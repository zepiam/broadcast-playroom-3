import { promises as fsp, mkdirSync, readdirSync, readFileSync } from 'node:fs';
import path from 'node:path';
import type { RelayConfig } from './config';

/** One webhook exactly as Hiwdo sent it. The relay never decodes or trusts it: BP3 checks the signature itself. */
export interface StoredItem {
  id: number;
  /** the raw request body, base64 (byte-exact, so the HMAC still matches) */
  body: string;
  /** the X-Hiwdo-Signature header as received */
  signature: string;
  receivedAt: number;
}

interface InboxRecord {
  lastId: number;
  lastReceivedAt: number;
  items: StoredItem[];
}

const INBOX_RE = /^[0-9a-f]{32}$/;
export const isInboxId = (value: string): boolean => INBOX_RE.test(value);

const MAX_WAITERS_PER_INBOX = 4;

export class InboxStore {
  private readonly records = new Map<string, InboxRecord>();
  private readonly known = new Set<string>();
  private readonly writes = new Map<string, Promise<void>>();
  private readonly waiters = new Map<string, Set<() => void>>();
  private readonly lastPulledAt = new Map<string, number>();

  constructor(private readonly cfg: RelayConfig, private readonly now: () => number = Date.now) {
    mkdirSync(cfg.dataDir, { recursive: true });
    for (const name of readdirSync(cfg.dataDir)) {
      const id = name.endsWith('.json') ? name.slice(0, -5) : '';
      if (isInboxId(id)) this.known.add(id);
    }
  }

  get inboxCount(): number {
    return this.known.size;
  }

  private file(inbox: string): string {
    return path.join(this.cfg.dataDir, `${inbox}.json`);
  }

  private load(inbox: string): InboxRecord | undefined {
    const cached = this.records.get(inbox);
    if (cached) return cached;
    if (!this.known.has(inbox)) return undefined;
    let record: InboxRecord = { lastId: 0, lastReceivedAt: 0, items: [] };
    try {
      const parsed = JSON.parse(readFileSync(this.file(inbox), 'utf8'));
      if (parsed && Array.isArray(parsed.items)) {
        record = {
          lastId: Number(parsed.lastId) || 0,
          lastReceivedAt: Number(parsed.lastReceivedAt) || 0,
          items: parsed.items.filter((it: StoredItem) => it && typeof it.body === 'string' && Number.isFinite(it.id)),
        };
      }
    } catch {
      // a damaged file starts empty; Hiwdo's retries refill anything that was not yet answered
    }
    this.records.set(inbox, record);
    return record;
  }

  /** writes are chained per inbox and land atomically (temp file + rename) */
  private save(inbox: string): Promise<void> {
    const previous = this.writes.get(inbox) || Promise.resolve();
    const next = previous.catch(() => undefined).then(async () => {
      const record = this.records.get(inbox);
      if (!record) return;
      const target = this.file(inbox);
      const temp = `${target}.${process.pid}.tmp`;
      await fsp.writeFile(temp, JSON.stringify(record));
      await fsp.rename(temp, target);
    });
    this.writes.set(inbox, next);
    void next.finally(() => {
      if (this.writes.get(inbox) === next) this.writes.delete(inbox);
    }).catch(() => undefined);
    return next;
  }

  /** stores one webhook; resolves once it is on disk. Returns false when the server is full (caller answers 503). */
  async add(inbox: string, body: Buffer, signature: string): Promise<boolean> {
    let record = this.load(inbox);
    if (!record) {
      if (this.known.size >= this.cfg.maxInboxes) return false;
      record = { lastId: 0, lastReceivedAt: 0, items: [] };
      this.records.set(inbox, record);
      this.known.add(inbox);
    }
    const now = this.now();
    // ids follow the clock, so they keep going up even if the data folder is lost or restored
    const id = Math.max(now * 1000, record.lastId + 1);
    record.lastId = id;
    record.lastReceivedAt = now;
    record.items.push({ id, body: body.toString('base64'), signature, receivedAt: now });
    if (record.items.length > this.cfg.maxItemsPerInbox) record.items.splice(0, record.items.length - this.cfg.maxItemsPerInbox);
    await this.save(inbox);
    this.wake(inbox);
    return true;
  }

