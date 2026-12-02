import assert from 'node:assert/strict';
import { createHmac, randomBytes, timingSafeEqual } from 'node:crypto';
import { mkdtempSync, readdirSync, rmSync } from 'node:fs';
import type { AddressInfo } from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { after, before, describe, it } from 'node:test';
import type { Server } from 'node:http';
import { createApp, inboxForKey } from '../src/app';
import type { RelayConfig } from '../src/config';
import { InboxStore } from '../src/store';

// Hiwdo's own example from its Webhook guide (test secret, not a real one). Signature verified against the guide.
const SAMPLE_SECRET = 'hw_3f9c2a7e1b4d8f6a0c5e9b2d7f1a4c8e6b0d3f9a2c7e5b1d';
const SAMPLE_DONATION = {
  ref: '6f1c2a9e4b7d4e0a9c3f2d8b1e5a7c40',
  donatorName: 'ต้นกล้า',
  amount: 100,
  message: 'สู้ ๆ นะ',
  paymentMethod: 'bank',
  time: 1792683703479,
};
const SAMPLE_BODY = JSON.stringify({ data: Buffer.from(JSON.stringify(SAMPLE_DONATION), 'utf8').toString('base64') });
const SAMPLE_SIGNATURE = 'sha256=48b23b39d970b86dde4a4ce3ae7cf5c7b175e3b85a5803011cb0a9c9bc2d552d';

const sign = (secret: string, body: string | Buffer): string => 'sha256=' + createHmac('sha256', secret).update(body).digest('hex');
const newKey = (): string => randomBytes(32).toString('base64url');

/** what BP3 does with a pulled item: check the signature on the exact bytes, then decode */
function verifyLikeBp3(item: { body: string; signature: string }, secret: string): Record<string, unknown> | null {
  const raw = Buffer.from(item.body, 'base64');
  const m = /^sha256=([0-9a-f]{64})$/i.exec(item.signature);
  if (!m) return null;
  const expected = createHmac('sha256', secret).update(raw).digest();
  const got = Buffer.from(m[1], 'hex');
  if (got.length !== expected.length || !timingSafeEqual(got, expected)) return null;
  return JSON.parse(Buffer.from(JSON.parse(raw.toString('utf8')).data, 'base64').toString('utf8'));
}

function config(dataDir: string, extra: Partial<RelayConfig> = {}): RelayConfig {
  return {
    basePath: '',
    dataDir,
    ttlMs: 24 * 3600_000,
    maxItemsPerInbox: 200,
    maxInboxes: 20000,
    pullWaitMaxMs: 25_000,
    webhookPerMinute: 120,
    pullPerMinute: 120,
    forgetAfterMs: 30 * 86400_000,
    ...extra,
  };
}

interface Running {
  base: string;
  store: InboxStore;
  close: () => Promise<void>;
}

async function start(cfg: RelayConfig, now: () => number = Date.now): Promise<Running> {
  const store = new InboxStore(cfg, now);
  const app = createApp(cfg, store, now);
  const server: Server = await new Promise((resolve) => {
    const s = app.listen(0, '127.0.0.1', () => resolve(s));
  });
  const { port } = server.address() as AddressInfo;
  return {
    base: `http://127.0.0.1:${port}`,
    store,
    close: async () => {
      store.releaseAll();
      await new Promise<void>((resolve) => server.close(() => resolve()));
      server.closeAllConnections?.();
      await store.flush();
    },
  };
}

