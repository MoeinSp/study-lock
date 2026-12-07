# -*- coding: utf-8 -*-
"""کمک‌های Win32 برای پنجره‌ها، مانیتور و فوکوس."""
import ctypes
import ctypes.wintypes as wt
import os
import subprocess

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
LRESULT = ctypes.c_ssize_t
EnumWindowsProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
MonitorEnumProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HANDLE, wt.HDC,
                                     ctypes.POINTER(wt.RECT), wt.LPARAM)
HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wt.WPARAM, wt.LPARAM)

ALWAYS_ALLOWED_EXES = {"screenclippinghost.exe", "snippingtool.exe",
                       "screensketch.exe", "textinputhost.exe"}


class MONITORINFOEXW(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT), ("rcWork", wt.RECT),
                ("dwFlags", wt.DWORD), ("szDevice", wt.WCHAR * 32)]


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("vkCode", wt.DWORD), ("scanCode", wt.DWORD), ("flags", wt.DWORD),
                ("time", wt.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


def _sig(fn, args, res=None):
    fn.argtypes = args
    if res is not None:
        fn.restype = res


_sig(user32.EnumWindows, [EnumWindowsProc, wt.LPARAM])
_sig(user32.EnumDisplayMonitors, [wt.HDC, ctypes.POINTER(wt.RECT), MonitorEnumProc, wt.LPARAM])
_sig(user32.GetMonitorInfoW, [wt.HANDLE, ctypes.POINTER(MONITORINFOEXW)])
_sig(user32.GetForegroundWindow, [], wt.HWND)
_sig(user32.SetForegroundWindow, [wt.HWND])
_sig(user32.BringWindowToTop, [wt.HWND])
_sig(user32.SwitchToThisWindow, [wt.HWND, wt.BOOL])
_sig(user32.ShowWindow, [wt.HWND, ctypes.c_int])
_sig(user32.SetWindowPos, [wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int,
                           ctypes.c_int, ctypes.c_int, wt.UINT])
_sig(user32.IsWindow, [wt.HWND])
_sig(user32.IsIconic, [wt.HWND])
_sig(user32.IsWindowVisible, [wt.HWND])
_sig(user32.GetAncestor, [wt.HWND, wt.UINT], wt.HWND)
_sig(user32.GetWindowTextLengthW, [wt.HWND])
_sig(user32.GetWindowTextW, [wt.HWND, wt.LPWSTR, ctypes.c_int])
_sig(user32.GetWindowThreadProcessId, [wt.HWND, ctypes.POINTER(wt.DWORD)], wt.DWORD)
_sig(user32.AttachThreadInput, [wt.DWORD, wt.DWORD, wt.BOOL])
_sig(user32.SetWindowsHookExW, [ctypes.c_int, HOOKPROC, wt.HINSTANCE, wt.DWORD], wt.HHOOK)
_sig(user32.CallNextHookEx, [wt.HHOOK, ctypes.c_int, wt.WPARAM, wt.LPARAM], LRESULT)
_sig(user32.UnhookWindowsHookEx, [wt.HHOOK])
_sig(user32.GetAsyncKeyState, [ctypes.c_int], ctypes.c_short)
_sig(kernel32.GetModuleHandleW, [wt.LPCWSTR], wt.HMODULE)
_sig(kernel32.OpenProcess, [wt.DWORD, wt.BOOL, wt.DWORD], wt.HANDLE)
_sig(kernel32.CloseHandle, [wt.HANDLE])
_sig(kernel32.QueryFullProcessImageNameW, [wt.HANDLE, wt.DWORD, wt.LPWSTR,
                                           ctypes.POINTER(wt.DWORD)])
_sig(user32.DefWindowProcW, [wt.HWND, ctypes.c_uint, wt.WPARAM, wt.LPARAM], LRESULT)
_sig(user32.DestroyWindow, [wt.HWND])
_sig(user32.CreateWindowExW, [
    wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD,
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID
], wt.HWND)
user32.RegisterClassW.restype = wt.ATOM

SW_RESTORE, SW_MAXIMIZE = 9, 3
GA_ROOT, GA_ROOTOWNER = 2, 3
HWND_TOPMOST, HWND_NOTOPMOST = wt.HWND(-1), wt.HWND(-2)
SWP_NOSIZE, SWP_NOMOVE, SWP_NOZORDER, SWP_NOACTIVATE = 0x1, 0x2, 0x4, 0x10
MY_PID = os.getpid()
_exe_cache = {}


def pid_of(hwnd):
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def exe_of(pid):
    if pid in _exe_cache:
        return _exe_cache[pid]
    name = ""
    h = kernel32.OpenProcess(0x1000, False, pid)
    if h:
        buf = ctypes.create_unicode_buffer(520)
        size = wt.DWORD(520)
        if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            name = os.path.basename(buf.value).lower()
        kernel32.CloseHandle(h)
    _exe_cache[pid] = name
    return name


def title_of(hwnd):
    n = user32.GetWindowTextLengthW(hwnd)
    if n <= 0:
        return ""
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value.strip()


def list_windows():
    result = []

    def cb(hwnd, _):
        if user32.IsWindowVisible(hwnd) and pid_of(hwnd) != MY_PID:
            t = title_of(hwnd)
            if t and t not in ("Program Manager", "Windows Input Experience",
                               "Settings", "Microsoft Text Input Application"):
                result.append({"hwnd": int(hwnd), "title": t})
        return True

    user32.EnumWindows(EnumWindowsProc(cb), 0)
    return result


def list_monitors():
    mons = []

    def cb(hmon, hdc, rc, lp):
        mi = MONITORINFOEXW()
        mi.cbSize = ctypes.sizeof(mi)
        user32.GetMonitorInfoW(hmon, ctypes.byref(mi))
        r, w = mi.rcMonitor, mi.rcWork
        mons.append({"rect": [r.left, r.top, r.right, r.bottom],
                     "work": [w.left, w.top, w.right, w.bottom],
                     "primary": bool(mi.dwFlags & 1)})
        return True

    user32.EnumDisplayMonitors(None, None, MonitorEnumProc(cb), 0)
    mons.sort(key=lambda m: (not m["primary"], m["rect"][0], m["rect"][1]))
    return mons


def force_foreground(hwnd):
    hwnd = wt.HWND(int(hwnd))
    if not hwnd or not user32.IsWindow(hwnd):
        return
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
    flags = SWP_NOMOVE | SWP_NOSIZE
    user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, flags)
    user32.SetWindowPos(hwnd, HWND_NOTOPMOST, 0, 0, 0, 0, flags)
    fg = user32.GetForegroundWindow()
    cur = kernel32.GetCurrentThreadId()
    fg_tid = user32.GetWindowThreadProcessId(fg, None) if fg else 0
    attached = False
    if fg_tid and fg_tid != cur:
        attached = bool(user32.AttachThreadInput(fg_tid, cur, True))
    user32.BringWindowToTop(hwnd)
    user32.SetForegroundWindow(hwnd)
    if attached:
        user32.AttachThreadInput(fg_tid, cur, False)
    if user32.GetForegroundWindow() != hwnd:
        user32.SwitchToThisWindow(hwnd, True)


