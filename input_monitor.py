"""Input Display widget backend (v3.135): which keys, mouse buttons and controller buttons are down right now.

How it reads (Windows only, no extra packages):
- keyboard and mouse: Raw Input on a hidden message-only window (RIDEV_INPUTSINK, so it works while a game has focus).
  Raw Input is queued by Windows; a slow reader never slows the PC's own keyboard or mouse (a low-level hook could).
- controllers: every connected pad. XInput for Xbox and XInput pads, the generic Windows joystick API (winmm) for other
  pads such as PlayStation controllers and arcade sticks, read with the usual DualShock 4 / DualSense button order.
  Each page gets every pad's state, the pad list with names, and which pad was used last (what "auto" shows).

Games run as administrator (v3.144): Windows does not hand keys or the mouse to a normal program while an administrator
window is in front. With the owner's switch on, a small key reader runs as administrator in its own process (Windows
asks the first time an Input Display with keys or mouse shows after BP3 opens; on unless the owner unticks it), reads the keyboard and mouse the same way and sends them back over a local socket.
BP3 itself stays a normal program. Controllers are still read here: Windows does not block those.

Privacy: it only runs while a page is listening (the widget is on screen), it never writes anything to disk, and each
listener only gets the keys it asked for (the widget's own keys). The stream endpoint refuses other websites.
"""
import ctypes
import json
import queue
import select
import socket
import threading
import time

# key names the widget may ask for -> Windows virtual-key codes
VK = {'ESC': 0x1B, 'TAB': 0x09, 'CAPS': 0x14, 'SHIFT': 0x10, 'CTRL': 0x11, 'ALT': 0x12, 'SPACE': 0x20, 'ENTER': 0x0D,
      'BACK': 0x08, 'UP': 0x26, 'DOWN': 0x28, 'LEFT': 0x25, 'RIGHT': 0x27}
for _c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789':
    VK[_c] = ord(_c)
for _i in range(1, 13):
    VK['F%d' % _i] = 0x6F + _i
VK_NAME = {v: k for k, v in VK.items()}
VK_ALIAS = {0xA0: 0x10, 0xA1: 0x10, 0xA2: 0x11, 0xA3: 0x11, 0xA4: 0x12, 0xA5: 0x12}
MOUSE_NAMES = ('M1', 'M2', 'M3', 'M4', 'M5')
MOUSE_VK = {'M1': 0x01, 'M2': 0x02, 'M3': 0x04, 'M4': 0x05, 'M5': 0x06}
PAD_NAMES = ('A', 'B', 'X', 'Y', 'LB', 'RB', 'BACK', 'START', 'LS', 'RS', 'UP', 'DOWN', 'LEFT', 'RIGHT', 'HOME', 'PAD')


class _Listener:
    def __init__(self, keys, mouse, pad):
        self.keys = set(k for k in keys if k in VK)
        self.mouse = bool(mouse)
        self.pad = bool(pad)
        self.q = queue.Queue(maxsize=200)