const post = (base: string, inbox: string, body: string, signature?: string): Promise<Response> =>
  fetch(`${base}/hiwdo/${inbox}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'User-Agent': 'Hiwdo-Webhook/1', ...(signature ? { 'X-Hiwdo-Signature': signature } : {}) },
    body,
  });

const pull = async (base: string, key: string, afterId = 0, wait = 0, signal?: AbortSignal) => {
  const res = await fetch(`${base}/bp3/pull?after=${afterId}&wait=${wait}`, { headers: { Authorization: `Bearer ${key}` }, signal });
  return { status: res.status, json: (await res.json()) as any };
};

describe('hiwdo relay', () => {
  let dir: string;
  let relay: Running;

  before(async () => {
    dir = mkdtempSync(path.join(os.tmpdir(), 'hiwdo-relay-'));
    relay = await start(config(dir));
  });
  after(async () => {
    await relay.close();
    rmSync(dir, { recursive: true, force: true });
  });

  it("Hiwdo's guide example: our signature check gives the same value the guide shows", () => {
    assert.equal(sign(SAMPLE_SECRET, SAMPLE_BODY), SAMPLE_SIGNATURE);
  });

  it('health answers', async () => {
    const res = await fetch(`${relay.base}/health`);
    assert.equal(res.status, 200);
    assert.equal(((await res.json()) as any).ok, true);
  });

  it('a donation goes Hiwdo -> relay -> BP3 byte for byte, and BP3 can verify it', async () => {
    const key = newKey();
    const inbox = inboxForKey(key);
    const res = await post(relay.base, inbox, SAMPLE_BODY, SAMPLE_SIGNATURE);
    assert.equal(res.status, 200);
    const { status, json } = await pull(relay.base, key);
    assert.equal(status, 200);
    assert.equal(json.items.length, 1);
    assert.equal(Buffer.from(json.items[0].body, 'base64').toString('utf8'), SAMPLE_BODY);
    assert.deepEqual(verifyLikeBp3(json.items[0], SAMPLE_SECRET), SAMPLE_DONATION);
    assert.equal(verifyLikeBp3(json.items[0], 'hw_wrong_secret'), null, 'a wrong secret must not verify');
  });

  it('the webhook URL answers a plain visit, and health says which API it speaks', async () => {
    assert.equal((await fetch(`${relay.base}/hiwdo/${inboxForKey(newKey())}`)).status, 200);
    assert.equal(((await (await fetch(`${relay.base}/health`)).json()) as any).api, 1);
  });

  it('a different signature format from Hiwdo in future still reaches BP3 untouched', async () => {
    const key = newKey();
    await post(relay.base, inboxForKey(key), '{"v":2,"payload":"abc"}', 't=1,v1=abcdef');
    const { json } = await pull(relay.base, key);
    assert.equal(json.items[0].signature, 't=1,v1=abcdef');
    assert.equal(Buffer.from(json.items[0].body, 'base64').toString('utf8'), '{"v":2,"payload":"abc"}');
  });

  it('a forged donation is stored but fails BP3\'s check', async () => {
    const key = newKey();
    const inbox = inboxForKey(key);
    const fake = JSON.stringify({ data: Buffer.from(JSON.stringify({ ...SAMPLE_DONATION, amount: 99999 })).toString('base64') });
    assert.equal((await post(relay.base, inbox, fake, SAMPLE_SIGNATURE)).status, 200);
    const { json } = await pull(relay.base, key);
    assert.equal(verifyLikeBp3(json.items[0], SAMPLE_SECRET), null);
  });

  it('handled donations are deleted when BP3 asks for newer ones', async () => {
    const key = newKey();
    const inbox = inboxForKey(key);
    await post(relay.base, inbox, SAMPLE_BODY, SAMPLE_SIGNATURE);
    await post(relay.base, inbox, SAMPLE_BODY, SAMPLE_SIGNATURE);
    const first = await pull(relay.base, key);
    assert.equal(first.json.items.length, 2);
    const lastId = first.json.items[1].id;
    assert.ok(first.json.items[0].id < lastId, 'ids go up');
    const second = await pull(relay.base, key, lastId);
    assert.equal(second.json.items.length, 0);
    assert.equal(relay.store.status(inbox).pending, 0);
  });

  it('a held pull answers as soon as a donation arrives', async () => {
    const key = newKey();
    const inbox = inboxForKey(key);
    const t0 = Date.now();
    const waiting = pull(relay.base, key, 0, 10);
    await new Promise((r) => setTimeout(r, 300));
    await post(relay.base, inbox, SAMPLE_BODY, SAMPLE_SIGNATURE);
    const { json } = await waiting;
    const took = Date.now() - t0;
    assert.equal(json.items.length, 1);
    assert.ok(took < 2000, `answered in ${took} ms`);
  });

  it('a held pull with nothing arriving ends empty after the wait', async () => {
    const t0 = Date.now();
    const { json } = await pull(relay.base, newKey(), 0, 1);
    assert.equal(json.items.length, 0);
    assert.ok(Date.now() - t0 >= 900);
  });

  it('BP3 hanging up while waiting leaves nothing behind', async () => {
    const key = newKey();
    const inbox = inboxForKey(key);
    const ctl = new AbortController();
    const waiting = pull(relay.base, key, 0, 10, ctl.signal).catch(() => 'aborted');
    await new Promise((r) => setTimeout(r, 200));
    ctl.abort();
    assert.equal(await waiting, 'aborted');
    await new Promise((r) => setTimeout(r, 200));
    assert.equal((relay.store as any).waiters.has(inbox), false);
  });

  it('one key cannot read another streamer\'s donations', async () => {
    const a = newKey();
    await post(relay.base, inboxForKey(a), SAMPLE_BODY, SAMPLE_SIGNATURE);
    const { json } = await pull(relay.base, newKey());
    assert.equal(json.items.length, 0);
  });

  it('bad requests are refused', async () => {
    const inbox = inboxForKey(newKey());
    assert.equal((await post(relay.base, 'not-an-inbox', SAMPLE_BODY, SAMPLE_SIGNATURE)).status, 404);
    assert.equal((await post(relay.base, inbox, SAMPLE_BODY)).status, 401, 'no signature');
    assert.equal((await post(relay.base, inbox, SAMPLE_BODY, 'x'.repeat(600))).status, 401, 'oversized signature');
    assert.equal((await post(relay.base, inbox, 'not json', SAMPLE_SIGNATURE)).status, 400);
    assert.equal((await post(relay.base, inbox, '{}', SAMPLE_SIGNATURE)).status, 400);
    assert.equal((await post(relay.base, inbox, '', SAMPLE_SIGNATURE)).status, 400);
    assert.equal((await post(relay.base, inbox, JSON.stringify({ data: 'x'.repeat(120_000) }), SAMPLE_SIGNATURE)).status, 413);
    assert.equal((await fetch(`${relay.base}/bp3/pull`)).status, 401, 'pull without key');
    assert.equal((await fetch(`${relay.base}/bp3/pull`, { headers: { Authorization: 'Bearer short' } })).status, 401);
    assert.equal(relay.store.status(inbox).pending, 0);
  });

  it('status gives the webhook path and says when something last arrived', async () => {
    const key = newKey();
    const inbox = inboxForKey(key);
    const get = async () => (await (await fetch(`${relay.base}/bp3/status`, { headers: { Authorization: `Bearer ${key}` } })).json()) as any;
    const empty = await get();
    assert.equal(empty.webhookPath, `/hiwdo/${inbox}`);
    assert.equal(empty.lastReceivedAt, null);
    await post(relay.base, inbox, SAMPLE_BODY, SAMPLE_SIGNATURE);
    const after1 = await get();
    assert.equal(after1.pending, 1);
    assert.ok(after1.lastReceivedAt > 0);
  });
});

describe('hiwdo relay: storage and limits', () => {
  it('BASE_PATH serves everything under a sub-path', async () => {
    const dir = mkdtempSync(path.join(os.tmpdir(), 'hiwdo-relay-'));
    const relay = await start(config(dir, { basePath: '/bp3-relay' }));
    try {
      const key = newKey();
      assert.equal((await fetch(`${relay.base}/health`)).status, 404);
      assert.equal((await post(`${relay.base}/bp3-relay`, inboxForKey(key), SAMPLE_BODY, SAMPLE_SIGNATURE)).status, 200);
      const { json } = await pull(`${relay.base}/bp3-relay`, key);
      assert.equal(json.items.length, 1);
    } finally {
      await relay.close();
      rmSync(dir, { recursive: true, force: true });
    }
  });

  it('waiting donations survive a server restart', async () => {
    const dir = mkdtempSync(path.join(os.tmpdir(), 'hiwdo-relay-'));
    try {
      const key = newKey();
      const first = await start(config(dir));
      await post(first.base, inboxForKey(key), SAMPLE_BODY, SAMPLE_SIGNATURE);
      await first.close();
      const second = await start(config(dir));
      const { json } = await pull(second.base, key);
      await second.close();
      assert.equal(json.items.length, 1);
      assert.deepEqual(verifyLikeBp3(json.items[0], SAMPLE_SECRET), SAMPLE_DONATION);
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
  });

  it('unpicked donations expire, and long-gone streamers are forgotten', async () => {
    const dir = mkdtempSync(path.join(os.tmpdir(), 'hiwdo-relay-'));
    let clock = Date.now();
    const relay = await start(config(dir, { ttlMs: 60_000, forgetAfterMs: 120_000 }), () => clock);
    try {
      const key = newKey();
      const inbox = inboxForKey(key);
      await post(relay.base, inbox, SAMPLE_BODY, SAMPLE_SIGNATURE);
      clock += 30_000;
      await relay.store.sweep();
      assert.equal(relay.store.status(inbox).pending, 1, 'still inside the time limit');
      clock += 40_000;
      await relay.store.sweep();
      assert.equal(relay.store.status(inbox).pending, 0, 'expired');
      assert.equal(readdirSync(dir).length, 1, 'file kept so "last received" is remembered');
      clock += 120_000;
      await relay.store.sweep();
      assert.equal(readdirSync(dir).length, 0, 'forgotten');
    } finally {
      await relay.close();
      rmSync(dir, { recursive: true, force: true });
    }
  });

  it('per-streamer queue is capped (oldest dropped) and the server-wide cap answers 503', async () => {
    const dir = mkdtempSync(path.join(os.tmpdir(), 'hiwdo-relay-'));
    const relay = await start(config(dir, { maxItemsPerInbox: 3, maxInboxes: 1 }));
    try {
      const key = newKey();
      const inbox = inboxForKey(key);
      for (let i = 0; i < 5; i += 1) assert.equal((await post(relay.base, inbox, SAMPLE_BODY, SAMPLE_SIGNATURE)).status, 200);
      assert.equal(relay.store.status(inbox).pending, 3);
      assert.equal((await post(relay.base, inboxForKey(newKey()), SAMPLE_BODY, SAMPLE_SIGNATURE)).status, 503);
    } finally {
      await relay.close();
      rmSync(dir, { recursive: true, force: true });
    }
  });

  it('a flood of webhooks to one inbox is slowed down', async () => {
    const dir = mkdtempSync(path.join(os.tmpdir(), 'hiwdo-relay-'));
    const relay = await start(config(dir, { webhookPerMinute: 5 }));
    try {
      const inbox = inboxForKey(newKey());
      const codes: number[] = [];
      for (let i = 0; i < 7; i += 1) codes.push((await post(relay.base, inbox, SAMPLE_BODY, SAMPLE_SIGNATURE)).status);
      assert.deepEqual(codes, [200, 200, 200, 200, 200, 429, 429]);
    } finally {
      await relay.close();
      rmSync(dir, { recursive: true, force: true });
    }
  });
});
