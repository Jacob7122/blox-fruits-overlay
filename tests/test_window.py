"""Checks the panel and logbook without showing them. Run: python3 tests/test_window.py"""
import json, os, sys, tempfile, time
from pathlib import Path
os.environ.update(QT_QPA_PLATFORM="offscreen", BLOX_OVERLAY_DATA=tempfile.mkdtemp())
P = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(P))
import numpy as np
from PIL import Image
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
import core, overlay
from reader import Reader
class Keys(overlay.QObject):
    pressed = overlay.Signal(str); failed = []
    def __init__(s, k): super().__init__()
class Watch(overlay.QObject):
    seen = overlay.Signal(object); avoid = None; buried = False
    def __init__(s, d): super().__init__()
overlay.Hotkeys, overlay.Watcher = Keys, Watch
qt = QApplication([]); a = overlay.App(qt)
def disk(): return json.loads((core.STORE / "settings.json").read_text())
p, was = a.plate, a.plate.pos()
QTest.mousePress(p, Qt.LeftButton, pos=QPoint(200, 60)); QTest.mouseMove(p, QPoint(260, 30)); QTest.mouseRelease(p, Qt.LeftButton, pos=QPoint(200, 60))
assert p.pos() - was == QPoint(60, -30) and (disk()["x"], disk()["y"]) == (p.x(), p.y()); print("ok   dragging moves it and is remembered")
a.keys.pressed.emit("lock"); assert disk()["locked"]; a.keys.pressed.emit("lock"); a.keys.pressed.emit("hide"); assert not p.isVisible(); a.keys.pressed.emit("hide"); assert p.isVisible(); print("ok   both keys")
r, L, t = Reader(a.data), json.loads((P / "tests/labels.json").read_text())["shots"], time.time() - 300     # the real pictures, in the order they were taken
for n in sorted((n for n in L if n.startswith("play")), reverse=True) + sorted(n for n in L if n.startswith("still")):
    t += 3; a.saw((t, "ok", r.read(np.asarray(Image.open(P / "tests/shots" / n).convert("RGB"))), None))
