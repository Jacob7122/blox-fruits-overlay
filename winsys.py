"""Windows only: finds the Roblox window, copies a strip of the screen, global keys, one copy at a time.
It looks at window positions and desktop pixels. It never opens, reads or sends anything to the game."""
import ctypes
import sys
import threading
from collections import namedtuple
from ctypes import POINTER, byref, sizeof, wintypes as W

import numpy as np

from reader import Screen, overlaps

TITLE, CLASS = "Roblox", "WINDOWSCLIENT"
KEYS = {"F7": 0x76, "F8": 0x77, "F9": 0x78, "F10": 0x79, "Home": 0x24, "End": 0x23, "Insert": 0x2D, "Pause": 0x13}
CLICK_THROUGH, TOOL = 0x20, 0x80                # extended window styles
# shown: neither minimised nor cloaked (on another virtual desktop, or a suspended app)
Window = namedtuple("Window", "hwnd title cls shown style rect")


def solid(w):
    """Can this window really hide what is under it? Click-through and tool windows are mostly invisible layers."""
    return w.shown and not w.style & (CLICK_THROUGH | TOOL) and w.rect[2] > 0 and w.rect[3] > 0


def pick(windows):
    """The game and the rectangles of solid windows above it, from a list that starts with the topmost window."""
    above = []
    for w in windows:
        if w.title == TITLE and w.cls == CLASS:
            return w, above
        if solid(w):
            above.append(w.rect)
    return None, []


def covers(windows, plate, spot):
    """Is a solid window above ours, at the same place?"""
    over = False
    for w in windows:
        if w.hwnd == plate:
            return over
        over = over or solid(w) and overlaps(w.rect, spot)
    return False


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("size", ctypes.c_uint32), ("width", ctypes.c_int32), ("height", ctypes.c_int32),
                ("planes", ctypes.c_uint16), ("bits", ctypes.c_uint16), ("compression", ctypes.c_uint32),
                ("image", ctypes.c_uint32), ("xppm", ctypes.c_int32), ("yppm", ctypes.c_int32),
                ("used", ctypes.c_uint32), ("important", ctypes.c_uint32)]


if sys.platform == "win32":
    user, gdi, dwm, kernel = (ctypes.WinDLL(n, use_last_error=True) for n in ("user32", "gdi32", "dwmapi", "kernel32"))
    EACH = ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    for dll, name, result, *args in (
            (user, "EnumWindows", W.BOOL, EACH, W.LPARAM),
            (user, "IsWindowVisible", W.BOOL, W.HWND),
            (user, "IsIconic", W.BOOL, W.HWND),
            (user, "GetWindowTextW", ctypes.c_int, W.HWND, W.LPWSTR, ctypes.c_int),
            (user, "GetClassNameW", ctypes.c_int, W.HWND, W.LPWSTR, ctypes.c_int),
            (user, "GetWindowLongW", W.LONG, W.HWND, ctypes.c_int),
            (user, "GetWindowRect", W.BOOL, W.HWND, POINTER(W.RECT)),
            (user, "GetClientRect", W.BOOL, W.HWND, POINTER(W.RECT)),
            (user, "ClientToScreen", W.BOOL, W.HWND, POINTER(W.POINT)),
            (user, "GetSystemMetrics", ctypes.c_int, ctypes.c_int),
            (user, "SetThreadDpiAwarenessContext", W.HANDLE, W.HANDLE),
            (user, "GetDC", W.HDC, W.HWND),
            (user, "ReleaseDC", ctypes.c_int, W.HWND, W.HDC),
            (user, "RegisterHotKey", W.BOOL, W.HWND, ctypes.c_int, W.UINT, W.UINT),
            (user, "GetMessageW", ctypes.c_int, POINTER(W.MSG), W.HWND, W.UINT, W.UINT),
            (gdi, "CreateCompatibleDC", W.HDC, W.HDC),
            (gdi, "CreateDIBSection", W.HBITMAP, W.HDC, POINTER(BITMAPINFOHEADER), W.UINT, POINTER(ctypes.c_void_p),
             W.HANDLE, W.DWORD),
            (gdi, "SelectObject", W.HGDIOBJ, W.HDC, W.HGDIOBJ),
            (gdi, "BitBlt", W.BOOL, W.HDC, *[ctypes.c_int] * 4, W.HDC, ctypes.c_int, ctypes.c_int, W.DWORD),
            (gdi, "GdiFlush", W.BOOL),
            (gdi, "DeleteObject", W.BOOL, W.HGDIOBJ),
            (gdi, "DeleteDC", W.BOOL, W.HDC),
            (dwm, "DwmGetWindowAttribute", ctypes.c_long, W.HWND, W.DWORD, ctypes.c_void_p, W.DWORD),
            (kernel, "CreateMutexW", W.HANDLE, ctypes.c_void_p, W.BOOL, W.LPCWSTR),
            (kernel, "CloseHandle", W.BOOL, W.HANDLE)):
        f = getattr(dll, name)
        f.restype, f.argtypes = result, args


