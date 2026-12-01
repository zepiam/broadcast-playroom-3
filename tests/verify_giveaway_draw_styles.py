"""Giveaway draw styles: every style in the Giveaway tool renders its own visual on the OBS page (/?p=1) and in the
Composer pop-out, shows the drawn winner, finishes, and removes itself after the hold time.
  gachapon -> box (mystery box), slot -> reel, shuffle -> flip (flip card), wheel -> wheel
usage: python tests/verify_giveaway_draw_styles.py [screenshot_dir]"""
import os,sys,tempfile,threading,time
from pathlib import Path
os.environ['BP3_EDITION']='lite';sys.path.insert(0,str(Path(__file__).resolve().parents[1]));sys.dont_write_bytecode=True
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
import launch_dev

MODE={'gachapon':'box','slot':'reel','shuffle':'flip','wheel':'wheel'}
LONG='น้องมะลิผู้น่ารักที่สุดในจักรวาลสตรีมมิ่งของประเทศไทยตลอดกาล'
SHOTS=Path(sys.argv[1]) if len(sys.argv)>1 else None
if SHOTS:SHOTS.mkdir(parents=True,exist_ok=True)
ROOT="'.gw-rz-host .bp3rz-root'"

def wait(page,fn,arg,timeout,what):
 try:page.wait_for_function(fn,arg=arg,timeout=timeout)
 except Exception:
  print('TIMEOUT',what,page.url,page.evaluate("()=>[...document.querySelectorAll('.bp3rz-root')].map(r=>[r.dataset.randomizerMode,r.className,!!r.querySelector('.bp3rz-winner.show')]).concat([document.querySelectorAll('.type-giveaway,#widget-gw').length,(document.querySelector('.type-giveaway .widget-inner,#widget-gw .widget-inner')||{}).outerHTML?.slice(0,400)])"),flush=True);raise

def shot(page,name):
 if SHOTS:page.screenshot(path=str(SHOTS/name))

