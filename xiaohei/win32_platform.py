"""Windows 平台封装：DPI 感知、单实例锁、分层透明窗口、光标轻推、前台窗口探测与进程监控。"""
from __future__ import annotations

import ctypes
import sys
import time
from typing import Optional, Tuple

from .config import APP_ICON, MONITOR_EXE_NAME, SINGLE_INSTANCE_MUTEX

IS_WINDOWS = sys.platform == "win32"

if IS_WINDOWS:
    from ctypes import wintypes
else:
    wintypes = None  # type: ignore[assignment]

GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080
ULW_ALPHA = 0x00000002
AC_SRC_OVER = 0x00
AC_SRC_ALPHA = 0x01

HWND_TOPMOST = -1
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010

SPI_GETWORKAREA = 0x0030
ERROR_ALREADY_EXISTS = 183

TH32CS_SNAPPROCESS = 0x00000002
PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010


class _SIZE(ctypes.Structure):
    _fields_ = [("cx", ctypes.c_long), ("cy", ctypes.c_long)]


class _POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class _BLENDFUNCTION(ctypes.Structure):
    _fields_ = [
        ("BlendOp", ctypes.c_ubyte),
        ("BlendFlags", ctypes.c_ubyte),
        ("SourceConstantAlpha", ctypes.c_ubyte),
        ("AlphaFormat", ctypes.c_ubyte),
    ]


if IS_WINDOWS:

    class _BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [
            ("biSize", wintypes.DWORD),
            ("biWidth", ctypes.c_long),
            ("biHeight", ctypes.c_long),
            ("biPlanes", wintypes.WORD),
            ("biBitCount", wintypes.WORD),
            ("biCompression", wintypes.DWORD),
            ("biSizeImage", wintypes.DWORD),
            ("biXPelsPerMeter", ctypes.c_long),
            ("biYPelsPerMeter", ctypes.c_long),
            ("biClrUsed", wintypes.DWORD),
            ("biClrImportant", wintypes.DWORD),
        ]

    class _BITMAPINFO(ctypes.Structure):
        _fields_ = [
            ("bmiHeader", _BITMAPINFOHEADER),
            ("bmiColors", wintypes.DWORD * 3),
        ]

    class _FILETIME(ctypes.Structure):
        _fields_ = [
            ("dwLowDateTime", wintypes.DWORD),
            ("dwHighDateTime", wintypes.DWORD),
        ]

    class _PROCESSENTRY32(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("th32DefaultHeapID", ctypes.c_void_p),
            ("th32ModuleID", wintypes.DWORD),
            ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD),
            ("pcPriClassBase", wintypes.LONG),
            ("dwFlags", wintypes.DWORD),
            ("szExeFile", wintypes.CHAR * 260),
        ]

    class _IO_COUNTERS(ctypes.Structure):
        _fields_ = [(f"_v{i}", ctypes.c_ulonglong) for i in range(6)]


class SingleInstanceLock:
    """Windows 命名互斥锁，防止双击启动多个小黑实例互相抢写 JSON。"""

    def __init__(self, name: str = SINGLE_INSTANCE_MUTEX) -> None:
        self.name = name
        self._handle = None
        self.acquired = False

    def acquire(self) -> bool:
        if not IS_WINDOWS:
            self.acquired = True
            return True
        try:
            k = ctypes.windll.kernel32
            k.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
            k.CreateMutexW.restype = wintypes.HANDLE
            k.GetLastError.restype = wintypes.DWORD
            handle = k.CreateMutexW(None, False, self.name)
            if not handle:
                return True
            if k.GetLastError() == ERROR_ALREADY_EXISTS:
                k.CloseHandle(handle)
                self.acquired = False
                return False
            self._handle = handle
            self.acquired = True
            return True
        except Exception:
            self.acquired = True
            return True

    def release(self) -> None:
        if IS_WINDOWS and self._handle:
            try:
                ctypes.windll.kernel32.CloseHandle(self._handle)
            except Exception:
                pass
            self._handle = None
        self.acquired = False


def init_dpi() -> float:
    """启用进程 DPI 感知并返回缩放倍数（必须在创建窗口前调用）。"""
    if not IS_WINDOWS:
        return 1.0
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass
    try:
        dpi = ctypes.windll.user32.GetDpiForSystem()
        if dpi and dpi > 0:
            return max(1.0, dpi / 96.0)
    except Exception:
        pass
    try:
        u = ctypes.windll.user32
        g = ctypes.windll.gdi32
        u.GetDC.argtypes = [wintypes.HWND]
        u.GetDC.restype = wintypes.HDC
        g.GetDeviceCaps.argtypes = [wintypes.HDC, ctypes.c_int]
        u.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
        hdc = u.GetDC(0)
        dpi = g.GetDeviceCaps(hdc, 88)
        u.ReleaseDC(0, hdc)
        return max(1.0, dpi / 96.0)
    except Exception:
        return 1.0


