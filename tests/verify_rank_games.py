"""Custom game (src/rank_games.html): the owner names a game, makes its ranks and adds pictures; one machine each.
- API /api/rank-games: save (a new id), change, bad input cleaned / refused, another site refused, delete takes the
  pictures with it; kept in rank_images/custom_games.json next to the layout.
- page: + New game makes a game with starter ranks; name and rank names save on their own; divisions; move; delete a rank;
  a picture per rank (250 x 250 WebP); a rank without a picture shows its name only in the preview.
- the game shows in the Rank section's game search (Composer), and on the OBS page the rank shows its name with no icon,
  or the picture once one is added; delete game asks first.
usage: python tests/verify_rank_games.py"""
import io, json, os, sys, tempfile, threading, urllib.request
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
os.environ['BP3_TEST_ISOLATE'] = '1'
import launch_dev
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
from PIL import Image
tmp = Path(tempfile.mkdtemp(prefix='bp3-rankgames-'))
launch_dev.LAYOUT_FILE = str(tmp / 'layout.json'); launch_dev._LAYOUT_CACHE = None
launch_dev.game_result.path_fn = lambda: tmp / 'game_result.json'; launch_dev.game_result._d = None
launch_dev.save_layout({'activePageId': 'p1', 'pages': [{'id': 'p1', 'name': 'p', 'widgets': [{'id': 'g1', 'type': 'game_result', 'x': 100, 'y': 100, 'width': 520, 'height': 300, 'grStyle': 'glass'}]}]})
srv = ThreadingHTTPServer(('127.0.0.1', 0), launch_dev.QuietHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
res, errors = [], []
def check(name, ok, detail=''):
    res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail else ''), flush=True)
def post(path, body, origin=None):
    req = urllib.request.Request(B + path, data=json.dumps(body).encode(), method='POST', headers={'Content-Type': 'application/json', 'Origin': origin or B})
    try:
        with urllib.request.urlopen(req) as r: return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e: return e.code, None
def get(path): return json.loads(urllib.request.urlopen(B + path).read())
store = tmp / 'rank_images' / 'custom_games.json'

# ── API ──
st, d = post('/api/rank-games', {'action': 'save', 'game': {'name': '  My   Game  ', 'ranks': [{'id': 0, 'name': 'Wood', 'div': 3}, {'id': 1, 'name': 'Stone', 'div': 9}, {'id': 1, 'name': 'dup'}, {'id': 2, 'name': ''}]}})
g = d and d['game']
check('API: save makes a new game (id cg…), cleans names, drops a repeated rank id, bad divisions become none',
      st == 200 and g['id'].startswith('cg') and g['name'] == 'My Game' and [(r['id'], r['name'], r['div']) for r in g['ranks']] == [(0, 'Wood', 3), (1, 'Stone', 0), (2, 'Rank 3', 0)], str(g))
check('API: kept next to the layout (rank_images/custom_games.json) and listed with the pictures', store.is_file() and get('/api/rank-img')['games'][0]['id'] == g['id'])
check('API: another site is refused', post('/api/rank-games', {'action': 'save', 'game': {'name': 'x'}}, origin='https://evil.example')[0] == 403)
check('API: a bad game id is refused', post('/api/rank-games', {'action': 'save', 'game': {'id': 'valorant', 'name': 'x'}})[0] == 400)
gid = g['id']
st, d = post('/api/rank-games', {'action': 'save', 'game': {'id': gid, 'name': 'My Game', 'ranks': [{'id': 0, 'name': 'Wood', 'div': 3}, {'id': 1, 'name': 'Stone', 'div': 0}]}})
check('API: saving with the id changes that game (no second one)', st == 200 and len(d['games']) == 1 and len(d['game']['ranks']) == 2)
def webp(color='red'):
    b = io.BytesIO(); Image.new('RGBA', (250, 250), color).save(b, 'WEBP'); import base64; return base64.b64encode(b.getvalue()).decode()