def move_to_monitor(hwnd, mon):
    hwnd = wt.HWND(int(hwnd))
    l, t, r, b = mon["work"]
    user32.ShowWindow(hwnd, SW_RESTORE)
    user32.SetWindowPos(hwnd, None, l + 40, t + 40, (r - l) - 80, (b - t) - 80,
                        SWP_NOZORDER | SWP_NOACTIVATE)
    user32.ShowWindow(hwnd, SW_MAXIMIZE)


def display_switch(arg):
    root = os.environ.get("SystemRoot", r"C:\Windows")
    for sub in ("System32", "Sysnative"):
        exe = os.path.join(root, sub, "DisplaySwitch.exe")
        if os.path.exists(exe):
            try:
                subprocess.Popen([exe, arg])
                return True
            except Exception:
                pass
    return False


def is_window(hwnd):
    return bool(user32.IsWindow(wt.HWND(int(hwnd))))


def get_foreground():
    return int(user32.GetForegroundWindow() or 0)


def get_ancestor_rootowner(hwnd):
    return int(user32.GetAncestor(wt.HWND(int(hwnd)), GA_ROOTOWNER) or hwnd)


# ---------- black overlay windows via Win32 ----------
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wt.HWND, ctypes.c_uint, wt.WPARAM, wt.LPARAM)
_overlay_wndproc_ref = None
_overlay_class = "StudyLockOverlay"