assert a.level() == 368 and a.tracker.total["exp"] == 391149 - 213977 and a.tracker.total["kills"] == 7, a.tracker.total; print("ok   real pictures through the whole program: 177,172 EXP gained")
a.open_book(); b = a.book; b.tabs.setCurrentIndex(4); b.sec_t.item(6, 0).setCheckState(Qt.Checked); assert disk()["found"] == ["Lookout Duty"] and b.sec_say.text().startswith("1 of 40"); print("ok   ticking a secret is remembered")
for i in range(b.tabs.count()): b.tabs.setCurrentIndex(i); b.refresh()
b.target.setValue(500); assert disk()["target"] == 500; a.store(); assert core.load("sessions.json", [])[0]["exp"] == 177172; print("ok   target and session saved")
a.new_session(); a.tracker.feed(time.time() - 600, 368, 0); a.typed = True; a.manual(369, 100000); assert abs(a.tracker.rate() - (a.data.need(368) + 100000) * 6) < 20000 * 6; print("ok   typing EXP in twice gives a speed")
from reader import Reading
R = lambda lv, e: Reading(lv, e, a.data.need(lv), True, 50, True); m = overlay.middle
assert m(R(368, 5), R(368, 5), R(368, 9)).exp == 5 and m(R(368, 5), R(368, 900), R(368, 9)) is None and m(R(368, 500), R(368, 9), R(368, 501)) is None and m(R(368, 5), R(369, 1), R(369, 2)).level == 369 and m(None, R(1, 1), R(1, 1)) is None; print("ok   one misread number never gets through")
bad = overlay.checked(dict(opacity=None, points=[1], x="a", key_hide="F8", key_lock="F8", scale=900, build="?", target=600), a.data.builds)
assert (bad["opacity"], bad["points"], bad["x"], bad["key_hide"], bad["scale"], bad["build"], bad["target"]) == (88, {}, None, "F7", 180, "Fruit", 600) and overlay.checked([], a.data.builds) == overlay.DEFAULTS; print("ok   damaged settings are repaired")
(core.STORE / "sessions.json").write_text("{oops"); assert core.load("sessions.json", []) == [] and (core.STORE / "sessions.json.bad").exists(); print("ok   a damaged history is kept aside")
a.change(scale=180); g = qt.primaryScreen().geometry(); assert g.contains(a.plate.frameGeometry()) or a.plate.width() > g.width(), (g, a.plate.frameGeometry()); print("ok   the biggest size stays on screen")
b.tabs.setCurrentIndex(8); b.key_boxes["key_hide"].setCurrentText("F8"); assert (a.cfg["key_hide"], a.cfg["key_lock"]) == ("F8", "F7") and b.key_boxes["key_lock"].currentText() == "F7"; print("ok   choosing the same key twice swaps them")
a.new_session(); a.manual(36, 5); a.manual(368, 5); assert a.level() == 368; print("ok   a typing mistake can be corrected")
a.new_session(); noon = time.time() - 86400; a.saw((noon, "ok", R(368, 5), None)); a.saw((time.time(), "ok", R(368, 9), None)); assert a.tracker.first == (368, 9); print("ok   a new day starts a new line")
b.tabs.setCurrentIndex(1); said = []; a.tray.showMessage = lambda *x: said.append(x[0]); clockless = [e["name"] for e in a.data.events if e["clock"] != "server"]
a.change(unwatched=clockless); a.new_server(); up = [x[0] for x in a.view()["timers"]]; assert up[0] == "Sword dealer" and len(up) == 3 and len(disk()["marks"]) == 4; print("ok   a brand new server starts three timers")
b.time_t.setCurrentCell(b.dealer, 1); b.began.click(); assert a.view()["timers"][0][::2] == ("Sword dealer", "now") and not said; print("ok   the button starts the dealer timer, without an alert")
a.change(marks={"Full moon": [time.time() + 400] * 2}); a.states.clear(); a.announce(); a.change(marks={"Full moon": [time.time() + 200] * 2}); a.announce(); a.announce(); assert said == ["Full moon"], said; print("ok   one alert when an event is close")
b.time_t.item(next(i for i, e in enumerate(a.data.events) if e["name"] == "Full moon"), 0).setCheckState(Qt.Unchecked); assert "Full moon" not in [x[0] for x in a.view()["timers"]] and "Full moon" in disk()["unwatched"]; print("ok   unticked events leave the panel")
b.hint.setCurrentIndex(1); a.manager_said(1); lo, hi = a.cfg["marks"]["Sword dealer"]; assert 890 < lo - time.time() <= 900 and 4490 < hi - time.time() <= 4500; print("ok   the Manager's answer sets the dealer timer")
b.tabs.setCurrentIndex(2); got, skill = b.kat["Shizu"]; got.setChecked(True); skill.setValue(300); assert disk()["katana"] == {"Shizu": 300} and "Oroshi and Saishi" in b.kat_say.text() and "6,000,000" in b.kat_pay.text(); print("ok   sword progress is remembered")
import themes
for n in themes.THEMES:
    a.change(theme=n); a.beat(); a.plate.grab()
    for i in range(b.tabs.count()): b.tabs.setCurrentIndex(i); b.refresh(); b.grab()
