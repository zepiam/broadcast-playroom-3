"""Playroom was removed in v3.180: old layouts still open, old OBS links stay empty, and the program's own fortune clips
(never the user's files) are deleted from the program folder."""
import os,sys,tempfile,hashlib,threading,urllib.request
os.environ['BP3_TEST_ISOLATE']='1'
from pathlib import Path
sys.dont_write_bytecode=True;ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import launch_dev
from layout_migration import normalize_layout
from legacy_compat import make_server
bad=[]
def check(name,ok):
    print('PASS' if ok else 'FAIL',name,flush=True)
    if not ok:bad.append(name)
old={'pages':[{'id':'p','widgets':[{'id':'a','type':'playroom'},{'id':'b','type':'text'}]},{'id':'q','widgets':[{'id':'c','type':'playroom'}]}],'activePageId':'q','legacyPlayroomTriggers':[{'code':'!fortune','clips':[]}]}
new=normalize_layout(old)
check('saved Playroom widgets are dropped, the others and the pages stay',[[w['id'] for w in p['widgets']] for p in new['pages']]==[['b'],[]] and new['activePageId']=='q')
check('old v2 profile with only a Playroom widget still opens',normalize_layout({'composer_widgets':[{'id':'a','type':'playroom'}]})['pages'][0]['widgets']==[])
s=make_server(launch_dev.QuietHandler,'playroom',0);threading.Thread(target=s.serve_forever,daemon=True).start()
for path in ('/','/playroom-widget','/playroom.html'):
    with urllib.request.urlopen(f'http://127.0.0.1:{s.server_port}{path}',timeout=5) as r:
        html=r.read().decode();check('old OBS link '+path+' gives an empty page',r.status==200 and '<body' not in html and len(html)<200)
s.shutdown();s.server_close()
with tempfile.TemporaryDirectory() as d:
    top=Path(d)/'app';clips={}
    real={n:(f'{n} fortune clip'*50).encode() for n in ('good.mp4','normal.mp4','bad.mp4')}
    keep=dict(launch_dev.OLD_FORTUNE_CLIPS)
    launch_dev.OLD_FORTUNE_CLIPS={n:(len(b),hashlib.sha256(b).hexdigest()) for n,b in real.items()}
    try:
        def put(p,b):p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b);return p
        for base in (top,top/'_internal'):
            for n,b in real.items():put(base/'playroom'/'media'/n,b)
        same_size=put(top/'media'/'good.mp4',b'x'*len(real['good.mp4']))          # same name and size, other content
        other=put(top/'media'/'my clip.mp4',real['bad.mp4']);gone=put(top/'media'/'bad.mp4',real['bad.mp4'])
        uploads=put(top/'data'/'playroom_uploads'/'good.mp4',real['good.mp4'])      # the user's own imports
        outside=put(Path(d)/'playroom'/'media'/'good.mp4',real['good.mp4'])
        n=launch_dev.remove_old_fortune_clips(top/'_internal')
        check('program copies removed (6 + 1), empty folders too',n==7 and not gone.exists() and not (top/'playroom').exists() and not (top/'_internal'/'playroom').exists())
        check('a file of the same name and size but other content stays',same_size.exists())
        check('other names, user uploads and folders outside the program stay',other.exists() and uploads.exists() and outside.exists())
        check('running it again does nothing',launch_dev.remove_old_fortune_clips(top)==0)
    finally:launch_dev.OLD_FORTUNE_CLIPS=keep
src=ROOT.parent/'dev from Zcode'/'tts-for-livestream'/'media'
if src.is_dir():check('sizes and SHA-256 match the original clips',all((src/n).stat().st_size==size and hashlib.sha256((src/n).read_bytes()).hexdigest()==h for n,(size,h) in keep.items()))
left=[f.name for f in (ROOT/'src').glob('*.*') if f.suffix in ('.js','.html') and any(k in f.read_text(encoding='utf-8') for k in ('PLAYROOM_PLAY_CLIP','PLAYROOM_PRESETS','PlayroomClip','win-playroom','btnRailPlayroom'))]
check('no Playroom code left in the pages '+str(left),not left)
print('ALL PASS' if not bad else 'FAILED '+str(bad));sys.exit(bool(bad))
