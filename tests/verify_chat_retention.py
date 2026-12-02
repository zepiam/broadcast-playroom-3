import sys,tempfile,time
from datetime import datetime,timedelta
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]));sys.dont_write_bytecode=True
from overlay_events import OverlayEvents
now=time.time();base=datetime.fromtimestamp(now);stamp=lambda dt:dt.strftime('%Y-%m-%d %H:%M:%S')
with tempfile.TemporaryDirectory(prefix='chat-retention-') as folder:
 path=Path(folder)/'log.txt';old='['+stamp(base-timedelta(days=8))+'] [Twitch] Old: test\n';recent='['+stamp(base-timedelta(days=6))+'] [Kick] New: สวัสดี\n';unknown='unknown historical format\n';path.write_text(old+recent+unknown,encoding='utf-8')
 e=OverlayEvents();e.chat_log_path=lambda:path;assert e.prune_chat_log(now)==1
 assert path.read_text(encoding='utf-8')==recent+unknown
 e.publish({'event':'CHAT_MESSAGE','payload':{'platform':'Kick','username':'Tester','text':'fresh'}})
 result=path.read_text(encoding='utf-8');assert recent in result and 'Tester: fresh' in result and old not in result
 assert e.prune_chat_log(now)==0
 print('PASS old dated entries removed, recent/unknown preserved, new appended')
 # daily files (the app): the old log.txt moves into one file per day, older days are deleted whole
 import os
 with tempfile.TemporaryDirectory(prefix='chat-daily-') as folder:
  folder=Path(folder);legacy=folder/'log.txt';day=lambda n:(base-timedelta(days=n)).strftime('%Y-%m-%d')
  legacy.write_text('['+stamp(base-timedelta(days=9))+'] [Twitch] Ancient: เก่ามาก\n'+'['+stamp(base-timedelta(days=2))+'] [Kick] Two: สองวันก่อน\n'+'continued line with no date\n'+'['+stamp(base)+'] [Twitch] Today: วันนี้\n',encoding='utf-8')
  e=OverlayEvents();e.chat_log_path=lambda:legacy;e.chat_log_dir=lambda:folder/'log'/'chat'
  removed=e.prune_chat_log(now);files=sorted(p.name for p in (folder/'log'/'chat').iterdir())
  assert not legacy.exists(),'old log.txt should be moved'
  assert files==[day(2)+'.txt',day(0)+'.txt'] and removed==1,(files,removed)
  two=(folder/'log'/'chat'/(day(2)+'.txt')).read_text(encoding='utf-8');assert 'Two: สองวันก่อน' in two and 'continued line with no date' in two,two
  e.publish({'event':'CHAT_MESSAGE','payload':{'platform':'Twitch','username':'Live','text':'ข้อความใหม่'}})
  today=(folder/'log'/'chat'/(time.strftime('%Y-%m-%d')+'.txt')).read_text(encoding='utf-8');assert 'Today: วันนี้' in today and 'Live: ข้อความใหม่' in today,today
  (folder/'log'/'chat'/(day(8)+'.txt')).write_text('x\n',encoding='utf-8');(folder/'log'/'chat'/'notes.txt').write_text('keep\n',encoding='utf-8')
  assert e.prune_chat_log(now)==1 and (folder/'log'/'chat'/'notes.txt').exists() and (folder/'log'/'chat'/(day(7)+'.txt')).exists()==False
  assert e.prune_chat_log(now)==0 and e.migrate_chat_log()==0
  print('PASS daily chat files: old log.txt moved by date, older than 7 days deleted whole, other files kept, new chat goes to today')
 # a broken log setting must never stop chat reaching OBS (the log is a side job)
 with tempfile.TemporaryDirectory(prefix='chat-broken-') as folder:
  e=OverlayEvents();e.chat_log_path=Path(folder)/'log.txt';e.chat_log_dir=lambda:Path(folder)/'log'/'chat'   # path given as a value, not a function
  for i in range(3):e.publish({'event':'CHAT_MESSAGE','payload':{'id':i+1,'platform':'Twitch','username':'U','text':'still here %d'%i}})
  e2=OverlayEvents();e2.chat_log_dir=lambda:(_ for _ in ()).throw(PermissionError('no access'))
  e2.publish({'event':'CHAT_MESSAGE','payload':{'id':9,'platform':'Twitch','username':'U','text':'no folder'}})
  assert len(e.chat)==3 and len(e2.chat)==1,(len(e.chat),len(e2.chat))
  print('PASS chat still reaches OBS when the log setting is broken or the folder cannot be written')