def get_work_area() -> Optional[Tuple[int, int, int, int]]:
    """获取主屏工作区 (left, top, right, bottom)，自动避开任务栏。"""
    if not IS_WINDOWS:
        return None
    try:
        rect = wintypes.RECT()
        ok = ctypes.windll.user32.SystemParametersInfoW(
            SPI_GETWORKAREA, 0, ctypes.byref(rect), 0
        )
        if ok:
            return (rect.left, rect.top, rect.right, rect.bottom)
    except Exception:
        pass
    return None


def nudge_cursor(dx: int, dy: int) -> bool:
    """把鼠标光标轻轻推偏 (dx, dy) 像素（调皮整活用，不抢窗口焦点）。"""
    if not IS_WINDOWS:
        return False
    try:
        u = ctypes.windll.user32
        pt = _POINT()
        if not u.GetCursorPos(ctypes.byref(pt)):
            return False
        sw = u.GetSystemMetrics(0)
        sh = u.GetSystemMetrics(1)
        nx = max(10, min(sw - 10, pt.x + int(dx)))
        ny = max(10, min(sh - 10, pt.y + int(dy)))
        return bool(u.SetCursorPos(nx, ny))
    except Exception:
        return False


def get_toplevel_hwnd(hwnd: int) -> int:
    """获取 tkinter 窗口真正的顶层 Win32 HWND。"""
    if not IS_WINDOWS:
        return hwnd
    u = ctypes.windll.user32
    u.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
    u.GetAncestor.restype = wintypes.HWND
    top = u.GetAncestor(wintypes.HWND(hwnd), 2)
    return int(top) if top else hwnd


def move_topmost_window(hwnd: int, x: int, y: int) -> None:
    if not IS_WINDOWS or not hwnd:
        return
    u = ctypes.windll.user32
    u.SetWindowPos.argtypes = [
        wintypes.HWND, wintypes.HWND,
        ctypes.c_int, ctypes.c_int,
        ctypes.c_int, ctypes.c_int, wintypes.UINT,
    ]
    u.SetWindowPos(
        hwnd, wintypes.HWND(HWND_TOPMOST),
        int(x), int(y), 0, 0,
        SWP_NOSIZE | SWP_NOACTIVATE,
    )


def show_window(hwnd: int, visible: bool) -> None:
    if not IS_WINDOWS or not hwnd:
        return
    ctypes.windll.user32.ShowWindow(hwnd, 5 if visible else 0)


def destroy_window(hwnd: int) -> None:
    if not IS_WINDOWS or not hwnd:
        return
    ctypes.windll.user32.DestroyWindow(hwnd)


