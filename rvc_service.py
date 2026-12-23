"""FULL-only RVC models, downloads and voice conversion. Heavy imports are lazy."""
from __future__ import annotations
import hashlib, importlib.util, io, json, logging, os, shutil, tempfile, threading
from pathlib import Path

ROOT=Path(__file__).resolve().parent

def _rvc_diag(message, exc=False):
    """Append a diagnostic line (and traceback) to <data>/rvc_debug.log. Never raises."""
    try:
        import time, traceback
        base = Path(os.environ.get('BP3_DATA_DIR', ROOT))
        base.mkdir(parents=True, exist_ok=True)
        log_file = base / 'rvc_debug.log'
        if log_file.is_file() and log_file.stat().st_size > 512 * 1024:
            log_file.replace(base / 'rvc_debug.old.log')
        with open(log_file, 'a', encoding='utf-8') as handle:
            handle.write('[%s] %s\n' % (time.strftime('%Y-%m-%d %H:%M:%S'), message))
            if exc:
                handle.write(traceback.format_exc() + '\n')
    except Exception:
        pass


def file_problem(path, full=False):
    """'damaged' when a .pth cannot be a complete model file, else ''. Quick: the file's own table of contents, which a
    cut-off download does not have. full: also every byte against its checksum (about 0.2 s). Never opens the contents."""
    import zipfile
    try:
        with open(path, 'rb') as stream:
            head = stream.read(2)
            if head[:1] == b'\x80': return ''               # the old single-stream format has no table of contents
            if head != b'PK': return 'damaged'              # e.g. a web page saved as .pth
            with zipfile.ZipFile(stream) as archive:
                if not any(name.endswith('data.pkl') for name in archive.namelist()): return 'damaged'
                if full and archive.testzip(): return 'damaged'
        return ''
    except OSError:
        return ''                                           # still being copied or in use: not known, so not blamed
    except Exception:
        return 'damaged'