class InputMonitor:
    def __init__(self):
        self.lock = threading.Lock()
        self.listeners = set()
        self.down = set()          # key names held
        self.mdown = set()         # mouse buttons held
        self.wheel = 0             # +1 / -1 for the latest wheel turn (sent once)
        self.move = [0.0, 0.0]     # mouse movement since the last send
        self.pad = None            # {'kind','b':[names],'lt','rt','lx','ly','rx','ry'} or None
        self.pads = {}             # every connected pad: id -> state like self.pad
        self.pad_list = []         # [{'id','name','kind'}] in a steady order
        self.pad_last = None       # id of the pad pressed or moved last (what "auto" shows); self.pad is its state
        self._kb_thread = None
        self._pad_thread = None
        self._stop = threading.Event()
        self._hwnd = None
        self._dirty = threading.Event()
        self._send_thread = None
        self.error = ''
        self._helper_on = False    # keyboard and mouse come from the administrator key reader, not from this process

    # ---- listeners
    def subscribe(self, keys, mouse=True, pad=False):
        lst = _Listener(keys, mouse, pad)
        with self.lock:
            self.listeners.add(lst)
            self._ensure_running()
        lst.q.put_nowait(self._snapshot(lst, move=False))
        if lst.keys or lst.mouse:
            elevated.auto_start()
        return lst

    def unsubscribe(self, lst):
        with self.lock:
            self.listeners.discard(lst)
            if not self.listeners:
                self._stop_all()

    def _snapshot(self, lst, move=True):
        d = {'k': sorted(self.down & lst.keys)}
        if lst.mouse:
            d['m'] = sorted(self.mdown)
            if self.wheel:
                d['w'] = self.wheel
            if move and (self.move[0] or self.move[1]):
                d['mv'] = [round(self.move[0], 1), round(self.move[1], 1)]
        if lst.pad:
            d['p'] = self.pad
            d['ps'] = self.pads
            d['pl'] = self.pad_list
            d['pa'] = self.pad_last
        return d

    def _push(self):
        self._dirty.set()

    def _sender(self):
        # at most ~60 updates a second to each page; each update is the whole small state
        last = None
        while not self._stop.is_set():
            if not self._dirty.wait(0.5):
                continue
            self._dirty.clear()
            with self.lock:
                outs = [(l, self._snapshot(l)) for l in self.listeners]
                self.wheel = 0
                self.move = [0.0, 0.0]
            for l, d in outs:
                try:
                    l.q.put_nowait(d)
                except queue.Full:
                    try:
                        l.q.get_nowait(); l.q.put_nowait(d)
                    except Exception:
                        pass
            time.sleep(1 / 60)

    def _ensure_running(self):
        if (self._kb_thread and self._kb_thread.is_alive()) or self._helper_on:
            if any(l.pad for l in self.listeners) and not (self._pad_thread and self._pad_thread.is_alive()):
                self._pad_thread = threading.Thread(target=self._pad_loop, name='input-pad', daemon=True); self._pad_thread.start()
            return
        self._stop.clear()
        self.down.clear(); self.mdown.clear(); self.pad = None; self.pads = {}; self.pad_list = []; self.pad_last = None
        if elevated.connected():
            self._helper_on = True; elevated.send('on')
        else:
            self._kb_thread = threading.Thread(target=self._raw_loop, name='input-raw', daemon=True); self._kb_thread.start()
        self._send_thread = threading.Thread(target=self._sender, name='input-send', daemon=True); self._send_thread.start()
        if any(l.pad for l in self.listeners):
            self._pad_thread = threading.Thread(target=self._pad_loop, name='input-pad', daemon=True); self._pad_thread.start()

    def _stop_all(self):
        self._stop.set(); self._dirty.set()
        if self._helper_on:
            self._helper_on = False; elevated.send('off')
            self.down.clear(); self.mdown.clear()
        try:
            if self._hwnd:
                ctypes.windll.user32.PostMessageW(self._hwnd, 0x0012, 0, 0)  # WM_QUIT to the raw-input thread
        except Exception:
            pass

    # ---- keyboard and mouse: Raw Input
    def _raw_loop(self):
        try:
            self._raw_loop_inner()
        except Exception as e:
            self.error = 'raw input: %s' % e

    def _raw_loop_inner(self):
        from ctypes import wintypes
        u32, k32 = ctypes.windll.user32, ctypes.windll.kernel32
        WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
        u32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        u32.DefWindowProcW.restype = ctypes.c_ssize_t

        class WNDCLASSEXW(ctypes.Structure):
            _fields_ = [('cbSize', wintypes.UINT), ('style', wintypes.UINT), ('lpfnWndProc', WNDPROC), ('cbClsExtra', ctypes.c_int),
                        ('cbWndExtra', ctypes.c_int), ('hInstance', wintypes.HINSTANCE), ('hIcon', wintypes.HICON), ('hCursor', wintypes.HANDLE),
                        ('hbrBackground', wintypes.HBRUSH), ('lpszMenuName', wintypes.LPCWSTR), ('lpszClassName', wintypes.LPCWSTR), ('hIconSm', wintypes.HICON)]

        class RAWINPUTDEVICE(ctypes.Structure):
            _fields_ = [('usUsagePage', wintypes.USHORT), ('usUsage', wintypes.USHORT), ('dwFlags', wintypes.DWORD), ('hwndTarget', wintypes.HWND)]

        class RAWINPUTHEADER(ctypes.Structure):
            _fields_ = [('dwType', wintypes.DWORD), ('dwSize', wintypes.DWORD), ('hDevice', wintypes.HANDLE), ('wParam', wintypes.WPARAM)]

        class RAWMOUSE(ctypes.Structure):
            _fields_ = [('usFlags', wintypes.USHORT), ('usButtonFlags', wintypes.USHORT), ('usButtonData', wintypes.USHORT),
                        ('ulRawButtons', wintypes.ULONG), ('lLastX', wintypes.LONG), ('lLastY', wintypes.LONG), ('ulExtraInformation', wintypes.ULONG)]
            # usFlags is followed by a 4-byte aligned union in the C header; account for the padding below

        class RAWMOUSE_C(ctypes.Structure):
            _fields_ = [('usFlags', wintypes.USHORT), ('_pad', wintypes.USHORT), ('usButtonFlags', wintypes.USHORT), ('usButtonData', wintypes.USHORT),
                        ('ulRawButtons', wintypes.ULONG), ('lLastX', wintypes.LONG), ('lLastY', wintypes.LONG), ('ulExtraInformation', wintypes.ULONG)]

        class RAWKEYBOARD(ctypes.Structure):
            _fields_ = [('MakeCode', wintypes.USHORT), ('Flags', wintypes.USHORT), ('Reserved', wintypes.USHORT), ('VKey', wintypes.USHORT),
                        ('Message', wintypes.UINT), ('ExtraInformation', wintypes.ULONG)]

        u32.GetRawInputData.argtypes = [wintypes.HANDLE, wintypes.UINT, ctypes.c_void_p, ctypes.POINTER(wintypes.UINT), wintypes.UINT]
        u32.GetRawInputData.restype = wintypes.UINT
        u32.CreateWindowExW.restype = wintypes.HWND
        u32.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                        wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID]
        u32.GetAsyncKeyState.argtypes = [ctypes.c_int]; u32.GetAsyncKeyState.restype = ctypes.c_short
        hdr_size = ctypes.sizeof(RAWINPUTHEADER)
        buf = ctypes.create_string_buffer(256)
        MB = {0x0001: ('M1', 1), 0x0002: ('M1', 0), 0x0004: ('M2', 1), 0x0008: ('M2', 0), 0x0010: ('M3', 1), 0x0020: ('M3', 0),
              0x0040: ('M4', 1), 0x0080: ('M4', 0), 0x0100: ('M5', 1), 0x0200: ('M5', 0)}

        def on_input(lparam):
            size = wintypes.UINT(256)
            got = u32.GetRawInputData(lparam, 0x10000003, buf, ctypes.byref(size), hdr_size)  # RID_INPUT
            if got in (0, 0xFFFFFFFF):
                return
            h = RAWINPUTHEADER.from_buffer_copy(buf.raw[:hdr_size])
            changed = False
            if h.dwType == 1:  # keyboard
                kb = RAWKEYBOARD.from_buffer_copy(buf.raw[hdr_size:hdr_size + ctypes.sizeof(RAWKEYBOARD)])
                vk = VK_ALIAS.get(kb.VKey, kb.VKey)
                name = VK_NAME.get(vk)
                if name:
                    up = bool(kb.Flags & 1)
                    with self.lock:
                        if up and name in self.down:
                            self.down.discard(name); changed = True
                        elif not up and name not in self.down:
                            self.down.add(name); changed = True
            elif h.dwType == 0:  # mouse
                m = RAWMOUSE_C.from_buffer_copy(buf.raw[hdr_size:hdr_size + ctypes.sizeof(RAWMOUSE_C)])
                f = m.usButtonFlags
                with self.lock:
                    for bit, (name, on) in MB.items():
                        if f & bit:
                            (self.mdown.add if on else self.mdown.discard)(name); changed = True
                    if f & 0x0400:  # wheel
                        delta = ctypes.c_short(m.usButtonData).value
                        if delta:
                            self.wheel = 1 if delta > 0 else -1; changed = True
                    if not (m.usFlags & 1) and (m.lLastX or m.lLastY):  # relative movement only
                        self.move[0] += m.lLastX; self.move[1] += m.lLastY; changed = True
            if changed:
                self._push()

        def wndproc(hwnd, msg, wparam, lparam):
            if msg == 0x00FF:  # WM_INPUT
                try:
                    on_input(lparam)
                except Exception:
                    pass
            return u32.DefWindowProcW(hwnd, msg, wparam, lparam)

        proc = WNDPROC(wndproc)
        hinst = k32.GetModuleHandleW(None)
        cls = WNDCLASSEXW(); cls.cbSize = ctypes.sizeof(WNDCLASSEXW); cls.lpfnWndProc = proc; cls.hInstance = hinst
        cls.lpszClassName = 'BP3InputDisplay%d' % threading.get_ident()
        u32.RegisterClassExW(ctypes.byref(cls))
        hwnd = u32.CreateWindowExW(0, cls.lpszClassName, 'BP3 input', 0, 0, 0, 0, 0, wintypes.HWND(-3), None, hinst, None)  # HWND_MESSAGE
        if not hwnd:
            self.error = 'no window'; return
        self._hwnd = hwnd
        devs = (RAWINPUTDEVICE * 2)()
        devs[0].usUsagePage, devs[0].usUsage, devs[0].dwFlags, devs[0].hwndTarget = 1, 6, 0x100, hwnd  # keyboard, RIDEV_INPUTSINK
        devs[1].usUsagePage, devs[1].usUsage, devs[1].dwFlags, devs[1].hwndTarget = 1, 2, 0x100, hwnd  # mouse
        if not u32.RegisterRawInputDevices(devs, 2, ctypes.sizeof(RAWINPUTDEVICE)):
            self.error = 'RegisterRawInputDevices failed'
        # a key let go while Windows was busy elsewhere must not stay lit: check the held ones now and then
        u32.SetTimer(hwnd, 1, 700, None)
        msg = wintypes.MSG()
        while not self._stop.is_set():
            r = u32.GetMessageW(ctypes.byref(msg), None, 0, 0)
            if r in (0, -1):
                break
            if msg.message == 0x0113:  # WM_TIMER
                with self.lock:
                    stale = [n for n in self.down if not (u32.GetAsyncKeyState(VK[n]) & 0x8000)]
                    mstale = [n for n in self.mdown if not (u32.GetAsyncKeyState(MOUSE_VK[n]) & 0x8000)]
                    for n in stale: self.down.discard(n)
                    for n in mstale: self.mdown.discard(n)
                if stale or mstale:
                    self._push()
                continue
            u32.TranslateMessage(ctypes.byref(msg)); u32.DispatchMessageW(ctypes.byref(msg))
        try:
            devs[0].dwFlags = devs[1].dwFlags = 0x1; devs[0].hwndTarget = devs[1].hwndTarget = None  # RIDEV_REMOVE
            u32.RegisterRawInputDevices(devs, 2, ctypes.sizeof(RAWINPUTDEVICE))
            u32.KillTimer(hwnd, 1); u32.DestroyWindow(hwnd); u32.UnregisterClassW(cls.lpszClassName, hinst)
        except Exception:
            pass
        self._hwnd = None
        with self.lock:
            self.down.clear(); self.mdown.clear()

    # ---- controller
    def _pad_loop(self):
        from ctypes import wintypes
        xi = None
        for dll in ('xinput1_4.dll', 'xinput1_3.dll', 'xinput9_1_0.dll'):
            try:
                xi = ctypes.WinDLL(dll); break
            except OSError:
                continue

        class XGAMEPAD(ctypes.Structure):
            _fields_ = [('wButtons', wintypes.WORD), ('bLeftTrigger', ctypes.c_ubyte), ('bRightTrigger', ctypes.c_ubyte),
                        ('sThumbLX', ctypes.c_short), ('sThumbLY', ctypes.c_short), ('sThumbRX', ctypes.c_short), ('sThumbRY', ctypes.c_short)]

        class XSTATE(ctypes.Structure):
            _fields_ = [('dwPacketNumber', wintypes.DWORD), ('Gamepad', XGAMEPAD)]

        class JOYINFOEX(ctypes.Structure):
            _fields_ = [('dwSize', wintypes.DWORD), ('dwFlags', wintypes.DWORD), ('dwXpos', wintypes.DWORD), ('dwYpos', wintypes.DWORD),
                        ('dwZpos', wintypes.DWORD), ('dwRpos', wintypes.DWORD), ('dwUpos', wintypes.DWORD), ('dwVpos', wintypes.DWORD),
                        ('dwButtons', wintypes.DWORD), ('dwButtonNumber', wintypes.DWORD), ('dwPOV', wintypes.DWORD), ('dwReserved1', wintypes.DWORD), ('dwReserved2', wintypes.DWORD)]
        try:
            winmm = ctypes.WinDLL('winmm.dll')
        except OSError:
            winmm = None
        XB = [(0x1000, 'A'), (0x2000, 'B'), (0x4000, 'X'), (0x8000, 'Y'), (0x0100, 'LB'), (0x0200, 'RB'), (0x0020, 'BACK'), (0x0010, 'START'),
              (0x0040, 'LS'), (0x0080, 'RS'), (0x0001, 'UP'), (0x0002, 'DOWN'), (0x0004, 'LEFT'), (0x0008, 'RIGHT')]
        # DualShock 4 / DualSense through the Windows joystick API: 1 square 2 cross 3 circle 4 triangle 5 L1 6 R1 7 L2 8 R2
        # 9 share/create 10 options 11 L3 12 R3 13 PS 14 touchpad. Named with the Xbox positions (cross = A, circle = B ...)
        PSB = [(1, 'X'), (2, 'A'), (3, 'B'), (4, 'Y'), (5, 'LB'), (6, 'RB'), (9, 'BACK'), (10, 'START'), (11, 'LS'), (12, 'RS'), (13, 'HOME'), (14, 'PAD')]
        class JOYCAPSW(ctypes.Structure):
            _fields_ = [('wMid', wintypes.WORD), ('wPid', wintypes.WORD), ('szPname', ctypes.c_wchar * 32)] + [(n, wintypes.UINT) for n in (
                'wXmin', 'wXmax', 'wYmin', 'wYmax', 'wZmin', 'wZmax', 'wNumButtons', 'wPeriodMin', 'wPeriodMax', 'wRmin', 'wRmax', 'wUmin', 'wUmax',
                'wVmin', 'wVmax', 'wCaps', 'wMaxAxes', 'wNumAxes', 'wMaxButtons')] + [('szRegKey', ctypes.c_wchar * 32), ('szOEMVxD', ctypes.c_wchar * 260)]

        def oem_name(vid, pid, fallback):
            # the name Windows shows in "Set up USB game controllers" (e.g. "Wireless Controller", "8BitDo Arcade Stick")
            try:
                import winreg
                key = r'System\CurrentControlSet\Control\MediaProperties\PrivateProperties\Joystick\OEM\VID_%04X&PID_%04X' % (vid, pid)
                for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
                    try:
                        with winreg.OpenKey(root, key) as k:
                            v = winreg.QueryValueEx(k, 'OEMName')[0]
                            if v:
                                return str(v).strip()[:60]
                    except OSError:
                        continue
            except Exception:
                pass
            return fallback

        st = XSTATE(); ji = JOYINFOEX(); ji.dwSize = ctypes.sizeof(JOYINFOEX); ji.dwFlags = 0xFF  # JOY_RETURNALL
        caps = JOYCAPSW()
        norm = lambda v: max(-1.0, min(1.0, v / 32767.0))
        xslots = []          # connected XInput slots
        joys = []            # connected winmm pads: (joystick number, id, name, kind)
        next_scan = 0.0
        last = {}            # id -> last state sent

        def read_x(i):
            if xi.XInputGetState(i, ctypes.byref(st)) != 0:
                return None
            g = st.Gamepad
            return {'kind': 'xbox', 'b': [n for bit, n in XB if g.wButtons & bit], 'lt': round(g.bLeftTrigger / 255, 2), 'rt': round(g.bRightTrigger / 255, 2),
                    'lx': round(norm(g.sThumbLX), 2), 'ly': round(-norm(g.sThumbLY), 2), 'rx': round(norm(g.sThumbRX), 2), 'ry': round(-norm(g.sThumbRY), 2)}

        def read_j(n, kind):
            if winmm.joyGetPosEx(n, ctypes.byref(ji)) != 0:
                return None
            b = ji.dwButtons
            names = [nm for i, nm in PSB if b & (1 << (i - 1))]
            pov = ji.dwPOV
            if pov != 0xFFFF and pov <= 36000:
                a = pov / 100.0
                if a >= 315 or a <= 45: names.append('UP')
                if 45 <= a <= 135: names.append('RIGHT')
                if 135 <= a <= 225: names.append('DOWN')
                if 225 <= a <= 315: names.append('LEFT')
            ax = lambda v: max(-1.0, min(1.0, (v - 32767.5) / 32767.5))
            # L2 / R2: the analog value when the pad has one, else full when the button is down (arcade sticks are digital)
            lt = max(ji.dwUpos / 65535.0 if ji.dwUpos > 2000 else 0.0, 1.0 if b & (1 << 6) else 0.0)
            rt = max(ji.dwVpos / 65535.0 if ji.dwVpos > 2000 else 0.0, 1.0 if b & (1 << 7) else 0.0)
            return {'kind': kind, 'b': names, 'lt': round(lt, 2), 'rt': round(rt, 2), 'lx': round(ax(ji.dwXpos), 2), 'ly': round(ax(ji.dwYpos), 2),
                    'rx': round(ax(ji.dwZpos), 2), 'ry': round(ax(ji.dwRpos), 2)}

        def busy(s):
            return bool(s and (s['b'] or s['lt'] > 0.3 or s['rt'] > 0.3 or any(abs(s[k]) > 0.35 for k in ('lx', 'ly', 'rx', 'ry'))))

        while not self._stop.is_set() and any(l.pad for l in list(self.listeners)):
            now = time.time(); changed = False
            if now >= next_scan:
                next_scan = now + 2.0   # an empty XInput slot is slow to ask: look for new pads only every 2 s
                xs = [i for i in range(4) if xi and xi.XInputGetState(i, ctypes.byref(st)) == 0]
                js, seen = [], {}
                if winmm:
                    for n in range(16):
                        if winmm.joyGetPosEx(n, ctypes.byref(ji)) != 0:
                            continue
                        vid = pid = 0; pname = ''
                        if winmm.joyGetDevCapsW(n, ctypes.byref(caps), ctypes.sizeof(JOYCAPSW)) == 0:
                            vid, pid, pname = caps.wMid, caps.wPid, caps.szPname
                        name = oem_name(vid, pid, pname or ('Controller %d' % (n + 1)))
                        # an Xbox pad shows up here too: XInput already reads it
                        if xs and (vid == 0x045E or any(t in name.lower() for t in ('xbox', 'xinput', 'x-box'))):
                            continue
                        base = 'j:%04x:%04x' % (vid, pid)
                        seen[base] = seen.get(base, 0) + 1
                        jid_ = base if seen[base] == 1 else '%s#%d' % (base, seen[base])
                        js.append((n, jid_, name if seen[base] == 1 else '%s %d' % (name, seen[base]), 'ps' if vid == 0x054C else 'other'))
                if xs != xslots or [j[1:] for j in js] != [j[1:] for j in joys]:
                    xslots, joys = xs, js; changed = True
            cur = {}
            for i in list(xslots):
                s_ = read_x(i)
                if s_ is None:
                    xslots.remove(i); changed = True
                else:
                    cur['x%d' % i] = s_
            for j in list(joys):
                s_ = read_j(j[0], j[3])
                if s_ is None:
                    joys.remove(j); changed = True
                else:
                    cur[j[1]] = s_
            for s_ in cur.values():   # small stick wobble is not news: send only real changes
                for k in ('lx', 'ly', 'rx', 'ry'):
                    if abs(s_[k]) < 0.08: s_[k] = 0.0
            plist = [{'id': 'x%d' % i, 'name': 'Xbox Controller %d' % (i + 1), 'kind': 'xbox'} for i in xslots] + [{'id': j[1], 'name': j[2], 'kind': j[3]} for j in joys]
            pick = self.pad_last if self.pad_last in cur else None
            for pid_, s_ in cur.items():
                if s_ != last.get(pid_) and busy(s_):
                    pick = pid_
            if pick is None and plist:
                pick = plist[0]['id']
            if changed or cur != last or pick != self.pad_last:
                with self.lock:
                    self.pads = cur; self.pad_list = plist; self.pad_last = pick
                    self.pad = cur.get(pick) if pick else None
                last = {k: dict(v) for k, v in cur.items()}
                self._push()
            time.sleep(1 / 60)
        with self.lock:
            self.pad = None; self.pads = {}; self.pad_list = []; self.pad_last = None


    # ---- the administrator key reader (see the top of this file)
    def helper_state(self, k, m, w, mv):
        """State sent by the key reader. Used only while this process is listening through it."""
        with self.lock:
            if not self._helper_on:
                return
            self.down = set(n for n in k if n in VK); self.mdown = set(n for n in m if n in MOUSE_VK)
            if w:
                self.wheel = 1 if w > 0 else -1
            self.move[0] += float(mv[0]); self.move[1] += float(mv[1])
        self._push()

    def switch_source(self):
        """The key reader came or went: move keyboard and mouse reading to it, or back here, without a gap."""
        with self.lock:
            if not self.listeners or self._stop.is_set():
                return
            if elevated.connected() and not self._helper_on:
                if self._hwnd:
                    try:
                        ctypes.windll.user32.PostMessageW(self._hwnd, 0x0012, 0, 0)  # WM_QUIT: only the raw-input loop ends
                    except Exception:
                        pass
                self._helper_on = True; elevated.send('on')
            elif not elevated.connected() and self._helper_on:
                self._helper_on = False; self.down.clear(); self.mdown.clear()
                self._kb_thread = threading.Thread(target=self._raw_loop, name='input-raw', daemon=True); self._kb_thread.start()
        self._push()


