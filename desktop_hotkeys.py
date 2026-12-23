"""Windows hotkeys with an owned message loop and explicit unregister."""
import ctypes,threading
from ctypes import wintypes
NAMED={**{'num'+str(n):0x60+n for n in range(10)},'nummul':0x6A,'numadd':0x6B,'numsub':0x6D,'numdec':0x6E,'numdiv':0x6F,
 'space':0x20,'pageup':0x21,'pagedown':0x22,'end':0x23,'home':0x24,'left':0x25,'up':0x26,'right':0x27,'down':0x28,'insert':0x2D,'delete':0x2E,
 'pause':0x13,'scrolllock':0x91,'backquote':0xC0,'minus':0xBD,'equal':0xBB,'bracketleft':0xDB,'bracketright':0xDD,'backslash':0xDC,'semicolon':0xBA,'quote':0xDE,'comma':0xBC,'period':0xBE,'slash':0xBF}
class DesktopHotkey:
 def __init__(self,chord,callback,direct=False):   # direct: run the callback on the key thread, at the moment of the press
  self.chord=chord.lower()
  parts=chord.lower().replace('control','ctrl').split('+');mods=0
  for part in parts[:-1]:
   if part not in {'ctrl':2,'shift':4,'alt':1,'win':8}:raise ValueError('Unsupported hotkey modifier')
   mods|={'ctrl':2,'shift':4,'alt':1,'win':8}[part]
  key=parts[-1].strip();vk=ord(key.upper()) if len(key)==1 and key.isalnum() else 0
  if key.startswith('f') and key[1:].isdigit() and 1<=int(key[1:])<=24:vk=0x70+int(key[1:])-1
  vk=vk or NAMED.get(key,0)
  if not vk:raise ValueError('Unsupported hotkey key')
  self.ready=threading.Event();self.thread_id=0;self.error=None
  def run():
   user32=ctypes.windll.user32;self.thread_id=ctypes.windll.kernel32.GetCurrentThreadId();message=wintypes.MSG();user32.PeekMessageW(ctypes.byref(message),None,0,0,0)
   if not user32.RegisterHotKey(None,1,mods|0x4000,vk):self.error='คีย์ลัด '+chord+' ถูกใช้งานอยู่';self.ready.set();return
   self.ready.set()
   try:
    while user32.GetMessageW(ctypes.byref(message),None,0,0)>0:
     if message.message==0x0312:
      if direct:
       try:callback()
       except Exception:__import__('logging').getLogger(__name__).exception('Hotkey failed')
      else:threading.Thread(target=callback,daemon=True).start()
   finally:user32.UnregisterHotKey(None,1)
  self.thread=threading.Thread(target=run,daemon=True);self.thread.start();self.ready.wait(3)
  if self.error:raise RuntimeError(self.error)
 def close(self):
  if self.thread.is_alive():ctypes.windll.user32.PostThreadMessageW(self.thread_id,0x0012,0,0);self.thread.join(timeout=2)
