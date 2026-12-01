import sys,tempfile,threading,os,time,urllib.parse,io,wave
os.environ['BP3_EDITION']='lite'
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]));sys.dont_write_bytecode=True
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
import launch_dev
with tempfile.TemporaryDirectory(prefix='bp3-ui-') as temp:
 launch_dev.LAYOUT_FILE=str(Path(temp)/'layout.json');launch_dev._LAYOUT_CACHE=None;launch_dev.save_layout({'activePageId':'one','pages':[{'id':'one','widgets':[]}]})
 server=ThreadingHTTPServer(('127.0.0.1',0),launch_dev.QuietHandler);threading.Thread(target=server.serve_forever,daemon=True).start();base=f'http://127.0.0.1:{server.server_port}'
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch();ctx=browser.new_context(viewport={'width':1280,'height':850});ctx.add_init_script("localStorage.setItem('bp3_master_tts','false')")
   # Keep the test away from the developer's saved channels (the app would auto-connect to real chat).
   ctx.route('**/api/platform/settings',lambda r:r.fulfill(json={}) if r.request.method=='GET' else r.continue_());page=ctx.new_page();page.goto(base+'/index.html')
   page.evaluate("injectIncomingChat({id:'emote-test',username:'Fixture',platform:'Kick',platform_key:'kick',avatar:'',text:'',segments:[{type:'emote',name:'Smile',url:'/assets/kick.png'}]})")
   icon=page.locator('[data-message-id="emote-test"] .plat-badge-mini img');icon.wait_for();page.wait_for_function("document.querySelector('[data-message-id=emote-test] .plat-badge-mini img').naturalWidth>0");assert icon.get_attribute('src')=='/logo/kick';print('PASS platform icon loaded')
   with page.expect_popup() as pop:page.evaluate("openAuthorModal('Fixture','Kick','','Fixture',false)")
   profile=pop.value;profile.wait_for_load_state();profile.wait_for_function("document.querySelector('#paneProfTab1')?.textContent.includes('Smile')");print('PASS history retains emote name')
   with page.expect_popup() as pop:page.locator('#btnRailSettings').click()
   settings=pop.value;settings.wait_for_load_state();settings.evaluate("switchSettingsSection('replace')");settings.locator('button[onclick="toggleAddWordForm()"]').click();assert settings.locator('#addWordFormContainer .dictionary-test-row button').count()==2
   # The settings window now fetches the preview itself (/api/tts?preview=1...) and plays it there, so check the request it makes.
   tts_urls=[];buf=io.BytesIO();w=wave.open(buf,'wb');w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000);w.writeframes(bytes(160));w.close();silent=buf.getvalue()
   ctx.route('**/api/tts?*',lambda r:(tts_urls.append(urllib.parse.unquote(r.request.url)),r.fulfill(status=200,content_type='audio/wav',body=silent)))
   settings.evaluate("document.getElementById('txtNewFindWord').value='original'; window.Audio=function(src){window.lastAudio=src;this.play=()=>Promise.resolve();this.pause=()=>{};}")
   def requested(word):
    deadline=time.monotonic()+10
    while time.monotonic()<deadline:
     if any('preview=1' in url and word in url for url in tts_urls):return True
     settings.wait_for_timeout(100)
    return False
   settings.locator('button[onclick="previewDictionaryWord(\'txtNewFindWord\')"]').click();assert requested('original');settings.wait_for_function("window.lastAudio?.startsWith('blob:')");print('PASS original dictionary preview requests raw Edge TTS')
   settings.evaluate("document.getElementById('txtNewReplaceWord').value='replacement'");settings.locator('button[onclick="previewDictionaryWord(\'txtNewReplaceWord\')"]').click();assert requested('replacement');print('PASS replacement preview')
   settings.evaluate("switchSettingsSection('ng')");assert settings.locator('#sec-ng textarea').evaluate('(e)=>e.getBoundingClientRect().height')>=180
   settings.evaluate("switchSettingsSection('secret')");assert settings.locator('#sec-secret textarea').evaluate('(e)=>e.getBoundingClientRect().height')>=180;print('PASS larger multiline fields')
   with page.expect_popup() as rand_pop:page.locator('#btnRailRandomizer').click()
   rand=rand_pop.value;rand.wait_for_load_state();assert rand.locator('#randItemsText').evaluate('(e)=>e.getBoundingClientRect().height')>=180;print('PASS larger Randomizer input')
   # The profile window is a full app page now (every tool window is in its DOM); check the profile window's own footer.
   footer=profile.locator('#win-author-profile .floating-footer');metrics=footer.evaluate('(e)=>{const r=e.getBoundingClientRect();return [...e.querySelectorAll("button")].every(b=>{const x=b.getBoundingClientRect();return x.top>=r.top && x.bottom<=r.bottom && x.left>=r.left && x.right<=r.right;})}');assert metrics;profile.evaluate("document.documentElement.dataset.uiTextSize='xlarge'");assert footer.evaluate('(e)=>{const r=e.getBoundingClientRect();return [...e.querySelectorAll("button")].every(b=>{const x=b.getBoundingClientRect();return x.top>=r.top && x.bottom<=r.bottom && x.left>=r.left && x.right<=r.right;})}');print('PASS footer buttons within bar at normal and larger text sizes')
   browser.close()
 finally:server.shutdown();server.server_close()