def _is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


class _Elevated:
    """Starts and talks to the administrator key reader. state: off, starting, running, declined, failed, admin."""

    def __init__(self):
        self.lock = threading.Lock()
        self.state = 'off'
        self.error = ''
        self._sock = None
        self._want = False
        self.wanted = None   # set by the app: reads the owner's switch (on unless unticked); None = never start by itself

    def connected(self):
        return self.state == 'running' and self._sock is not None

    def status(self):
        return {'state': self.state, 'error': self.error}

    def send(self, cmd):
        s = self._sock
        if s is None:
            return
        try:
            s.sendall((cmd + '\n').encode('ascii'))
        except OSError:
            pass

    def auto_start(self):
        """A widget that shows keys or the mouse came on screen: start the key reader once per app run.
        After a 'no' in the Windows prompt or a failure it waits for the owner to tick the box again."""
        try:
            if self.state != 'off' or self._want or not (self.wanted and self.wanted()):
                return
        except Exception:
            return
        self.enable()

    def enable(self):
        with self.lock:
            self._want = True
            if self.state in ('starting', 'running', 'admin'):
                return self.status()
            if _is_admin():
                self.state = 'admin'; self.error = ''   # BP3 already runs as administrator: it can read games itself
                return self.status()
            self.state = 'starting'; self.error = ''
        threading.Thread(target=self._start, name='input-elevated', daemon=True).start()
        return self.status()

    def disable(self):
        with self.lock:
            self._want = False
            s, self._sock = self._sock, None
            self.state = 'off'; self.error = ''
        if s is not None:
            try:
                s.sendall(b'quit\n')
            except OSError:
                pass
            try:
                s.close()
            except OSError:
                pass
        monitor.switch_source()
        return self.status()

    def _command(self):
        import os
        import sys
        if getattr(sys, 'frozen', False):
            return sys.executable, '', os.path.dirname(sys.executable)
        here = os.path.dirname(os.path.abspath(__file__))
        return sys.executable, '"%s" ' % os.path.join(here, 'launch_dev.py'), here

    def _start(self):
        import os
        import secrets
        from ctypes import wintypes
        token = secrets.token_hex(16)
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            srv.bind(('127.0.0.1', 0)); srv.listen(1); srv.settimeout(1.0)
            port = srv.getsockname()[1]
            exe, pre, cwd = self._command()

            class SEI(ctypes.Structure):
                _fields_ = [('cbSize', wintypes.DWORD), ('fMask', ctypes.c_ulong), ('hwnd', wintypes.HWND), ('lpVerb', wintypes.LPCWSTR),
                            ('lpFile', wintypes.LPCWSTR), ('lpParameters', wintypes.LPCWSTR), ('lpDirectory', wintypes.LPCWSTR),
                            ('nShow', ctypes.c_int), ('hInstApp', wintypes.HINSTANCE), ('lpIDList', ctypes.c_void_p),
                            ('lpClass', wintypes.LPCWSTR), ('hkeyClass', wintypes.HKEY), ('dwHotKey', wintypes.DWORD),
                            ('hIcon', wintypes.HANDLE), ('hProcess', wintypes.HANDLE)]
            sei = SEI(); sei.cbSize = ctypes.sizeof(SEI); sei.fMask = 0x40  # SEE_MASK_NOCLOSEPROCESS
            # test runs start the same key reader without asking Windows (no prompt on the owner's screen)
            sei.lpVerb = 'open' if os.environ.get('BP3_TEST_ISOLATE') == '1' else 'runas'; sei.lpFile = exe; sei.lpDirectory = cwd; sei.nShow = 0  # hidden
            sei.lpParameters = '%s--bp3-input-helper %d %s' % (pre, port, token)
            ctypes.windll.shell32.ShellExecuteExW.argtypes = [ctypes.POINTER(SEI)]
            if not ctypes.windll.shell32.ShellExecuteExW(ctypes.byref(sei)):
                err = ctypes.GetLastError()
                with self.lock:
                    if self._want:
                        self.state = 'declined' if err == 1223 else 'failed'   # 1223: the person said no to Windows
                        self.error = '' if err == 1223 else 'start error %d' % err
                return
            proc = sei.hProcess
            k32 = ctypes.windll.kernel32
            conn = None
            deadline = time.time() + 30
            while time.time() < deadline and self._want:
                try:
                    c, addr = srv.accept()
                except socket.timeout:
                    if proc and k32.WaitForSingleObject(proc, 0) == 0:
                        break   # the key reader ended before it reached us
                    continue
                c.settimeout(5)
                try:
                    line = c.makefile('rb').readline(80).strip().decode('ascii', 'replace')
                except OSError:
                    line = ''
                if addr[0] == '127.0.0.1' and secrets.compare_digest(line, token):
                    conn = c; break
                c.close()
            if proc:
                k32.CloseHandle(proc)
            if conn is None:
                with self.lock:
                    if self._want:
                        self.state = 'failed'; self.error = 'no answer from the key reader'
                return
            self._attach(conn)
        except Exception as e:
            with self.lock:
                if self._want:
                    self.state = 'failed'; self.error = str(e)[:200]
        finally:
            try:
                srv.close()
            except OSError:
                pass

    def _attach(self, conn):
        """The key reader answered with the right token: read from it until it goes away."""
        conn.settimeout(None)
        with self.lock:
            if not self._want:
                try:
                    conn.sendall(b'quit\n'); conn.close()
                except OSError:
                    pass
                return
            self._sock = conn; self.state = 'running'; self.error = ''
        monitor.switch_source()
        self._read(conn)

    def _read(self, conn):
        f = conn.makefile('rb')
        try:
            while True:
                line = f.readline(4096)
                if not line:
                    break
                try:
                    d = json.loads(line)
                    monitor.helper_state(d.get('k') or [], d.get('m') or [], int(d.get('w') or 0), d.get('mv') or [0, 0])
                except (ValueError, TypeError, AttributeError, IndexError):
                    continue
        except OSError:
            pass
        with self.lock:
            if self._sock is conn:
                self._sock = None
                self.state = 'failed'; self.error = 'the key reader closed'
        monitor.switch_source()