class LayeredRenderer:
    """通过 UpdateLayeredWindow 推送预乘 Alpha 的 32 位 BGRA 位图。"""

    def __init__(self, hwnd: int, w: int, h: int, click_through: bool = False) -> None:
        self.hwnd = hwnd
        self.w, self.h = w, h
        self.ok = False
        self.topmost_ok = False
        self.hdc_screen = 0
        self.hdc_mem = 0
        self.hbm = 0
        self.bits = ctypes.c_void_p()
        self.buf_size = w * h * 4

        if not IS_WINDOWS:
            return

        self.user32 = ctypes.windll.user32
        self.gdi32 = ctypes.windll.gdi32
        u, g = self.user32, self.gdi32

        u.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
        u.GetWindowLongPtrW.restype = ctypes.c_longlong
        u.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_longlong]
        u.SetWindowLongPtrW.restype = ctypes.c_longlong
        u.SetWindowPos.argtypes = [
            wintypes.HWND, wintypes.HWND,
            ctypes.c_int, ctypes.c_int,
            ctypes.c_int, ctypes.c_int, wintypes.UINT,
        ]
        u.SetWindowPos.restype = wintypes.BOOL
        u.UpdateLayeredWindow.argtypes = [
            wintypes.HWND, wintypes.HDC, ctypes.POINTER(_POINT),
            ctypes.POINTER(_SIZE), wintypes.HDC, ctypes.POINTER(_POINT),
            wintypes.COLORREF, ctypes.POINTER(_BLENDFUNCTION), wintypes.DWORD,
        ]
        u.UpdateLayeredWindow.restype = wintypes.BOOL
        u.GetDC.argtypes = [wintypes.HWND]
        u.GetDC.restype = wintypes.HDC
        g.CreateCompatibleDC.argtypes = [wintypes.HDC]
        g.CreateCompatibleDC.restype = wintypes.HDC
        g.CreateDIBSection.argtypes = [
            wintypes.HDC, ctypes.POINTER(_BITMAPINFO), wintypes.UINT,
            ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD,
        ]
        g.CreateDIBSection.restype = wintypes.HBITMAP
        g.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
        g.SelectObject.restype = wintypes.HGDIOBJ

        hw = wintypes.HWND(hwnd)
        style = u.GetWindowLongPtrW(hw, GWL_EXSTYLE) or 0
        new_style = style | WS_EX_LAYERED | WS_EX_TOOLWINDOW
        if click_through:
            new_style |= WS_EX_TRANSPARENT
        u.SetWindowLongPtrW(hw, GWL_EXSTYLE, new_style)

        self.topmost_ok = bool(
            u.SetWindowPos(
                hw, wintypes.HWND(HWND_TOPMOST), 0, 0, 0, 0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE,
            )
        )

        self.hdc_screen = u.GetDC(None)
        self.hdc_mem = g.CreateCompatibleDC(self.hdc_screen)

        bmi = _BITMAPINFO()
        bmi.bmiHeader.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
        bmi.bmiHeader.biWidth = w
        bmi.bmiHeader.biHeight = -h
        bmi.bmiHeader.biPlanes = 1
        bmi.bmiHeader.biBitCount = 32
        bmi.bmiHeader.biCompression = 0

        self.hbm = g.CreateDIBSection(
            self.hdc_mem, ctypes.byref(bmi), 0, ctypes.byref(self.bits), None, 0
        )
        if not self.hbm:
            self.dispose()
            return
        g.SelectObject(self.hdc_mem, self.hbm)
        self.ok = True

    def dispose(self) -> None:
        if not IS_WINDOWS:
            self.ok = False
            return
        g, u = self.gdi32, self.user32
        try:
            if self.hbm:
                g.DeleteObject(self.hbm)
        except Exception:
            pass
        try:
            if self.hdc_mem:
                g.DeleteDC(self.hdc_mem)
        except Exception:
            pass
        try:
            if self.hdc_screen:
                u.ReleaseDC(None, self.hdc_screen)
        except Exception:
            pass
        self.hbm = 0
        self.hdc_mem = 0
        self.hdc_screen = 0
        self.ok = False

    def update(self, bgra: bytes) -> bool:
        if not self.ok or len(bgra) != self.buf_size:
            return False
        ctypes.memmove(self.bits, bgra, self.buf_size)
        size = _SIZE(self.w, self.h)
        pt_src = _POINT(0, 0)
        blend = _BLENDFUNCTION(AC_SRC_OVER, 0, 255, AC_SRC_ALPHA)
        res = self.user32.UpdateLayeredWindow(
            self.hwnd, self.hdc_screen, None,
            ctypes.byref(size), self.hdc_mem, ctypes.byref(pt_src),
            0, ctypes.byref(blend), ULW_ALPHA,
        )
        return bool(res)


def _window_rect_ok(hwnd: int) -> Optional[Tuple[int, int, int, int, int]]:
    if not IS_WINDOWS or not hwnd:
        return None
    u = ctypes.windll.user32
    try:
        cls = ctypes.create_unicode_buffer(64)
        u.GetClassNameW(wintypes.HWND(hwnd), cls, 64)
        if cls.value in ("Progman", "WorkerW", "Shell_TrayWnd", "DV2ControlHost"):
            return None
        if not u.IsWindowVisible(wintypes.HWND(hwnd)):
            return None
        rect = wintypes.RECT()
        if not u.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(rect)):
            return None
        w = rect.right - rect.left
        h = rect.bottom - rect.top
        if w < 300 or h < 150:
            return None
        if u.IsIconic(wintypes.HWND(hwnd)):
            return None
        sw = u.GetSystemMetrics(0)
        sh = u.GetSystemMetrics(1)
        if rect.left < -100 or rect.top < -100 or rect.left > sw or rect.top > sh:
            return None
        length = u.GetWindowTextLengthW(wintypes.HWND(hwnd))
        if length > 0:
            buf = ctypes.create_unicode_buffer(length + 1)
            u.GetWindowTextW(wintypes.HWND(hwnd), buf, length + 1)
            if "小黑" in buf.value:
                return None
        return (rect.left, rect.top, w, h, int(hwnd))
    except Exception:
        return None


