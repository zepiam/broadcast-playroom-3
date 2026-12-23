"""Helper processes for verify_relay_core.py (PyAV blocks the whole interpreter during network I/O, so the fake
OBS and the fake platforms must run in their own processes).
  publish <port> <seconds>      stream a 640x360 test picture + silent AAC like OBS would
  sink <port> <out.json>        act as a platform: accept one RTMP publish, decode it, write counts to out.json
"""
import sys, time, json
from fractions import Fraction
import av, numpy as np

def publish(port, seconds):
    out = av.open(f'rtmp://127.0.0.1:{port}/live/test', 'w', format='flv', timeout=10)
    v = out.add_stream('libx264', rate=30); v.width, v.height = 640, 360; v.pix_fmt = 'yuv420p'
    v.options = {'g': '30', 'preset': 'ultrafast', 'tune': 'zerolatency', 'b': '1500k'}
    a = out.add_stream('aac', rate=48000); a.layout = 'stereo'
    t0 = time.time(); n = 0; samples = 0
    while time.time() - t0 < seconds:
        img = np.zeros((360, 640, 3), np.uint8); img[:, :, 0] = (n * 4) % 255; img[(n * 3) % 360, :, :] = 255
        f = av.VideoFrame.from_ndarray(img, format='rgb24'); f.pts = n; f.time_base = Fraction(1, 30)
        for p in v.encode(f): out.mux(p)
        while samples < (n + 1) * 1600:
            af = av.AudioFrame.from_ndarray(np.zeros((2, 1024), np.float32), format='fltp', layout='stereo'); af.sample_rate = 48000; af.pts = samples
            for p in a.encode(af): out.mux(p)
            samples += 1024
        n += 1
        time.sleep(max(0, t0 + n / 30 - time.time()))
    for p in v.encode(): out.mux(p)
    out.close()

def sink(port, path):
    r = {'video': 0, 'keys': 0, 'audio': 0, 'decoded': 0, 'size': None, 'err': '', 'first_key': None}
    def save(): open(path, 'w').write(json.dumps(r))
    save()
    try:
        c = av.open(f'rtmp://127.0.0.1:{port}/app', format='flv', options={'listen': '1'}, timeout=(60, 15))
        for pkt in c.demux():
            if pkt.dts is None: continue
            if pkt.stream.type == 'video':
                if r['first_key'] is None: r['first_key'] = bool(pkt.is_keyframe)
                r.setdefault('t_first', time.time()); r['t_last'] = time.time()
                r['video'] += 1; r['keys'] += bool(pkt.is_keyframe)
                try:
                    for fr in pkt.decode(): r['decoded'] += 1; r['size'] = [fr.width, fr.height]
                except Exception: pass
            elif pkt.stream.type == 'audio': r['audio'] += 1
            if r['video'] % 30 == 0: save()
        c.close()
    except Exception as e:
        r['err'] = str(e)[:200]
    save()

if __name__ == '__main__':
    if sys.argv[1] == 'publish': publish(int(sys.argv[2]), float(sys.argv[3]))
    else: sink(int(sys.argv[2]), sys.argv[3])
