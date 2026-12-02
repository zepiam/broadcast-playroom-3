import path from 'node:path';

export interface RelayConfig {
  /** serve under a sub-path, e.g. "/bp3-relay" (empty = at the root) */
  basePath: string;
  /** where waiting donations are kept (one small JSON file per streamer) */
  dataDir: string;
  /** a donation BP3 never picks up is deleted after this long (Hiwdo itself retries for 24 h) */
  ttlMs: number;
  /** most donations kept waiting per streamer; the oldest are dropped past this */
  maxItemsPerInbox: number;
  /** most streamers this server holds at once; new ones get 503 (Hiwdo retries) past this */
  maxInboxes: number;
  /** longest time BP3's "wait for a donation" request is held open */
  pullWaitMaxMs: number;
  /** requests per minute: Hiwdo posts per streamer, BP3 pulls per streamer */
  webhookPerMinute: number;
  pullPerMinute: number;
  /** a streamer with nothing waiting and no donation for this long has its file removed */
  forgetAfterMs: number;
}

function num(name: string, fallback: number): number {
  const raw = process.env[name];
  if (raw === undefined || raw === '') return fallback;
  const value = Number(raw);
  if (!Number.isFinite(value) || value <= 0) throw new Error(`${name} must be a positive number (got "${raw}")`);
  return value;
}

export function configFromEnv(): RelayConfig {
  const base = (process.env.BASE_PATH || '').trim().replace(/\/+$/, '');
  if (base && !/^\/[A-Za-z0-9._~\/-]*$/.test(base)) throw new Error(`BASE_PATH must look like /some/path (got "${base}")`);
  return {
    basePath: base,
    dataDir: path.resolve(process.env.DATA_DIR || path.join(__dirname, '..', '..', 'data')),
    ttlMs: num('TTL_HOURS', 24) * 3600_000,
    maxItemsPerInbox: num('MAX_ITEMS_PER_INBOX', 200),
    maxInboxes: num('MAX_INBOXES', 20000),
    pullWaitMaxMs: num('PULL_WAIT_MAX_SECONDS', 25) * 1000,
    webhookPerMinute: num('WEBHOOK_PER_MINUTE', 120),
    pullPerMinute: num('PULL_PER_MINUTE', 120),
    forgetAfterMs: num('FORGET_AFTER_DAYS', 30) * 86400_000,
  };
}
