"""Keep owned tool windows above the app, without pinning them above other applications."""
import os
import re
import time
from pathlib import Path

TITLES = {
 'composer':'Overlay Composer','settings':'ตั้งค่าระบบ','user-manager':'จัดการผู้ชม',
 'voice-settings':'ตั้งค่าเสียงอ่าน','chat-settings':'ตั้งค่าแชท','chat-widget':'ปรับแต่ง Chat Widget',
 'author-profile':'โปรไฟล์ผู้ชม','playroom':'Playroom Studio',
 'giveaway':'สุ่มแจกรางวัล','ask':'ASK ตั้งคำถามโหวต',
 'replie':'Replie ข้อความตอบกลับ','randomizer':'สุ่มชื่อ',
}
FREE_WINDOWS = frozenset(('giveaway','ask','randomizer','replie'))

def set_owner(hwnd, owner):
    import win32con,win32gui
    previous=win32gui.GetWindow(hwnd,win32con.GW_OWNER)
    if previous != owner:
        win32gui.SetWindowLong(hwnd,win32con.GWL_HWNDPARENT,owner)
    return win32gui.GetWindow(hwnd,win32con.GW_OWNER) == owner

def set_tool_owner(name, timeout=8.0, data_root=None):   # the tool window gets its title only after it loaded
    if name not in TITLES:return {'ok':False,'error':'unknown window'}
    try:
        import psutil,win32con,win32gui,win32process
        # the app window's browser profile lives in the app's data folder (shared ../data for installs), older builds used LOCALAPPDATA
        bases=[Path(data_root)] if data_root else []
        bases.append(Path(os.environ.get('LOCALAPPDATA') or Path.home())/'BroadcastPlayroom3')
        profiles={os.path.normcase(os.path.realpath(str(b/p))) for b in bases for p in ('browser_profile','browser_profile_edge')}
        def app_process(pid):
            try:
                process=psutil.Process(pid)
                if process.name().lower() not in ('chrome.exe','msedge.exe'):return False
                return any(arg.lower().startswith('--user-data-dir=') and os.path.normcase(os.path.realpath(arg.split('=',1)[1].strip('"'))) in profiles for arg in process.cmdline())
            except (psutil.Error,OSError):return False
        # main window: "Broadcast Playroom v3.103" (older: "Broadcast Playroom 3"); tool window: "<tool title> - Broadcast Playroom v3.103"
        main_re=re.compile(r'Broadcast Playroom (?:3|v[\d.]+)(?: - (?:Google Chrome|Microsoft Edge))?')
        child_prefix=TITLES[name]+' - Broadcast Playroom'
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            windows=[]
            def collect(hwnd,_):
                if not win32gui.IsWindowVisible(hwnd):return
                label=win32gui.GetWindowText(hwnd)
                if not (main_re.fullmatch(label) or label.startswith(child_prefix)):return
                pid=win32process.GetWindowThreadProcessId(hwnd)[1]
                if app_process(pid):windows.append((hwnd,label,pid))
            win32gui.EnumWindows(collect,None)
            mains=[entry for entry in windows if main_re.fullmatch(entry[1])]
            children=[entry for entry in windows if entry[1].startswith(child_prefix)]
            if len(mains)==1 and len(children)==1 and mains[0][2]==children[0][2]:
                main,child=mains[0][0],children[0][0]
                previous=win32gui.GetWindow(child,win32con.GW_OWNER)
                if name in FREE_WINDOWS:
                    if previous==main:return {'ok':set_owner(child,0),'owned':False}
                    return {'ok':True,'owned':False}
                if previous not in (0,main):return {'ok':False,'error':'window already owned by another window'}
                return {'ok':set_owner(child,main),'owned':True}
            time.sleep(.4)   # light polling: this runs in the background while the tool window loads
        return {'ok':False,'error':'application windows not found or ambiguous'}
    except Exception:
        return {'ok':False,'error':'window ownership unavailable'}