def get_foreground_window_rect() -> Optional[Tuple[int, int, int, int, int]]:
    if not IS_WINDOWS:
        return None
    u = ctypes.windll.user32
    try:
        u.GetForegroundWindow.restype = wintypes.HWND
        r = _window_rect_ok(u.GetForegroundWindow())
        if r:
            return r
    except Exception:
        pass

    result: list = [None]
    cb_type = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

    def _cb(h, _l):
        r = _window_rect_ok(int(h))
        if r:
            result[0] = r
            return False
        return True

    try:
        u.EnumWindows(cb_type(_cb), 0)
    except Exception:
        pass
    return result[0]


def query_perched_window(hwnd: int) -> Tuple[str, int, int]:
    if not IS_WINDOWS or not hwnd:
        return ("gone", 0, 0)
    try:
        u = ctypes.windll.user32
        if not u.IsWindow(hwnd) or not u.IsWindowVisible(hwnd):
            return ("gone", 0, 0)
        if u.IsIconic(hwnd):
            return ("minimized", 0, 0)
        rect = wintypes.RECT()
        if not u.GetWindowRect(hwnd, ctypes.byref(rect)):
            return ("gone", 0, 0)
        return ("ok", rect.left, rect.top)
    except Exception:
        return ("gone", 0, 0)


class SessionMonitor:
    """采样目标进程 CPU / IO 活跃度（支持逗号分隔多进程名前缀，大小写不敏感）。"""

    def __init__(self, exe_name: str = MONITOR_EXE_NAME, cpu_threshold: float = 3.0) -> None:
        raw_names = [
            p.strip().lower().encode("ascii", "ignore")
            for p in exe_name.replace(";", ",").split(",")
            if p.strip()
        ]
        self.exe_prefixes: tuple[bytes, ...] = tuple(raw_names) if raw_names else (b"workbuddy",)
        self.exe = self.exe_prefixes[0]
        self.cpu_threshold = cpu_threshold
        self._baseline: dict = {}
        self.last_active = False
        self._k = None

        if not IS_WINDOWS:
            return

        self._k = ctypes.windll.kernel32
        self._k.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
        self._k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        self._k.Process32First.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PROCESSENTRY32)]
        self._k.Process32First.restype = wintypes.BOOL
        self._k.Process32Next.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PROCESSENTRY32)]
        self._k.Process32Next.restype = wintypes.BOOL
        self._k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        self._k.OpenProcess.restype = wintypes.HANDLE
        self._k.GetProcessTimes.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(_FILETIME), ctypes.POINTER(_FILETIME),
            ctypes.POINTER(_FILETIME), ctypes.POINTER(_FILETIME),
        ]
        self._k.GetProcessTimes.restype = wintypes.BOOL
        self._k.GetProcessIoCounters.argtypes = [wintypes.HANDLE, ctypes.POINTER(_IO_COUNTERS)]
        self._k.GetProcessIoCounters.restype = wintypes.BOOL
        self._k.CloseHandle.argtypes = [wintypes.HANDLE]
        self._k.CloseHandle.restype = wintypes.BOOL

    def _matches_exe(self, raw_name: bytes) -> bool:
        low = raw_name.lower()
        return any(low.startswith(prefix) for prefix in self.exe_prefixes)

    def _enum_pids(self) -> list[int]:
        if not IS_WINDOWS or self._k is None:
            return []
        h = self._k.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        if not h or h == wintypes.HANDLE(-1).value:
            return []
        pe = _PROCESSENTRY32()
        pe.dwSize = ctypes.sizeof(_PROCESSENTRY32)
        pids: list[int] = []
        if self._k.Process32First(h, ctypes.byref(pe)):
            while True:
                raw = pe.szExeFile
                name = raw if isinstance(raw, bytes) else raw.value
                if self._matches_exe(name):
                    pids.append(pe.th32ProcessID)
                if not self._k.Process32Next(h, ctypes.byref(pe)):
                    break
        self._k.CloseHandle(h)
        return pids

    def _sample_pid(self, pid: int, now_ns: int):
        if not IS_WINDOWS or self._k is None:
            return None
        h = self._k.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
        if not h:
            return None
        try:
            ctime = _FILETIME()
            etime = _FILETIME()
            ktime = _FILETIME()
            utime = _FILETIME()
            if not self._k.GetProcessTimes(
                h, ctypes.byref(ctime), ctypes.byref(etime),
                ctypes.byref(ktime), ctypes.byref(utime),
            ):
                return None
            io = _IO_COUNTERS()
            io_ok = self._k.GetProcessIoCounters(h, ctypes.byref(io))
            user = (utime.dwHighDateTime << 32) | utime.dwLowDateTime
            kernel = (ktime.dwHighDateTime << 32) | ktime.dwLowDateTime
            io_total = (io._v1 + io._v3) if io_ok else 0
            return (now_ns, user + kernel, io_total)
        finally:
            self._k.CloseHandle(h)

    def sample(self) -> bool:
        if not IS_WINDOWS:
            return False
        now_ns = time.time_ns()
        pids = self._enum_pids()
        if not pids:
            self._baseline.clear()
            self.last_active = False
            return False
        cur = {}
        active = False
        for pid in pids:
            s = self._sample_pid(pid, now_ns)
            if not s:
                continue
            cur[pid] = s
            base = self._baseline.get(pid)
            if base:
                wall = (s[0] - base[0]) / 1e9
                if wall > 0.2:
                    cpu = (s[1] - base[1]) / wall / 1e7
                    io_delta = s[2] - base[2]
                    if cpu > self.cpu_threshold or io_delta > 1_000_000:
                        active = True
        self._baseline = cur
        self.last_active = active
        return active


