"""Seven voices to read chat (female v1-v3, male v1-v4), their recorded samples: the backup when a voice does not answer, every picker, both languages, and the
real service. python tests/verify_voice_choices.py"""
import os, sys, asyncio, threading, tempfile, time, json, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT); sys.dont_write_bytecode = True
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev as L, tts_service as T
L.LAYOUT_FILE = str(Path(tempfile.mkdtemp()) / 'l.json'); L._LAYOUT_CACHE = None
res = []
def check(n, ok, d=''): res.append(bool(ok)); print('PASS' if ok else 'FAIL', n, '' if ok else d, flush=True)
V = T.CHAT_VOICES
check('names: known kept, unknown is female', [T.clean_gender(x) for x in ('male3', 'female2', 'niwat', None, 'x', 'MALE')] == ['male3', 'female2', 'male', 'female', 'female', 'male'])
check('Thai and English use the picked voice, Japanese its own of the same sex', T.resolve_voice_for_lang('th', 'male2') == V['male2'] and T.resolve_voice_for_lang('en', 'female3') == V['female3'] and T.resolve_voice_for_lang('ja', 'male3') == 'ja-JP-KeitaNeural')
class S(T.TTSService):
    def __init__(s, dead): s._voice_trouble = {}; s.dead = dead; s.log = []
    async def _synthesize_single(s, text, voice, rate='', pitch='', volume=''): s.log.append((voice, pitch)); return b'' if voice in s.dead or text == '...' else b'ok'