def need(result):
    if not result:
        raise ctypes.WinError(ctypes.get_last_error())
    return result


def window_rect(hwnd):
    """(x, y, width, height) in real pixels; all zero if the window is gone."""
    r = W.RECT()
    # 9 = the edges you see; GetWindowRect adds an invisible border a few pixels wide
    if dwm.DwmGetWindowAttribute(hwnd, 9, byref(r), sizeof(r)) != 0 and not user.GetWindowRect(hwnd, byref(r)):
        return 0, 0, 0, 0
    return r.left, r.top, r.right - r.left, r.bottom - r.top


def client_rect(hwnd):
    """The same without title bar and borders: the part the game draws in."""
    r, p = W.RECT(), W.POINT()
    if not user.GetClientRect(hwnd, byref(r)) or not user.ClientToScreen(hwnd, byref(p)):
        return 0, 0, 0, 0
    return p.x, p.y, r.right, r.bottom


def look():
    """Every visible window, topmost first."""
    found, out, text = [], [], ctypes.create_unicode_buffer(256)
    each = EACH(lambda hwnd, _: found.append(hwnd) or True)
    need(user.EnumWindows(each, 0))
    for hwnd in found:
        if not user.IsWindowVisible(hwnd):
            continue
        title = text.value if user.GetWindowTextW(hwnd, text, 256) else ""
        cls = text.value if user.GetClassNameW(hwnd, text, 256) else ""
        cloaked = W.DWORD()
        dwm.DwmGetWindowAttribute(hwnd, 14, byref(cloaked), sizeof(cloaked))
        out.append(Window(hwnd, title, cls, not user.IsIconic(hwnd) and not cloaked.value,
                          user.GetWindowLongW(hwnd, -20), window_rect(hwnd)))
    return out


class WinScreen:
    """The same as reader.Screen, for the normal Roblox program on Windows."""
    strip = staticmethod(Screen.strip)
    rect = staticmethod(window_rect)

    def __init__(self):
        user.SetThreadDpiAwarenessContext(-4)       # real pixels on this thread, whatever the scaling

    def close(self):
        pass                                        # nothing stays open between two looks

    def inside(self, box):
        x, y, w, h = (user.GetSystemMetrics(i) for i in (76, 77, 78, 79))       # all monitors; x and y can be negative
        return box[0] >= x and box[1] >= y and box[0] + box[2] <= x + w and box[1] + box[3] <= y + h

    def covered(self, plate, spot):
        return covers(look(), plate, spot)

    def find(self):
        """Returns (game rectangle or None, is it on screen, rectangles of windows above it)."""
        game, above = pick(look())
        if not game:
            return None, False, []
        rect = client_rect(game.hwnd)
        return rect, game.shown and rect[3] > 0, above

    def grab(self, box):
        x, y, w, h = box
        head = BITMAPINFOHEADER(size=sizeof(BITMAPINFOHEADER), width=w, height=-h, planes=1, bits=32)   # -h: top row first
        bits, memory, bitmap, old = ctypes.c_void_p(), None, None, None
        desktop = need(user.GetDC(None))
        try:
            memory = need(gdi.CreateCompatibleDC(desktop))
            bitmap = need(gdi.CreateDIBSection(desktop, byref(head), 0, byref(bits), None, 0))
            old = need(gdi.SelectObject(memory, bitmap))
            need(gdi.BitBlt(memory, 0, 0, w, h, desktop, x, y, 0x00CC0020))     # plain copy
            gdi.GdiFlush()
            return np.frombuffer(ctypes.string_at(bits, w * h * 4), np.uint8).reshape(h, w, 4)[:, :, 2::-1]
        finally:
            if old:
                gdi.SelectObject(memory, old)
            if bitmap:
                gdi.DeleteObject(bitmap)
            if memory:
                gdi.DeleteDC(memory)
            user.ReleaseDC(None, desktop)


def listen(keys, callback):
    """Global keys: callback(name) runs on its own thread. Returns the keys another program already has."""
    failed, ready = [], threading.Event()

    def run():
        names = dict(enumerate(keys, 1))
        try:
            for i, name in names.items():
                if not user.RegisterHotKey(None, i, 0x4000, KEYS[keys[name]]):      # 0x4000: a held key counts once
                    failed.append(keys[name])
        finally:
            ready.set()
        msg = W.MSG()
        while user.GetMessageW(byref(msg), None, 0, 0) > 0:
            if msg.message == 0x0312 and msg.wParam in names:
                callback(names[msg.wParam])

    threading.Thread(target=run, daemon=True).start()
    ready.wait()
    return failed


def single_instance():
    """A handle that Windows frees when the program ends, or None if the overlay already runs."""
    handle = kernel.CreateMutexW(None, False, "Local\\BloxFruitsOverlay")
    if handle and ctypes.get_last_error() == 183:       # it existed already
        kernel.CloseHandle(handle)
        return None
    return handle
