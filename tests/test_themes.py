"""Checks every look of the panel and the logbook without showing them. Run: python3 tests/test_themes.py"""
import math, os, re, sys, tempfile
from pathlib import Path
os.environ.update(QT_QPA_PLATFORM="offscreen", BLOX_OVERLAY_DATA=tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QImage, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QApplication, QWidget
import themes
W = 330; qt = QApplication([])
play = dict(level="368", percent="24%", part=.245, live=True, move=False, tip=False, head="Level up in 12 min", speed="7.20M EXP/h, 5.3 levels/h (2x)",
            goal="About 3 h 05 min to level 700", here="Military Spy, Magma Village", next="Next: Magma General in 7 levels", timers=[])
empty = dict(play, level="--", percent="", part=None, live=False, head="Waiting for Sober", speed="Open Blox Fruits to begin", goal="")
rows = [("Sword dealer", "1:12:40", "wait"), ("Full moon", "4:10", "soon"), ("Castle raid", "now", "now")]
long = {k: "Extremely long words that go on… " * 5 for k in ("head", "speed", "goal", "here", "next")}
full = dict(play, level="2800", percent="99%", part=.999, live=False, move=True, tip=True, timers=[(long["head"], long["goal"], s) for s in ("wait", "soon", "now")], **long)
states = [play, empty, full, dict(play, part=0.0), dict(play, part=1.0), dict(play, timers=rows), dict(empty, timers=rows[:1]), dict(play, timers=[("Sword dealer", "--", "idle")] * 2)]
def picture(draw, v, k=1.0, margin=0):
    m = QImage(round(W * k) + 2 * margin, round(themes.height(v) * k) + 2 * margin, QImage.Format_ARGB32); m.fill(Qt.transparent); p = QPainter(m)
    p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing); p.translate(margin, margin); p.scale(k, k); draw(p); p.end(); return m
def paint(name, v, locked=False, opacity=88, **kw): return picture(lambda p: themes.paint(p, themes.THEMES[name], v, locked, opacity, W), v, **kw)

def old(p, v, locked, opacity):       # the drawing as it was before there were themes
    DEEP, LINE_C, BRASS, SAIL, FOAM, CORAL, MIST = (QColor(c) for c in ("#0c1b22", "#2c5160", "#e2ac4b", "#f3e9d0", "#6fd0b9", "#ff7d5c", "#9db6b9"))
    def font(px, weight=QFont.Medium, serif=False, italic=False):
        f = QFont("DejaVu Serif Condensed" if serif else "Noto Sans"); f.setPixelSize(max(int(round(px)), 1)); f.setWeight(weight); f.setItalic(italic); return f
    def words(x, y, text, f, color, room):
        p.setFont(f); p.setPen(color); p.drawText(QPointF(x, y), QFontMetricsF(f).elidedText(text, Qt.ElideRight, room))
    back = QColor(DEEP); back.setAlpha(round(255 * opacity / 100)); case, dial, part = QPainterPath(), QPainterPath(), v["part"]
    case.addRoundedRect(QRectF(50, 13, W - 51, 102), 7, 7); dial.addEllipse(QPointF(64, 64), 62, 62); p.fillPath(case.united(dial), back)
    p.setPen(QPen(FOAM if locked else BRASS, 1.3)); p.drawPath(case.united(dial).simplified())
    for i in range(60):
        ang = math.radians(i * 6 - 90); lit, big = part is not None and i < part * 60, i % 15 == 0
        p.setPen(QPen(BRASS if lit else LINE_C, 3.0 if big else 2.0, Qt.SolidLine, Qt.FlatCap)); r0 = 47 if big else 50
        p.drawLine(QPointF(64 + r0 * math.cos(ang), 64 + r0 * math.sin(ang)), QPointF(64 + 56 * math.cos(ang), 64 + 56 * math.sin(ang)))
    if part is not None:
        p.save(); p.translate(64, 64); p.rotate(part * 360); p.setPen(Qt.NoPen); p.setBrush(CORAL)
        p.drawPolygon(QPolygonF([QPointF(0, -58), QPointF(-4.5, -41), QPointF(4.5, -41)])); p.restore()
    p.setPen(MIST); p.setFont(font(10.5)); p.drawText(QRectF(14, 34, 100, 14), Qt.AlignCenter, "Level")
    p.setPen(SAIL); p.setFont(font(31 if len(v["level"]) < 4 else 26, QFont.ExtraBold)); p.drawText(QRectF(14, 45, 100, 36), Qt.AlignCenter, v["level"])
    p.setPen(BRASS); p.setFont(font(11, QFont.DemiBold)); p.drawText(QRectF(14, 80, 100, 15), Qt.AlignCenter, v["percent"])
    x, room = 137, W - 137 - 12
    words(x, 38, v["head"], font(17, QFont.Bold), SAIL, room); words(x, 56, v["speed"], font(11.5), FOAM if v["live"] else MIST, room); words(x, 71, v["goal"], font(11.5), MIST, room)
    p.setPen(QPen(LINE_C, 1)); p.drawLine(QPointF(x, 78.5), QPointF(W - 12, 78.5))
    words(x, 93, v["here"], font(12, QFont.Bold, True), CORAL if v["move"] else BRASS, room); words(x, 107, v["next"], font(10.5, QFont.Normal, True, True), SAIL if v["tip"] else MIST, room)