def query_perched_window_rect(hwnd: int) -> Tuple[str, int, int, int]:
    """返回 (status, left, top, width)，支持在窗口顶边平滑跟手与踱步。"""
    if not IS_WINDOWS or not hwnd:
        return ("gone", 0, 0, 0)
    try:
        u = ctypes.windll.user32
        if not u.IsWindow(hwnd) or not u.IsWindowVisible(hwnd):
            return ("gone", 0, 0, 0)
        if u.IsIconic(hwnd):
            return ("minimized", 0, 0, 0)
        rect = wintypes.RECT()
        if not u.GetWindowRect(hwnd, ctypes.byref(rect)):
            return ("gone", 0, 0, 0)
        return ("ok", rect.left, rect.top, max(0, rect.right - rect.left))
    except Exception:
        return ("gone", 0, 0, 0)


_AUTOSTART_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
_AUTOSTART_VALUE_NAME = "XiaoheiDesktopPet"


def get_autostart_enabled() -> bool:
    """检查是否已开启 Windows 开机自启。"""
    if not IS_WINDOWS:
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _AUTOSTART_REG_PATH, 0, winreg.KEY_READ) as key:
            val, _ = winreg.QueryValueEx(key, _AUTOSTART_VALUE_NAME)
            return bool(val)
    except Exception:
        return False


def set_autostart_enabled(enabled: bool) -> bool:
    """开启或关闭 Windows 开机自启；返回当前是否开启。"""
    if not IS_WINDOWS:
        return False
    try:
        import os
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _AUTOSTART_REG_PATH, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                if getattr(sys, "frozen", False):
                    cmd = f'"{sys.executable}"'
                else:
                    pet_py = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "pet.py"))
                    py_exe = sys.executable.replace("python.exe", "pythonw.exe")
                    if not os.path.isfile(py_exe):
                        py_exe = sys.executable
                    cmd = f'"{py_exe}" "{pet_py}"'
                winreg.SetValueEx(key, _AUTOSTART_VALUE_NAME, 0, winreg.REG_SZ, cmd)
                return True
            try:
                winreg.DeleteValue(key, _AUTOSTART_VALUE_NAME)
            except FileNotFoundError:
                pass
            return False
    except Exception:
        return False