class RVCService:
    def __init__(self, edition=None, model_dir=None, state_file=None, roots=None, engine_factory=None, downloader=None):
        self.edition=(edition or os.environ.get('BP3_EDITION','full')).lower()
        if self.edition not in ('full','lite'):raise ValueError('Edition must be full or lite')
        data_root=Path(os.environ.get('BP3_DATA_DIR', ROOT))
        self.model_dir=Path(model_dir or data_root/'rvc_models')
        self.state_file=Path(state_file or data_root/'rvc_settings.json')
        app_local = Path(os.environ.get('LOCALAPPDATA', '')) / 'BroadcastPlayroom3'
        self.roots = list(roots or [
            self.model_dir,
            ROOT / 'rvc_models',
            ROOT.parent / 'rvc_models',
            ROOT.parent / 'data' / 'rvc_models',
            app_local / 'data' / 'rvc_models',
            app_local / 'rvc_models',
            ROOT.parent / 'broadcast playroom dev' / 'rvc_models',
            Path.home() / '.tts-for-livestream' / 'voices'
        ])
        self.lock=threading.RLock();self.model_lock=threading.Lock()
        self.engine_factory=engine_factory;self.downloader=downloader
        self.bad_files={};self.engine=None;self.cancel_event=threading.Event();self.worker=None;self.last_convert_error=''
        self.data={'enabled':False,'selected':None,'state':'idle','progress':0,'error':'','loaded':False}
        _rvc_diag('init: edition=%s state_file=%s exists=%s model_dir=%s' % (self.edition, self.state_file, self.state_file.is_file(), self.model_dir))
        if self.edition=='full' and self.state_file.is_file():
            try:
                previous=json.loads(self.state_file.read_text(encoding='utf-8'))
                _rvc_diag('init: saved state %s' % previous)
                self.data['selected']=previous.get('selected')
                if previous.get('enabled') and self.data['selected']:
                    try:self.select(self.data['selected'],enabled=True)
                    except Exception as error:
                        _rvc_diag('init: auto-load failed: %s' % error, exc=True)
                        self.data.update(state='error',error=str(error),loaded=False,enabled=False)
            except (OSError,ValueError):
                _rvc_diag('init: could not read saved state', exc=True)

    def require_full(self):
        if self.edition!='full':raise PermissionError('RVC is available only in FULL')

    def capabilities(self):
        return {'edition':self.edition,'rvc':self.edition=='full','model_downloads':self.edition=='full'}

    def models(self):
        self.require_full();found={}
        for root in self.roots:
            root=Path(root)
            if not root.is_dir():continue
            for path in root.rglob('*.pth'):
                if any(part.startswith('.download-') for part in path.parts):continue
                resolved=path.resolve();key=hashlib.sha256(str(resolved).lower().encode()).hexdigest()[:20]
                found[key]={'id':key,'name':path.stem,'filename':path.name,'size':path.stat().st_size,'path':resolved,'bad':self._bad(resolved)}
        return found

    def _bad(self,path):
        """'' or why this file can never work: 'damaged', 'code' or 'v1' (the last two are only found when it is opened)."""
        if self.engine_factory:return ''
        try:stat=path.stat()
        except OSError:return ''
        key=(str(path),stat.st_size,stat.st_mtime_ns)
        if key not in self.bad_files:self.bad_files[key]=file_problem(path)
        return self.bad_files[key]

    def _note_bad(self,model,error):
        kind=getattr(error,'kind','')
        if kind:
            try:stat=model['path'].stat();self.bad_files[(str(model['path']),stat.st_size,stat.st_mtime_ns)]=kind
            except OSError:pass

    def public_models(self):
        return [{key:value for key,value in model.items() if key!='path'} for model in self.models().values()]

    def status(self):
        self.require_full()
        with self.lock:return dict(self.data,device=getattr(self.engine,'device',None) if self.engine else None,last_convert_error=getattr(self,'last_convert_error',''))

    def _save(self):
        self.state_file.parent.mkdir(parents=True,exist_ok=True)
        temporary=self.state_file.with_suffix('.tmp')
        temporary.write_text(json.dumps({'selected':self.data['selected'],'enabled':self.data['enabled']}),encoding='utf-8')
        os.replace(temporary,self.state_file)

    def _start(self,task,**state):
        self.require_full()
        with self.lock:
            if self.worker and self.worker.is_alive():raise ValueError('RVC is busy')
            self.cancel_event=threading.Event();self.data.update(state)   # before the thread starts: the answer to the page already says so
            self.worker=threading.Thread(target=task,daemon=True)
            self.worker.start()

    def select(self,model_id,enabled=True):
        self.require_full()
        if not enabled or model_id in (None,'','none'):
            with self.lock:
                if self.worker and self.worker.is_alive():raise ValueError('Wait for the current model operation')
                self.data.update(enabled=False,loaded=False,state='idle',error='')
            with self.model_lock:
                if self.engine:self.engine.unload()
                self.engine=None
            self._save();return self.status()
        with self.lock:
            if self.data.get('selected') == model_id:
                if self.data.get('state') == 'loading' and self.worker and self.worker.is_alive():
                    return self.status()
                if self.data.get('state') == 'ready' and self.data.get('loaded') and self.data.get('enabled') and self.engine:
                    return self.status()
        model=self.models().get(model_id)
        if not model:raise ValueError('Model not found; refresh the list')
        def load():
            try:
                with self.lock:self.data.update(state='loading',selected=model_id,enabled=False,loaded=False,error='',progress=0)
                with self.model_lock:
                    if self.engine:self.engine.unload()
                    if self.engine_factory:engine=self.engine_factory(str(model['path']))
                    else:
                        from rvc_engine import RVCEngine
                        engine=RVCEngine(model_path=str(model['path']))
                    engine.load()
                    if not engine.is_loaded:raise RuntimeError('Model did not load')
                    self.engine=engine
                    matching=[p for p in model['path'].parent.glob('*.index') if model['path'].stem.lower() in p.stem.lower()]
                    self.index_path=str(matching[0]) if matching else ''
                    # Warm up the engine with a brief silent buffer so the first real user message converts instantly
                    try:
                        import numpy as np
                        dummy = np.zeros(8000, dtype=np.float32)
                        if self.engine_factory:
                            self.engine.convert_array(dummy, 16000)
                        else:
                            from rvc_engine import RVCParams
                            self.engine.convert_array(dummy, 16000, RVCParams(index_path=self.index_path))
                    except Exception as warmup_err:
                        logging.getLogger(__name__).debug('RVC warmup notice: %s', warmup_err)
                        _rvc_diag('warmup conversion failed: %s' % warmup_err, exc=True)
                        self.last_convert_error = 'warmup: %s' % warmup_err
                with self.lock:self.data.update(state='ready',enabled=True,loaded=True,progress=100,error='')
                self._save()
            except Exception as error:
                self._note_bad(model,error)
                logging.getLogger(__name__).exception('RVC model loading failed')
                _rvc_diag('load failed: %s' % error, exc=True)
                with self.lock:self.data.update(state='error',enabled=False,loaded=False,error=str(error))
        self._start(load,state='loading',selected=model_id,enabled=False,loaded=False,error='',progress=0);return self.status()

    def catalog(self):
        self.require_full()
        from voice_downloader import get_catalog_voices
        return get_catalog_voices()

    def _catalog_manifest_file(self):
        return self.model_dir/'.catalog_downloads.json'

    def _read_catalog_manifest(self):
        try:
            data=json.loads(self._catalog_manifest_file().read_text(encoding='utf-8'))
            return data if isinstance(data,dict) else {}
        except (OSError,ValueError):
            return {}

    @staticmethod
    def _source_key(voice):
        """The name and where it is downloaded from: if an update points it at another file, the mark no longer applies."""
        return '|'.join([voice.name,str(getattr(voice,'repo','') or ''),str(getattr(voice,'zip_path','') or ''),*map(str,getattr(voice,'files',None) or [])])

    def _broken_file(self):
        return self.model_dir/'.catalog_unusable.json'

    def _read_broken(self):
        try:
            data=json.loads(self._broken_file().read_text(encoding='utf-8'))
            return data if isinstance(data,dict) else {}
        except (OSError,ValueError):
            return {}

    def _record_broken(self,voice,kind):
        try:
            data=self._read_broken();data[self._source_key(voice)]=kind
            target=self._broken_file();temporary=target.with_suffix('.tmp')
            temporary.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8');os.replace(temporary,target)
        except Exception:
            _rvc_diag('could not record unusable model %s' % voice.name, exc=True)

    def _record_catalog_download(self,voice_name,filenames):
        """Remember which .pth files came from which catalog entry (exact 'downloaded' check later)."""
        try:
            data=self._read_catalog_manifest()
            data[voice_name]=sorted(set(filenames))
            target=self._catalog_manifest_file();temporary=target.with_suffix('.tmp')
            temporary.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
            os.replace(temporary,target)
        except Exception:
            _rvc_diag('could not record catalog download for %s' % voice_name, exc=True)

    @staticmethod
    def _norm_key(text):
        return ''.join(ch for ch in str(text).lower() if ch.isalnum())

    @classmethod
    def _catalog_keys(cls,voice):
        keys={cls._norm_key(voice.name)}
        zip_path=getattr(voice,'zip_path','') or ''
        if zip_path:
            import re
            base=os.path.basename(zip_path).rsplit('.',1)[0]
            keys.add(cls._norm_key(re.sub(r'\s+\d+k?\s+epochs.*$','',base,flags=re.I)))
        return {key for key in keys if len(key)>=3}

    def _catalog_installed(self,voices):
        """Map catalog index -> installed model id. Manifest first, then filename matching
        (a local file is credited to the catalog entry with the longest matching key only)."""
        models=list(self.models().values())
        model_dir=self.model_dir.resolve() if self.model_dir.exists() else None
        result={};used=set()
        manifest=self._read_catalog_manifest()
        for index,voice in enumerate(voices):
            wanted={name.lower() for name in manifest.get(voice.name,[])}
            if not wanted:continue
            for model in models:
                if model['id'] in used or model['filename'].lower() not in wanted:continue
                if model_dir is not None and model['path'].parent!=model_dir:continue
                result[index]=model['id'];used.add(model['id']);break
        keys=[self._catalog_keys(voice) for voice in voices]
        for model in models:
            if model['id'] in used:continue
            stem=self._norm_key(Path(model['filename']).stem)
            best=None;best_len=0
            for index,voice_keys in enumerate(keys):
                for key in voice_keys:
                    if key in stem and len(key)>best_len:best,best_len=index,len(key)
            if best is not None and best not in result:
                result[best]=model['id'];used.add(model['id'])
        return result

    def public_catalog(self):
        voices=self.catalog()
        try:installed=self._catalog_installed(voices)
        except Exception:
            _rvc_diag('catalog installed check failed', exc=True);installed={}
        bad={m['id']:m['bad'] for m in self.models().values()};broken=self._read_broken()
        return [{'id':str(index),'name':voice.name,'bad':bad.get(installed.get(index),''),'unusable':self._source_key(voice) in broken,'category':voice.category,'size':voice.size,'tag':getattr(voice,'tag',''),
                 'installed':index in installed,'model_id':installed.get(index)} for index,voice in enumerate(voices)]

    def download(self,catalog_id):
        self.require_full()
        catalog=self.catalog()
        try:voice=catalog[int(catalog_id)]
        except (ValueError,IndexError,TypeError):raise ValueError('Unknown catalog model')
        if int(catalog_id)<0:raise ValueError('Unknown catalog model')
        if self._source_key(voice) in self._read_broken():raise ValueError('โมเดลนี้ใช้ไม่ได้แล้ว')
        def perform():
            staging=None
            try:
                with self.lock:self.data.update(state='downloading',progress=0,error='')
                self.model_dir.mkdir(parents=True,exist_ok=True)
                staging=Path(tempfile.mkdtemp(prefix='.download-',dir=self.model_dir))
                def progress(done,total):
                    with self.lock:self.data['progress']=min(99,round(done*100/max(1,total)))
                if self.downloader:download=self.downloader
                else:
                    from voice_downloader import download_voice
                    download=download_voice
                download(voice,str(staging),progress,self.cancel_event)
                if self.cancel_event.is_set():raise InterruptedError('Download cancelled')
                files=[p for p in staging.iterdir() if p.suffix.lower() in ('.pth','.index') and p.is_file()]
                if not any(p.suffix.lower()=='.pth' for p in files):raise ValueError('Download contained no model')
                if not self.engine_factory:
                    from rvc_engine import RVCEngine
                    for path in files:
                        if path.suffix.lower()=='.pth':RVCEngine(model_path=str(path)).check_file()
                for path in files:
                    destination=self.model_dir/path.name
                    if destination.exists():raise FileExistsError('A model with this filename already exists')
                for path in files:os.replace(path,self.model_dir/path.name)
                self._record_catalog_download(voice.name,[p.name for p in files if p.suffix.lower()=='.pth'])
                with self.lock:self.data.update(state='ready' if self.engine else 'idle',progress=100,error='')
            except InterruptedError:
                with self.lock:self.data.update(state='ready' if self.engine else 'idle',progress=0,error='Download cancelled')
            except Exception as error:
                import zipfile,zlib
                kind=getattr(error,'kind','') or ('damaged' if isinstance(error,(zipfile.BadZipFile,zlib.error)) else '')
                text=str(error)
                if kind:                                    # it arrived whole and still cannot work: downloading again gives the same file
                    self._record_broken(voice,kind);text='โมเดลนี้ใช้ไม่ได้แล้ว'
                _rvc_diag('download failed for %s: %s %s' % (voice.name,kind,error), exc=True)
                with self.lock:self.data.update(state='error',error=text)
            finally:
                if staging and staging.is_dir() and staging.resolve().parent==self.model_dir.resolve() and staging.name.startswith('.download-'):shutil.rmtree(staging)
        self._start(perform,state='downloading',progress=0,error='');return self.status()

    def _model_files(self,model):
        """The .pth plus its .index files (same rule as load(); an index that better matches
        another .pth in the folder, e.g. raiden-jp vs raiden, is left alone)."""
        pth=model['path'];stem=pth.stem.lower()
        others=[p.stem.lower() for p in pth.parent.glob('*.pth') if p!=pth]
        files=[pth]
        for index in pth.parent.glob('*.index'):
            low=index.stem.lower()
            if stem not in low:continue
            if any(other!=stem and stem in other and other in low for other in others):continue
            files.append(index)
        return files

    @staticmethod
    def _recycle(paths):
        """Move files to the Windows Recycle Bin (recoverable); plain delete elsewhere."""
        paths=[str(Path(p)) for p in paths if Path(p).exists()]
        if not paths:return
        if os.name=='nt':
            import ctypes
            from ctypes import wintypes
            class SHFILEOPSTRUCTW(ctypes.Structure):
                _fields_=[('hwnd',wintypes.HWND),('wFunc',wintypes.UINT),('pFrom',wintypes.LPCWSTR),('pTo',wintypes.LPCWSTR),
                          ('fFlags',ctypes.c_ushort),('fAnyOperationsAborted',wintypes.BOOL),('hNameMappings',ctypes.c_void_p),('lpszProgressTitle',wintypes.LPCWSTR)]
            buffer=ctypes.create_unicode_buffer('\0'.join(paths)+'\0\0')
            op=SHFILEOPSTRUCTW(None,3,ctypes.cast(buffer,wintypes.LPCWSTR),None,0x0040|0x0010|0x0004|0x0400,False,None,None)
            code=ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
            if code!=0 or op.fAnyOperationsAborted or any(Path(p).exists() for p in paths):
                raise OSError('ลบไฟล์โมเดลไม่สำเร็จ (รหัส %s) ไฟล์อาจถูกใช้งานอยู่' % code)
        else:
            for p in paths:os.remove(p)

    def delete_model(self,model_id):
        """Remove a local model (.pth + its .index) to the Recycle Bin. Unloads it first if active."""
        self.require_full()
        model=self.models().get(model_id)
        if not model:raise ValueError('ไม่พบไฟล์โมเดลนี้ กรุณาเปิดหน้าต่างใหม่อีกครั้ง')
        with self.lock:
            if self.worker and self.worker.is_alive():raise ValueError('กรุณารอให้การโหลดหรือดาวน์โหลดโมเดลเสร็จก่อน')
            was_selected=self.data.get('selected')==model_id
        if was_selected:
            with self.model_lock:
                if self.engine:self.engine.unload()
                self.engine=None
            with self.lock:self.data.update(enabled=False,loaded=False,state='idle',error='',selected=None)
            self._save()
        files=self._model_files(model)
        _rvc_diag('delete model: %s' % [str(p) for p in files])
        self._recycle(files)
        try:
            data=self._read_catalog_manifest();name=model['filename'].lower()
            kept={k:v for k,v in data.items() if name not in [x.lower() for x in v]}
            if kept!=data:
                target=self._catalog_manifest_file();temporary=target.with_suffix('.tmp')
                temporary.write_text(json.dumps(kept,ensure_ascii=False),encoding='utf-8');os.replace(temporary,target)
        except Exception:
            _rvc_diag('could not update catalog manifest after delete', exc=True)
        return self.status()

    def cancel(self):
        self.require_full();self.cancel_event.set();return self.status()

    def preview(self,model_id,audio_bytes):
        """Convert audio with one specific model for the catalog's test-listen button.
        Uses the active engine if it is that model; otherwise loads a temporary engine
        (HuBERT is shared/cached) and unloads it afterwards. One preview at a time."""
        self.require_full()
        model=self.models().get(model_id)
        if not model:raise ValueError('ไม่พบไฟล์โมเดลนี้ กรุณาเปิดหน้าต่างใหม่อีกครั้ง')
        with self.lock:
            if self.worker and self.worker.is_alive():raise ValueError('กรุณารอให้การโหลดหรือดาวน์โหลดโมเดลเสร็จก่อน')
            use_active=self.data.get('selected')==model_id and self.data.get('loaded') and self.engine is not None
        if not hasattr(self,'_preview_lock'):self._preview_lock=threading.Lock();self._preview_cache={}
        if not self._preview_lock.acquire(blocking=False):raise ValueError('กำลังทดสอบเสียงโมเดลอื่นอยู่ กรุณารอให้จบก่อน')
        try:
            key=(model_id,hashlib.sha256(audio_bytes).hexdigest())
            if key in self._preview_cache:return self._preview_cache[key]
            import numpy as np
            import soundfile as sf
            audio,sample_rate=sf.read(io.BytesIO(audio_bytes),dtype='float32')
            if getattr(audio,'ndim',1)>1:audio=audio.mean(axis=1)
            index_files=[str(p) for p in self._model_files(model) if p.suffix.lower()=='.index']
            def run(engine,index_path):
                if self.engine_factory:return engine.convert_array(audio,sample_rate)
                from rvc_engine import RVCParams
                return engine.convert_array(audio,sample_rate,RVCParams(index_path=index_path))
            if use_active:
                with self.model_lock:
                    if not self.engine:raise ValueError('โมเดลถูกปิดไปแล้ว กรุณาลองใหม่')
                    result,rate=run(self.engine,getattr(self,'index_path',''))
            else:
                if self.engine_factory:engine=self.engine_factory(str(model['path']))
                else:
                    from rvc_engine import RVCEngine
                    engine=RVCEngine(model_path=str(model['path']))
                try:
                    engine.load()
                    if not engine.is_loaded:raise RuntimeError('Model did not load')
                    result,rate=run(engine,index_files[0] if index_files else '')
                finally:
                    try:engine.unload()
                    except Exception:pass
            out=io.BytesIO();sf.write(out,np.asarray(result),int(rate),format='WAV',subtype='PCM_16')
            data=out.getvalue()
            if len(self._preview_cache)>=8:self._preview_cache.pop(next(iter(self._preview_cache)))
            self._preview_cache[key]=data
            return data
        except ValueError:
            raise
        except Exception as error:
            self._note_bad(model,error)
            _rvc_diag('preview failed for %s: %s' % (model.get('filename'),error), exc=True)
            raise ValueError('ทดสอบเสียงไม่สำเร็จ: %s' % error)
        finally:
            self._preview_lock.release()

    # ── Recorder slot: the voice save page's own model, apart from the chat voice ──
    # A profile on that page can use any model without touching the model that reads chat.
    # If it is the same model the chat already has loaded, that engine is shared instead of loading it twice.
    # Unloaded when the page closes, when it switches back to the program's voice, or after REC_IDLE_SECS unused.
    REC_IDLE_SECS = 600
    REC_WATCH_SECS = 15

    def _rec_init(self):
        if not hasattr(self, '_rec_lock'):
            self._rec_lock = threading.RLock()         # guards the fields below (re-entrant: status is read inside it)
            self._rec_run_lock = threading.Lock()      # one recorder load/convert at a time
            self._rec = {'model': '', 'state': 'idle', 'error': '', 'engine': None, 'index': '', 'used': 0.0, 'thread': None}

    def recorder_status(self):
        self._rec_init()
        with self._rec_lock:
            r = self._rec
            return {'model': r['model'], 'state': r['state'], 'error': r['error'], 'shared': r['engine'] == 'chat'}

    def _rec_chat_engine_for(self, model_id):
        with self.lock:
            same = self.data.get('selected') == model_id and self.data.get('loaded') and self.engine is not None
        return same

    def recorder_unload(self):
        self._rec_init()
        with self._rec_lock:
            eng = self._rec['engine']
            self._rec.update(model='', state='idle', error='', engine=None, index='')
        if eng not in (None, 'chat'):
            try: eng.unload()
            except Exception: pass
        return self.recorder_status()

    def _rec_watch(self):
        import time
        while True:
            time.sleep(self.REC_WATCH_SECS)
            with self._rec_lock:
                if self._rec['engine'] is None: return
                idle = time.time() - self._rec['used'] > self.REC_IDLE_SECS and not self._rec_run_lock.locked()
            if idle:
                _rvc_diag('recorder model unloaded after idle')
                self.recorder_unload(); return

    def recorder_load(self, model_id, wait=False):
        """Start loading model_id into the recorder slot (or share the chat engine). wait=True blocks until ready."""
        import time
        self.require_full(); self._rec_init()
        model = self.models().get(model_id)
        if not model: raise ValueError('ไม่พบไฟล์โมเดลนี้ กรุณาเปิดหน้าต่างใหม่อีกครั้ง')
        with self._rec_lock:
            r = self._rec
            if r['model'] == model_id and r['state'] == 'ready':
                return self.recorder_status()
            if r['model'] == model_id and r['state'] == 'loading':
                pass                                    # already on its way: wait for it below if asked
            else:
                old = r['engine']
                r.update(model=model_id, state='loading', error='', engine=None, index='', used=time.time())
                if old not in (None, 'chat'):
                    try: old.unload()
                    except Exception: pass
                def job():
                    try:
                        with self._rec_run_lock:
                            if self._rec_chat_engine_for(model_id):
                                eng, idx = 'chat', ''
                            else:
                                if self.engine_factory: eng = self.engine_factory(str(model['path']))
                                else:
                                    from rvc_engine import RVCEngine
                                    eng = RVCEngine(model_path=str(model['path']))
                                eng.load()
                                if not eng.is_loaded: raise RuntimeError('Model did not load')
                                idx = next((str(p) for p in self._model_files(model) if p.suffix.lower() == '.index'), '')
                        with self._rec_lock:
                            if self._rec['model'] != model_id:          # switched again while loading
                                if eng != 'chat':
                                    try: eng.unload()
                                    except Exception: pass
                                return
                            self._rec.update(engine=eng, index=idx, state='ready', used=time.time())
                        threading.Thread(target=self._rec_watch, daemon=True).start()
                    except Exception as error:
                        self._note_bad(model, error)
                        _rvc_diag('recorder load failed: %s' % error, exc=True)
                        with self._rec_lock:
                            if self._rec['model'] == model_id:
                                self._rec.update(state='error', error=str(error)[:200], engine=None)
                t = threading.Thread(target=job, daemon=True); r['thread'] = t; t.start()
        if wait:
            t = self._rec['thread']
            if t is not None: t.join(timeout=300)
        return self.recorder_status()

    def recorder_convert(self, model_id, audio_bytes):
        """Convert with the recorder slot's model (loads it first if needed). -> WAV bytes."""
        import time
        import numpy as np
        import soundfile as sf
        st = self.recorder_load(model_id, wait=True)
        if st['state'] != 'ready':
            raise ValueError('โหลดโมเดล RVC ไม่สำเร็จ ลองอีกครั้ง')
        audio, sample_rate = sf.read(io.BytesIO(audio_bytes), dtype='float32')
        if getattr(audio, 'ndim', 1) > 1: audio = audio.mean(axis=1)
        with self._rec_run_lock:
            with self._rec_lock:
                eng, idx = self._rec['engine'], self._rec['index']
                self._rec['used'] = time.time()
            if eng is None:
                raise ValueError('โหลดโมเดล RVC ไม่สำเร็จ ลองอีกครั้ง')
            if eng == 'chat':
                with self.model_lock:
                    if not self.engine or self.data.get('selected') != model_id:
                        raise ValueError('โมเดลถูกเปลี่ยนไปแล้ว ลองอีกครั้ง')
                    eng_obj, idx = self.engine, getattr(self, 'index_path', '')
                    result, rate = self._rec_run(eng_obj, audio, sample_rate, idx)
            else:
                result, rate = self._rec_run(eng, audio, sample_rate, idx)
            with self._rec_lock: self._rec['used'] = time.time()
        out = io.BytesIO(); sf.write(out, np.asarray(result), int(rate), format='WAV', subtype='PCM_16')
        return out.getvalue()

    def _rec_run(self, engine, audio, sample_rate, index_path):
        if self.engine_factory: return engine.convert_array(audio, sample_rate)
        from rvc_engine import RVCParams
        return engine.convert_array(audio, sample_rate, RVCParams(index_path=index_path))

    def convert(self,audio_bytes):
        default_mime = 'audio/wav' if (audio_bytes and audio_bytes[:4] == b'RIFF') else 'audio/mpeg'
        if self.edition!='full':return audio_bytes, default_mime

        # If RVC model is currently loading, wait for worker thread to complete instead of discarding RVC
        with self.lock:
            is_loading = (self.data.get('state') == 'loading')
            worker = self.worker
        if is_loading and worker and worker.is_alive():
            logging.getLogger(__name__).info('RVC model is still loading; waiting for initialization to finish...')
            worker.join(timeout=30.0)

        with self.lock:enabled=self.data['enabled'] and self.data['loaded']
        if not enabled:
            self._skip_logged = getattr(self, '_skip_logged', 0)
            if self._skip_logged < 5:
                self._skip_logged += 1
                _rvc_diag('convert skipped: enabled=%s loaded=%s state=%s' % (self.data.get('enabled'), self.data.get('loaded'), self.data.get('state')))
            return audio_bytes, default_mime
        try:
            import numpy as np
            import soundfile as sf
            with self.model_lock:
                if not self.engine:return audio_bytes, default_mime
                audio,sample_rate=sf.read(io.BytesIO(audio_bytes),dtype='float32')
                if getattr(audio,'ndim',1)>1:audio=audio.mean(axis=1)
                if self.engine_factory:
                    result,rate=self.engine.convert_array(audio,sample_rate)
                else:
                    from rvc_engine import RVCParams
                    result,rate=self.engine.convert_array(audio,sample_rate,RVCParams(index_path=getattr(self,'index_path','')))
            out=io.BytesIO();sf.write(out,np.asarray(result),int(rate),format='WAV',subtype='PCM_16')
            return out.getvalue(),'audio/wav'
        except Exception as convert_error:
            self.last_convert_error = '%s: %s' % (type(convert_error).__name__, convert_error)
            _rvc_diag('convert failed: %s' % self.last_convert_error, exc=True)
            raise

rvc_service=RVCService()