def run_helper(args):
    """The administrator key reader itself: `BroadcastPlayroom3.exe --bp3-input-helper <port> <token>`.
    Reads the keyboard and mouse only while BP3 says a page is listening ('on' / 'off'), sends the held keys and
    buttons to BP3 at most ~120 times a second, and ends when BP3 says 'quit' or goes away."""
    port, token = int(args[0]), str(args[1])
    s = socket.create_connection(('127.0.0.1', port), timeout=10)
    s.settimeout(None)
    s.sendall((token + '\n').encode('ascii'))
    m = InputMonitor()
    alive = threading.Event(); alive.set()

    def sender():
        last = None
        while alive.is_set():
            if not m._dirty.wait(0.5):
                continue
            m._dirty.clear()
            with m.lock:
                d = {'k': sorted(m.down), 'm': sorted(m.mdown), 'w': m.wheel, 'mv': [round(m.move[0], 1), round(m.move[1], 1)]}
                m.wheel = 0; m.move = [0.0, 0.0]
            if d != last or d['w'] or d['mv'] != [0, 0]:
                try:
                    s.sendall(json.dumps(d, separators=(',', ':')).encode('ascii') + b'\n')
                except OSError:
                    break
                last = d
            time.sleep(1 / 120)

    threading.Thread(target=sender, name='helper-send', daemon=True).start()
    try:
        for line in s.makefile('rb'):
            cmd = line.strip()
            if cmd == b'on':
                if m._stop.is_set() and m._kb_thread:
                    m._kb_thread.join(2.0)   # an 'off' just before: let that reading end first, then start again
                if not (m._kb_thread and m._kb_thread.is_alive()):
                    m._stop.clear()
                    m._kb_thread = threading.Thread(target=m._raw_loop, name='input-raw', daemon=True); m._kb_thread.start()
            elif cmd == b'off':
                m._stop_all()
                with m.lock:
                    m.down.clear(); m.mdown.clear()
                m._push()
            elif cmd == b'quit':
                break
    except OSError:
        pass
    alive.clear(); m._stop_all()
    try:
        s.close()
    except OSError:
        pass
    return 0