run = lambda s, v, t='hi': (s.log.clear(), asyncio.run(s._synthesize_with_fallback(t, V[v])), [x[0] for x in s.log])[1:]
s = S({V['female']})
check('dead female v1: v2 reads, never a man pitched up', run(s, 'female') == (b'ok', [V['female'], V['female2']]) and all(p == '' for _, p in s.log))
run(s, 'female'); check('after two failures it rests: no more waiting', run(s, 'female')[1] == [V['female2']])
s._voice_trouble[V['female']] = (2, time.monotonic() - 1); s.dead = set(); check('tried again after the rest, and it is back', run(s, 'female')[1] == [V['female']] and not s._voice_trouble)
s = S({V['female'], V['female2'], V['female3']}); check('all women silent: the man in his own voice', run(s, 'female2')[1][-1] == V['male'])
s = S(set()); check('text nobody can read blames no voice', run(s, 'male2', '...')[0] == b'' and not s._voice_trouble)
check('every voice has its recorded sample, in dist too', all((ROOT / d / 'assets' / 'voices' / f'{k}.mp3').stat().st_size > 8000 for k in V for d in ('src', 'dist')))
from http.server import ThreadingHTTPServer
srv = ThreadingHTTPServer(('127.0.0.1', 0), L.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start(); B = f'http://127.0.0.1:{srv.server_port}'
real = T.tts_service.generate_audio_bytes; seen = []
def live():
    out = {}
    def one(k):
        t = time.time(); a = real('ลุงหมีใจดี บอกว่า hello ครับ', k, '+10%', '+5Hz'); out[k] = (len(a), round(time.time() - t, 1))
    th = [threading.Thread(target=one, args=(k,)) for k in V]; [x.start() for x in th]; [x.join() for x in th]; return out
r = live(); check('real service: every choice gives sound, with speed and pitch', all(n > 3000 for n, _ in r.values()), str(r)); print('   ', r)
T.tts_service.generate_audio_bytes = lambda text, gender='female', *a: seen.append(gender) or b'ID3' + b'0' * 50
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(args=['--autoplay-policy=no-user-gesture-required'])
    for lang in ('th', 'en'):
        c = b.new_context(viewport={'width': 1240, 'height': 800}); c.add_init_script(f"localStorage.setItem('bp3_lang','{lang}')"); er = []; c.route('**/api/rvc/models', lambda r: r.fulfill(status=404, body=''))   # the owner's RVC model would show instead
        g = c.new_page(); g.on('pageerror', lambda e: er.append(str(e))); g.goto(B + '/index.html'); g.wait_for_timeout(2200)
        with c.expect_page() as i: g.evaluate("openToolWindow('voice-settings')")
        w = i.value; w.on('pageerror', lambda e: er.append(str(e))); w.wait_for_timeout(2200)
        names = w.eval_on_selector_all('#win-voice-settings .voice-pick-name', 'e=>e.filter(x=>x.offsetWidth&&x.scrollWidth<=x.clientWidth+1).map(x=>x.innerText.trim())')
        f, m = ('หญิง', 'ชาย') if lang == 'th' else ('Female', 'Male'); want = [f'{f} v{n}' for n in (1, 2, 3)] + [f'{m} v{n}' for n in (1, 2, 3, 4)]
        check(f'{lang}: seven voices, nothing cut off', names == want, str(names))
        w.click('#winGenderFemale3'); w.wait_for_timeout(500)
        check(f'{lang}: only the pressed one is lit, main page follows', w.eval_on_selector_all('#win-voice-settings [data-voice-gender].active', 'e=>e.map(x=>x.dataset.voiceGender)') == ['female3'] and g.evaluate('window._currentVoiceGender') == 'female3', str(w.eval_on_selector_all('[data-voice-gender].active', 'e=>e.map(x=>x.dataset.voiceGender)')))
        lab = w.inner_text('#winVoiceStatusLabel'); check(f'{lang}: status names the voice', ('หญิง v3' if lang == 'th' else 'female v3') in lab, lab)
        got = []; w.on('response', lambda r: '/assets/voices/' in r.url and got.append((r.url.split('/')[-1], r.status, r.headers.get('content-type'))))
        playing = lambda: w.eval_on_selector_all('#win-voice-settings .voice-pick-say.play', 'e=>e.map(x=>x.parentNode.dataset.voiceGender)')
        say = lambda k: w.click(f'#win-voice-settings [data-voice-gender={k}] .voice-pick-say')
        say('male4'); w.wait_for_timeout(400); a = playing(); say('female2'); w.wait_for_timeout(400); b2 = playing()
        w.screenshot(path=str(Path(tempfile.gettempdir()) / f'voices_play_{lang}.png'))
        say('female2'); c2 = playing(); say('male3'); w.wait_for_timeout(300); d2 = playing(); w.wait_for_function("!document.querySelector('.voice-pick-say.play')", timeout=9000)
        check(f'{lang}: samples: one at a time, press again to stop, ends by itself, the choice stays', (a, b2, c2, d2) == (['male4'], ['female2'], [], ['male3']) and g.evaluate('window._currentVoiceGender') == 'female3', str((a, b2, c2, d2)))
        check(f'{lang}: samples come from the app itself', {x[0] for x in got} == {'male4.mp3', 'female2.mp3', 'male3.mp3'} and all(x[1] in (200, 206) and x[2] == 'audio/mpeg' for x in got), str(got))
        w.screenshot(path=str(Path(tempfile.gettempdir()) / f'voices_{lang}.png'))
        w.click('#winGenderMale2'); w.wait_for_timeout(300); g.click('#tbGenderToggle'); a = g.evaluate('window._currentVoiceGender'); g.click('#tbGenderToggle'); check(f'{lang}: the top button goes back and forth between the two last picks', (a, g.evaluate('window._currentVoiceGender')) == ('female3', 'male2'), a)
        g.evaluate("flipVoiceGender('female')"); check(f'{lang}: the OBS dock switch keeps the pick too', g.evaluate('window._currentVoiceGender') == 'female3')
        g.reload(); g.wait_for_timeout(1800); check(f'{lang}: remembered after a reload', g.evaluate('window._currentVoiceGender') == 'female3')
        v = c.new_page(); v.on('pageerror', lambda e: er.append(str(e))); v.goto(B + '/voice_save.html'); v.wait_for_timeout(1200)
        check(f'{lang}: recorder offers all base voices', (lambda o: len(o) == 7 and o[4])(v.eval_on_selector_all('#pGender option', 'e=>e.map(x=>x.value+"|"+x.textContent)')) == ('male2|เสียงผู้ชาย v2' if lang == 'th' else 'male2|Male voice v2'))
        check(f'{lang}: and shows the voice in use', ('เสียงผู้หญิง v3' if lang == 'th' else 'Female voice v3') in v.inner_text('body')); check(f'{lang}: no page errors', not er, str(er)); c.close()
    b.close()
seen.clear(); urllib.request.urlopen(B + '/api/tts?text=abc&gender=male3').read(); check('the server passes the picked voice on', seen == ['male3'], str(seen))
check('a saved profile keeps it', L._tts_clean_spec({'gender': 'female2'})['gender'] == 'female2')
print('ALL PASS' if all(res) else 'SOME FAILED', f'{sum(res)}/{len(res)}'); sys.stdout.flush(); os._exit(not all(res))