def _overlay_wndproc(hwnd, msg, wparam, lparam):
    if msg == 0x0010:  # WM_CLOSE
        return 0
    if msg == 0x0002:  # WM_DESTROY
        return 0
    return user32.DefWindowProcW(hwnd, msg, wparam, lparam)


def _ensure_overlay_class():
    global _overlay_wndproc_ref
    if _overlay_wndproc_ref is not None:
        return
    _overlay_wndproc_ref = WNDPROC(_overlay_wndproc)
    class WNDCLASS(ctypes.Structure):
        _fields_ = [
            ("style", ctypes.c_uint),
            ("lpfnWndProc", WNDPROC),
            ("cbClsExtra", ctypes.c_int),
            ("cbWndExtra", ctypes.c_int),
            ("hInstance", wt.HINSTANCE),
            ("hIcon", wt.HICON),
            ("hCursor", wt.HCURSOR),
            ("hbrBackground", wt.HBRUSH),
            ("lpszMenuName", wt.LPCWSTR),
            ("lpszClassName", wt.LPCWSTR),
        ]
    wc = WNDCLASS()
    wc.style = 0
    wc.lpfnWndProc = _overlay_wndproc_ref
    wc.cbClsExtra = 0
    wc.cbWndExtra = 0
    wc.hInstance = kernel32.GetModuleHandleW(None)
    wc.hIcon = None
    wc.hCursor = None
    wc.hbrBackground = ctypes.windll.gdi32.CreateSolidBrush(0x000000)
    wc.lpszMenuName = None
    wc.lpszClassName = _overlay_class
    user32.RegisterClassW(ctypes.byref(wc))


def create_overlay(rect):
    _ensure_overlay_class()
    l, t, r, b = rect
    WS_POPUP = 0x80000000
    WS_EX_TOPMOST = 0x00000008
    WS_EX_TOOLWINDOW = 0x00000080
    hwnd = user32.CreateWindowExW(
        WS_EX_TOPMOST | WS_EX_TOOLWINDOW,
        _overlay_class, "",
        WS_POPUP,
        l, t, r - l, b - t,
        None, None, kernel32.GetModuleHandleW(None), None
    )
    if hwnd:
        user32.ShowWindow(hwnd, 5)  # SW_SHOW
        user32.SetWindowPos(hwnd, HWND_TOPMOST, l, t, r - l, b - t, 0)
    return int(hwnd) if hwnd else 0


def destroy_overlay(hwnd):
    if hwnd and user32.IsWindow(wt.HWND(int(hwnd))):
        user32.DestroyWindow(wt.HWND(int(hwnd)))


def show_overlay(hwnd):
    if hwnd and user32.IsWindow(wt.HWND(int(hwnd))):
        user32.ShowWindow(wt.HWND(int(hwnd)), 5)
        user32.SetWindowPos(wt.HWND(int(hwnd)), HWND_TOPMOST, 0, 0, 0, 0,
                            SWP_NOMOVE | SWP_NOSIZE)


def hide_overlay(hwnd):
    if hwnd and user32.IsWindow(wt.HWND(int(hwnd))):
        user32.ShowWindow(wt.HWND(int(hwnd)), 0)


def position_window(hwnd, x, y, w, h, topmost=True):
    hwnd = wt.HWND(int(hwnd))
    flags = 0
    insert = HWND_TOPMOST if topmost else HWND_NOTOPMOST
    user32.SetWindowPos(hwnd, insert, x, y, w, h, flags)
