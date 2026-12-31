"""Saved local OBS connection and retrying status monitor."""
import json, os, socket, tempfile, threading, time
from urllib.parse import urlsplit, parse_qs
from pathlib import Path

class ObsAddError(Exception):
    """A problem the owner can act on; the text is shown in the Composer."""

def _on_this_pc(host):
    """True when the OBS address belongs to this PC (only then can its browser source open a 127.0.0.1 page)."""
    try:
        family,_,_,_,address=socket.getaddrinfo(host,0,type=socket.SOCK_DGRAM)[0]
        with socket.socket(family,socket.SOCK_DGRAM) as probe:probe.bind(address)
        return True
    except OSError:return False

class ObsConnection:
    def __init__(self, path, clip_markers, protect=None, unprotect=None, interval=5, source_ports=None):
        self.path=Path(path); self.clip_markers=clip_markers; self.interval=interval; self.source_ports=source_ports or (lambda: {8801}); self.last_refresh={}
        self.lock=threading.RLock(); self.wake=threading.Event(); self.stopped=threading.Event(); self.thread=None
        self.config={'enabled':False,'host':'127.0.0.1','port':4455,'password':''}; self.state='disabled'; self.reason=''; self.generation=0
        self.scene={'connected':False,'scene_name':'','has_overlay':False,'sources':[]}; self.stream={'active':False,'timecode':'','duration_ms':0}; self.event_client=None
        self.add_lock=threading.Lock(); self.last_added=None; self.on_stream=None   # on_stream(connected, active, duration_ms) after every look at OBS
        if protect is None or unprotect is None:
            import win32crypt
            protect=lambda data:win32crypt.CryptProtectData(data,'Broadcast Playroom OBS',None,None,None,0)
            unprotect=lambda data:win32crypt.CryptUnprotectData(data,None,None,None,0)[1]
        self.protect=protect; self.unprotect=unprotect
        try:
            if self.path.exists():
                value=json.loads(self.unprotect(self.path.read_bytes()).decode('utf-8'))
                if isinstance(value,dict): self.config.update(value)
                if self.config['enabled']:
                    self.state='waiting'; self.clip_markers.configure(self.config['host'],self.config['port'],self.config['password'])
        except Exception: self.state='error'

    def public(self):
        with self.lock:
            return {'enabled':bool(self.config['enabled']),'host':self.config['host'],'port':self.config['port'], 'has_password':bool(self.config['password']),'state':self.state,'reason':self.reason,'scene':dict(self.scene),'stream':dict(self.stream)}

    def password_for(self, host, port):
        with self.lock:
            return self.config['password'] if self.config['host']==host and self.config['port']==port else ''

    def save(self, data):
        host=data.get('host','').strip(); port=int(data.get('port',0)); password=data.get('password','')
        if not host or len(host)>253 or any(c in host for c in '/\\@?#') or not 1<=port<=65535 or not isinstance(password,str) or len(password)>1024: raise ValueError('invalid')
        with self.lock:
            if not password and not data.get('clear_password'): password=self.config['password']
            new={'enabled':bool(data.get('enabled')),'host':host,'port':port,'password':password}
            blob=self.protect(json.dumps(new,ensure_ascii=False).encode('utf8'))
            self.path.parent.mkdir(parents=True,exist_ok=True); temp=None
            try:
                with tempfile.NamedTemporaryFile(dir=self.path.parent,delete=False) as file: temp=file.name;file.write(blob)
                os.replace(temp,self.path);temp=None
            finally:
                if temp and os.path.exists(temp):os.unlink(temp)
            changed=new != self.config
            self.config=new
            if changed:self.generation+=1;self.reason='';self.state='waiting' if new['enabled'] else 'disabled'
            self.clip_markers.configure(host,port,password) if new['enabled'] else self.clip_markers.configure(None,None,None)
        if changed:self._stop_events()
        self.wake.set();self.start();return self.public()

    def start(self):
        with self.lock:
            if self.thread and self.thread.is_alive():return
            self.thread=threading.Thread(target=self._run,name='OBS-monitor',daemon=True);self.thread.start()

    def stop(self):
        self.stopped.set();self.wake.set()
        self._stop_events()
        if self.thread:self.thread.join(timeout=4)

    def _stop_events(self):
        with self.lock: client=self.event_client;self.event_client=None
        if client:
            try:client.unsubscribe()
            except Exception:pass

    def _start_events(self, obs, config, generation):
        if not hasattr(obs, 'EventClient'):return
        client=None
        try:
            client=obs.EventClient(host=config['host'],port=config['port'],password=config['password'],timeout=3)
            def on_current_program_scene_changed(data):self.wake.set()
            def on_scene_item_enable_state_changed(data):self.wake.set()
            def on_scene_item_created(data):self.wake.set()
            def on_scene_item_removed(data):self.wake.set()
            def on_scene_item_list_reindexed(data):self.wake.set()
            def on_input_settings_changed(data):self.wake.set()
            def on_input_name_changed(data):self.wake.set()
            def on_stream_state_changed(data):self.wake.set()
            client.callback.register((on_current_program_scene_changed,on_scene_item_enable_state_changed,on_scene_item_created,on_scene_item_removed,on_scene_item_list_reindexed,on_input_settings_changed,on_input_name_changed,on_stream_state_changed))
            with self.lock:
                if generation==self.generation and not self.stopped.is_set():self.event_client=client;client=None
        except Exception:pass  # polling remains available when event subscription is unavailable
        finally:
            if client:
                try:client.unsubscribe()
                except Exception:pass

    def _inspect_scene(self, client):
        current=client.get_current_program_scene()
        name=getattr(current,'current_program_scene_name',getattr(current,'scene_name','')) or ''
        sources=[]; pages=[]   # pages: every overlay page in the scene, also the ones switched off with the eye icon
        allowed_ports=set(self.source_ports())
        def visit(scene_name, group=False, path=(), shown=True):
            # Nested scene references can be cyclic. Only inspect visible ancestors.
            if not scene_name or scene_name in path or len(path)>=16:return
            try:
                response=client.get_group_scene_item_list(scene_name) if group else client.get_scene_item_list(scene_name)
                items=response.scene_items or []
            except Exception:return
            for item in items:
                visible=shown and bool(item.get('sceneItemEnabled',True))
                source=item.get('sourceName','')
                if not source:continue
                if item.get('isGroup') or item.get('inputKind')=='group':
                    visit(source,True,path+(scene_name,),visible);continue
                if item.get('sourceType')=='OBS_SOURCE_TYPE_SCENE' or item.get('inputKind')=='scene':
                    visit(source,False,path+(scene_name,),visible);continue
                if item.get('inputKind')!='browser_source':continue
                try:
                    url=urlsplit(str((client.get_input_settings(source).input_settings or {}).get('url','')))
                    if url.scheme!='http' or url.hostname not in ('localhost','127.0.0.1') or url.port not in allowed_ports or url.path not in ('/','/composer','/composer.html'):continue
                    query=parse_qs(url.query);pinned=(query.get('p') or query.get('page') or [None])[0]
                    pages.append(pinned)
                    if visible:sources.append({'source_name':source,'is_pinned':bool(pinned),'pinned_page':pinned})
                except Exception:continue
        visit(name)
        return {'connected':True,'scene_name':name,'has_overlay':bool(sources),'sources':sources,'pages':pages}

    # ---- "Add to OBS" in the Overlay Composer. Nothing here changes or removes what the owner made in OBS:
    # it only adds one scene item, and undo removes only that same item.
    def _request(self):
        with self.lock:config=dict(self.config)
        if not config['enabled']:raise ObsAddError('ยังไม่ได้เชื่อมต่อ OBS')
        import obsws_python as obs
        try:return obs.ReqClient(host=config['host'],port=config['port'],password=config['password'],timeout=4),config
        except Exception:raise ObsAddError('ยังไม่ได้เชื่อมต่อ OBS')

    def _overlay_inputs(self, client):
        """{source name: page in its link, None when it follows the open page}, whatever the owner renamed it to."""
        found={};ports=set(self.source_ports())
        for item in client.get_input_list('browser_source').inputs or []:
            name=item.get('inputName','')
            if not name or item.get('inputKind')!='browser_source':continue
            try:url=urlsplit(str((client.get_input_settings(name).input_settings or {}).get('url','')));port=url.port
            except Exception:continue
            if url.scheme!='http' or url.hostname not in ('localhost','127.0.0.1') or port not in ports or url.path not in ('/','/composer','/composer.html'):continue
            query=parse_qs(url.query);found[name]=(query.get('p') or query.get('page') or [None])[0]
        return found

    def _scene_pages(self, client, scene, inputs):
        pages=[]
        def visit(name,group,path):
            if name in path or len(path)>=16:return
            items=(client.get_group_scene_item_list(name) if group else client.get_scene_item_list(name)).scene_items or []
            for item in items:
                source=item.get('sourceName','')
                if item.get('isGroup'):visit(source,True,path+(name,))
                elif item.get('sourceType')=='OBS_SOURCE_TYPE_SCENE':visit(source,False,path+(name,))
                elif source in inputs:pages.append(inputs[source])
        visit(scene,False,());return pages

    @staticmethod
    def _close(client):
        try:client.base_client.ws.close()
        except Exception:pass

    def list_scenes(self):
        """Every OBS scene, top one first, with the overlay pages it already holds."""
        client,_=self._request()
        try:
            answer=client.get_scene_list();inputs=self._overlay_inputs(client)
            names=[s.get('sceneName','') for s in sorted(answer.scenes or [],key=lambda s:-int(s.get('sceneIndex',0)))]
            return {'current':getattr(answer,'current_program_scene_name','') or '','scenes':[{'name':n,'pages':self._scene_pages(client,n,inputs)} for n in names if n]}
        finally:self._close(client)

    def add_overlay(self, scene, page, same, label, port, width=1920, height=1080):
        """Put one overlay page into a scene. `same(pin)` tells whether a link's page is this page."""
        with self.add_lock:
            client,config=self._request()
            try:
                if not _on_this_pc(config['host']):raise ObsAddError('OBS อยู่คนละเครื่องกับโปรแกรม จึงเปิดหน้านี้ไม่ได้')
                scenes=[s.get('sceneName','') for s in client.get_scene_list().scenes or []]
                if scene not in scenes:raise ObsAddError('ไม่พบ Scene นี้ใน OBS แล้ว')
                inputs=self._overlay_inputs(client)
                if any(same(pin) for pin in self._scene_pages(client,scene,inputs)):return {'already':True,'scene':scene}
                shared=next((name for name,pin in inputs.items() if pin is not None and same(pin)),None)
                if shared:   # the page is already in another scene: use that source again, OBS then runs the page only once
                    name=shared;item=client.create_scene_item(scene,name,True).scene_item_id
                else:
                    taken={i.get('inputName','') for i in client.get_input_list().inputs or []}|set(scenes)
                    name=label;n=2
                    while name in taken:name=f'{label} {n}';n+=1
                    item=client.create_input(scene,name,'browser_source',{'url':f'http://127.0.0.1:{port}/?p={page}','width':width,'height':height},True).scene_item_id
                self.last_added=(scene,item)
                try:
                    video=client.get_video_settings()
                    client.set_scene_item_transform(scene,item,{'positionX':0,'positionY':0,'alignment':5,'rotation':0,'boundsType':'OBS_BOUNDS_SCALE_INNER','boundsAlignment':0,'boundsWidth':video.base_width,'boundsHeight':video.base_height})
                except Exception:pass   # the source is in; only the fit to the screen is left as OBS made it
                return {'already':False,'scene':scene,'name':name,'shared':bool(shared)}
            finally:self._close(client);self.wake.set()

    def undo_overlay(self):
        with self.add_lock:
            if not self.last_added:raise ObsAddError('ไม่มีรายการให้เลิกทำ')
            scene,item=self.last_added;client,_=self._request()
            try:
                if not any(i.get('sceneItemId')==item and i.get('inputKind')=='browser_source' for i in client.get_scene_item_list(scene).scene_items or []):
                    self.last_added=None;raise ObsAddError('ไม่มีรายการให้เลิกทำ')
                client.remove_scene_item(scene,item);self.last_added=None
                return {'scene':scene}
            finally:self._close(client);self.wake.set()

    def _inspect_stream(self, client):
        status=client.get_stream_status()
        return {'active':bool(getattr(status,'output_active',False)),'timecode':str(getattr(status,'output_timecode','') or ''),'duration_ms':int(getattr(status,'output_duration',0) or 0)}

    def _tell_stream(self, connected, stream):
        if not self.on_stream:return
        try:self.on_stream(connected,bool(stream.get('active')),int(stream.get('duration_ms') or 0))
        except Exception:pass   # a listener's problem must never stop the monitor

    def _refresh_sources(self, client):
        allowed_paths={'/','/composer','/composer.html','/overlay.html','/chat-widget','/giveaway','/giveaway_overlay.html','/playroom-widget','/playroom.html','/viewer_overlay.html'}
        try: inputs=client.get_input_list().inputs or []
        except Exception:return
        for source in inputs:
            try:
                if source.get('inputKind')!='browser_source':continue
                name=source.get('inputName','')
                if not name:continue
                settings=client.get_input_settings(name).input_settings or {}
                url=urlsplit(str(settings.get('url','')))
                if url.scheme!='http' or url.hostname not in ('localhost','127.0.0.1') or url.port not in set(self.source_ports()) or url.path not in allowed_paths:continue
                now=time.monotonic()
                if now-self.last_refresh.get(name,0)<30:continue
                client.press_input_properties_button(name,'refreshnocache');self.last_refresh[name]=now
            except Exception:continue

    def _run(self):
        while not self.stopped.is_set():
            reason=''
            with self.lock: config=dict(self.config); generation=self.generation
            if config['enabled']:
                client=None
                try:
                    import obsws_python as obs
                    client=obs.ReqClient(host=config['host'],port=config['port'],password=config['password'],timeout=3)
                    client.get_version(); state='connected'
                    with self.lock: fresh=generation==self.generation and self.state!='connected'
                    if fresh:
                        self._refresh_sources(client);self._start_events(obs,config,generation)
                    try:scene=self._inspect_scene(client)
                    except Exception:scene={'connected':True,'scene_name':'','has_overlay':False,'sources':[]}
                    try:
                        stream=self._inspect_stream(client)
                        if generation==self.generation:self.clip_markers.update_stream(stream['active'])
                        self._tell_stream(True,stream)
                    except Exception:stream={'active':False,'timecode':'','duration_ms':0}
                except Exception as error:
                    # OBS answered but refused us = the password; anything else = OBS closed or its WebSocket off
                    reason='password' if type(error).__name__=='OBSSDKError' else 'offline'
                    state='waiting';scene={'connected':False,'scene_name':'','has_overlay':False,'sources':[]};stream={'active':False,'timecode':'','duration_ms':0};self._stop_events();self._tell_stream(False,stream)
                finally:
                    if client:
                        try:client.base_client.ws.close()
                        except Exception:pass
                with self.lock:
                    if generation==self.generation:self.state=state;self.reason=reason;self.scene=scene;self.stream=stream
            else:
                self._tell_stream(False,{})
                with self.lock:self.scene={'connected':False,'scene_name':'','has_overlay':False,'sources':[]};self.stream={'active':False,'timecode':'','duration_ms':0}
            self.wake.wait(min(self.interval,1.5));self.wake.clear()
