import { createHash } from 'node:crypto';
import express, { type NextFunction, type Request, type Response } from 'express';
import type { RelayConfig } from './config';
import { InboxStore, isInboxId } from './store';

export const RELAY_VERSION = '1.0.0';
/** bumped only if the BP3-facing API ever changes in a way old BP3 versions can't use */
export const RELAY_API = 1;
const PULL_BATCH = 50;
const KEY_RE = /^[A-Za-z0-9_-]{32,128}$/;
// The relay does not check the signature (it has no secret) or read the donation: BP3 does both. So it only asks for
// what any Hiwdo webhook has, which keeps it working even if Hiwdo changes its fields or signature format.
const SIGNATURE_RE = /^[!-~]{1,512}$/;

/**
 * BP3 makes a random read key on the streamer's PC and keeps it there. The inbox id in the Hiwdo webhook URL is
 * derived from it one way, so someone who sees the webhook URL still cannot read the donations.
 */
export function inboxForKey(key: string): string {
  return createHash('sha256').update(`bp3-hiwdo-inbox:${key}`).digest('hex').slice(0, 32);
}

class PerMinute {
  private readonly hits = new Map<string, { start: number; count: number }>();
  constructor(private readonly limit: number, private readonly now: () => number) {}
  allow(key: string): boolean {
    const now = this.now();
    const entry = this.hits.get(key);
    if (!entry || now - entry.start >= 60_000) {
      this.hits.set(key, { start: now, count: 1 });
      if (this.hits.size > 50_000) this.prune(now);
      return true;
    }
    entry.count += 1;
    return entry.count <= this.limit;
  }
  prune(now: number): void {
    for (const [key, entry] of this.hits) if (now - entry.start >= 60_000) this.hits.delete(key);
  }
}

function readKey(req: Request): string | null {
  const header = String(req.get('authorization') || '');
  const match = /^Bearer\s+(\S+)$/i.exec(header);
  return match && KEY_RE.test(match[1]) ? match[1] : null;
}

function parseAfter(value: unknown): number {
  const text = typeof value === 'string' ? value : '';
  return /^\d{1,16}$/.test(text) ? Number(text) : 0;
}

export function createApp(cfg: RelayConfig, store: InboxStore, now: () => number = Date.now): express.Express {
  const app = express();
  app.disable('x-powered-by');
  const r = express.Router();
  app.use(cfg.basePath || '/', r);
  const webhookLimit = new PerMinute(cfg.webhookPerMinute, now);
  const pullLimit = new PerMinute(cfg.pullPerMinute, now);
  setInterval(() => {
    webhookLimit.prune(now());
    pullLimit.prune(now());
  }, 5 * 60_000).unref();

  r.get('/health', (_req, res) => {
    res.json({ ok: true, service: 'bp3-hiwdo-relay', version: RELAY_VERSION, api: RELAY_API });
  });

  // ---- Hiwdo -> relay -------------------------------------------------------------------------------------------
  // Hiwdo needs a 2xx within 5 s, so this only checks the shape, stores the raw body, and answers.
  r.post('/hiwdo/:inbox', express.raw({ type: () => true, limit: '100kb' }), async (req: Request, res: Response) => {
    const inbox = String(req.params.inbox || '');
    if (!isInboxId(inbox)) return res.status(404).json({ ok: false, error: 'unknown inbox' });
    const signature = String(req.get('x-hiwdo-signature') || '').trim();
    if (!SIGNATURE_RE.test(signature)) return res.status(401).json({ ok: false, error: 'Invalid signature' });
    const body: Buffer = Buffer.isBuffer(req.body) ? req.body : Buffer.alloc(0);
    try {
      const parsed = JSON.parse(body.toString('utf8'));
      if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed) || !Object.keys(parsed).length) throw new Error('empty');
    } catch {
      return res.status(400).json({ ok: false, error: 'a JSON body is required' });
    }
    if (!webhookLimit.allow(inbox)) return res.status(429).json({ ok: false, error: 'too many requests' });
    try {
      const stored = await store.add(inbox, body, signature);
      if (!stored) return res.status(503).json({ ok: false, error: 'relay is full, try again later' });
    } catch (err) {
      console.error('[hiwdo-relay] could not store a webhook:', (err as Error).message);
      return res.status(500).json({ ok: false, error: 'could not store' }); // Hiwdo retries
    }
    return res.json({ ok: true });
  });

  // some services open the URL once to see that it exists; answer plainly
  r.get('/hiwdo/:inbox', (req: Request, res: Response) => {
    if (!isInboxId(String(req.params.inbox || ''))) return res.status(404).json({ ok: false, error: 'unknown inbox' });
    return res.json({ ok: true, service: 'bp3-hiwdo-relay' });
  });

  // ---- BP3 -> relay -------------------------------------------------------------------------------------------
  r.use('/bp3', (_req, res, next) => {
    res.set('Cache-Control', 'no-store');
    next();
  });

  // GET /bp3/pull?after=<last id handled>&wait=<seconds>
  // Deletes everything up to `after`, then returns what is newer. With wait>0 it holds the request open until a
  // donation arrives (or the time runs out), so BP3 sees donations at once without asking every few seconds.
  r.get('/bp3/pull', async (req: Request, res: Response) => {
    const key = readKey(req);
    if (!key) return res.status(401).json({ ok: false, error: 'missing or malformed key' });
    const inbox = inboxForKey(key);
    if (!pullLimit.allow(inbox)) return res.status(429).json({ ok: false, error: 'too many requests' });
    const after = parseAfter(req.query.after);
    const waitMs = Math.min(Math.max(Number(req.query.wait) || 0, 0) * 1000, cfg.pullWaitMaxMs);
    try {
      await store.ack(inbox, after);
    } catch (err) {
      console.error('[hiwdo-relay] could not delete handled donations:', (err as Error).message);
    }
    let items = store.pending(inbox, after);
    if (!items.length && waitMs > 0) {
      await store.waitForItems(inbox, waitMs, (stop) => res.on('close', stop));
      if (res.writableEnded || res.destroyed) return; // BP3 hung up while waiting
      items = store.pending(inbox, after);
    }
    store.markPulled(inbox);
    return res.json({
      ok: true,
      inbox,
      items: items.slice(0, PULL_BATCH),
      more: items.length > PULL_BATCH,
      serverTime: now(),
    });
  });

  // GET /bp3/status -> the webhook path to give Hiwdo, plus whether anything has ever arrived
  r.get('/bp3/status', (req: Request, res: Response) => {
    const key = readKey(req);
    if (!key) return res.status(401).json({ ok: false, error: 'missing or malformed key' });
    const inbox = inboxForKey(key);
    if (!pullLimit.allow(inbox)) return res.status(429).json({ ok: false, error: 'too many requests' });
    return res.json({ ok: true, inbox, webhookPath: `/hiwdo/${inbox}`, ...store.status(inbox), serverTime: now() });
  });

  app.use((_req, res) => {
    res.status(404).json({ ok: false, error: 'not found' });
  });

  app.use((err: { type?: string; status?: number }, _req: Request, res: Response, _next: NextFunction) => {
    if (err && err.type === 'entity.too.large') return res.status(413).json({ ok: false, error: 'body too large' });
    const status = err && typeof err.status === 'number' && err.status >= 400 && err.status < 500 ? err.status : 500;
    if (status === 500) console.error('[hiwdo-relay] error:', err);
    return res.status(status).json({ ok: false, error: status === 500 ? 'server error' : 'bad request' });
  });

  return app;
}
