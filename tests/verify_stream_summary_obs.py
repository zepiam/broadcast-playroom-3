"""Stream summary over the real WebSocket path: a stand-in OBS that speaks obs-websocket 5 on this PC, the app's own monitor
and the real obsws library. Start, stop, OBS closed mid-stream, OBS back. Never touches the owner's OBS (own port, own data folder)."""
import os, sys, json, time, threading, asyncio, socket, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT); sys.dont_write_bytecode = True
os.environ['BP3_TEST_ISOLATE'] = '1'
import websockets
import launch_dev as L
L.LAYOUT_FILE = str(Path(tempfile.mkdtemp()) / 'l.json'); L._LAYOUT_CACHE = None   # the summaries go beside the layout
res = []
def check(n, ok, d=''): res.append(bool(ok)); print('PASS' if ok else 'FAIL', n, '' if ok else d, flush=True)
def until(fn, t=8):
    end = time.time() + t
    while time.time() < end:
        if fn(): return True
        time.sleep(.05)
    return bool(fn())
s = socket.socket(); s.bind(('127.0.0.1', 0)); PORT = s.getsockname()[1]; s.close()
class Obs:
    def __init__(self): self.live = 0; self.clients = set(); self.asked = 0
    def answer(self, kind):
        d = int((time.time() - self.live) * 1000) if self.live else 0
        return {'GetVersion': {'obsVersion': '31.0.0', 'obsWebSocketVersion': '5.5.4', 'rpcVersion': 1, 'availableRequests': [], 'supportedImageFormats': [], 'platform': 'windows', 'platformDescription': ''},
                'GetStreamStatus': {'outputActive': bool(self.live), 'outputReconnecting': False, 'outputTimecode': '00:00:00.000', 'outputDuration': d, 'outputCongestion': 0, 'outputBytes': 1, 'outputSkippedFrames': 0, 'outputTotalFrames': 1},
                'GetCurrentProgramScene': {'currentProgramSceneName': 'Game', 'sceneName': 'Game', 'sceneUuid': 'x'}, 'GetSceneItemList': {'sceneItems': []}, 'GetInputList': {'inputs': []}}.get(kind, {})
    async def client(self, ws, *_):
        await ws.send(json.dumps({'op': 0, 'd': {'obsWebSocketVersion': '5.5.4', 'rpcVersion': 1}})); self.clients.add(ws)
        try:
            async for raw in ws:
                m = json.loads(raw)
                if m['op'] == 1: await ws.send(json.dumps({'op': 2, 'd': {'negotiatedRpcVersion': 1}}))
                if m['op'] == 6:
                    self.asked += 1; d = m['d']
                    await ws.send(json.dumps({'op': 7, 'd': {'requestType': d['requestType'], 'requestId': d['requestId'], 'requestStatus': {'result': True, 'code': 100}, 'responseData': self.answer(d['requestType'])}}))
        except Exception: pass
        finally: self.clients.discard(ws)
    def open(self):
        up = threading.Event()
        async def main():
            self.loop = asyncio.get_running_loop(); self.end = asyncio.Event()
            async with websockets.serve(self.client, '127.0.0.1', PORT): up.set(); await self.end.wait()
        self.t = threading.Thread(target=lambda: asyncio.run(main()), daemon=True); self.t.start(); return up.wait(5)
    def close(self): self.loop.call_soon_threadsafe(self.end.set); self.t.join(8)
    def set(self, on):
        self.live = time.time() if on else 0; ev = {'op': 5, 'd': {'eventType': 'StreamStateChanged', 'eventIntent': 64, 'eventData': {'outputActive': on, 'outputState': 'OBS_WEBSOCKET_OUTPUT_' + ('STARTED' if on else 'STOPPED')}}}
        async def go(): [await c.send(json.dumps(ev)) for c in list(self.clients)]
        asyncio.run_coroutine_threadsafe(go(), self.loop).result(5)
import stream_summary as M
M.MIN_SECONDS = 2; M.OBS_LOST_SECONDS = 3
O = L.obs_connection; T = L.stream_summary; fake = Obs()
check('works in its own data folders', 'broadcast playroom 3' not in (str(O.path) + str(T._path('2026-12-31_12-00-00', '.json'))).lower())
O.save({'enabled': True, 'host': '127.0.0.1', 'port': PORT, 'password': ''})
if not O.thread: O.start()
fake.open(); check('the app finds OBS', until(lambda: O.state == 'connected', 12), O.state)
time.sleep(1); check('OBS open but not streaming: nothing counted', T.live is None and T.pending is None and T.state()['hears_obs'])
t = time.time(); fake.set(True); check('Start Streaming begins a round', until(lambda: T.live is not None), str(O.stream)); print('   heard after %.1f s' % (time.time() - t))
L.overlay_events.publish({'event': 'CHAT_MESSAGE', 'payload': {'username': 'Luna', 'platform_key': 'twitch', 'event': 'message', 'text': 'hi'}}); time.sleep(3)
t = time.time(); fake.set(False); check('Stop Streaming brings the question', until(lambda: T.pending is not None)); print('   asked after %.1f s' % (time.time() - t))
check('with what was counted', T.pending and T.pending['messages'] == 1 and T.live is None, str(T.pending))
T.answer(False); fake.set(True); until(lambda: T.live is not None); time.sleep(2.5)
fake.close(); check('OBS closed in the middle: asked after the wait', until(lambda: T.pending is not None, 20)); T.answer(True); check('kept', len(T.list()) == 1)
fake.live = 0; fake.open(); check('OBS opened again is found by itself', until(lambda: O.state == 'connected', 15)); time.sleep(1); check('and starts nothing', T.live is None and T.pending is None)
print('ALL PASS' if all(res) else 'SOME FAILED', f'{sum(res)}/{len(res)}'); sys.stdout.flush(); os._exit(not all(res))