  /** BP3 has handled everything up to and including `after`: those are deleted */
  async ack(inbox: string, after: number): Promise<void> {
    const record = this.load(inbox);
    if (!record || after <= 0) return;
    const before = record.items.length;
    record.items = record.items.filter((it) => it.id > after);
    if (record.items.length !== before) await this.save(inbox);
  }

  pending(inbox: string, after: number): StoredItem[] {
    const record = this.load(inbox);
    if (!record) return [];
    return record.items.filter((it) => it.id > after);
  }

  markPulled(inbox: string): void {
    this.lastPulledAt.set(inbox, this.now());
  }

  status(inbox: string): { pending: number; lastReceivedAt: number | null; lastPulledAt: number | null } {
    const record = this.load(inbox);
    return {
      pending: record ? record.items.length : 0,
      lastReceivedAt: record && record.lastReceivedAt ? record.lastReceivedAt : null,
      lastPulledAt: this.lastPulledAt.get(inbox) ?? null,
    };
  }

  /**
   * Holds a pull open until a donation arrives, the time runs out, or `onGone` fires (BP3 hung up).
   * A few BP3 windows may wait on the same inbox; past that the oldest waiter is answered first.
   */
  waitForItems(inbox: string, ms: number, onGone: (stop: () => void) => void): Promise<void> {
    return new Promise((resolve) => {
      let set = this.waiters.get(inbox);
      if (!set) {
        set = new Set();
        this.waiters.set(inbox, set);
      }
      if (set.size >= MAX_WAITERS_PER_INBOX) {
        const oldest = set.values().next().value;
        if (oldest) oldest();
      }
      let done = false;
      const finish = (): void => {
        if (done) return;
        done = true;
        clearTimeout(timer);
        const current = this.waiters.get(inbox);
        if (current) {
          current.delete(finish);
          if (!current.size) this.waiters.delete(inbox);
        }
        resolve();
      };
      const timer = setTimeout(finish, ms);
      set.add(finish);
      onGone(finish);
    });
  }

  private wake(inbox: string): void {
    const set = this.waiters.get(inbox);
    if (!set) return;
    for (const finish of [...set]) finish();
  }

  /** drops donations nobody picked up in time and forgets streamers who have been gone a long while */
  async sweep(): Promise<void> {
    const now = this.now();
    for (const inbox of [...this.known]) {
      const record = this.load(inbox);
      if (!record) continue;
      const before = record.items.length;
      record.items = record.items.filter((it) => now - it.receivedAt < this.cfg.ttlMs);
      const waiting = this.waiters.has(inbox);
      if (!record.items.length && !waiting && now - record.lastReceivedAt > this.cfg.forgetAfterMs) {
        await (this.writes.get(inbox) || Promise.resolve()).catch(() => undefined);
        await fsp.rm(this.file(inbox), { force: true });
        this.records.delete(inbox);
        this.known.delete(inbox);
        this.lastPulledAt.delete(inbox);
        continue;
      }
      if (record.items.length !== before) await this.save(inbox);
      if (!record.items.length && !waiting) {
        // keep memory small; the file stays. Let any queued write finish first so it still sees the record.
        await (this.writes.get(inbox) || Promise.resolve()).catch(() => undefined);
        if (!record.items.length && !this.waiters.has(inbox)) this.records.delete(inbox);
      }
    }
  }

  async flush(): Promise<void> {
    await Promise.all([...this.writes.values()].map((p) => p.catch(() => undefined)));
  }

  /** answers every held pull (used when the server shuts down) */
  releaseAll(): void {
    for (const inbox of [...this.waiters.keys()]) this.wake(inbox);
  }
}