class SystemTrayIcon:
    """零依赖 Windows 系统托盘图标（ctypes Shell_NotifyIconW）：左键打开设置，右键弹出快捷菜单。"""

    WM_TRAYICON = 0x0400 + 20
    WM_LBUTTONUP = 0x0202
    WM_RBUTTONUP = 0x0205
    WM_DESTROY = 0x0002
    NIM_ADD = 0x00000000
    NIM_DELETE = 0x00000002
    NIF_MESSAGE = 0x00000001
    NIF_ICON = 0x00000002
    NIF_TIP = 0x00000004
    TPM_RIGHTBUTTON = 0x0002
    TPM_RETURNCMD = 0x0100
    MF_STRING = 0x0000
    MF_SEPARATOR = 0x0800

    def __init__(self, callbacks: dict, tooltip: str = "小黑桌面宠物", icon_path: Optional[str] = APP_ICON) -> None:
        self._callbacks = callbacks
        self._tooltip = tooltip
        self._icon_path = icon_path
        self._thread = None
        self._hwnd = 0
        self._running = False

    def start(self) -> bool:
        if not IS_WINDOWS or self._running:
            return False
        import threading
        self._running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        return True

    def _run_loop(self) -> None:
        try:
            u = ctypes.windll.user32
            k = ctypes.windll.kernel32
            s = ctypes.windll.shell32

            # 64-bit Windows 安全声明，防止句柄/指针被截断为 32 位 c_int
            k.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
            k.GetModuleHandleW.restype = wintypes.HMODULE
            u.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
            u.DefWindowProcW.restype = ctypes.c_ssize_t
            u.CreateWindowExW.argtypes = [
                wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
                ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, ctypes.c_void_p,
            ]
            u.CreateWindowExW.restype = wintypes.HWND
            u.DestroyWindow.argtypes = [wintypes.HWND]
            u.DestroyWindow.restype = wintypes.BOOL
            u.LoadIconW.argtypes = [wintypes.HINSTANCE, ctypes.c_void_p]
            u.LoadIconW.restype = wintypes.HICON
            u.DestroyIcon.argtypes = [wintypes.HICON]
            u.DestroyIcon.restype = wintypes.BOOL
            u.CreatePopupMenu.argtypes = []
            u.CreatePopupMenu.restype = wintypes.HMENU
            u.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR]
            u.AppendMenuW.restype = wintypes.BOOL
            u.TrackPopupMenu.argtypes = [
                wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int,
                ctypes.c_int, wintypes.HWND, ctypes.c_void_p,
            ]
            u.TrackPopupMenu.restype = wintypes.BOOL
            u.DestroyMenu.argtypes = [wintypes.HMENU]
            u.DestroyMenu.restype = wintypes.BOOL
            u.SetForegroundWindow.argtypes = [wintypes.HWND]
            u.SetForegroundWindow.restype = wintypes.BOOL
            u.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
            u.PostMessageW.restype = wintypes.BOOL

            class _NOTIFYICONDATAW(ctypes.Structure):
                _fields_ = [
                    ("cbSize", wintypes.DWORD),
                    ("hWnd", wintypes.HWND),
                    ("uID", wintypes.UINT),
                    ("uFlags", wintypes.UINT),
                    ("uCallbackMessage", wintypes.UINT),
                    ("hIcon", wintypes.HICON),
                    ("szTip", wintypes.WCHAR * 128),
                    ("dwState", wintypes.DWORD),
                    ("dwStateMask", wintypes.DWORD),
                    ("szInfo", wintypes.WCHAR * 256),
                    ("uTimeoutOrVersion", wintypes.UINT),
                    ("szInfoTitle", wintypes.WCHAR * 64),
                    ("dwInfoFlags", wintypes.DWORD),
                ]

            WNDPROC = ctypes.WINFUNCTYPE(
                ctypes.c_longlong, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
            )

            class _WNDCLASSW(ctypes.Structure):
                _fields_ = [
                    ("style", wintypes.UINT),
                    ("lpfnWndProc", WNDPROC),
                    ("cbClsExtra", ctypes.c_int),
                    ("cbWndExtra", ctypes.c_int),
                    ("hInstance", wintypes.HINSTANCE),
                    ("hIcon", wintypes.HICON),
                    ("hCursor", wintypes.HICON),
                    ("hbrBackground", wintypes.HBRUSH),
                    ("lpszMenuName", wintypes.LPCWSTR),
                    ("lpszClassName", wintypes.LPCWSTR),
                ]

            def _dispatch(key: str) -> None:
                cb = self._callbacks.get(key)
                if cb is not None:
                    try:
                        cb()
                    except Exception:
                        pass

            def _show_menu(hwnd: int) -> None:
                hmenu = u.CreatePopupMenu()
                if not hmenu:
                    return
                items = [
                    (101, "⚙ 打开设置面板"),
                    (106, "隐藏 / 显示小黑 (Ctrl+Alt+H)"),
                    (102, "切换勿扰模式 (Ctrl+Alt+D)"),
                    (103, "切换音效"),
                    (104, "重置小黑位置"),
                    (0, None),
                    (105, "退出小黑"),
                ]
                for cmd_id, label in items:
                    if label is None:
                        u.AppendMenuW(hmenu, self.MF_SEPARATOR, 0, None)
                    else:
                        u.AppendMenuW(hmenu, self.MF_STRING, cmd_id, label)
                pt = _POINT()
                u.GetCursorPos(ctypes.byref(pt))
                u.SetForegroundWindow(hwnd)
                cmd = u.TrackPopupMenu(
                    hmenu, self.TPM_RIGHTBUTTON | self.TPM_RETURNCMD, pt.x, pt.y, 0, hwnd, None
                )
                u.DestroyMenu(hmenu)
                mapping = {
                    101: "open_settings",
                    106: "toggle_hide",
                    102: "toggle_dnd",
                    103: "toggle_sound",
                    104: "reset_position",
                    105: "quit",
                }
                if cmd in mapping:
                    _dispatch(mapping[cmd])

            def _wnd_proc(hwnd, msg, wparam, lparam):
                if msg == self.WM_TRAYICON:
                    ev = lparam & 0xFFFF
                    if ev == self.WM_LBUTTONUP:
                        _dispatch("open_settings")
                    elif ev == self.WM_RBUTTONUP:
                        _show_menu(hwnd)
                    return 0
                if msg == self.WM_DESTROY:
                    u.PostQuitMessage(0)
                    return 0
                return u.DefWindowProcW(hwnd, msg, wparam, lparam)

            self._proc_ref = WNDPROC(_wnd_proc)
            hinst = k.GetModuleHandleW(None)
            cls_name = f"XiaoheiTray_{id(self)}"
            wc = _WNDCLASSW()
            wc.lpfnWndProc = self._proc_ref
            wc.hInstance = hinst
            wc.lpszClassName = cls_name
            u.RegisterClassW(ctypes.byref(wc))

            hwnd = u.CreateWindowExW(0, cls_name, cls_name, 0, 0, 0, 0, 0, 0, 0, hinst, 0)
            if not hwnd:
                self._running = False
                return
            self._hwnd = int(hwnd)

            import os as _os
            hicon = 0
            custom_icon = False
            if self._icon_path and _os.path.isfile(self._icon_path):
                try:
                    u.LoadImageW.argtypes = [
                        wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT,
                        ctypes.c_int, ctypes.c_int, wintypes.UINT,
                    ]
                    u.LoadImageW.restype = wintypes.HANDLE
                    # IMAGE_ICON=1, LR_LOADFROMFILE=0x0010 | LR_DEFAULTSIZE=0x0040
                    hicon = u.LoadImageW(0, self._icon_path, 1, 0, 0, 0x0010 | 0x0040)
                    custom_icon = bool(hicon)
                except Exception:
                    hicon = 0
            if not hicon:
                hicon = u.LoadIconW(0, ctypes.c_void_p(32512))  # IDI_APPLICATION
            nid = _NOTIFYICONDATAW()
            nid.cbSize = ctypes.sizeof(_NOTIFYICONDATAW)
            nid.hWnd = hwnd
            nid.uID = 1
            nid.uFlags = self.NIF_MESSAGE | self.NIF_ICON | self.NIF_TIP
            nid.uCallbackMessage = self.WM_TRAYICON
            nid.hIcon = hicon
            nid.szTip = self._tooltip[:127]
            s.Shell_NotifyIconW(self.NIM_ADD, ctypes.byref(nid))

            msg = wintypes.MSG()
            while self._running and u.GetMessageW(ctypes.byref(msg), 0, 0, 0) > 0:
                u.TranslateMessage(ctypes.byref(msg))
                u.DispatchMessageW(ctypes.byref(msg))

            s.Shell_NotifyIconW(self.NIM_DELETE, ctypes.byref(nid))
            if custom_icon and hicon:
                try:
                    u.DestroyIcon(hicon)
                except Exception:
                    pass
            u.DestroyWindow(hwnd)
        except Exception:
            pass
        finally:
            self._hwnd = 0
            self._running = False

    def dispose(self) -> None:
        self._running = False
        if IS_WINDOWS and self._hwnd:
            try:
                ctypes.windll.user32.PostMessageW(self._hwnd, self.WM_DESTROY, 0, 0)
            except Exception:
                pass