assert disk()["theme"] == n; print("ok   every theme draws the panel and all pages")
bad = overlay.checked(dict(theme="?", marks={"Full moon": ["x", 1]}, katana={"Shizu": "a"}, unwatched=3), a.data.builds); assert (bad["theme"], bad["marks"], bad["katana"], bad["unwatched"]) == ("Compass", {}, {}, overlay.DEFAULTS["unwatched"]); print("ok   damaged timers and themes are repaired")
b.tabs.setCurrentIndex(3); b.show_guide("Leviathan"); assert b.frame.look == "Ice" and b.guide_url().toString() == "https://blox-fruits.fandom.com/wiki/Leviathan#Summoning"; b.frame.resize(800, 480); b.frame.grab(); b.label_guide(overlay.QUrl("https://blox-fruits.fandom.com/wiki/Yama/Puzzle#Steps")); assert (b.frame.look, b.frame.title, b.guide.currentText()) == ("Katana", "Yama", "Yama"); b.label_guide(overlay.QUrl("https://blox-fruits.fandom.com/wiki/Elite_Hunter")); assert b.frame.title == "Elite Hunter" and not b.guide_say.text() and not b.guide.currentText() and b.shown.path() == "/wiki/Elite_Hunter"; print("ok   a guide opens in its own border")
U = overlay.QUrl; assert overlay.wiki(U("https://blox-fruits.fandom.com/wiki/Yama")) and not any(overlay.wiki(U(u)) for u in ("https://fandom.com.evil.example/", "http://blox-fruits.fandom.com/", "file:///etc/passwd")); print("ok   only the wiki opens inside")
ours = ("https://blox-fruits.fandom.com/load.php", "https://static.wikia.nocookie.net/a.png", "https://www.youtube.com/embed/x", "data:image/png;base64,AA"); ads = ("https://securepubads.g.doubleclick.net/x.js", "https://beacon.wikia-services.com/x", "https://evilfandom.com/", "https://fandom.com.evil.example/", "wss://sock.cosmosdawn.org/")
assert not any(overlay.advert(U(u)) for u in ours) and all(overlay.advert(U(u)) for u in ads); web = overlay.web_view(None); assert web is None or web.adverts; print("ok   adverts are blocked, the wiki's own parts are not")
a.change(scale=100, unwatched=[], x=20, y=745); a.new_server(); a.beat(); a.saw((time.time(), "ok", None, (0, 0, 1920, 1080))); on = overlay.QRect(0, 0, 1920, 1080); S = (0, 878, 400, 30)
for x, y in ((20, 745), (20, 912), (900, 912)):
    spot = overlay.QRect(x, min(y, 1080 - p.height()), p.width(), p.height()); at = p.clear(spot, on); assert not overlay.overlaps((at.x(), at.y(), p.width(), p.height()), S) and (x < 400 or at == spot.topLeft()), (x, y, at)
print("ok   a growing panel keeps off the EXP text")
a.change(marks={}); a.manager_said(4); first = a.cfg["marks"]["Sword dealer"]; a.cfg["marks"]["Sword dealer"] = [n - 1200 for n in first]; a.manager_said(4); lo, hi = a.cfg["marks"]["Sword dealer"]; assert abs(hi - lo - 600) < 2; print("ok   asking the Manager twice narrows it down")
bad = overlay.checked(dict(marks={"Full moon": [0, float("inf")]}, katana={"Shizu": float("inf")}), a.data.builds); assert not bad["marks"] and not bad["katana"]; print("ok   endless numbers are refused")
Q = overlay.QRect; two = [(Q(0, 0, 1920, 1080), 1.0), (Q(1920, 0, 1280, 720), 1.5)]; assert overlay.to_qt((1920, 878, 400, 30), two) == (1920, 585, 267, 20) and overlay.to_qt((0, 878, 400, 30), two) == (0, 878, 400, 30) and overlay.to_qt((0, 878, 400, 30), [(Q(0, 0, 1280, 720), 1.5)]) == (0, 585, 267, 20); print("ok   the EXP text is found on a scaled second screen")
for n in themes.THEMES: a.change(theme=n); b.grab(); bar = b.tabs.tabBar(); assert bar.sizeHint().width() <= b.tabs.width(), (n, bar.sizeHint().width())
print("ok   all tabs fit in every theme")
some = lambda ago: (a.change(marks={"Sword dealer": [time.time() + (n - ago) * 60 for n in (75, 285)]}), a.manager_said(0), [round((n - time.time()) / 60) for n in a.cfg["marks"]["Sword dealer"]])[2]
assert some(20) == [75, 265] and some(180) == [75, 285], (some(20), some(180)); print("ok   clues about two different visits are not mixed")
a.level = lambda: 372; b.tabs.setCurrentIndex(2); b.refresh(); assert b.kat_say.text().startswith("First reach the Second Sea at level 700"); a.level = lambda: 700; b.refresh(); assert b.kat_say.text().startswith("Buy "); print("ok   the katana page starts with the Second Sea below level 700")
table = overlay.QTableWidget(0, 2); overlay.fill(table, [("a", 1), ("b", 2)], [overlay.Qt.red, None]); cell = table.item(0, 0); overlay.fill(table, [("c", 3)]); assert table.item(0, 0) is cell and cell.text() == "c" and cell.data(overlay.Qt.ForegroundRole) is None and table.rowCount() == 1; print("ok   tables reuse their cells")