for v in (dict(s, timers=[]) for s in states):
    for lock, op, k in ((False, 88, 1), (True, 60, .8), (False, 100, 1.8)):
        assert paint("Compass", v, lock, op, k=k) == picture(lambda p: old(p, v, lock, op), v, k)
print("ok   Compass is the old drawing, pixel for pixel")

def outside(m):             # anything painted beyond the panel, give or take the pixel lost to rounding its size
    return [(x, y) for y in range(m.height()) for x in range(m.width()) if not (9 <= x < m.width() - 9 and 9 <= y < m.height() - 9) and m.pixelColor(x, y).alpha()]
for name in themes.THEMES:
    seen = [paint(name, v) for v in states]
    assert all(a != b for i, a in enumerate(seen) for b in seen[:i]), name
    for v in states:
        assert paint(name, v, True) != paint(name, v, False), name
        for k in (.8, 1, 1.8): assert not outside(paint(name, v, margin=10, k=k)), (name, k)
    assert paint(name, play, opacity=60) != paint(name, play, opacity=100), name
print(f"ok   {len(themes.THEMES)} looks paint every state, differ when locked, and stay inside the panel")
assert themes.height(play) == 128 and themes.height({}) == 128 and 128 < themes.height(dict(timers=rows[:1])) < themes.height(dict(timers=rows)); print("ok   the panel grows with its timers")

def light(c): return sum(w * (x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4) for w, x in zip((.2126, .7152, .0722), (c.redF(), c.greenF(), c.blueF())))
def contrast(a, b): a, b = sorted((light(QColor(a)), light(QColor(b)))); return (b + .05) / (a + .05)
for name, t in themes.THEMES.items():
    pairs = [(n, getattr(t, n), "deep", t.deep) for n in ("sail", "mist", "brass", "foam", "coral")] + [(n, getattr(t, n), "alt", t.alt) for n in ("sail", "mist", "brass", "foam", "coral")]
    pairs += [("sail", t.sail, "hull", t.hull), ("sail", t.sail, "pick", t.pick), ("deep", t.deep, "coral", t.coral)]
    bad = [(a, b, round(contrast(x, y), 2)) for a, x, b, y in pairs if contrast(x, y) < 4.5]; assert not bad, (name, bad)
print("ok   text contrast is at least 4.5 to 1 everywhere")
for name, t in themes.THEMES.items():
    css = themes.style(t); w = QWidget(); w.setStyleSheet(css); w.ensurePolished()
    assert "@" not in css and "url(" in css and all(Path(u).exists() for u in re.findall(r'url\("(.*?)"\)', css)) and "QLabel#quiet" in css and "QLabel#say" in css and "QCheckBox" in css, name
print("ok   every logbook style is complete")
for name, t in themes.THEMES.items():
    assert callable(getattr(themes, t.draw.__name__ + "_border", None)), name
    for w, h in ((560, 330), (776, 470), (1300, 800)):
        m = QImage(w + 20, h + 20, QImage.Format_ARGB32); m.fill(Qt.transparent); p = QPainter(m); p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        p.translate(10, 10); themes.border(p, name, w, h, "True Triple Katana " * (w == 560) + "guide"); p.end()
        clear = lambda x0, y0, x1, y1: not any(m.pixelColor(x, y).alpha() for x in range(x0, x1, 3) for y in range(y0, y1, 3)); L, T, R, B = themes.HOLE
        assert clear(10 + L, 10 + T, 10 + w + R, 10 + h + B) and clear(0, 0, 9, h + 20) and clear(w + 11, 0, w + 20, h + 20) and clear(0, 0, w + 20, 9) and clear(0, h + 11, w + 20, h + 20) and m.pixelColor(10 + w // 2, 10 + 23).alpha(), (name, w, h)
print("ok   every border leaves the page free and stays inside its area")
