"""Checks the Windows part with made-up windows and a pretend Windows, so it runs on Linux too. Run: python3 tests/test_winsys.py"""
import ctypes, importlib, sys
from pathlib import Path
from unittest.mock import MagicMock, patch
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np
import winsys
from winsys import *
from reader import Screen
def win(hwnd, title="x", cls="y", shown=True, style=0, rect=(0, 0, 500, 500)): return Window(hwnd, title, cls, shown, style, rect)
GAME = win(7, "Roblox", "WINDOWSCLIENT", rect=(-1920, 0, 1920, 1080))
def test_game_only():       # browser tab, Explorer folder, Studio and the launcher are not the game
    others = [win(1, "Roblox", "Chrome_WidgetWin_1"), win(2, "Roblox", "CabinetWClass"), win(3, "Roblox - Google Chrome"), win(4, "Roblox Studio", "WINDOWSCLIENT")]
    assert pick(others) == (None, []) and pick([]) == (None, []) and pick(others + [GAME])[0] is GAME
def test_above():           # only what is in front of the game and really hides it
    a, b = win(1, rect=(1, 2, 3, 4)), win(9)
    ghosts = [win(2, shown=False), win(3, style=CLICK_THROUGH), win(4, style=TOOL), win(5, rect=(5, 5, 0, 0))]
    assert pick([a, *ghosts, GAME, b]) == (GAME, [(1, 2, 3, 4)])
def test_covers():
    me, spot = win(8, style=TOOL), (100, 100, 50, 50)
    assert covers([win(1), me], 8, spot) and not covers([me, win(1)], 8, spot) and not covers([win(1)], 8, spot)
    assert not covers([win(1, rect=(150, 100, 9, 9)), me], 8, spot) and not covers([win(1, style=CLICK_THROUGH), me], 8, spot)
    assert covers([win(1, rect=(-300, -300, 200, 200)), me], 8, (-200, -200, 50, 50))
def test_same_interface():
    assert {n for n in vars(Screen) if n[0] != "_"} <= set(dir(WinScreen)) and WinScreen.strip((-1920, 0, 1920, 1080)) == (-1920, 878, 400, 30)
def test_bitmap_header(): assert ctypes.sizeof(BITMAPINFOHEADER) == 40
def pretend():
    """winsys as Windows would load it, with every Windows call replaced by a recorder."""
    dlls = {n: MagicMock(name=n) for n in ("user32", "gdi32", "dwmapi", "kernel32")}
    with patch.object(sys, "platform", "win32"), patch.object(ctypes, "WinDLL", lambda n, **_: dlls[n], create=True), \
            patch.object(ctypes, "WINFUNCTYPE", ctypes.CFUNCTYPE, create=True):
        return importlib.reload(winsys), *dlls.values()
def test_grab_and_free():
    w, user, gdi, _, _ = pretend(); keep = ctypes.create_string_buffer(bytes([3, 2, 1, 0] * 6)); user.GetDC.return_value = 11; gdi.CreateCompatibleDC.return_value = 12
    def section(dc, head, usage, bits, *_): bits._obj.value = ctypes.addressof(keep); return 13
    gdi.CreateDIBSection.side_effect = section; gdi.SelectObject.return_value = 14; shot = w.WinScreen().grab((-5, 4, 3, 2))
    assert shot.shape == (2, 3, 3) and shot.dtype == np.uint8 and (shot == (1, 2, 3)).all() and gdi.BitBlt.call_args.args[6:8] == (-5, 4)
    for broken, objects, dcs in (("BitBlt", 1, 1), ("SelectObject", 1, 1), ("CreateDIBSection", 0, 1), ("CreateCompatibleDC", 0, 0)):
        gdi.DeleteObject.reset_mock(); gdi.DeleteDC.reset_mock(); user.ReleaseDC.reset_mock(); f = getattr(gdi, broken); was = f.side_effect, f.return_value; f.side_effect, f.return_value = None, 0
        with patch.object(ctypes, "WinError", lambda c: OSError(c), create=True), patch.object(ctypes, "get_last_error", lambda: 5, create=True):
            try: w.WinScreen().grab((0, 0, 3, 2)); assert False, broken
            except OSError: pass
        f.side_effect, f.return_value = was
        assert (gdi.DeleteObject.call_count, gdi.DeleteDC.call_count, user.ReleaseDC.call_count) == (objects, dcs, 1), broken
def test_find():            # a minimised game is found but not on screen
    w, user, _, dwm, _ = pretend(); user.EnumWindows.side_effect = lambda each, _: each(7, 0)
    def text(s): return lambda hwnd, buf, n: setattr(buf, "value", s) or len(s)
    user.GetWindowTextW.side_effect, user.GetClassNameW.side_effect = text("Roblox"), text("WINDOWSCLIENT"); user.GetWindowLongW.return_value = 0; dwm.DwmGetWindowAttribute.return_value = 1
    def client(hwnd, r): r._obj.right, r._obj.bottom = 1280, 720; return 1
    def corner(hwnd, p): p._obj.x, p._obj.y = -1270, 31; return 1
    user.GetClientRect.side_effect, user.ClientToScreen.side_effect = client, corner; user.IsIconic.return_value = 0
    assert w.WinScreen().find() == ((-1270, 31, 1280, 720), True, [])
    user.IsIconic.return_value = 1; assert w.WinScreen().find()[1] is False
    user.IsWindowVisible.return_value = 0; assert w.WinScreen().find() == (None, False, [])
def test_inside():
    w, user, *_ = pretend(); user.GetSystemMetrics.side_effect = {76: -1920, 77: -200, 78: 3840, 79: 1280}.get; s = w.WinScreen()
    assert s.inside((-1920, -200, 400, 30)) and s.inside((1520, 1050, 400, 30)) and not s.inside((-1921, 0, 9, 9)) and not s.inside((1521, 0, 400, 30))
def test_keys():
    w, user, *_ = pretend(); got = []; sent = [(0x312, 2), (0x312, 99), (0x100, 1), (0x312, 1)]
    user.RegisterHotKey.side_effect = lambda h, i, mods, key: mods == 0x4000 and key != 0x77; done = w.threading.Event()
    def message(m, *_):
        if not sent: done.set(); return 0
        m._obj.message, m._obj.wParam = sent.pop(0); return 1
    user.GetMessageW.side_effect = message
    assert w.listen({"hide": "F7", "lock": "F8"}, got.append) == ["F8"] and done.wait(2) and got == ["lock", "hide"]
def test_one_copy():
    w, _, _, _, kernel = pretend(); kernel.CreateMutexW.return_value = 5
    with patch.object(ctypes, "get_last_error", lambda: 0, create=True): assert w.single_instance() == 5 and not kernel.CloseHandle.called
    with patch.object(ctypes, "get_last_error", lambda: 183, create=True): assert w.single_instance() is None and kernel.CloseHandle.called
bad = 0
for n, f in list(globals().items()):
    if n.startswith("test_"):
        try: f(); print("ok  ", n[5:])
        except Exception as e: bad += 1; print("FAIL", n[5:], repr(e))
sys.exit(bool(bad))