monitor = InputMonitor()
elevated = _Elevated()


def sse_handler(handler, query):
    """GET /api/input/stream?keys=W,A,S,D&mouse=1&pad=0 : server-sent events with the input state.
    Called by the app's request handler; refuses other websites (this would otherwise be a keylogger for them)."""
    import urllib.parse
    origin = handler.headers.get('Origin', '')
    site = handler.headers.get('Sec-Fetch-Site', '')
    if origin:
        o = urllib.parse.urlparse(origin)
        if o.scheme != 'http' or o.hostname not in ('localhost', '127.0.0.1') or o.port != handler.server.server_port:
            handler.send_response(403); handler.end_headers(); return
    if site and site not in ('same-origin', 'none'):
        handler.send_response(403); handler.end_headers(); return
    q = urllib.parse.parse_qs(query or '')
    keys = [k.strip().upper() for k in (q.get('keys', [''])[0]).split(',') if k.strip()][:80]
    mouse = q.get('mouse', ['1'])[0] == '1'
    pad = q.get('pad', ['0'])[0] == '1'
    handler.send_response(200)
    handler.send_header('Content-Type', 'text/event-stream')
    handler.send_header('Cache-Control', 'no-store')
    handler.end_headers()
    lst = monitor.subscribe(keys, mouse, pad)
    try:
        handler.connection.settimeout(5)
        last_ping = time.time()
        while True:
            try:
                d = lst.q.get(timeout=1.0)
                handler.wfile.write(b'data: ' + json.dumps(d, separators=(',', ':')).encode('utf-8') + b'\n\n'); handler.wfile.flush()
            except queue.Empty:
                # the page went away (OBS scene switched, widget removed): stop within a second, not at the next write
                try:
                    r, _, _ = select.select([handler.connection], [], [], 0)
                    if r and not handler.connection.recv(1, socket.MSG_PEEK):
                        break
                except (OSError, ValueError):
                    break
                if time.time() - last_ping > 10:
                    handler.wfile.write(b': ping\n\n'); handler.wfile.flush(); last_ping = time.time()
    except Exception:
        pass
    finally:
        monitor.unsubscribe(lst)