def is_foreground_fullscreen() -> bool:
    """检测当前前台窗口是否为全屏应用（看视频/打游戏/演示），自动避让不打扰。"""
    if not IS_WINDOWS:
        return False
    try:
        u = ctypes.windll.user32
        u.GetForegroundWindow.argtypes = []
        u.GetForegroundWindow.restype = wintypes.HWND
        u.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        u.GetClassNameW.restype = ctypes.c_int
        u.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        u.GetWindowRect.restype = wintypes.BOOL
        hwnd = u.GetForegroundWindow()
        if not hwnd:
            return False
        buf = ctypes.create_unicode_buffer(128)
        u.GetClassNameW(hwnd, buf, 128)
        cls = buf.value
        if cls in ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
            return False
        length = u.GetWindowTextLengthW(hwnd)
        if length > 0:
            tbuf = ctypes.create_unicode_buffer(length + 1)
            u.GetWindowTextW(hwnd, tbuf, length + 1)
            if "小黑" in tbuf.value:
                return False
        rect = wintypes.RECT()
        if not u.GetWindowRect(hwnd, ctypes.byref(rect)):
            return False
        sw = u.GetSystemMetrics(0)
        sh = u.GetSystemMetrics(1)
        if sw <= 0 or sh <= 0:
            return False
        return (
            rect.left <= 2
            and rect.top <= 2
            and rect.right >= sw - 2
            and rect.bottom >= sh - 2
        )
    except Exception:
        return False