post('/api/rank-img', {'action': 'set', 'g': gid, 'k': 't1', 'data': webp()})
check('API: a rank picture is kept under the game', (tmp / 'rank_images' / gid / 't1.webp').is_file())
st, d = post('/api/rank-games', {'action': 'save', 'game': {'name': 'Second'}})
gid2 = d['game']['id']
st, d = post('/api/rank-games', {'action': 'del', 'id': gid2})
check('API: delete removes the game', st == 200 and [x['id'] for x in d['games']] == [gid])

with sync_playwright() as p:
    br = p.chromium.launch(channel='msedge')
    ctx = br.new_context(viewport={'width': 1400, 'height': 950}); ctx.route('https://**/*', lambda r: r.abort())
    ctx.add_init_script("try{localStorage.setItem('bp3_master_tts','false')}catch(e){}")
    ctx.on('page', lambda pg: pg.on('pageerror', lambda e: errors.append(pg.url.split('/')[-1] + ': ' + str(e)[:200])))
    pg = ctx.new_page(); pg.on('pageerror', lambda e: errors.append('rank_games: ' + str(e)[:200]))
    pg.goto(B + '/rank_games.html'); pg.wait_for_function("document.querySelectorAll('#ranks .rrow').length===2", timeout=8000)
    pv = pg.evaluate("[...document.querySelectorAll('#prev .pv')].map(x=>[x.textContent,!!x.querySelector('svg image')])")
    check('page: opens the first game; the preview shows every step, a picture only where one was added',
          pv == [['Wood 1', False], ['Wood 2', False], ['Wood 3', False], ['Stone', True]], str(pv))
    pg.click('#newGame'); pg.wait_for_timeout(1200)
    gs = get('/api/rank-img')['games']
    check('page: ＋ New game makes a game with 6 starter ranks and opens it', len(gs) == 2 and len(gs[1]['ranks']) == 6 and pg.evaluate("document.querySelectorAll('#ranks .rrow').length") == 6, str([x['name'] for x in gs]))
    pg.fill('#gname', 'Arena X'); pg.fill('#ranks .rrow[data-i="0"] .rname', 'Rookie'); pg.wait_for_timeout(1200)
    g2 = get('/api/rank-img')['games'][1]
    check('page: the game name and a rank name save on their own', g2['name'] == 'Arena X' and g2['ranks'][0]['name'] == 'Rookie', str(g2)[:200])
    pg.select_option('#ranks .rrow[data-i="0"] .rdiv', '4'); pg.wait_for_timeout(900)
    check('page: divisions per rank', get('/api/rank-img')['games'][1]['ranks'][0]['div'] == 4)
    pg.click('#ranks .rrow[data-i="1"] [data-mv="1"]'); pg.wait_for_timeout(900)
    check('page: ▼ moves a rank one higher', [r['name'] for r in get('/api/rank-img')['games'][1]['ranks']][:3] == ['Rookie', 'Silver', 'Bronze'])
    pg.click('#ranks .rrow[data-i="5"] [data-del]'); pg.wait_for_timeout(900)
    pg.click('#addRank'); pg.wait_for_timeout(900)
    rk = get('/api/rank-img')['games'][1]['ranks']
    check('page: ✕ deletes a rank, ＋ Add rank adds a new highest one', len(rk) == 6 and 'Diamond' not in [r['name'] for r in rk] and rk[-1]['name'] == 'Rank 6' and len({r['id'] for r in rk}) == 6, str(rk)[-160:])
    up = tmp / 'pic.png'; Image.new('RGB', (500, 300), 'blue').save(up)
    with pg.expect_file_chooser() as fc: pg.click('#ranks .rrow[data-i="0"] .pic')
    fc.value.set_files(str(up)); pg.wait_for_timeout(2000)
    g2id = get('/api/rank-img')['games'][1]['id']; f = tmp / 'rank_images' / g2id / f"t{rk[0]['id']}.webp"
    ok = f.is_file()
    if ok:
        with Image.open(f) as im: im.load(); ok = (im.format, im.size) == ('WEBP', (250, 250))
    check('page: a picture per rank, made into a 250 x 250 WebP; the row shows it', ok and pg.evaluate("!!document.querySelector('#ranks .rrow[data-i=\"0\"] .pic img')"))
    pg.click('#ranks .rrow[data-i="0"] [data-picdel]'); pg.wait_for_timeout(1000)
    check('page: the picture can be taken off again', not f.exists() and not pg.evaluate("!!document.querySelector('#ranks .rrow[data-i=\"0\"] .pic img')"))

    # the game in the Rank section's search (Composer) and on the OBS page
    post('/api/game-result', {'action': 'rank_cfg', 'game': gid, 'on': True}); post('/api/game-result', {'action': 'rank_cfg', 'cur': {'': 1}})
    o = ctx.new_page(); o.goto(B + '/overlay.html'); o.wait_for_function("!!document.querySelector('.gr-box .gr-rk-t')", timeout=10000); o.wait_for_timeout(800)
    ob = o.evaluate("(()=>{const r=document.querySelector('.gr-box .gr-rk-t').closest('div');return [document.querySelector('.gr-box .gr-rk-t').textContent, r.querySelectorAll('svg').length]})()")
    check('OBS: a rank without a picture shows its name only (no icon)', ob[0].replace(' ', '') == 'Wood2' and ob[1] == 0, str(ob))
    post('/api/game-result', {'action': 'rank_cfg', 'cur': {'': 3}}); o.wait_for_timeout(1500)
    ob = o.evaluate("(()=>{const t=document.querySelector('.gr-box .gr-rk-t'), r=t.closest('div');return [t.textContent, !!r.querySelector('svg image')]})()")
    check('OBS: a rank with a picture shows it', ob == ['Stone', True], str(ob))
    app = ctx.new_page(); app.goto(B + '/index.html'); app.wait_for_function("typeof openToolWindow==='function'"); app.wait_for_timeout(1200)
    with app.expect_popup() as pp: app.evaluate("openToolWindow('composer')")
    cm = pp.value; cm.wait_for_load_state('domcontentloaded'); cm.set_viewport_size({'width': 1400, 'height': 950}); cm.wait_for_timeout(2500)
    cm.evaluate("ComposerStudio.selectWidget('g1'); ComposerStudio.openWidgetSettings('g1')"); cm.wait_for_timeout(1200)
    cm.evaluate("document.querySelector('[data-gr-acc=rank]').click()"); cm.wait_for_timeout(600)
    cm.click('#grRankCfg .rk-gp-in'); cm.fill('#grRankCfg .rk-gp-in', 'arena'); cm.wait_for_timeout(300)
    hits = cm.evaluate("[...document.querySelectorAll('#grRankCfg .rk-gp-it')].map(b=>b.textContent.trim())")
    check('Composer: own games are found in the game search (first hit)', bool(hits) and hits[0].endswith('Arena X'), str(hits))
    cm.fill('#grRankCfg .rk-gp-in', ''); cm.wait_for_timeout(200)
    first = cm.evaluate("[...document.querySelectorAll('#grRankCfg .rk-gp-it')].slice(0,2).map(b=>b.dataset.g)")
    check('Composer: own games come first in the list', first == [gid, g2id], str(first))
    cm.evaluate("document.activeElement.blur()"); cm.wait_for_timeout(300)
    with cm.expect_popup() as pp2: cm.click('#grRankCfg .rk-cfg-own')
    pp2.value.wait_for_load_state('domcontentloaded')
    check('Composer: 🛠 Make your own game opens the Custom game page', '/rank_games.html' in pp2.value.url, pp2.value.url)
    pp2.value.close()

    # delete game asks first
    pg.click('#side [data-g="%s"]' % g2id); pg.wait_for_timeout(500)
    pg.click('#delGame'); pg.wait_for_timeout(300)
    asked = pg.evaluate("!!document.querySelector('.rk-modal')")
    pg.click('.rk-modal-no'); pg.wait_for_timeout(400)
    kept = len(get('/api/rank-img')['games']) == 2
    pg.click('#delGame'); pg.wait_for_timeout(300); pg.click('.rk-modal-yes'); pg.wait_for_timeout(1000)
    check('page: Delete game asks first; No keeps it, Yes deletes it', asked and kept and [x['id'] for x in get('/api/rank-img')['games']] == [gid])
    br.close()
check('no page errors', not errors, '; '.join(errors[:3]))
srv.shutdown()
print('ALL PASS' if all(res) else f'FAILED {res.count(False)} of {len(res)}')