with tempfile.TemporaryDirectory(prefix='bp3-gwstyle-') as tmp:
 launch_dev.LAYOUT_FILE=str(Path(tmp)/'layout.json');launch_dev._LAYOUT_CACHE=None
 launch_dev._get_user_roster_paths=lambda _p=Path(tmp)/'user_roster.json':[_p];launch_dev._save_user_roster=lambda data:None
 launch_dev._get_platform_settings_paths=lambda _p=Path(tmp)/'platform_settings.json':[_p]
 launch_dev.save_layout({'activePageId':'one','pages':[{'id':'one','widgets':[{'id':'gw','type':'giveaway','x':0,'y':0,'width':1920,'height':1080}]}]})
 server=ThreadingHTTPServer(('127.0.0.1',0),launch_dev.QuietHandler);threading.Thread(target=server.serve_forever,daemon=True).start()
 base=f'http://127.0.0.1:{server.server_port}'
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(channel='msedge')
   ctx=browser.new_context(viewport={'width':1280,'height':850})
   ctx.add_init_script("localStorage.setItem('bp3_master_tts','false');localStorage.setItem('bp3_giveaway_enabled','1')")
   errors=[]
   app=ctx.new_page();app.on('pageerror',lambda e:errors.append(('app',str(e))));app.goto(base+'/index.html')
   with app.expect_popup() as info:app.locator('#btnRailComposer').click()
   studio=info.value;studio.set_default_timeout(10000);studio.wait_for_load_state();studio.locator('#widget-gw').wait_for(state='attached')
   studio.on('pageerror',lambda e:errors.append(('studio',str(e))))
   obsctx=browser.new_context(viewport={'width':1920,'height':1080});obs=obsctx.new_page();obs.on('pageerror',lambda e:errors.append(('obs',str(e))))
   obs.goto(base+'/?p=1');obs.locator('.type-giveaway').wait_for(state='attached')
   with app.expect_popup() as info:app.locator('#btnRailGw').click()
   gw=info.value;gw.set_default_timeout(10000);gw.wait_for_load_state();gw.locator('#gwInputCodeCustom').wait_for(state='attached')
   gw.locator('#gwHold').select_option('8')
   surfaces=[('obs',obs,'.type-giveaway'),('studio',studio,'#widget-gw')]

   def set_people(names):
    gw.evaluate("names=>{window._gwParticipants=names.map((n,i)=>({id:i+1,username:n,platform:['Twitch','YouTube','Kick','TikTok'][i%4],time:'now'}));renderGwTable()}",names)

   def draw(style,tag,names,force_last=False,calm=False,theme='gold',font='prompt'):
    set_people(names)
    gw.locator('#chkGwCalm').set_checked(calm)
    gw.locator('#gwDrawTheme').select_option(theme)
    gw.locator(f'#gwFontList label.rz-opt:has(input[value="{font}"])').click()
    gw.locator(f'#gwStyleList label.rz-opt:has(input[value="{style}"])').click();assert gw.locator('#gwDrawStyle').input_value()==style
    # force the last entrant (the long Thai name) when asked, otherwise a normal random draw
    gw.evaluate("force=>{const r=Math.random;if(force)Math.random=()=>0.99999;try{rerollGwWinner()}finally{Math.random=r}}",force_last)
    opts=gw.evaluate('getGwOverlayOptions()');winner=opts['candidates'][opts['winnerIndex']]
    picked=gw.evaluate("BP3GiveawayUI.wins.slice(-1)[0].username")
    assert winner==picked,(winner,picked)
    if force_last:assert picked==names[-1],picked
    mode=MODE[style];t0=time.time()
    for name,page,scope in surfaces:
     wait(page,"([s,m])=>{const r=[...document.querySelectorAll(s+' .gw-rz-host .bp3rz-root')];return r.length===1&&r[0].dataset.randomizerMode===m}",[scope,mode],8000,(tag,name,'mount'))
    if not calm:
     obs.wait_for_timeout(2200)
     for name,page,scope in surfaces:
      st=page.evaluate("s=>{const r=document.querySelector(s+' .bp3rz-root');return {running:!r.querySelector('.bp3rz-winner.show'),inf:document.getAnimations().filter(a=>{const t=a.effect&&a.effect.target;return t&&t.closest&&t.closest('.gw-rz-host')&&a.effect.getTiming().iterations===Infinity}).length}}",scope)
      assert st['running'] and st['inf']==0,(tag,name,st)
      shot(page,f'{tag}_{name}_mid.png')
    for name,page,scope in surfaces:
     wait(page,"s=>document.querySelector(s+' .bp3rz-root .bp3rz-winner.show')",scope,12000,(tag,name,'reveal'))
     got=page.evaluate("s=>{const r=document.querySelector(s+' .bp3rz-root');const b=r.querySelector('.bp3rz-face.back .bp3rz-face-text');return {name:r.querySelector('.bp3rz-winner-name').textContent,back:b?b.textContent:null,mode:r.dataset.randomizerMode,live:r.querySelector('.bp3rz-sr').textContent}}",scope)
     assert got['name']==picked and got['mode']==mode,(tag,name,got,picked)
     if mode=='flip':assert got['back']==picked,(tag,name,got)
     assert picked in got['live'],(tag,name,got)
    reveal=time.time()-t0
    if not calm:assert reveal>3.5,(tag,'finished too early',reveal)
    obs.wait_for_timeout(900)
    for name,page,scope in surfaces:
     # all transitions/animations in the visual have finished at the reveal (confetti may still fall, it is finite)
     inf=page.evaluate("s=>document.getAnimations().filter(a=>{const t=a.effect&&a.effect.target;return t&&t.closest&&t.closest('.gw-rz-host')&&a.effect.getTiming().iterations===Infinity}).length",scope)
     assert inf==0,(tag,name,inf)
     shot(page,f'{tag}_{name}_reveal.png')
    for name,page,scope in surfaces:
     wait(page,"s=>!document.querySelector(s+' .bp3rz-root')",scope,14000,(tag,name,'removed'))
     idle=page.evaluate("s=>({anims:document.getAnimations().filter(a=>{const t=a.effect&&a.effect.target;return t&&t.isConnected&&t.closest&&t.closest('.type-giveaway,#widget-gw')}).length,left:[...document.querySelectorAll(s+' .gw-rz-host *')].filter(e=>e.children.length||e.textContent.trim()||getComputedStyle(e).backgroundImage!=='none'||getComputedStyle(e).backgroundColor!=='rgba(0, 0, 0, 0)').length})",scope)
     assert idle['anims']==0 and idle['left']==0,(tag,name,idle)
    gone=time.time()-t0
    print(f'PASS {tag}: mode={mode} winner={picked!r} reveal={reveal:.1f}s removed={gone:.1f}s',flush=True)
    gw.wait_for_function("!BP3GiveawayUI.wins.some(w=>w.pending)",timeout=10000)

   many=[f'ผู้ชม{i:02d}' if i%3 else f'Viewer_{i:02d}' for i in range(1,60)]+[LONG]
   gw.locator('#chkGwExclude').set_checked(False)
   for style in ['gachapon','shuffle','slot','wheel']:
    draw(style,f'{MODE[style]}_many',many,force_last=True)
   draw('gachapon','box_one',['คนเดียว'],theme='neon',font='kanit')
   draw('shuffle','flip_one',['คนเดียว'],theme='sakura',font='mitr')
   draw('shuffle','flip_calm',many[:8],calm=True)
   draw('gachapon','box_calm',many[:8],calm=True)
   # the Randomizer tool's own picker: wheel (default), slot, card roll, elimination, spotlight
   assert app.evaluate("BP3RandomizerVisual.STYLES.map(s=>s.id).join()")=='wheel,reel,cards,elim,list'
   assert app.evaluate("BP3RandomizerVisual.normalize({style:'gachapon'}).style+BP3RandomizerVisual.normalize({style:'shuffle'}).style")=='boxflip'
   assert not errors,errors
   print('PASS giveaway draw styles: box, flip, reel and wheel on OBS and Composer, winner shown, finished and removed',flush=True)
   browser.close()
 finally:server.shutdown();server.server_close()