def focus_window_by_title(title_substr: str) -> bool:
    """按标题关键字（不区分大小写）将匹配的可见窗口置前。"""
    if not IS_WINDOWS or not title_substr:
        return False
    needle = title_substr.strip().lower()
    if not needle:
        return False
    try:
        u = ctypes.windll.user32
        u.IsWindowVisible.argtypes = [wintypes.HWND]
        u.IsWindowVisible.restype = wintypes.BOOL
        u.GetWindowTextLengthW.argtypes = [wintypes.HWND]
        u.GetWindowTextLengthW.restype = ctypes.c_int
        u.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        u.GetWindowTextW.restype = ctypes.c_int
        u.IsIconic.argtypes = [wintypes.HWND]
        u.IsIconic.restype = wintypes.BOOL
        u.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
        u.ShowWindow.restype = wintypes.BOOL
        u.SetForegroundWindow.argtypes = [wintypes.HWND]
        u.SetForegroundWindow.restype = wintypes.BOOL
        found: list[int] = []
        cb_type = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

        def _cb(hwnd, _lparam):
            if not u.IsWindowVisible(hwnd):
                return True
            length = u.GetWindowTextLengthW(hwnd)
            if length <= 0:
                return True
            buf = ctypes.create_unicode_buffer(length + 1)
            u.GetWindowTextW(hwnd, buf, length + 1)
            title = buf.value
            if "小黑" in title:
                return True
            if needle in title.lower():
                found.append(int(hwnd))
                return False
            return True

        u.EnumWindows(cb_type(_cb), 0)
        if not found:
            return False
        target_hwnd = wintypes.HWND(found[0])
        if u.IsIconic(target_hwnd):
            u.ShowWindow(target_hwnd, 9)  # SW_RESTORE
        u.SetForegroundWindow(target_hwnd)
        return True
    except Exception:
        return False


class GlobalHotkeyManager:
    """零依赖 Windows 全局快捷键管理器（RegisterHotKey + 独立消息线程）。

    默认快捷键：
    - Ctrl+Alt+H : toggle_hide（老板键：隐藏/显示小黑）
    - Ctrl+Alt+D : toggle_dnd（切换勿扰模式）
    - Ctrl+Alt+P : toggle_pomodoro（启停/暂停番茄钟）
    """

    MOD_ALT = 0x0001
    MOD_CONTROL = 0x0002
    MOD_NOREPEAT = 0x4000
    WM_HOTKEY = 0x0312
    WM_QUIT = 0x0012

    DEFAULT_BINDINGS = (
        (1, MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, 0x48, "toggle_hide"),
        (2, MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, 0x44, "toggle_dnd"),
        (3, MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, 0x50, "toggle_pomodoro"),
    )

    def __init__(self, callbacks: dict) -> None:
        self._callbacks = callbacks
        self._thread = None
        self._thread_id = 0
        self._running = False

    def start(self) -> bool:
        if not IS_WINDOWS or self._running:
            return False
        import threading
        self._running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        return True

    def _run_loop(self) -> None:
        registered: list[int] = []
        try:
            u = ctypes.windll.user32
            k = ctypes.windll.kernel32
            self._thread_id = int(k.GetCurrentThreadId())
            u.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
            u.RegisterHotKey.restype = wintypes.BOOL
            u.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
            u.UnregisterHotKey.restype = wintypes.BOOL

            id_to_action: dict[int, str] = {}
            for hk_id, mods, vk, action in self.DEFAULT_BINDINGS:
                if u.RegisterHotKey(None, hk_id, mods, vk):
                    registered.append(hk_id)
                    id_to_action[hk_id] = action

            msg = wintypes.MSG()
            while self._running and u.GetMessageW(ctypes.byref(msg), 0, 0, 0) > 0:
                if msg.message == self.WM_HOTKEY:
                    action = id_to_action.get(int(msg.wParam))
                    cb = self._callbacks.get(action) if action else None
                    if cb is not None:
                        try:
                            cb()
                        except Exception:
                            pass
        except Exception:
            pass
        finally:
            try:
                u = ctypes.windll.user32
                for hk_id in registered:
                    u.UnregisterHotKey(None, hk_id)
            except Exception:
                pass
            self._thread_id = 0
            self._running = False

    def dispose(self) -> None:
        self._running = False
        if IS_WINDOWS and self._thread_id:
            try:
                u = ctypes.windll.user32
                u.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
                u.PostThreadMessageW.restype = wintypes.BOOL
                u.PostThreadMessageW(self._thread_id, self.WM_QUIT, 0, 0)
            except Exception:
                pass
