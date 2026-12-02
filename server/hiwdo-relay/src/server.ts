import { createApp, RELAY_VERSION } from './app';
import { configFromEnv } from './config';
import { InboxStore } from './store';

const cfg = configFromEnv();
const store = new InboxStore(cfg);
const app = createApp(cfg, store);

const host = process.env.HOST || '127.0.0.1';
const port = Number(process.env.PORT || 3002);

const server = app.listen(port, host, () => {
  console.log(`[hiwdo-relay] v${RELAY_VERSION} listening on http://${host}:${port}  data: ${cfg.dataDir}`);
});
// long pulls are held up to PULL_WAIT_MAX_SECONDS; keep sockets open a little longer than that
server.keepAliveTimeout = cfg.pullWaitMaxMs + 10_000;
server.headersTimeout = cfg.pullWaitMaxMs + 15_000;
server.requestTimeout = cfg.pullWaitMaxMs + 20_000;

const sweeper = setInterval(() => {
  store.sweep().catch((err) => console.error('[hiwdo-relay] sweep failed:', (err as Error).message));
}, 10 * 60_000);
sweeper.unref();

let stopping = false;
function shutdown(signal: string): void {
  if (stopping) return;
  stopping = true;
  console.log(`[hiwdo-relay] ${signal}: stopping`);
  clearInterval(sweeper);
  store.releaseAll();
  server.close(() => {
    store.flush().finally(() => process.exit(0));
  });
  setTimeout(() => process.exit(0), 5000).unref();
}
process.on('SIGINT', () => shutdown('SIGINT'));
process.on('SIGTERM', () => shutdown('SIGTERM'));
