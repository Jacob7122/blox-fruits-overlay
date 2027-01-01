"""The looks of the panel and the logbook. Every theme draws the same App.view() in its own layout."""
import math
import random
import unicodedata
from functools import lru_cache
from types import SimpleNamespace

from PySide6.QtCore import QPointF, QRect, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QConicalGradient, QFont, QFontMetricsF, QImage, QLinearGradient, QPainter,
                           QPainterPath, QPainterPathStroker, QPen, QPolygonF, QRadialGradient, QRegion, QTransform)

import core

SANS = ["Noto Sans", "Segoe UI", "DejaVu Sans"]
SERIF = ["DejaVu Serif Condensed", "Georgia"]
MONO = ["DejaVu Sans Mono", "Consolas"]
BOOK = ["Noto Serif", "Cambria", "DejaVu Serif"]


def height(v):
    n = len(v.get("timers", ()))
    return 134 + 16 * n if n else 128


def font(px, weight=QFont.Medium, italic=False, family=SANS, space=0):
    f = QFont()
    f.setFamilies(family)
    f.setPixelSize(max(int(round(px)), 1))
    f.setWeight(weight)
    f.setItalic(italic)
    if space:
        f.setLetterSpacing(QFont.AbsoluteSpacing, space)
    return f


# A 5x7 letter set for the Pocket theme, space to underscore: five columns a letter, lowest bit on top.
GLYPHS = bytes.fromhex(
    "0000000000 00005f0000 0007000700 147f147f14 242a7f2a12 2313086462 3649562050 0008070300 001c224100 0041221c00"
    "2a1c7f1c2a 08083e0808 0080703000 0808080808 0000606000 2010080402 3e5149453e 00427f4000 7249494946 2141494d33"
    "1814127f10 2745454539 3c4a494931 4121110907 3649494936 464949291e 0000140000 0040340000 0008142241 1414141414"
    "0041221408 0201590906 3e415d594e 7c1211127c 7f49494936 3e41414122 7f4141413e 7f49494941 7f09090901 3e41415173"
    "7f0808087f 00417f4100 2040413f01 7f08142241 7f40404040 7f021c027f 7f0408107f 3e4141413e 7f09090906 3e4151215e"
    "7f09192946 2649494932 03017f0103 3f4040403f 1f2040201f 3f4038403f 6314081463 0304780403 6159494d43 007f414141"
    "0204081020 004141417f 0402010204 4040404040")


@lru_cache(256)
def letters(text, color):
    m = QImage(max(6 * len(text), 1), 8, QImage.Format_ARGB32_Premultiplied)
    m.fill(Qt.transparent)
    for i, c in enumerate(text):
        at = 5 * (ord(c) - 32)
        for x, bits in enumerate(GLYPHS[at:at + 5]):
            for y in range(8):
                if bits >> y & 1:
                    m.setPixelColor(6 * i + x, y, QColor(color))
    return m


def pixel_words(p, x, y, text, size, color, room, halo, side):
    """Words in square pixels that always land on whole screen pixels. Returns where they end."""
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().upper()
    to = p.deviceTransform()
    k = to.m11()
    s = max(round(size * 1.2 * k), 1) / k
    if room and size > 1 and len(text) * 6 * s > room:
        s = max(round(1.2 * k), 1) / k
    if room and len(text) * 6 * s > room:
        text = text[:max(int(room / (6 * s)) - 3, 0)].rstrip(" ,") + "..."
    w = len(text) * 6 * s
    x -= w * side
    at = to.map(QPointF(x, y - 7 * s))
    at = to.inverted()[0].map(QPointF(round(at.x()), round(at.y())))
    box = QRectF(at.x(), at.y(), w, 8 * s)
    p.save()
    p.setRenderHint(QPainter.SmoothPixmapTransform, False)
    if halo:
        for dx, dy in ((-s, 0), (s, 0), (0, -s), (0, s)):
            p.drawImage(box.translated(dx, dy), letters(text, halo.name()))
    p.drawImage(box, letters(text, color.name()))
    p.restore()
    return x + w


def words(p, x, y, text, f, color, room=None, halo=None, side=0):
    """One line of text, cut to its room. side: 0 starts at x, 0.5 is centred on it, 1 ends there.
    The halo is the theme's own background colour, so text holds up when the game shines through."""
    if not text:
        return x
    if not isinstance(f, QFont):
        return pixel_words(p, x, y, text, f, color, room, halo, side)
    m = QFontMetricsF(f)
    if room:
        text = m.elidedText(text, Qt.ElideRight, room)
    w = m.horizontalAdvance(text)
    x -= w * side
    if halo:
        path = QPainterPath()
        path.addText(QPointF(x, y), f, text)
        p.strokePath(path, QPen(halo, 3.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setFont(f)
    p.setPen(color)
    p.drawText(QPointF(x, y), text)
    return x + w


def strip(p, t, v, x, right, f, halo=None, side_mark=9):
    """The timers, one line each: a full bar means now, a full mark means soon, a hollow one means waiting."""
    for i, (name, left, state) in enumerate(v.get("timers", ())):
        y = 140 + 16 * i
        now, idle = state == "now", state == "idle"
        color = t.deep if now else t.brass if state == "soon" else t.mist if idle else t.sail
        if now:
            p.setPen(Qt.NoPen)
            p.setBrush(t.coral)
            p.drawRoundedRect(QRectF(x - 4, y - 11.5, right - x + 8, 15), 3, 3)
        mark = QRectF(x, y - 7, 6, 6)
        if state == "soon" or now:
            p.fillRect(mark, color)
        elif not idle:
            p.setPen(QPen(t.mist, 1))
            p.setBrush(Qt.NoBrush)
            p.drawRect(mark.adjusted(.5, .5, -.5, -.5))
        glow = None if now else halo
        room = right - x - side_mark
        m = QFontMetricsF(f) if isinstance(f, QFont) else None
        words(p, right, y, left, f, color, room * .5, glow, 1)
        used = m.horizontalAdvance(left) if m else 7.5 * len(left)
        words(p, x + side_mark + 1, y, name, f, color, room - min(used, room * .5) - 10, glow)


def padlock(p, x, y, color):
    p.setPen(QPen(color, 1.6))
    p.setBrush(Qt.NoBrush)
    p.drawArc(QRectF(x + 1.8, y, 5.4, 7), 0, 180 * 16)
    p.fillRect(QRectF(x, y + 4, 9, 6.5), color)


KEPT = {}


def kept(p, key, W, H, draw):
    """Paints draw(painter) from a stored picture, made once for each key and size. The key must name everything
    the drawing depends on, such as the theme, the height, the progress step and the lock."""
    k = p.deviceTransform().m11()
    key = (key, W, H, k)
    if key not in KEPT:
        if len(KEPT) >= 48:
            KEPT.clear()
        m = QImage(math.ceil(W * k), math.ceil(H * k), QImage.Format_ARGB32_Premultiplied)
        m.fill(Qt.transparent)
        q = QPainter(m)
        q.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
        q.scale(k, k)
        draw(q)
        q.end()
        KEPT[key] = m
    m = KEPT[key]
    p.drawImage(QRectF(0, 0, m.width() / k, m.height() / k), m)


def fade(color, alpha):
    c = QColor(color)
    c.setAlphaF(alpha)
    return c


def compass(p, t, v, locked, opacity, W):
    H = height(v)
    back = QColor(t.deep)
    back.setAlpha(round(255 * opacity / 100))
    # a compass case: round on the left where the dial sits, square on the right
    case = QPainterPath()
    case.addRoundedRect(QRectF(50, 13, W - 51, 102 if H == 128 else H - 15), 7, 7)
    dial = QPainterPath()
    dial.addEllipse(QPointF(64, 64), 62, 62)
    p.fillPath(case.united(dial), back)
    p.setPen(QPen(t.foam if locked else t.brass, 1.3))
    p.drawPath(case.united(dial).simplified())
    part = v["part"]
    for i in range(60):                                      # the ring: 60 marks, lit up to your progress
        ang = math.radians(i * 6 - 90)
        lit, big = part is not None and i < part * 60, i % 15 == 0
        p.setPen(QPen(t.brass if lit else t.line, 3.0 if big else 2.0, Qt.SolidLine, Qt.FlatCap))
        r0 = 47 if big else 50
        p.drawLine(QPointF(64 + r0 * math.cos(ang), 64 + r0 * math.sin(ang)),
                   QPointF(64 + 56 * math.cos(ang), 64 + 56 * math.sin(ang)))
    if part is not None:                                     # the needle
        p.save()
        p.translate(64, 64)
        p.rotate(part * 360)
        p.setPen(Qt.NoPen)
        p.setBrush(t.coral)
        p.drawPolygon(QPolygonF([QPointF(0, -58), QPointF(-4.5, -41), QPointF(4.5, -41)]))
        p.restore()
    p.setPen(t.mist)
    p.setFont(font(10.5))
    p.drawText(QRectF(14, 34, 100, 14), Qt.AlignCenter, "Level")
    p.setPen(t.sail)
    p.setFont(font(31 if len(v["level"]) < 4 else 26, QFont.ExtraBold))
    p.drawText(QRectF(14, 45, 100, 36), Qt.AlignCenter, v["level"])
    p.setPen(t.brass)
    p.setFont(font(11, QFont.DemiBold))
    p.drawText(QRectF(14, 80, 100, 15), Qt.AlignCenter, v["percent"])
    x, room = 137, W - 137 - 12
    words(p, x, 38, v["head"], font(17, QFont.Bold), t.sail, room)
    words(p, x, 56, v["speed"], font(11.5), t.foam if v["live"] else t.mist, room)
    words(p, x, 71, v["goal"], font(11.5), t.mist, room)
    p.setPen(QPen(t.line, 1))
    p.drawLine(QPointF(x, 78.5), QPointF(W - 12, 78.5))
    words(p, x, 93, v["here"], font(12, QFont.Bold, family=SERIF), t.coral if v["move"] else t.brass, room)
    words(p, x, 107, v["next"], font(10.5, QFont.Normal, True, SERIF), t.sail if v["tip"] else t.mist, room)
    if H > 128:
        p.setPen(QPen(t.line, 1))
        p.drawLine(QPointF(x, 119.5), QPointF(W - 12, 119.5))
        strip(p, t, v, 64, W - 12, font(11.5))


@lru_cache(48)
def speckle(w, h, seed, color, low=0):
    """Seeded dots of one colour (name). Drawn stretched, they turn into fog, stains, fibres or brushed steel.
    Dots below low (0 to 255) are left out."""
    table = bytes(max(b - low, 0) * 255 // (255 - low) for b in range(256))
    m = QImage(random.Random(seed).randbytes(w * h).translate(table), w, h, w, QImage.Format_Alpha8)
    m = m.convertToFormat(QImage.Format_ARGB32_Premultiplied)
    q = QPainter(m)
    q.setCompositionMode(QPainter.CompositionMode_SourceIn)
    q.fillRect(m.rect(), QColor(color))
    q.end()
    return m


def soft(p, box, k, draw):
    """Paints draw(painter) blurred inside box: on a picture k times smaller, stretched back."""
    m = QImage(math.ceil(box.width() / k), math.ceil(box.height() / k), QImage.Format_ARGB32_Premultiplied)
    m.fill(Qt.transparent)
    q = QPainter(m)
    q.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    q.scale(1 / k, 1 / k)
    q.translate(-box.topLeft())
    draw(q)
    q.end()
    size = QRectF(box.x(), box.y(), m.width() * k, m.height() * k)
    p.drawImage(size, m.scaled(m.size() * 2, Qt.IgnoreAspectRatio, Qt.SmoothTransformation))


def calm_ground(p, key, W, H, opacity, boxes, draw):
    """Paints the ground at the panel's opacity, then once more, softly, just under the words: they hold when the game
    shines through, without an outline round every letter (which costs 20 times as much to paint)."""
    def under(q):
        draw(q)
        q.setClipping(False)
        q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        soft(q, QRectF(0, 0, W, H), 11, lambda s: [s.fillRect(QRectF(*b), fade("#000000", .6)) for b in boxes])
    p.setOpacity(opacity / 100)
    kept(p, (key, "ground", H), W, H, draw)
    p.setOpacity(1)
    kept(p, (key, "under", H), W, H, under)


def blend(x0, y0, x1, y1, *stops):
    """A straight gradient from evenly spread colours."""
    g = QLinearGradient(x0, y0, x1, y1)
    for i, c in enumerate(stops):
        g.setColorAt(i / (len(stops) - 1), QColor(c))
    return g


def bloom(p, x, y, r, color, a):
    g = QRadialGradient(QPointF(x, y), r)
    for at, k in ((0, 1), (.25, .5), (.55, .15), (1, 0)):
        g.setColorAt(at, fade(color, a * k))
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawEllipse(QPointF(x, y), r, r)


def ps2_towers():
    """The avenue of towers, far to near: left, width, top, foot. Both lines run from one point behind the left edge."""
    r, x, w, out = random.Random(11), 11, 4.5, []
    for i in range(20):
        u = i / 19
        foot = 113 + 19 * u ** 1.4
        top = foot - (14 + 60 * u ** 2.9) * r.uniform(.78, 1)
        out.append((x + w * .3, w, max(top, 99 if x < 180 else 91 if x < 205 else 0), foot))      # clear of the words
        x += w * 1.42
        w *= 1.083
    return out


def ps2_fog(p, W, seed, a, top, full):
    """Drifting fog, thickest on the right and from full downward, gone above top."""
    def draw(s):
        s.setOpacity(a)
        s.drawImage(QRectF(0, top, W, 130), speckle(11, 9, seed, "#7ba6ff", 90))
        s.setOpacity(1)
        s.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        for g in (blend(0, top, 0, full, fade("#000000", 0), "#000000"), blend(0, 0, W * .9, 0, fade("#000000", .1), "#000000"), blend(0, 126, 0, 146, "#000000", fade("#000000", 0))):
            s.fillRect(QRectF(-9, top - 9, W + 18, 200), g)
    soft(p, QRectF(0, top, W, 150 - top), 3, draw)


def ps2_tower(p, x, w, top, foot, lit, t):
    """One glass tower, seen a little from above, mirrored in the floor. lit: 0 to 1, from the foot up."""
    dx, dy, deep = -w * .42, -w * .34, (foot - top) * .5
    glass = QColor("#5d78e0")
    face = QPolygonF([QPointF(x, top), QPointF(x + w, top), QPointF(x + w, foot), QPointF(x, foot)])
    side = QPolygonF([QPointF(x, top), QPointF(x + dx, top + dy), QPointF(x + dx, foot), QPointF(x, foot)])
    lid = QPolygonF([QPointF(x, top), QPointF(x + w, top), QPointF(x + w + dx, top + dy), QPointF(x + dx, top + dy)])
    p.setPen(Qt.NoPen)
    for shape, a in ((side, .2), (face, .34), (lid, .5)):
        p.setBrush(blend(0, top, 0, foot, fade(glass, a), fade(glass, a * .5), fade(glass, a * .25)) if shape is not lid else fade(glass, a))
        p.drawPolygon(shape)
    wet = fade(t.brass, .5) if lit == 1 else fade(glass, .2)
    p.fillRect(QRectF(x + dx, foot, w - dx, deep), blend(0, foot, 0, foot + deep, wet, fade(wet, wet.alphaF() * .2), fade(wet, 0)))
    if lit:
        y = foot - (foot - top) * lit
        p.save()
        p.setClipRect(QRectF(x + dx, y + dy, w - dx, foot), Qt.IntersectClip)
        p.setBrush(blend(0, top, 0, foot, fade("#3f9df0", .75), fade("#2456c8", .7), fade("#1f4ab4", .5)))
        p.drawPolygon(side)
        p.setBrush(blend(0, top, 0, foot, fade("#c9f0ff", .95), fade(t.brass, .8), fade("#3f86ee", .8), fade("#2f6fe6", .6)))
        p.drawPolygon(face)
        p.setBrush(blend(x + dx, 0, x + w, 0, "#ffffff", "#bfeaff"))
        p.drawPolygon(lid)
        p.restore()
    shine = .9 if lit else .34
    p.setBrush(blend(0, top, 0, top + (foot - top) * .8, fade("#ffffff", shine * .7), fade("#ffffff", 0)))
    p.drawRect(QRectF(x + w * .16, top + 1, w * .16, foot - top))   # light bent down the inside of the glass
    p.setPen(QPen(blend(0, top, 0, foot, fade("#eaf7ff", shine), fade("#eaf7ff", 0)), .6))
    p.drawLine(QPointF(x, top), QPointF(x, foot))
    p.setPen(QPen(fade("#eaf7ff", shine), .6))
    p.drawLine(QPointF(x, top), QPointF(x + w, top))


def ps2_cube(p, x, y, r, turn, lean):
    """A block of glass: the far faces show through, the light gathers at the rims and in the middle."""
    a, b = math.radians(turn), math.radians(lean)
    see = []
    for i in range(8):
        px, py, pz = (1 if i >> n & 1 else -1 for n in range(3))
        px, pz = px * math.cos(a) - pz * math.sin(a), px * math.sin(a) + pz * math.cos(a)
        py, pz = py * math.cos(b) - pz * math.sin(b), py * math.sin(b) + pz * math.cos(b)
        k = r * .62 * 6 / (6 - pz)
        see.append((x + px * k, y + py * k, pz))
    faces = sorted(((0, 1, 3, 2), (4, 5, 7, 6), (0, 1, 5, 4), (2, 3, 7, 6), (0, 2, 6, 4), (1, 3, 7, 5)), key=lambda f: sum(see[i][2] for i in f))
    bloom(p, x, y, r * 2.1, "#4f9bff", .5)
    poly = lambda f: QPolygonF([QPointF(*see[i][:2]) for i in f])
    for f in faces[:3]:                                      # the far side, darker, its rims bent inward
        p.setPen(QPen(fade("#9fd8ff", .35), .5))
        p.setBrush(fade("#0b1a50", .72))
        p.drawPolygon(poly(f))
    bloom(p, x, y + r * .12, r * .85, "#d9f4ff", .95)
    for f in faces[3:]:
        pts = [see[i] for i in f]
        cx, cy = sum(q[0] for q in pts) / 4, sum(q[1] for q in pts) / 4
        up = max(0, (y - cy) / r)                            # the more a face looks up, the more light it takes
        hi, lo = min(pts, key=lambda q: q[0] + 2 * q[1]), max(pts, key=lambda q: q[0] + 2 * q[1])
        p.setBrush(blend(hi[0], hi[1], lo[0], lo[1], fade("#f2fbff", .5 + .45 * up), fade("#6fb8ff", .2 + .4 * up), fade("#2b57c9", .22), fade("#9fdcff", .42)))
        p.setPen(Qt.NoPen)
        p.drawPolygon(poly(f))
        inner = QPolygonF([QPointF(cx + (q[0] - cx) * .76, cy + (q[1] - cy) * .76) for q in pts])
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(blend(hi[0], hi[1], lo[0], lo[1], fade("#ffffff", .6), fade("#ffffff", 0), fade("#bfe6ff", .35)), .5))
        p.drawPolygon(inner)
        p.setPen(QPen(blend(hi[0], hi[1], lo[0], lo[1], "#ffffff", fade("#a9dcff", .55), fade("#dff4ff", .9)), .8))
        p.drawPolygon(poly(f))


def ps2(p, t, v, locked, opacity, W):
    H, part = height(v), v["part"]
    step = None if part is None else int(min(part, 1) * 60)
    case = QPainterPath()
    case.addRoundedRect(QRectF(1, 1, W - 2, H - 2), 4, 4)

    def void(q):
        q.setClipPath(case)
        q.fillPath(case, blend(0, 0, 0, H, "#03051a", "#060b2c", "#0a1444" if H > 128 else "#0d1c5c"))
        for x, y, r, c, a in ((292, 96, 150, "#2c62dc", .95), (210, 124, 110, "#2348b8", .7), (330, 20, 90, "#3a2ea8", .35)):
            bloom(q, x, y, r, c, a)
        ps2_fog(q, W, 5, .5, 46, 120)
        soft(q, QRectF(-20, -20, W, 150), 6, lambda s: s.fillRect(QRectF(-20, -20, 240, 108), blend(150, 0, 220, 0, fade("#04071e", .75), fade("#04071e", 0))))
        if H > 128:
            q.fillRect(QRectF(0, 118, W, H), blend(0, 118, 0, 142, fade("#060a28", 0), fade("#060a28", .88)))

    def scene(q):
        q.setClipPath(case)
        towers = ps2_towers()
        far = random.Random(4)
        for x, w, y in ((232, 15, 26), (262, 20, 8), (296, 24, 2)):        # giants, close by and out of focus
            soft(q, QRectF(200, 0, 130, 130), 3, lambda s: (s.fillRect(QRectF(x, y, w, 130), blend(0, y, 0, 120, fade("#5f86ff", .3), fade("#5f86ff", .02))),
                                                            s.fillRect(QRectF(x - 7, y + 4, 7, 130), blend(0, y, 0, 110, fade("#5f86ff", .14), fade("#5f86ff", 0)))))
        soft(q, QRectF(0, 60, W, 70), 1.6, lambda s: [s.fillRect(QRectF(x, y, w, 128 - y), blend(0, y, 0, 128, fade("#6c8cf0", .34), fade("#6c8cf0", 0)))
                                                      for x, w, y in ((i * 13.5 + far.uniform(-3, 3), far.uniform(5, 9), 112 - 30 * (i / 24) ** 2 - far.uniform(0, 10)) for i in range(25))])
        q.setPen(QPen(blend(0, 0, W, 0, fade("#7fb0ff", .3), fade("#7fb0ff", .12)), .5))
        for y in (114, 117, 121, 127, 135, 148):             # the floor, ruled toward the same point
            q.drawLine(QPointF(-40, 111), QPointF(W, y))
        glow = (step or 0) / 60 * 20
        soft(q, QRectF(0, 40, W, 90), 4, lambda s: [s.fillRect(QRectF(x - 2, y - 3, w + 4, foot - y + 5), fade("#3fa4ff", .6)) for x, w, y, foot in towers[:int(glow)]])
        for i, (x, w, y, foot) in enumerate(towers):
            ps2_tower(q, x, w, y, foot, max(0, min(1, glow - i)), t)
        ps2_fog(q, W, 8, .3, 100, 130)
        r = random.Random(9)
        for _ in range(9):                                   # sparks that drift by, each with its streak
            x, y, s, c = r.uniform(236, 322), r.uniform(58, 108), r.uniform(.5, 1.1), r.choice(("#9fe3ff", "#ffffff", "#c9b6ff"))
            n = r.uniform(9, 22)
            q.setPen(QPen(blend(x, y, x - n, y + n * .3, fade(c, .7), fade(c, 0)), s))
            q.drawLine(QPointF(x, y), QPointF(x - n, y + n * .3))
            bloom(q, x, y, s * 5, c, .9)
        ps2_cube(q, 247, 70, 18, 32, 27)
        ps2_cube(q, 280, 84, 7, 60, 20)
        if step is not None:                                 # the orb that carries the light from tower to tower
            x, w, y, _ = towers[min(int(glow), 19)]
            x, y = x + w * .4, y - 5
            for dx, dy, a in ((26, .7, .9), (.6, 8, .8)):
                g = QRadialGradient(QPointF(0, 0), 1)
                g.setColorAt(0, fade("#e9fbff", a))
                g.setColorAt(1, fade("#5fc4ff", 0))
                q.save()
                q.translate(x, y)
                q.scale(dx, dy)
                q.setPen(Qt.NoPen)
                q.setBrush(g)
                q.drawEllipse(QPointF(0, 0), 1, 1)
                q.restore()
            bloom(q, x, y, 12, "#6fd0ff", .95)
            bloom(q, x, y, 3.4, "#ffffff", 1)
            bloom(q, x, y, 2.4, "#ffffff", 1)
        q.setClipping(False)
        rim = t.foam if locked else t.brass                  # a pane of glass: lit rim, dark groove, thin inner light
        q.setBrush(Qt.NoBrush)
        q.setPen(QPen(blend(0, 0, W, H, rim, fade(rim, .9 if locked else .35), fade(rim, .8 if locked else .28), rim), 1.3))
        q.drawRoundedRect(QRectF(1.2, 1.2, W - 2.4, H - 2.4), 4, 4)
        q.setPen(QPen(fade("#01020c", .7), 1))
        q.drawRoundedRect(QRectF(2.6, 2.6, W - 5.2, H - 5.2), 3, 3)
        q.setPen(QPen(blend(0, 3, 0, H, fade("#ffffff", .32), fade("#ffffff", .03), fade(rim, .25)), .8))
        q.drawRoundedRect(QRectF(3.6, 3.6, W - 7.2, H - 7.2), 2.4, 2.4)

    calm_ground(p, "ps2", W, H, opacity, ((9, 9, W - 18, 43), (9, 50, 218, 46), (9, 132, W - 18, H - 140)), void)
    kept(p, ("ps2", H, step, locked), W, H, scene)
    right = W - (28 if locked else 14)
    if locked:
        padlock(p, W - 22, 11, t.foam)
    big = font(31, QFont.Light)
    words(p, right, 34, v["level"], big, t.sail, side=1)
    wide = QFontMetricsF(big).horizontalAdvance(v["level"])
    a = QFontMetricsF(font(11.5, QFont.DemiBold)).horizontalAdvance(v["percent"])
    words(p, right, 48, v["percent"], font(11.5, QFont.DemiBold), t.brass, side=1)
    words(p, right - (a + 6 if a else 0), 48, "Level", font(10.5), t.mist, side=1)
    words(p, 14, 25, v["head"], font(16, QFont.DemiBold), t.sail, right - wide - 26)
    words(p, 14, 42, v["speed"], font(11.5), t.foam if v["live"] else t.mist, 212)
    words(p, 14, 57, v["goal"], font(11.5), t.mist, 212)
    words(p, 14, 76, v["here"], font(12, QFont.DemiBold), t.coral if v["move"] else t.brass, 212)
    words(p, 14, 91, v["next"], font(11), t.sail if v["tip"] else t.mist, 212)
    strip(p, t, v, 16, W - 16, font(11.5))


def terminal(p, t, v, locked, opacity, W):
    H, part = height(v), v["part"]
    tube = QPainterPath(QPointF(10, 6))                      # the bulging glass of an old screen
    tube.quadTo(W / 2, -1, W - 10, 6)
    tube.quadTo(W - 4, 7, W - 4, 14)
    tube.quadTo(W + 1, H / 2, W - 4, H - 14)
    tube.quadTo(W - 4, H - 7, W - 10, H - 6)
    tube.quadTo(W / 2, H + 1, 10, H - 6)
    tube.quadTo(4, H - 7, 4, H - 14)
    tube.quadTo(-1, H / 2, 4, 14)
    tube.quadTo(4, 7, 10, 6)
    p.setOpacity(opacity / 100)
    p.fillPath(tube, t.deep)
    p.save()
    p.setClipPath(tube)
    for y in range(4, H, 3):
        p.fillRect(QRectF(0, y, W, 1), fade(t.line, .33))
    p.restore()
    p.setOpacity(1)
    p.setPen(QPen(t.hull, 4))
    p.drawPath(tube)
    p.setPen(QPen(t.coral if locked else t.brass, 1.2))
    p.drawPath(tube)
    d, mono = t.deep, lambda px, w=QFont.Medium: font(px, w, family=MONO)
    a = words(p, 14, 26, "LVL " + v["level"], mono(16, QFont.Bold), t.sail, None, d) + 10
    b = W - 16 - (16 if locked else 0)
    if locked:
        padlock(p, W - 25, 15, t.coral)
    words(p, b, 25, v["percent"], mono(12, QFont.Bold), t.brass, None, d, 1)
    n = int((b - 32 - a) / 7)
    for i in range(n):                                       # the bar is made of blocks, like typed characters
        lit = part is not None and i < part * n
        p.fillRect(QRectF(a + i * 7, 15, 5, 11) if lit else QRectF(a + i * 7 + 1, 20, 3, 2), t.brass if lit else t.mist)
    x, room = 27, W - 27 - 16
    for y in (44, 93):
        words(p, 14, y, ">", mono(12, QFont.Bold), t.brass, None, d)
    end = words(p, x, 44, v["head"], mono(14, QFont.Bold), t.sail, room - 12, d)
    p.fillRect(QRectF(end + 4, 33, 7, 13), t.brass)
    words(p, x, 60, v["speed"], mono(11.5), t.brass if v["live"] else t.mist, room, d)
    words(p, x, 74, v["goal"], mono(11.5), t.mist, room, d)
    words(p, x, 93, v["here"], mono(12, QFont.Bold), t.coral if v["move"] else t.brass, room, d)
    words(p, x, 108, v["next"], mono(11), t.sail if v["tip"] else t.mist, room, d)
    if H > 128:
        p.setPen(QPen(t.mist, 1, Qt.DashLine))
        p.drawLine(QPointF(14, 121.5), QPointF(W - 14, 121.5))
        strip(p, t, v, 15, W - 16, mono(11.5), d)


def pocket(p, t, v, locked, opacity, W):
    H, part = height(v), v["part"]
    p.setRenderHint(QPainter.Antialiasing, False)

    def box(x, y, w, h, fill, edge):                         # a box with stepped corners
        p.fillRect(QRectF(x + 4, y, w - 8, h), edge)
        p.fillRect(QRectF(x, y + 4, w, h - 8), edge)
        p.fillRect(QRectF(x + 2, y + 2, w - 4, h - 4), edge)
        if fill:
            p.fillRect(QRectF(x + 4, y + 2, w - 8, h - 4), fill)
            p.fillRect(QRectF(x + 2, y + 4, w - 4, h - 8), fill)
    path = QPainterPath()
    path.setFillRule(Qt.WindingFill)
    for r in ((5, 1, W - 10, H - 2), (1, 5, W - 2, H - 10), (3, 3, W - 6, H - 6)):
        path.addRect(QRectF(*r))
    edge = t.coral if locked else t.line
    p.setPen(Qt.NoPen)
    p.setOpacity(opacity / 100)
    p.fillPath(path, t.deep)
    p.setOpacity(1)
    for r in ((5, 1, W - 10, 2), (5, H - 3, W - 10, 2), (1, 5, 2, H - 10), (W - 3, 5, 2, H - 10), (3, 3, 2, 2),
              (W - 5, 3, 2, 2), (3, H - 5, 2, 2), (W - 5, H - 5, 2, 2)):
        p.fillRect(QRectF(*r), edge)
    d, right = t.deep, W - 11
    if locked:                                               # a square padlock in the corner
        p.fillRect(QRectF(W - 23, 14, 12, 9), t.sail)
        for r in ((W - 21, 10, 2, 4), (W - 15, 10, 2, 4), (W - 19, 8, 4, 2)):
            p.fillRect(QRectF(*r), t.sail)
        p.fillRect(QRectF(W - 18, 17, 2, 3), d)
    words(p, 11, 24, v["head"], 2, t.sail, right - 11 - (18 if locked else 0), d)
    a = words(p, 11, 45, "LV" + v["level"], 2, t.sail, None, d)
    b = words(p, right, 42, v["percent"], 1, t.sail, None, d, 1) - (8 if not v["percent"] else 36)
    box(a, 33, b - a, 11, t.deep, t.sail)                    # the EXP bar fills like the one in a battle
    if part is not None:
        p.fillRect(QRectF(a + 4, 36, round((b - a - 8) * min(part, 1)), 5), t.brass)
    lamp = QRectF(11, 51, 6, 6)
    p.fillRect(lamp, t.sail)
    if not v["live"]:
        p.fillRect(lamp.adjusted(2, 2, -2, -2), d)
    words(p, 21, 58, v["speed"], 1, t.foam if v["live"] else t.mist, right - 21, d)
    words(p, 21, 71, v["goal"], 1, t.mist, right - 21, d)
    ink, paper = (t.deep, t.sail) if v["move"] else (t.sail, t.hull)
    box(7, 78, W - 14, 43, paper, t.sail)
    words(p, 15, 96, v["here"], 1, ink, W - 32)
    words(p, 15, 111, v["next"], 1, ink, W - 32)
    strip(p, t, v, 13, W - 13, 1, d, 12)


def sunset(p, t, v, locked, opacity, W):
    H, part, sky = height(v), v["part"], 78
    case = QPolygonF([QPointF(14, 3), QPointF(W - 3, 3), QPointF(W - 14, H - 3), QPointF(3, H - 3)])
    shape = QPainterPath()
    shape.addPolygon(case)
    shape.closeSubpath()
    p.setOpacity(opacity / 100)
    p.fillPath(shape, t.deep)
    p.save()
    p.setClipPath(shape)
    p.fillRect(QRectF(0, sky, W, H - sky), t.hull)
    p.setOpacity(1)
    p.setPen(QPen(fade(t.line, .8), 1))                      # the floor runs to a point behind the horizon
    for i in range(-14, 15):
        p.drawLine(QPointF(262 + i * 9, sky), QPointF(262 + i * 46, sky + 82))
    y, gap = sky, 4
    while y < H:
        p.drawLine(QPointF(0, y), QPointF(W, y))
        y, gap = y + gap, gap * 1.45
    p.setPen(Qt.NoPen)
    sun = QLinearGradient(0, 14, 0, sky)
    sun.setColorAt(0, QColor("#ffd34e"))
    sun.setColorAt(.55, QColor("#ff6a5c"))
    sun.setColorAt(1, QColor("#e0369a"))
    p.setBrush(sun)
    disc = QPainterPath()
    disc.addEllipse(QPointF(262, 56), 44, 44)
    for i in range(6):                                       # the slits get wider towards the horizon
        cut = QPainterPath()
        cut.addRect(QRectF(200, 52 + i * 5, 130, .8 + i * .5))
        disc = disc.subtracted(cut)
    p.setClipRect(QRectF(0, 0, W, sky), Qt.IntersectClip)
    p.drawPath(disc)
    p.restore()
    p.setOpacity(1)
    edge = t.foam if locked else t.brass
    for width, a in ((5, .25), (1.5, 1)):
        p.setPen(QPen(fade(edge, a), width))
        p.setBrush(Qt.NoBrush)
        p.drawPath(shape)
    x0, x1 = 8, W - 9                                        # the horizon is the progress bar
    p.setPen(QPen(t.mist, 1))
    p.drawLine(QPointF(x0, sky), QPointF(x1, sky))
    if part:
        end = QPointF(x0 + (x1 - x0) * min(part, 1), sky)
        for width, a in ((7, .3), (2.6, 1)):
            p.setPen(QPen(fade(t.foam, a), width))
            p.drawLine(QPointF(x0, sky), end)
        p.setPen(QPen(t.sail, 2))
        p.drawLine(end - QPointF(0, 5), end + QPointF(0, 5))
    d, fat = t.deep, lambda px, w=QFont.Bold: font(px, w, True)
    words(p, 262, 62, v["level"], fat(36 if len(v["level"]) < 4 else 31, QFont.Black), t.sail, None, d, .5)
    words(p, W - 19, 97, v["percent"], fat(13, QFont.Black), t.foam, None, d, 1)
    if locked:
        padlock(p, W - 30, 103, t.foam)
    words(p, 19, 27, v["head"], fat(16, QFont.ExtraBold), t.sail, 198, d)
    words(p, 17, 46, v["speed"], font(11.5, QFont.DemiBold), t.foam if v["live"] else t.mist, 196, d)
    words(p, 15, 62, v["goal"], font(11.5), t.mist, 196, d)
    words(p, 14, 98, v["here"], fat(12), t.coral if v["move"] else t.brass, W - 14 - 54, d)
    words(p, 13, 113, v["next"], font(11), t.sail if v["tip"] else t.mist, W - 13 - 40, d)
    strip(p, t, v, 15, W - 25, font(11.5, QFont.DemiBold), d)


@lru_cache(32)
def torn(W, H, rough, step, seed):
    """A sheet whose edges are a little uneven. Always the same one for the same size."""
    r, pts = random.Random(seed), []
    for (x0, y0), (x1, y1) in (((3, 3), (W - 3, 3)), ((W - 3, 3), (W - 3, H - 3)), ((W - 3, H - 3), (3, H - 3)), ((3, H - 3), (3, 3))):
        n = max(int((abs(x1 - x0) + abs(y1 - y0)) / step), 1)
        pts += [QPointF(x0 + (x1 - x0) * i / n + r.uniform(-rough, rough), y0 + (y1 - y0) * i / n + r.uniform(-rough, rough))
                for i in range(n)]
    path = QPainterPath()
    path.addPolygon(QPolygonF(pts))
    path.closeSubpath()
    return path


def katana_at(u, q):
    """A point on the blade. u runs from the collar (0) to the point (1), q from the back (0) to the edge (1)."""
    tip = math.sqrt(max(1 - ((u - .925) / .075) ** 2, 0)) ** 1.1 if u > .925 else 1
    return QPointF(99 + 217 * u, 52 + 8 * u - 15 * u * u + (13 - 2.6 * u) * q * tip)


def katana_band(a, b, end=1):
    """The part of the blade between two lines that run its length; a and b are functions of u."""
    us = [end * i / 110 for i in range(111)]
    return outline([katana_at(u, a(u)).toTuple() for u in us] + [katana_at(u, b(u)).toTuple() for u in reversed(us)])


def katana_temper(u):
    """Where the temper line runs: uneven waves, as clay leaves them."""
    return .68 + .075 * math.sin(u * 74) + .05 * math.sin(u * 41 + 1) + .03 * math.sin(u * 131)


def katana_stroke(p, pts, width, color, seed, dry=.5):
    """One pull of a loaded brush along pts: it swells, thins out, and breaks into dry streaks toward its end."""
    r, n = random.Random(seed), 60
    path = QPainterPath(QPointF(*pts[0]))
    path.quadTo(QPointF(*pts[1]), QPointF(*pts[2]))
    spots = [(path.pointAtPercent(i / n), math.radians(path.angleAtPercent(i / n))) for i in range(n + 1)]
    p.setBrush(Qt.NoBrush)
    for k in range(9):                                       # nine hairs; the outer ones run dry first
        off, start, stop = (k - 4) / 4, r.uniform(0, .015), 1 - r.uniform(0, dry) * (.35 + abs(k - 4) / 6)
        line = []
        wander = r.uniform(0, 6)
        for i, (q, a) in enumerate(spots):
            u = i / n
            if start <= u <= stop:
                w = width * (.55 + .45 * math.sin(math.pi * min(u * 1.15 + .12, 1))) * (off + .22 * math.sin(u * 5 + wander)) * .5
                line.append(QPointF(q.x() + math.sin(a) * w, q.y() + math.cos(a) * w))
        p.setPen(QPen(fade(color, r.uniform(.72, 1)), width / 6 * r.uniform(.8, 1.35), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPolyline(line)


def katana_paper(p, t, W, H):
    """Washi: long pale and dark fibres, a few flecks of bark, and hills in thinned ink low on the right."""
    sheet, r = torn(W, H, .9, 5, 3), random.Random(21)
    p.setClipPath(sheet)
    p.fillPath(sheet, blend(0, 0, W * .3, H, "#faf6ea", t.deep, "#ece4d0"))
    p.setOpacity(.1)
    p.drawImage(QRectF(0, 0, W, H), speckle(26, 11, 2, "#b79f6c", 120))
    p.setOpacity(.1)
    p.drawImage(QRectF(0, 0, W, H), speckle(40, 190, 3, "#8f7a4d", 120))
    p.setOpacity(1)
    p.setBrush(Qt.NoBrush)
    for i in range(110):
        x, y, a, n = r.uniform(0, W), r.uniform(0, H), r.uniform(0, 6.3), r.uniform(8, 26)
        path = QPainterPath(QPointF(x, y))
        path.quadTo(x + n * math.cos(a), y + n * math.sin(a), x + n * 1.6 * math.cos(a + r.uniform(-.9, .9)), y + n * 1.6 * math.sin(a + .5))
        p.setPen(QPen(fade("#ffffff", .5) if i % 3 else fade("#8a7448", .2), r.uniform(.3, .7)))
        p.drawPath(path)
    foot = 124
    for seed, top, a in ((5, 74, .3), (6, 90, .34), (7, 104, .42)):
        r, ridge = random.Random(seed), [(W, foot), (150, foot)]
        for i in range(25):
            u = i / 24
            ridge.append((150 + (W - 150) * u, foot - (foot - top) * (u ** .8) * (.62 + .38 * math.sin(u * 7 + seed * 1.7)) - r.uniform(0, 1.6)))
        def hill(s, ridge=ridge, top=top, a=a):
            s.setPen(Qt.NoPen)
            s.setBrush(blend(0, top, 0, foot, fade("#4b5a68", a), fade("#4b5a68", a * .35), fade("#4b5a68", 0)))
            s.drawPath(outline(ridge))
        soft(p, QRectF(140, 70, W - 140, 60), 1.3, hill)
    p.setPen(QPen(fade("#b8a987", .55), 2.5))                # the thin, lighter deckle edge
    p.setBrush(Qt.NoBrush)
    p.drawPath(sheet)


def katana_grip(p, t):
    """From the guard to the pommel, drawn level with x = 0 at the collar."""
    p.setPen(Qt.NoPen)
    grip = QRectF(-82, -5.6, 68, 11.2)
    shape = QPainterPath()
    shape.addRoundedRect(grip, 2.4, 2.4)
    p.save()
    p.setClipPath(shape, Qt.IntersectClip)
    p.fillRect(grip, blend(0, -5.6, 0, 5.6, "#fffaf0", "#e5dcc6", "#8d8269"))   # ray skin, all small knots
    r = random.Random(3)
    for _ in range(260):
        x, y, s = r.uniform(-82, -14), r.uniform(-5, 5), r.uniform(.35, .75)
        p.setBrush(fade("#6f6346", .55))
        p.drawEllipse(QPointF(x + .25, y + .3), s, s)
        p.setBrush(QColor("#fffdf5"))
        p.drawEllipse(QPointF(x, y), s * .75, s * .75)
    p.setBrush(blend(-58, -3, -36, 3, "#f6d489", "#b9822d", "#6b4412"))         # an ornament held under the cord
    p.drawEllipse(QRectF(-57, -2.3, 20, 4.6))
    for i in range(9):                                       # two cords cross, turn about on top
        x = -80 + i * 8.2
        for way in ((1, -1) if i % 2 else (-1, 1)):
            x0, x1 = (x - 4.6, x + 4.6) if way == 1 else (x + 4.6, x - 4.6)
            band = outline(((x0 - 2, -6), (x0 + 2, -6), (x1 + 2, 6), (x1 - 2, 6)))
            p.fillPath(band.translated(.5, .7), fade("#0a0d18", .45))
            p.fillPath(band, blend(0, -6, 0, 6, "#55679a", "#2b3862", "#141b34", "#0b0f20"))
            p.setPen(QPen(fade("#93a6d8", .5), .35))
            p.drawLine(QPointF(x0 - 1, -5), QPointF(x1 - 1, 5))
            p.setPen(QPen(fade("#05070f", .55), .35))
            p.drawLine(QPointF(x0 + .6, -6), QPointF(x1 + .6, 6))
            p.setPen(Qt.NoPen)
    p.fillRect(grip, blend(0, -5.6, 0, 5.6, fade("#ffffff", .22), fade("#ffffff", 0), fade("#000000", .1), fade("#000000", .4)))
    p.restore()
    iron = ("#7d8796", "#39414e", "#171b23", "#3a4250")
    for x, w, h in ((-87, 9, 6.5), (-19, 6, 6.3)):           # pommel and the sleeve by the guard, edged with gold
        p.setBrush(blend(0, -h, 0, h, *iron))
        p.drawRoundedRect(QRectF(x, -h, w, 2 * h), 2.6 if x < -50 else .8, 2.6 if x < -50 else .8)
        p.fillRect(QRectF(x + w - 1.3 if x < -50 else x, -h, 1.3, 2 * h), blend(0, -h, 0, h, "#ffe7a6", "#c58d33", "#6b4412"))
    p.setBrush(fade("#000000", .28))
    p.drawEllipse(QPointF(-8.4, 1.8), 4.6, 14)
    p.setBrush(blend(-13, -14, -6, 14, "#8d98a8", "#3c4553", "#161a22", "#2c3440"))   # the guard, three parts turned to us
    p.drawEllipse(QPointF(-10.4, 0), 4.9, 14.2)
    p.setPen(QPen(blend(0, -14, 0, 14, "#ffe9ae", "#cf9638", "#744a14", "#c58d33"), 1.1))
    p.drawEllipse(QPointF(-9.9, 0), 4.5, 13.7)
    p.setPen(Qt.NoPen)
    for y in (-8.6, 8.6):                                    # pierced, so the paper shows
        p.setBrush(QColor("#e9e1cd"))
        p.drawEllipse(QPointF(-9.7, y), 1.5, 2.5)
        p.setBrush(fade("#000000", .5))
        p.drawEllipse(QPointF(-10.2, y - .3), .9, 2.1)
    p.setBrush(blend(0, -7, 0, 7, "#ffe9ae", "#e0a945", "#8a5a1c", "#c99242"))
    p.drawRect(QRectF(-8.4, -7.2, 1.8, 14.4))


def katana_blade(p, t, part):
    """Steel: a dark polished back, the ridge, grained flat, and the frosted edge that heats up with your EXP."""
    whole = katana_band(lambda u: 0, lambda u: 1)
    for turn, a in ((6.4, .16), (3.2, .28)):                 # two more blades behind it, in thinned ink
        p.save()
        p.translate(99, 58)
        p.rotate(turn)
        p.translate(-99, -58)
        for lo, hi, c, k in ((0, 1, "#3a4754", 1), (0, .36, "#1c252f", 1.5), (.7, 1, "#ffffff", 2.2)):
            p.fillPath(katana_band(lambda u: lo, lambda u: hi), blend(99, 0, 316, 0, fade(c, a * k * .4), fade(c, a * k), fade(c, a * k * 1.4)))
        p.restore()
    soft(p, QRectF(90, 40, 236, 40), 2.2, lambda s: s.fillPath(whole.translated(1.2, 3.4), fade("#2a2118", .5)))
    if part:
        hot = katana_band(lambda u: .7, lambda u: 1.25, part)
        soft(p, QRectF(90, 40, 236, 40), 3, lambda s: s.fillPath(hot, fade("#ff5a1f", .75)))
    p.save()
    p.setClipPath(whole, Qt.IntersectClip)
    box = QRectF(98, 40, 222, 34)
    p.fillRect(box, blend(99, 0, 316, 0, "#8e99a6", "#c6ced6", "#9ba6b2", "#d6dce2", "#a4aeb9", "#e1e6ea"))
    p.fillPath(katana_band(lambda u: 0, lambda u: .36), blend(99, 0, 316, 0, "#2c333d", "#6d7885", "#343c47", "#57626f", "#272e38", "#8b96a3", "#3a434e"))
    p.setOpacity(.2)
    p.drawImage(box, speckle(18, 90, 8, "#1b222b", 90))      # the grain of folded steel
    p.setOpacity(1)
    p.fillPath(katana_band(katana_temper, lambda u: 1), blend(0, 50, 0, 66, "#f7fafb", "#ffffff"))
    edge_line = lambda q, color, w, end=1: (p.setPen(QPen(color, w)), p.drawPolyline([katana_at(end * i / 140, q(end * i / 140) if callable(q) else q) for i in range(141)]))
    edge_line(lambda u: katana_temper(u) - .05, fade("#ffffff", .5), 1.6)
    if part:                                                 # heat along the edge, bleeding up into the flat
        x = 99 + 217 * part
        p.fillPath(katana_band(lambda u: .36, lambda u: 1, part), blend(0, 54, 0, 66, fade("#b0201a", .25), fade("#b0201a", .75)))
        p.fillPath(katana_band(katana_temper, lambda u: 1, part), blend(99, 0, x, 0, "#a81410", "#d42a15", "#f4551d", "#ffb347"))
        edge_line(katana_temper, blend(99, 0, x, 0, fade("#ff9a66", .7), fade("#ffd9a0", .9), "#fff6dc"), .8, part)
    edge_line(.36, fade("#171c24", .6), .7)
    edge_line(.31, fade("#ffffff", .85), .6)
    edge_line(.04, fade("#ffffff", .6), .7)
    a, b = katana_at(.925, .33), katana_at(.925, 1)          # the line where the point begins
    p.setPen(QPen(fade("#3a434e", .7), .6))
    p.drawLine(a, b)
    p.setPen(QPen(fade("#ffffff", .8), .6))
    p.drawLine(a + QPointF(.7, 0), b + QPointF(.7, 0))
    p.restore()
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(blend(0, 46, 0, 66, fade("#10141b", .9), fade("#10141b", .55)), .7))
    p.drawPath(whole)
    if part and part < 1:
        q = katana_at(part, .8)
        bloom(p, q.x(), q.y(), 8, "#ff8a2a", .8)
        bloom(p, q.x(), q.y(), 3.2, "#fffbe8", 1)
    p.setPen(QPen(fade("#3b2408", .6), .4))                  # the gold collar
    p.setBrush(blend(0, 50, 0, 67, "#fff0c0", "#e6b04c", "#a06a1e", "#e0a945"))
    p.drawPath(outline(((91, 51), (102, 51.4), (103.4, 58), (102, 66), (91, 65.6))))
    for i in range(4):
        p.drawLine(QPointF(93.5 + i * 2.2, 52), QPointF(92.3 + i * 2.2, 65))


def katana_tassel(p):
    r, x, y = random.Random(8), 20, 74
    p.setBrush(Qt.NoBrush)
    for c, w in (("#5c0d0b", 2.2), ("#c42a20", 1.3), ("#f08a6a", .4)):
        p.setPen(QPen(QColor(c), w, Qt.SolidLine, Qt.RoundCap))
        cord = QPainterPath(QPointF(14, 60))
        cord.cubicTo(8, 66, 14, 72, 20, 71)
        p.drawPath(cord)
        p.drawArc(QRectF(16.5, 68, 7, 6), 0, 360 * 16)
    for i in range(30):                                      # silk, dark at the back, lit in front
        u, n = r.uniform(-1, 1), r.uniform(30, 37)
        path = QPainterPath(QPointF(x + u * 2, y + 6))
        path.cubicTo(x + u * 4.6, y + 14, x + u * 4.2 + 1, y + 24, x + u * 4.8 + 2, y + n)
        c = ("#6d0f0c", "#941813", "#b0201a", "#cf3a2a", "#ea7258")[min(i // 7, 4)]
        p.setPen(QPen(QColor(c), .9 if i < 21 else .55, Qt.SolidLine, Qt.RoundCap))
        p.drawPath(path)
    p.setPen(Qt.NoPen)
    p.setBrush(blend(x - 4, 0, x + 4, 0, "#ffe7a6", "#d09a3e", "#6b4412"))
    p.drawRoundedRect(QRectF(x - 2.6, y, 5.2, 6.4), 1.4, 1.4)


def katana_seal(p, t, x, y, locked):
    """A carved seal in red paste. It says three swords."""
    color, r = t.foam if locked else t.coral, random.Random(12)
    w, h = 27, 35
    rim = [(x + w * u, y) for u in (.06, .3, .55, .8, .95)] + [(x + w, y + h * u) for u in (.05, .3, .6, .95)] \
        + [(x + w * u, y + h) for u in (.94, .7, .45, .2, .05)] + [(x, y + h * u) for u in (.95, .65, .4, .05)]
    rim = outline([(a + r.uniform(-.5, .5), b + r.uniform(-.5, .5)) for a, b in rim])
    p.setPen(Qt.NoPen)
    p.fillPath(rim, color)
    p.save()
    p.setClipPath(rim, Qt.IntersectClip)
    p.setOpacity(.3)
    p.drawImage(QRectF(x, y, w, h), speckle(20, 26, 4, "#3a0503" if not locked else "#04150f", 150))
    p.setOpacity(.5)
    p.drawImage(QRectF(x, y, w, h), speckle(46, 60, 6, "#f4efe2", 225))
    p.setOpacity(1)
    p.restore()
    cut = QColor("#fbf6ea")
    p.setPen(QPen(cut, .9))
    p.setBrush(Qt.NoBrush)
    p.drawRect(QRectF(x + 2.4, y + 2.4, w - 4.8, h - 4.8))
    if locked:
        padlock(p, x + 9, y + 12, cut)
        return
    marks = (((6, 7), (20.6, 6), (21, 8), (6.2, 8.8)), ((7.6, 11.4), (19, 10.8), (19.2, 12.7), (7.8, 13.2)), ((5, 16), (21.8, 15), (22.2, 17.2), (5.2, 18)),
             ((6, 20.4), (21, 19.6), (21.2, 21.8), (6.2, 22.4)), ((18.9, 20), (21.2, 20), (20, 30), (16.6, 31), (14.6, 28.6), (17.8, 28.4)),
             ((11.6, 21), (13.9, 21), (11.4, 27), (6.8, 31), (5.8, 29.6), (9.6, 26)))
    for m in marks:
        shape = outline([(x + a, y + b) for a, b in m])
        p.fillPath(shape.translated(-.5, -.5), fade("#4a0805", .7))
        p.fillPath(shape, cut)


def katana(p, t, v, locked, opacity, W):
    H, part = height(v), v["part"]
    step = None if part is None else int(min(part, 1) * 60)

    def art(q):
        ink, r = t.foam if locked else t.sail, random.Random(2)
        for i, (a, b, w) in enumerate((((6, 6), (W - 7, 5), 3.8), ((W - 5.5, 7), (W - 5, H - 8), 2.6), ((W - 8, H - 4.6), (7, H - 4.4), 2.4), ((5.6, H - 8), (6, 7), 3.4))):
            mid = ((a[0] + b[0]) / 2 + r.uniform(-.8, .8), (a[1] + b[1]) / 2 + r.uniform(-.8, .8))
            katana_stroke(q, (a, mid, b), w, ink, 30 + i)
        katana_tassel(q)
        katana_blade(q, t, None if step is None else step / 60)
        q.save()
        q.translate(99, 58.3)
        q.rotate(2)
        katana_grip(q, t)
        q.restore()
        katana_seal(q, t, W - 41, 82, locked)
        if H > 128:
            katana_stroke(q, ((16, 124.5), (W / 2, 123.6), (W - 16, 124.4)), 1.5, ink, 44, .9)

    calm_ground(p, "katana", W, H, opacity, ((10, 9, W - 20, H - 18),), lambda q: katana_paper(q, t, W, H))
    kept(p, ("katana", H, step, locked), W, H, art)
    ink = lambda px, w=QFont.Medium, it=False: font(px, w, it, BOOK)
    a = words(p, 14, 40, v["level"], ink(31, QFont.Black), t.sail)
    a = words(p, a + 6, 40, v["percent"], ink(13, QFont.Bold), t.coral) if v["percent"] else a
    x = max(a + 13, 128)
    words(p, x, 24, v["head"], ink(15, QFont.Bold), t.sail, W - 14 - x)
    words(p, x, 40, v["speed"], ink(11.5, QFont.DemiBold), t.foam if v["live"] else t.mist, W - 14 - x)
    x, room = 38, W - 48 - 38
    words(p, x, 85, v["goal"], ink(11.5), t.mist, room)
    words(p, x, 102, v["here"], ink(12.5, QFont.Bold), t.coral if v["move"] else t.brass, room)
    words(p, x, 116.5, v["next"], ink(11, it=True), t.sail if v["tip"] else t.mist, room)
    strip(p, t, v, 16, W - 16, ink(11.5, QFont.DemiBold))


def poster_curve(points, closed=True):
    """A smooth line through all the points."""
    pts, n = [QPointF(*q) for q in points], len(points)
    at = (lambda i: pts[i % n]) if closed else (lambda i: pts[min(max(i, 0), n - 1)])
    path = QPainterPath(pts[0])
    for i in range(n if closed else n - 1):
        a, b, c, d = (at(i + j) for j in (-1, 0, 1, 2))
        path.cubicTo(b + (c - a) / 6, c - (d - b) / 6, c)
    return path


def poster_pen(p, points, width, color):
    """One engraved stroke: thin where it starts and ends, full in the middle."""
    path, left, right = poster_curve(points, False), [], []
    for i in range(33):
        u = i / 32
        q, a = path.pointAtPercent(u), math.radians(path.angleAtPercent(u))
        w = width / 2 * (.18 + .82 * math.sin(math.pi * u) ** .7 if 0 < u < 1 else .18)
        left.append(QPointF(q.x() + math.sin(a) * w, q.y() + math.cos(a) * w))
        right.append(QPointF(q.x() - math.sin(a) * w, q.y() - math.cos(a) * w))
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(color))
    p.drawPolygon(QPolygonF(left + right[::-1]))


# An old captain of our own, 76 by 76, lit from the upper left. Each shape: outline, then its tone from left to right.
POSTER_TONES = (
    (((-2, 78), (1, 67), (12, 60), (26, 56), (38, 60), (50, 56), (64, 60), (75, 67), (78, 78)), (.62, .8, .95)),            # coat
    (((27, 24), (25.5, 34), (26.5, 43), (31, 52), (38, 55), (45, 52), (49, 43), (50, 34), (49, 24)), (.04, .1, .22, .55)),   # face
    (((31, 60), (38, 57), (46, 60), (44, 78), (33, 78)), (.05, .12, .4)),                                                    # neckcloth
    (((25, 53), (16, 57), (14, 63), (24, 77), (35, 78), (31, 66)), (.3, .5, .66)),                                           # collar
    (((51, 53), (61, 57), (63, 63), (54, 77), (42, 78), (46, 66)), (.72, .85, .95)),
    (((50, 16), (54, 7), (62, 2), (71, 2), (75, 8), (70, 9), (66, 14), (60, 19)), (.02, .1, .3)),                            # plume
    (((22, 24), (24, 11), (37, 5), (51, 9), (56, 23)), (.55, .7, .95)),                                                      # crown of the hat
    (((2, 27), (9, 18), (22, 13.5), (38, 17), (54, 12.5), (67, 16), (75, 25), (62, 26), (50, 24.5), (38, 26.5), (26, 25), (14, 27.5)), (.5, .72, .8, .97)),
)
POSTER_HAIR = (26, 27), (20.5, 35), (18.5, 46), (13, 56), (17, 62), (26, 60), (27.4, 49), (25.8, 36)
POSTER_HAIR_DARK = (48, 27), (55.5, 36), (57, 47), (62, 56), (58, 62), (49, 60), (48.8, 48), (50.2, 36)
POSTER_BEARD = (26.3, 40), (27, 48), (29, 57), (33, 65), (38, 70), (43, 65), (48, 57), (50, 47), (50, 40), (46, 45), (38, 47), (31, 46)


def poster_tone(p):
    """The portrait as a soft grey picture; poster_engraving() cuts it into lines."""
    p.fillRect(0, 0, 76, 76, Qt.white)
    g = QRadialGradient(QPointF(27, 32), 62)
    for at, a in ((0, .02), (.45, .16), (1, .5)):
        g.setColorAt(at, fade("#000000", a))
    p.fillRect(0, 0, 76, 76, g)
    p.setPen(Qt.NoPen)
    for i, (points, tones) in enumerate(POSTER_TONES):
        shape = poster_curve(points)
        box = shape.boundingRect()
        p.setBrush(blend(box.left(), box.top(), box.right(), box.top() + box.height() * .35, *(QColor.fromRgbF(1 - a, 1 - a, 1 - a) for a in tones)))
        p.drawPath(shape)
    shade = lambda x, y, a, b, k, c="#000000": (p.save(), p.translate(x, y), p.scale(a, b), bloom(p, 0, 0, 1, c, k), p.restore())
    shade(38, 27, 17, 7, .95)                                # under the brim
    shade(31, 35.5, 5, 3.4, .6)                              # eye socket, nose, cheek
    shade(40, 41, 4.5, 6, .6)
    shade(47.5, 43, 4, 9, .5)
    shade(29.5, 41.5, 3.6, 2.8, .9, "#ffffff")
    shade(36, 39, 1.8, 5, 1, "#ffffff")
    shade(20, 17, 15, 4, .5, "#ffffff")                      # sheen on the felt and the shoulders
    shade(32, 9, 8, 4, .5, "#ffffff")
    shade(9, 63, 9, 3.5, .8, "#ffffff")


@lru_cache(4)
def poster_engraving(k, ink):
    """The portrait in ink at k pixels a unit: lines that swell with the shade, a second set across the darkest parts,
    then the drawing by pen and the lights scratched back out."""
    tone = QImage(152, 152, QImage.Format_Grayscale8)
    q = QPainter(tone)
    q.setRenderHint(QPainter.Antialiasing)
    q.scale(2, 2)
    poster_tone(q)
    q.end()
    grey, row = bytes(tone.constBits()), tone.bytesPerLine()
    dark = lambda x, y: 1 - grey[min(int(y * 2), 151) * row + min(int(x * 2), 151)] / 255 if 0 <= x < 76 and 0 <= y < 76 else 0
    m = QImage(math.ceil(76 * k), math.ceil(76 * k), QImage.Format_ARGB32_Premultiplied)
    m.fill(Qt.transparent)
    p = QPainter(m)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(k, k)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(ink))

    def cut(at, low, gain):
        top, bottom = [], []
        for i in range(103):
            x, y = at(i * .76)
            w = max(dark(x, y) - low, 0) * gain
            if w > .03:
                top.append(QPointF(x, y - w))
                bottom.append(QPointF(x, y + w))
            if top and (w <= .03 or i == 102):
                p.drawPolygon(QPolygonF(top + bottom[::-1]))
                top, bottom = [], []
    for n in range(-3, 42):                                  # gently bowed, so the head looks round
        cut(lambda s, n=n: (s, n * 1.9 + 5 * ((s - 36) / 38) ** 2), 0, .92)
    for n in range(-38, 44):
        cut(lambda s, n=n: (s, n * 2 + s * .9), .6, 1.1)

    def pen(w, *pts, out=False):                             # out scratches the ink away again
        p.setCompositionMode(QPainter.CompositionMode_DestinationOut if out else QPainter.CompositionMode_SourceOver)
        poster_pen(p, pts, w, ink)

    def strands(w, rows, out=False):
        for a in rows:
            pen(w, a[:2], a[2:4], a[4:], out=out)

    for shape in (POSTER_HAIR, POSTER_HAIR_DARK, POSTER_BEARD):
        p.drawPath(poster_curve(shape))
    strands(2, ((29, 58, 31, 64, 33.4, 69.5), (34, 60, 35.6, 67, 36.4, 74), (41.6, 60, 40, 67, 39.4, 75), (47, 56, 44.6, 63, 42.4, 68.6),        # ragged ends
                (17, 50, 15, 57, 11.6, 60), (19, 52, 18, 59, 16, 64), (58, 50, 60, 56, 64, 60)))
    strands(.8, ((23.6, 31, 20.6, 42, 15.6, 55), (25, 33, 22.4, 46, 18.6, 59), (26, 44, 24.6, 51, 21.6, 59), (28.2, 47, 29.8, 56, 33, 64), (30.6, 49, 32, 58, 35, 67.6),
                 (33, 49, 34, 59, 36.6, 70), (35.6, 49, 36, 60, 37.7, 72)), True)                          # lit from the left ...
    strands(.5, ((22, 36, 19, 46, 15, 54), (39.4, 49, 39.2, 60, 38.9, 71), (42.4, 49, 41.6, 59, 40, 69), (45.2, 49, 44, 57, 41.6, 65), (53, 33, 55.6, 45, 59.4, 56), (51.6, 38, 53, 49, 56, 60)), True)
    pen(1.5, (2, 27), (14, 27.5), (26, 25), (38, 26.5), (50, 24.5), (62, 26), (75, 25))                   # the brim
    pen(.9, (2, 27), (9, 18), (22, 13.5), (38, 17), (54, 12.5), (67, 16), (75, 25))
    pen(.8, (23, 14), (25, 10), (37, 5), (51, 9), (54, 13))
    pen(.9, (26.4, 27), (25.6, 34), (26.6, 42), (29, 48))                                                  # cheek
    pen(2, (26.6, 33.6), (30, 32.2), (35.4, 34.4))                                                         # brow, eye, nose
    pen(1, (28, 36.3), (30.6, 35), (33.8, 36.8))
    pen(.5, (28.8, 37.6), (31, 38.2), (33.4, 37.2))
    p.drawEllipse(QPointF(31.2, 36.4), 1.15, 1.25)
    pen(.5, (28, 39.6), (30.6, 40.6), (33.4, 39.6))
    pen(.8, (37.4, 34.5), (36.3, 38.5), (34.2, 42.2), (35.2, 43.6), (37.4, 43.2))
    pen(1.1, (37.2, 43.4), (39.4, 44.1), (41, 42.4), (39.8, 39.5))
    pen(1.2, (27, 28.6), (36, 31), (44, 34), (50.5, 33.5))                                                 # patch and strap
    p.drawPath(poster_curve(((39.6, 34.2), (44, 32.6), (49, 33.6), (48.6, 38.4), (44.6, 40.6), (40.4, 38.2))))
    for side in ((37.4, 45.6), (33, 45.8), (28.6, 49.2), (22.8, 50.6), (18.6, 48.6), (18, 45.4), (20.4, 43.8), (21.8, 45.6)), \
            ((38.2, 45.6), (42.6, 45.6), (47.2, 49), (53.2, 50.2), (57.4, 48), (58, 44.8), (55.6, 43.4), (54.2, 45.2)):   # moustache, curled, clear of beard and hair
        pen(5.4, *side, out=True)
        pen(3.3, *side)
    strands(.5, ((35.6, 45.2, 31, 46.6, 26, 49.8), (40.6, 45.2, 45, 47, 50, 49.8)), True)
    strands(.9, ((52, 17, 60, 9, 74, 6), (58, 19, 66, 14, 70, 9), (62, 2, 71, 2, 75, 8), (51, 15, 54, 7, 62, 2)))                                   # plume
    strands(.5, ((54, 12, 58, 6, 63, 3), (58, 10, 64, 5, 69, 3), (57, 13, 64, 12, 69, 9), (62, 9, 68, 9, 73, 8)))
    pen(1, (25, 53), (16, 57), (14, 63), (24, 77))                                                         # collar, lapels
    pen(1, (51, 53), (61, 57), (63, 63), (54, 77))
    pen(.9, (31, 66), (32, 71), (35, 77))
    pen(1.1, (21, 57), (17.4, 59), (16.6, 63), (26, 76), out=True)
    pen(.8, (56, 58), (59.4, 60), (60.6, 63), (53, 75), out=True)
    pen(1.5, (5, 23.6), (11, 19), (22, 15.6), (38, 19), (54, 14.6), (65, 17.6), (72, 23), out=True)        # braid and badge on the hat
    p.drawPolygon(QPolygonF([QPointF(38 + s * math.sin(i * math.pi / 5), 21.4 - s * math.cos(i * math.pi / 5)) for i in range(10) for s in ((1.05, 2.5)[i % 2 == 0],)]))
    pen(.7, (41, 35.2), (43.6, 34), (46.6, 34.4), out=True)
    for x, y, r in ((30.8, 35.9, .4), (8, 70, 1.3), (68, 70, 1.3)):
        p.drawEllipse(QPointF(x, y), r, r)
    p.end()
    return m


@lru_cache(8)
def poster_sheet(W, H):
    """Torn parchment, with bites burnt out of its edges and the top left corner gone: that one has curled over."""
    sheet, r = torn(W, H, 1.3, 4, 8), random.Random(5)
    bites = [(W - 1, 104, 5), (236, 1, 5), (2, 72, 5.5), (70, H - 1, 4.5)]
    for x, y, s in bites:
        sheet = sheet.subtracted(poster_curve([(x + s * r.uniform(.8, 1.25) * math.cos(a * .7), y + s * r.uniform(.8, 1.25) * math.sin(a * .7)) for a in range(9)]))
    return sheet.subtracted(outline(((-5, -5), (23, -5), (19, 4), (4, 19), (-5, 23))))


def poster_paper(p, t, W, H):
    sheet, r = poster_sheet(W, H), random.Random(6)
    p.fillPath(sheet.translated(.8, 1.4), fade("#1a0d04", .55))
    p.setClipPath(sheet)
    g = QRadialGradient(QPointF(130, 62), 250)
    for at, c in ((0, "#efd9a6"), (.5, t.deep), (1, "#c99f5f")):
        g.setColorAt(at, QColor(c))
    p.fillPath(sheet, g)
    for a, w, h, seed, low in ((.16, 14, 6, 1, 110), (.12, 40, 16, 2, 120), (.1, 30, 200, 3, 110), (.12, W, H, 4, 150)):
        p.setOpacity(a)                                      # stains, mottling, fibres, grain
        p.drawImage(QRectF(0, 0, W, H), speckle(w, h, seed, "#6f4415", low))
    p.setOpacity(1)
    p.setBrush(Qt.NoBrush)
    for _ in range(70):
        x, y, n = r.uniform(0, W), r.uniform(0, H), r.uniform(5, 15)
        p.setPen(QPen(fade(r.choice(("#7b4f1f", "#fff2cc")), .3), .45))
        p.drawPath(poster_curve(((x, y), (x + n * .5, y + r.uniform(-2, 2)), (x + n, y + r.uniform(-3, 3))), False))
    for x0, y0, x1, y1 in ((228.5, 0, 226.5, H), (0, 89, W, 87.5)):                                        # where it was folded
        dx, dy = (4, 0) if y1 - y0 > 50 else (0, 4)
        p.fillPath(outline(((x0, y0), (x1, y1), (x1 + dx, y1 + dy), (x0 + dx, y0 + dy))), blend(x0, y0, x0 + dx, y0 + dy, fade("#5a3510", .22), fade("#5a3510", 0)))
        p.setPen(QPen(fade("#fff6da", .5), .7))
        p.drawLine(QPointF(x0 - dx * .1, y0 - dy * .1), QPointF(x1 - dx * .1, y1 - dy * .1))
    def scorch(s):
        s.setClipPath(sheet)
        s.setBrush(Qt.NoBrush)
        for w, c, a in ((26, "#8a5418", .2), (16, "#6b3a10", .3), (9, "#45220a", .45), (4, "#1d0c04", .8)):
            s.setPen(QPen(fade(c, a), w))
            s.drawPath(sheet)
    soft(p, QRectF(0, 0, W, H), 1.5, scorch)
    def shadow(s):
        s.fillPath(outline(((24, 3), (26, 15), (17, 24), (3, 25), (4, 19), (19, 4))), fade("#2a1204", .75))
    soft(p, QRectF(0, 0, 36, 36), 2, shadow)
    p.setClipping(False)
    curl = QPainterPath(QPointF(20.5, 3))                    # the corner, rolled back on itself
    curl.cubicTo(22, 9, 20, 15, 16.5, 17.5)
    curl.cubicTo(13, 20, 8, 21.5, 3, 20.5)
    curl.cubicTo(7, 15, 14, 9, 20.5, 3)
    p.fillPath(curl, blend(10, 10, 18, 19, "#7d4f1f", "#f3dfae", "#cda265", "#8f6028"))
    p.setPen(QPen(fade("#3a1c08", .8), .7))
    p.drawPath(curl)


def poster_nail(p, x, y):
    soft(p, QRectF(x - 8, y - 8, 20, 20), 1.5, lambda s: s.fillPath(outline(((x - 2, y - 2), (x + 3, y - 2), (x + 7, y + 6), (x + 3, y + 6))), fade("#1a0a02", .8)))
    g = QRadialGradient(QPointF(x - 1, y - 1.2), 4.6)
    for at, c in ((0, "#f0ece4"), (.25, "#a39c92"), (.7, "#4d4740"), (1, "#1c1713")):
        g.setColorAt(at, QColor(c))
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawPath(poster_curve([(x + 3.2 * math.cos(a), y + (3 if i % 2 else 3.4) * math.sin(a)) for i, a in enumerate(i * math.pi / 4 for i in range(8))]))


def poster(p, t, v, locked, opacity, W):
    H, part = height(v), v["part"]
    step = None if part is None else int(min(part, 1) * 60)
    old = lambda px, w=QFont.Medium, it=False, space=0: font(px, w, it, BOOK, space)
    mid, room, frame, cream = 121, 200, QRectF(W - 93, 11, 76, 76), QColor("#f3e4bf")

    def art(q):
        sheet = poster_sheet(W, H)
        q.setBrush(Qt.NoBrush)
        q.setPen(QPen(t.foam if locked else QColor("#2b1207"), 2 if locked else 1))
        q.drawPath(sheet)
        poster_nail(q, W - 8.5, 9)
        poster_nail(q, 10, 117)
        # the headline, pressed into the paper with worn wooden letters
        f = old(25, QFont.Black, space=6.5)
        word = QPainterPath()
        word.addText(QPointF(mid - QFontMetricsF(f).horizontalAdvance("WANTED") / 2 + 3, 31), f, "WANTED")
        q.fillPath(word.translated(.6, .8), fade("#fff3cf", .75))
        q.fillPath(word, blend(0, 12, 0, 32, "#8a3513", t.brass, "#5a1c08"))
        q.save()
        q.setCompositionMode(QPainter.CompositionMode_DestinationOut)
        q.setClipRect(QRectF(26, 10, 196, 24))
        q.setOpacity(.38)
        q.drawImage(QRectF(26, 10, 196, 24), speckle(150, 20, 7, "#000000", 190))
        q.drawImage(QRectF(26, 10, 196, 24), speckle(34, 9, 9, "#000000", 170))
        q.restore()
        for x0, x1 in ((20, mid - 9), (mid + 9, 222)):       # a rule, thick and thin, around a cut diamond
            q.fillRect(QRectF(x0, 36.4, x1 - x0, 1.5), t.sail)
            q.fillRect(QRectF(x0, 39, x1 - x0, .6), t.sail)
        q.fillPath(outline(((mid - 6, 38), (mid, 35), (mid + 6, 38), (mid, 41))), t.brass)
        # the portrait comes up out of the paper like ink, from the bottom
        k = q.deviceTransform().m11()
        q.fillRect(frame, cream)
        q.drawImage(frame, poster_engraving(k, t.sail.name()))
        r, y = random.Random(3), frame.bottom() - 76 * (step or 0) / 60
        if step != 60:
            q.save()
            q.setClipRect(frame)
            wave = [(frame.x() - 4 + i * 6, r.uniform(-2.2, 2.2) if step else 9) for i in range(15)]
            for dy, a in ((1.6, .35), (0, .45), (-1.8, .55)):
                edge_path = poster_curve([(x, y + dy + w) for x, w in wave], False)
                edge_path.lineTo(frame.right() + 9, 0)
                edge_path.lineTo(frame.x() - 9, 0)
                q.fillPath(edge_path, fade(cream, a))
            q.restore()
        q.fillRect(frame, blend(frame.x(), frame.y(), frame.x() + 12, frame.y() + 12, fade("#5a3510", .4), fade("#5a3510", 0)))
        q.setBrush(Qt.NoBrush)
        q.setPen(QPen(t.sail, 1.7))
        q.drawRect(frame)
        q.setPen(QPen(t.sail, .6))
        q.drawRect(frame.adjusted(-2.4, -2.4, 2.4, 2.4))
        bar = QRectF(frame.x() - 2.4, 92.5, 80.8, 6)         # the bounty so far
        q.setPen(QPen(t.sail, .8))
        q.setBrush(cream)
        q.drawRect(bar)
        if step:
            q.fillRect(QRectF(bar.x() + 1.2, bar.y() + 1.2, (bar.width() - 2.4) * step / 60, 3.6), blend(0, 93, 0, 98, "#b0281a", t.coral, "#5f0d07"))
        if locked:
            q.fillRect(QRectF(frame.right() - 17, frame.y(), 17, 17), t.foam)
            padlock(q, frame.right() - 13, frame.y() + 3, cream)
        if H > 128:
            q.fillRect(QRectF(16, 126, W - 32, 1), t.sail)
            q.fillRect(QRectF(16, 128, W - 32, .5), t.sail)

    calm_ground(p, "poster", W, H, opacity, ((14, 12, W - 28, H - 24),), lambda q: poster_paper(q, t, W, H))
    kept(p, ("poster", H, step, locked), W, H, art)
    words(p, mid, 55, v["head"], old(15, QFont.Bold), t.sail, room, side=.5)
    words(p, mid, 70, v["speed"], old(11.5, QFont.DemiBold), t.foam if v["live"] else t.mist, room, side=.5)
    words(p, mid, 84, v["goal"], old(11.5), t.mist, room, side=.5)
    words(p, mid, 103, v["here"], old(12, QFont.Bold), t.coral if v["move"] else t.brass, room, side=.5)
    words(p, mid, 117, v["next"], old(11, it=True), t.sail if v["tip"] else t.mist, room - 8, side=.5)
    big, small = old(21 if len(v["level"]) < 4 else 19, QFont.Black), old(11, QFont.Bold)
    a, b = QFontMetricsF(big).horizontalAdvance(v["level"]), QFontMetricsF(small).horizontalAdvance(v["percent"])
    x = words(p, frame.center().x() - (a + b + (5 if b else 0)) / 2, 117, v["level"], big, t.sail)
    words(p, x + 5, 117, v["percent"], small, t.coral)
    strip(p, t, v, 17, W - 17, old(11.5, QFont.DemiBold))


# The fruit themes. They share these three helpers; the shape, motif and progress display are their own.
def lines(p, t, v, x, room, ys, family=SANS, side=0, big=15, italic=False):
    """The five lines of text, at the five heights in ys."""
    d = t.deep
    for y, text, f, color in zip(ys, (v["head"], v["speed"], v["goal"], v["here"], v["next"]), (
            font(big, QFont.Bold, italic, family), font(11.5, QFont.DemiBold, False, family), font(11.5, QFont.Medium, False, family),
            font(12, QFont.Bold, italic, family), font(11, QFont.Medium, False, family)), (
            t.sail, t.foam if v["live"] else t.mist, t.mist, t.coral if v["move"] else t.brass, t.sail if v["tip"] else t.mist)):
        words(p, x, y, text, f, color, room, d, side)


def ground(p, t, shape, opacity, fill=None):
    """The background, and the only thing that fades. Leaves the painter clipped to the panel: restore() ends that."""
    p.setOpacity(opacity / 100)
    p.fillPath(shape, fill or t.deep)
    p.setOpacity(1)
    p.save()
    p.setClipPath(shape)


def edge(p, t, shape, locked, width=1.4):
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(t.foam if locked else t.brass, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPath(shape)


def outline(points):
    path = QPainterPath()
    path.addPolygon(QPolygonF([QPointF(*q) for q in points]))
    path.closeSubpath()
    return path


def shadowed(p, t, write):
    """Calls write(a, b) for the words, first for dark copies around them: a stroked halo takes over 1 ms a line.
    a is the theme for lines(), which draws no halo of its own without deep, and b the one for strip()."""
    night = SimpleNamespace(**{n: t.deep if isinstance(c, QColor) else c for n, c in vars(t).items()})
    plain = lambda s: SimpleNamespace(**{**vars(s), "deep": None})
    for x, y in ((-1.5, 0), (1.5, 0), (0, -1.5), (0, 1.5), (-1.1, -1.1), (1.1, -1.1), (-1.1, 1.1), (1.1, 1.1)):
        p.save()
        p.translate(x, y)
        write(plain(night), night)
        p.restore()
    write(plain(t), t)


DRAGON_GREEN = ("#02150f", "#064332", "#0b7a56", "#1fb880", "#8ff5c4")
DRAGON_GOLD = ("#5a2500", "#b85a06", "#f59a14", "#ffd23c", "#fffbd0")
DRAGON_HORN = ("#2c160c", "#70452a", "#b88555", "#e8c391", "#fff0d2")
DRAGON_MANE = ("#050a24", "#0c1c56", "#1c3f9e", "#4a7fe0", "#a9d0ff")


@lru_cache(512)
def dragon_tone(ramp, step):
    """A colour of the ramp, from 0 in shadow to 24 in light."""
    i, f = divmod(min(max(step, 0), 23.99) / 6, 1)
    a, b = QColor(ramp[int(i)]), QColor(ramp[int(i) + 1])
    return QColor.fromRgbF(*(x + (y - x) * f for x, y in zip(a.getRgbF()[:3], b.getRgbF()[:3])))


def dragon_flow(text, closed=True):
    """A soft curve through the points of "x,y x,y"; a point with ! is a sharp corner."""
    raw = text.split()
    q = [tuple(map(float, s.strip("!").split(","))) for s in raw]
    n, path = len(q), QPainterPath(QPointF(*q[0]))

    def slope(i):
        if raw[i % n].endswith("!"):
            return 0, 0
        a, b = (q[i - 1], q[(i + 1) % n]) if closed else (q[max(i - 1, 0)], q[min(i + 1, n - 1)])
        return (b[0] - a[0]) / 6, (b[1] - a[1]) / 6
    for i in range(n if closed else n - 1):
        (ax, ay), (bx, by), (sx, sy), (ex, ey) = q[i], q[(i + 1) % n], slope(i), slope((i + 1) % n)
        path.cubicTo(ax + sx, ay + sy, bx - ex, by - ey, bx, by)
    return path


def dragon_shade(a, b, ramp, *steps):
    """A gradient from point a to point b through steps of the ramp."""
    g = QLinearGradient(QPointF(*a), QPointF(*b))
    for i, s in enumerate(steps):
        g.setColorAt(i / (len(steps) - 1), dragon_tone(ramp, s))
    return g


def dragon_taper(path, width, n, belly=0.0):
    """side(i, u) gives points across a curve that thins to its tip; u runs from -1 to 1. belly: thinner at the root too."""
    def side(i, u):
        k = min(max(i / n, 0), 1)
        a, w = math.radians(path.angleAtPercent(k)), width * (1 - k) ** .75 * (1 - belly * (1 - k) ** 4) + .25
        return path.pointAtPercent(k) + QPointF(math.sin(a), math.cos(a)) * w * u
    return side, QPolygonF([side(i, -1) for i in range(n + 1)] + [side(i, 1) for i in range(n, -1, -1)])


def dragon_horn(p, text, width, light):
    n = 44
    side, whole = dragon_taper(dragon_flow(text, False), width, n)
    p.setPen(QPen(dragon_tone(DRAGON_HORN, 0), 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(dragon_tone(DRAGON_HORN, 4))
    p.drawPolygon(whole)
    p.setPen(Qt.NoPen)
    for i in range(n):                                       # rounded ribs, closer and flatter towards the tip
        rib = (3, 2, 0, -6)[i % 4] * (1 - i / n)
        for u, s in ((-1, 14), (-.72, 19), (-.44, 21), (-.1, 17), (.2, 13), (.5, 9), (.76, 6)):
            p.setBrush(dragon_tone(DRAGON_HORN, round(s + light + rib)))
            p.drawPolygon(QPolygonF([side(i, u), side(i + 1.15, u), side(i + 1.15, min(u + .36, 1)), side(i, min(u + .36, 1))]))


def dragon_lock(p, text, width, ramp, step, root=.5):
    """A lock of hair or a whisker."""
    path = dragon_flow(text, False)
    side, whole = dragon_taper(path, width, 30, root)
    a, b = path.pointAtPercent(0), path.pointAtPercent(1)
    p.setPen(QPen(dragon_tone(ramp, 0), 1.3, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(dragon_shade((a.x(), a.y()), (b.x(), b.y()), ramp, step - 5, step, step + 3, step - 3))
    p.drawPolygon(whole)
    p.setPen(Qt.NoPen)
    p.setBrush(fade(dragon_tone(ramp, step + 8), .8))
    p.drawPolygon(QPolygonF([side(i, -.72) for i in range(3, 26)] + [side(i, -.2) for i in range(25, 2, -1)]))


def dragon_head(p):
    """The head in profile, looking left, in a box of 220 by 130. The light comes from the upper left."""
    G, M, O, B = DRAGON_GREEN, DRAGON_MANE, DRAGON_GOLD, DRAGON_HORN
    f = dragon_flow

    def piece(text, fill, color=None, width=1.5):
        p.setPen(QPen(color, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin) if color else Qt.NoPen)
        p.setBrush(fill)
        p.drawPath(f(text))

    def line(text, color, width, alpha=1.0):
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(fade(color, alpha), width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(f(text, False))

    def light(x, y, rx, ry, color, alpha):
        g = QRadialGradient(QPointF(0, 0), 1)
        g.setColorAt(0, fade(color, alpha))
        g.setColorAt(.5, fade(color, alpha * .45))
        g.setColorAt(1, fade(color, 0))
        p.save()
        p.translate(x, y)
        p.scale(rx, ry)
        p.fillRect(QRectF(-1, -1, 2, 2), g)
        p.restore()
    dark, gum = dragon_tone(G, 0), QColor("#2a0a10")
    for text, w, s in (("124,38 160,26 188,34 222,20", 9, 5), ("130,52 168,42 196,52 226,44", 10, 4), ("130,70 164,68 192,82 222,76", 10, 4),
                       ("124,86 150,96 172,114 204,114", 10, 3), ("112,98 134,112 148,126 172,128", 8, 2),
                       ("126,44 156,36 178,44 206,36", 8, 11), ("130,60 162,56 184,68 214,62", 9, 12), ("128,80 156,82 176,98 206,97", 9, 10),
                       ("120,94 138,104 154,120 180,123", 8, 9), ("128,52 154,48 172,57 194,53", 5, 15), ("130,72 154,70 172,84 194,82", 5, 15)):
        dragon_lock(p, text, w, M, s, .2)
    dragon_horn(p, "118,38 130,20 152,13 176,20 202,12", 6.5, -6)
    # lower jaw, mouth and tongue
    piece("114,80 92,92 66,97 46,95 30,87! 23,94 27,106 46,115 78,119 108,114 136,94", dragon_shade((58, 92), (70, 120), G, 15, 9, 3), dark)
    line("31,107 48,114 78,117 106,112 126,100", dragon_tone(O, 15), 1.6, .55)    # gold bounced up from the body
    piece("112,78! 92,74 60,74 32,79! 31,89 48,98 74,99 96,94", dragon_shade((0, 76), (0, 98), ("#16020a", "#2c0410", "#4a0a1a", "#7a1428", "#a02038"), 2, 14))
    piece("102,90! 82,85 60,87 46,85 41,90 56,97 82,97", dragon_shade((48, 84), (62, 99), ("#4a0718", "#8c1a33", "#d8405a", "#ff8a94", "#ffd6d6"), 18, 6))
    line("46,89 62,91 84,90", QColor("#5a0c20"), 1, .7)
    for x, h in ((36, 12), (48, 7), (58, 6), (68, 6), (78, 5)):
        y = 98.5 if x > 40 else 94
        piece(f"{x - 3},{y}! {x - 1.5},{y - h * .5} {x + 1},{y - h}! {x + 2.8},{y - h * .4} {x + 3.5},{y}!", dragon_shade((x - 3, 0), (x + 4, 0), B, 24, 15), gum, .8)
    line("31,92 48,100 74,102 98,96", dragon_tone(G, 20), 1.6, .7)
    for text, w, s in (("62,109 76,121 100,126", 5, 4), ("52,109 62,122 86,131", 6, 8), ("43,107 49,122 68,133", 6, 5), ("36,104 35,119 50,134", 6, 11),
                       ("29,98 20,110 25,121 20,131", 6, 13)):
        dragon_lock(p, text, w, M, s)
    for x, y, h in ((31, 79, 21), (49, 81, 14), (60, 79, 11), (70, 76, 10), (80, 75, 9)):   # upper teeth, set behind the lip
        piece(f"{x - 4},{y}! {x - 2.5},{y + h * .6} {x + 1},{y + h}! {x + 3.4},{y + h * .5} {x + 4},{y}!", dragon_shade((x - 4, 0), (x + 5, 0), B, 24, 22, 13), gum, .9)
    # the upper head: one form, modelled by soft lights and shadows
    skull = ("114,100! 103,89 88,81 70,79 54,87 40,85 24,84 10,78 3,65 8,52 21,45 34,49 46,52 58,48 70,38 88,31 110,27 "
             "134,34 147,52 146,74 133,92")
    piece(skull, dragon_shade((58, 26), (88, 98), G, 18, 14, 8, 3), dark)
    p.save()
    p.setClipPath(f(skull), Qt.IntersectClip)
    for x, y, rx, ry, s, a in ((20, 50, 20, 13, 24, .75), (56, 52, 20, 9, 23, .45), (112, 30, 34, 13, 24, .6), (62, 68, 30, 10, 1, .6), (18, 76, 22, 8, 1, .55),
                               (118, 74, 20, 17, 20, .45), (128, 100, 40, 20, 0, .8), (150, 62, 14, 36, 0, .55), (88, 60, 26, 14, 0, .6)):
        light(x, y, rx, ry, dragon_tone(G, s), a)
    for row in range(8):                                     # cheek and crown scales, smaller towards the face
        for col in range(7):
            x, y = 100 + col * 8 + row % 2 * 4, 35 + row * 7.6
            if x - abs(y - 62) * .3 > 99:
                s = 20 - row * 1.6 - col
                piece(f"{x - 4.4},{y}! {x - 3.4},{y + 5} {x + 1},{y + 8}! {x + 4.6},{y + 4} {x + 4.4},{y}!", fade(dragon_tone(G, 1), .55))
                piece(f"{x - 3.4},{y}! {x - 2.6},{y + 4} {x + 1},{y + 6.4}! {x + 3.6},{y + 3} {x + 3.4},{y}!", fade(dragon_tone(G, round(s)), .75))
    p.restore()
    dragon_lock(p, "124,92 106,116 84,120 96,130 122,125 146,134", 2.4, O, 16, .2)
    # the ear: a webbed fin held open by spines
    tips, web = ((166, 41), (194, 54), (192, 76), (178, 96), (154, 110)), ((172, 56), (181, 70), (174, 85), (156, 97))
    edge_of = " ".join(f"{x},{y}! {a},{b}" for (x, y), (a, b) in zip(tips, web)) + " 154,110!"
    piece("116,66! 136,50 " + edge_of + " 128,104 114,88", dragon_shade((118, 60), (184, 92), G, 2, 8, 13), dark, 1.4)
    for i, (x, y) in enumerate(tips):
        rx, ry = 120 + i * .8, 66 + i * 6
        mid = (rx + x) / 2 + 3, (ry + y) / 2 - 4 + i * 2
        dragon_lock(p, f"{rx},{ry} {mid[0]},{mid[1]} {x},{y}", 3.6, G, 19 - i * 2, .1)
    piece("104,68! 112,60 124,60 130,70 130,88 120,98 108,92! 114,80", dragon_shade((108, 60), (126, 98), G, 19, 12, 5), dark, 1.2)
    line("112,64 122,63 126,71", dragon_tone(G, 24), 1.2, .7)
    for a, b in ((37, 50), (46, 52), (55, 50)):              # folds over the snout
        line(f"{a},{b} {a + 6},{b + 7} {a + 5},{b + 15}", dragon_tone(G, 1), 2.2, .5)
        line(f"{a + 2.4},{b} {a + 8},{b + 7} {a + 7},{b + 13}", dragon_tone(G, 24), 1, .6)
    piece("7,73 24,79 40,81 54,83 70,76 88,76 110,96! 88,81 70,79.5 54,87.5 40,86 22,84 11,79", dragon_shade((20, 74), (100, 92), B, 22, 17, 8), dragon_tone(G, 1), .9)
    line("10,75 24,80.5 40,82.5 54,84.5 70,77.5 84,77.5", dragon_tone(B, 24), 1, .9)
    piece("8,60 14,51 25,53 29,61 21,67 11,66", dragon_shade((12, 48), (22, 70), G, 24, 11), dragon_tone(G, 2), 1)
    piece("12,61 18,57 24,60 19,64", QColor("#010e09"))
    # the eye, deep under a golden brow
    piece("68,59! 79,50 95,50 106,59! 95,66.5 80,66.5", QColor("#010e09"))
    piece("73,59! 82,53 94,53 101,59! 93,63.5 82,63.5", dragon_shade((76, 52), (94, 65), O, 24, 21, 13, 7))
    piece("86.5,53! 89.5,58 86.5,63.6! 83.5,58", QColor("#140600"))
    piece("78,55.5 81,54 83,55.5 81,57.5", QColor("#ffffff"))
    line("72,63 82,68 95,67.5 106,62", dragon_tone(G, 19), 1.3, .7)
    for text, w, s in (("112,36 124,42 134,40 148,46", 5, 11), ("106,42 118,50 128,50 140,58", 4.5, 9)):
        dragon_lock(p, text, w, O, s)
    piece("54,52! 62,42 78,36 98,36 124,42! 112,51 104,58! 94,50 78,49.5 66,58!", dragon_shade((74, 34), (86, 60), O, 24, 18, 12, 6), QColor("#3c1a00"), 1.3)
    line("60,48 74,40.5 94,39 110,41", QColor("#fffdf0"), 1.6, .9)
    for a in (72, 82, 92):
        line(f"{a},49 {a + 2},45 {a + 7},41", dragon_tone(O, 5), 1, .6)
    dragon_horn(p, "113,33 119,14 140,2 172,7 214,-3", 9.5, 1)
    piece("99,42! 101,31 112,27 124,31 129,43! 114,39", dragon_shade((104, 28), (122, 42), G, 22, 7), dark, 1.2)     # the brow bone that holds it
    piece("84,33! 90,20 97,31! 92,36", dragon_shade((84, 22), (97, 36), ("#1c0838", "#4b1d8f", "#8b4be0", "#c79bff", "#f4e6ff"), 23, 15, 5), QColor("#160528"), 1.1)
    line("9,51 21,45 34,49 46,52 58,48 70,38 83,33", dragon_tone(G, 24), 1.5, .85)
    dragon_lock(p, "19,67 0,74 -9,92 -1,110 -7,132", 2.7, O, 17, .75)


def dragon_body(p, lit):
    """The body: a tube seen from the side that rolls over where it climbs to the neck. lit: how much of it is gold."""
    path = QPainterPath(QPointF(17, 115))
    path.cubicTo(40, 101, 66, 106, 96, 111)
    path.cubicTo(130, 117, 156, 104, 190, 109)
    path.cubicTo(226, 115, 250, 114, 276, 114.3)
    path.cubicTo(321, 114, 315, 84, 313, 70)
    path.cubicTo(311, 50, 300, 42, 276, 42)
    length, at, s = path.length(), [], 0
    while s < length:                                        # the stations, closer together where the body is thin
        k = s / length
        q, a = path.pointAtPercent(k), math.radians(path.angleAtPercent(k))
        r = .6 + 8.2 * min(k / .42, 1) ** .7
        turn = min(max((k - .66) / .2, 0), 1)
        at.append((k, q.x(), q.y(), math.cos(a), -math.sin(a), r, -70 + 145 * turn * turn * (3 - 2 * turn)))
        s += 1 + r * .42
    dragon_tube(p, at, lit)


def dragon_frame(p, H, W, locked):
    """A bevelled band with round medallions, like the golden rings around the fruit."""
    ramp = ("#06251c", "#0f6b50", "#35b88e", "#8ff5d6", "#f0fffa") if locked else DRAGON_GOLD
    rim = QPainterPath()
    rim.addRoundedRect(QRectF(2.6, 2.6, W - 5.2, H - 5.2), 6, 6)
    p.setBrush(Qt.NoBrush)
    for w, a, b in ((4, 0, 0), (2.6, 17, 7), (1, 24, 13)):
        p.setPen(QPen(dragon_shade((0, 0), (W * .5, H * 1.6), ramp, a, b, a * .8), w))
        p.drawPath(rim)
    for x, y in ((9, 9), (9, H - 9), (W - 9, H - 9)):       # medallions, with swooshes of energy along the frame
        sx, sy = 1 if x < W / 2 else -1, 1 if y < H / 2 else -1
        for ex, ey in ((70, -4), (-4, 44))[y > 9:1 if x > 9 and H < 140 else 2]:
            far = ex > ey
            curve = QPainterPath(QPointF(x + sx * (5 if far else 2), y + sy * (2 if far else 5)))
            curve.quadTo(x + sx * (26 if far else 3), y + sy * (3 if far else 20), x + sx * ex, y + sy * ey)
            p.setPen(QPen(dragon_tone(ramp, 1), .9))
            p.setBrush(dragon_tone(ramp, 19))
            p.drawPolygon(dragon_taper(curve, 1.9, 20)[1])
        for r, a, b in ((7.3, 0, 0), (6.6, 24, 13), (4.5, 1, 0), (2.5, 24, 17)):
            p.setPen(Qt.NoPen)
            p.setBrush(dragon_shade((x - r, y - r), (x + r, y + r), ramp, a, b))
            p.drawEllipse(QPointF(x, y), r, r)


def dragon(p, t, v, locked, opacity, W):
    H, part = height(v), v["part"]
    step = -1 if part is None else min(int(part * 60 + .5), 60) if part < 1 else 60

    def back(q):
        shape = QPainterPath()
        shape.addRoundedRect(QRectF(1.5, 1.5, W - 3, H - 3), 7, 7)
        q.fillPath(shape, t.deep)
        g = QRadialGradient(QPointF(262, 56), 120)
        g.setColorAt(0, QColor("#12503d"))
        g.setColorAt(.5, fade(QColor("#0c3326"), .8))
        g.setColorAt(1, fade(t.deep, 0))
        q.fillPath(shape, g)

    def head(q):
        q.translate(216, 7)
        q.scale(.47, .47)
        dragon_head(q)
    p.setOpacity(opacity / 100)
    kept(p, ("dragon", H), W, H, back)
    p.setOpacity(1)
    kept(p, ("dragon frame", H, locked), W, H, lambda q: dragon_frame(q, H, W, locked))
    kept(p, ("dragon body", step), W, 128, lambda q: dragon_body(q, step / 60))
    kept(p, "dragon head", W, 128, head)

    def write(a, b):
        words(p, 262, 88, v["level"], font(25 if len(v["level"]) < 4 else 23, QFont.Black, family=BOOK), a.sail, None, None, .5)
        words(p, 262, 99.5, v["percent"], font(11.5, QFont.Bold, family=BOOK), a.brass, None, None, .5)
        lines(p, a, v, 20, 184, (28, 45, 59, 76, 90), BOOK)
        strip(p, b, v, 22, W - 22, font(11.5, QFont.DemiBold, family=BOOK))
    shadowed(p, t, write)
    if locked:
        padlock(p, 224, 90, t.foam)


# what lines() shows, for keys: its halos cost more than all the art, so Portal and Ice keep the finished block
PORTAL_TEXT = "head speed goal here next live move tip".split()


def portal_mix(a, b, k, alpha=1):
    """The colour k of the way from a to b. Ice uses it too."""
    a, b = QColor(a), QColor(b)
    return QColor.fromRgbF(*(m + (n - m) * min(max(k, 0), 1) for m, n in zip(a.getRgbF()[:3], b.getRgbF()[:3])), alpha)


def portal_glow(p, path, color, widths, alpha):
    """Light round a line: the same stroke, wide and faint to narrow and strong."""
    p.setBrush(Qt.NoBrush)
    for w in widths:
        p.setPen(QPen(fade(color, alpha), w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(path)


def portal_facets(p, outer, inner, seed, rough=.12):
    """The cut faces between two outlines with the same number of corners, lit from the upper left."""
    r, n = random.Random(seed), len(outer)
    for i in range(n):
        a, b, c, d = outer[i], outer[(i + 1) % n], inner[(i + 1) % n], inner[i]
        long = math.hypot(b[0] - a[0], b[1] - a[1]) or 1
        nx, ny = (b[1] - a[1]) / long, (a[0] - b[0]) / long   # clockwise outlines, so this points outward
        sun = .5 - .5 * (nx * .5 + ny * .86)
        for tri, k in (((a, b, c), sun), ((a, c, d), sun + r.uniform(-rough, rough))):
            g = QLinearGradient(QPointF(*tri[0]), QPointF(*tri[2]))
            k = k * k * (3 - 2 * k) if 0 < k < 1 else k
            g.setColorAt(0, portal_mix("#0c0d3c", "#7d8cf5", k))
            g.setColorAt(1, portal_mix("#07072a", "#3b3fb4", k))
            p.setPen(QPen(g, .5))
            p.setBrush(g)
            p.drawPath(outline(tri))
        p.setPen(QPen(portal_mix("#1c2070", "#c9d2ff", sun * sun, .9), .5 + .8 * sun))
        p.drawLine(QPointF(*d), QPointF(*a))
        p.drawLine(QPointF(*d), QPointF(*c))


PORTAL = QPointF(267, 70)
PORTAL_SHELL = [(-41, -52), (-4, -57), (33, -53), (54, -30), (59, 8), (48, 42), (24, 54), (-26, 55), (-50, 41), (-58, 6), (-55, -31)]


PORTAL_MIST = ((((186, 126, 7), (198, 120, 9), (213, 112, 12), (228, 113, 10), (242, 124, 9), (292, 122, 10), (306, 113, 11), (319, 107, 8)), .7),
               (((193, 128, 6), (205, 124, 9), (219, 117, 11), (232, 122, 9), (245, 127, 6), (262, 130, 6), (287, 127, 7), (299, 121, 9), (312, 115, 11), (322, 121, 7)), 1))


def portal_mist(p):
    """Cloud rolling round the foot of the shell: a bluer bank behind, a bright one in front, both thinning out downward."""
    for puffs, a in PORTAL_MIST:
        bank = QPainterPath()
        bank.setFillRule(Qt.WindingFill)
        for x, y, r in puffs:
            bank.addEllipse(QPointF(x, y), r, r)
        front = a > .9
        p.fillPath(bank, fade("#a5e6fb" if front else "#2b86d2", a))
        p.setPen(Qt.NoPen)
        for x, y, r in puffs:                                # each puff is a ball: light on top, blue underneath
            g = QRadialGradient(QPointF(x - r * .15, y - r * .35), r * 1.25)
            for at, k in ((0, 1), (.35, .85), (1, 0)):
                g.setColorAt(at, fade("#ffffff" if front else "#6fd0f6", a * k))
            p.setBrush(g)
            p.drawEllipse(QPointF(x, y), r, r)
    for x, y, long in ((150, 121, 34), (172, 124.5, 50), (232, 125, 60), (300, 125, 50)):   # thin wisps along the floor
        g = QLinearGradient(x - long, 0, x + long, 0)
        for at, k in ((0, 0), (.6, .5), (1, 0)):
            g.setColorAt(at, fade("#6fc8f6", k * .8))
        p.setBrush(g)
        p.drawEllipse(QPointF(x, y), long, 1.5)
    p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    sink = QLinearGradient(0, 117, 0, 128)
    sink.setColorAt(0, QColor("#ffffff"))
    sink.setColorAt(1, fade("#ffffff", 0))
    p.fillRect(QRectF(0, 0, 400, 130), sink)


def portal_back(p, t, H, W, locked, opacity):
    """The slab and the fruit: everything that does not move with progress."""
    c = PORTAL
    slab = [(13, 9), (120, 11), (W - 28, 9), (W - 3, 32), (W - 4, H * .6), (W - 3, H - 14), (W - 13, H - 2), (W * .45, H - 3), (11, H - 2),
            (2, H - 13), (4, H * .45), (2, 21)]
    inset = [(x + (4 if x < 9 else -4 if x > W - 9 else 1.5 if x < W / 2 else -1.5), y + (4 if y < 30 else -3 if y > H - 9 else -1)) for x, y in slab]
    shape, bed = outline(slab), QRadialGradient(c, 130)
    bed.setColorAt(.4, QColor("#1b2f86"))
    bed.setColorAt(1, t.deep)
    ground(p, t, shape, opacity, bed)
    p.restore()
    portal_facets(p, slab, inset, 3)
    if locked:
        portal_glow(p, shape, t.foam, (4, 2.6), .35)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(t.foam if locked else QColor("#5d62cf"), 1.6 if locked else .9, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPath(shape)
    p.save()
    p.setClipRect(QRectF(0, 0, W, H))
    p.translate(c)
    portal_fruit(p)
    p.restore()


def portal_ring(p, t, step):
    """The energy that runs round the rift as the level fills."""
    c, r = PORTAL, 44
    p.setPen(QPen(QColor("#28357f"), 3))
    p.setBrush(Qt.NoBrush)
    p.drawEllipse(c, r, r)
    if step:
        arc = QPainterPath()
        box = QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r)
        arc.arcMoveTo(box, 90)
        arc.arcTo(box, 90, -6 * step)
        portal_glow(p, arc, QColor("#19c8ff"), (10, 7.5, 5.5), .2)
        portal_glow(p, arc, QColor("#3fe6ff"), (3.6,), 1)
        portal_glow(p, arc, QColor("#eaffff"), (1.5,), 1)
        if step < 60:
            q = arc.currentPosition()
            flare = QRadialGradient(q, 7)
            for at, a in ((0, 1), (.3, .9), (.5, .35), (1, 0)):
                flare.setColorAt(at, fade("#ffffff" if at < .4 else "#6ff0ff", a))
            p.fillRect(QRectF(q.x() - 7, q.y() - 7, 14, 14), flare)


def portal(p, t, v, locked, opacity, W):
    H, part, c = height(v), v["part"], PORTAL
    kept(p, ("portal", locked, opacity), W, H, lambda q: portal_back(q, t, H, W, locked, opacity))
    step = 0 if part is None else round(part * 60) if part >= 1 else min(int(part * 60) + 1, 59) if part else 0
    kept(p, ("portal ring", step), W, 128, lambda q: portal_ring(q, t, step))
    kept(p, "portal mist", W, 128, portal_mist)
    words(p, c.x(), c.y() + 9, v["level"], font(28 if len(v["level"]) < 4 else 23, QFont.Black), t.sail, None, fade("#02031a", .8), .5)
    words(p, c.x(), c.y() + 23, v["percent"], font(11.5, QFont.Bold), t.foam, None, t.deep, .5)
    if locked:
        padlock(p, c.x() - 4.5, c.y() - 28, t.foam)
    kept(p, ("portal text", *(v[k] for k in PORTAL_TEXT)), W, 128, lambda q: lines(q, t, v, 15, 186, (34, 52, 67, 89, 105)))
    strip(p, t, v, 17, W - 17, font(11.5), t.deep)


def ice_facet(p, pts, a, b, start, end):
    g = QLinearGradient(QPointF(*start), QPointF(*end))
    g.setColorAt(0, QColor(a))
    g.setColorAt(1, QColor(b))
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawPath(outline(pts))


def ice_spike(p, a, root, tip, wide, grown):
    """One crystal of the crown, split by its ridge into a lit and a shaded face. grown: 0 a faint ghost of itself, 1 solid."""
    u, n = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
    at = lambda r, s: (u[0] * r + n[0] * s, u[1] * r + n[1] * s)
    sun = n[0] * .5 + n[1] * .86                             # below 0 the far side of the ridge faces the light
    for size, ghost in ((tip - 3, True), (root + (tip - root) * (.45 + .55 * grown), False)):
        if ghost and grown == 1 or not ghost and not grown:
            continue
        neck = root + (size - root) * .55
        for s in (-1, 1):
            k = .5 + .5 * sun * -s
            pair = ((portal_mix("#5a9cc6", "#a8d8ee", k, .5), portal_mix("#7db8da", "#d5effa", k, .4)) if ghost else
                    (portal_mix("#0b57a8", "#7fd4fd", k), portal_mix("#55b6f0", "#ffffff", k)))
            ice_facet(p, [at(root, 0), at(root, s * wide), at(neck, s * wide * .86), at(size, 0)], *pair, at(root, 0), at(size, 0))
        if ghost:
            p.setPen(QPen(QColor("#6aa9cd"), .6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPolyline(QPolygonF([QPointF(*q) for q in (at(root, -wide), at(neck, -wide * .86), at(size, 0), at(neck, wide * .86), at(root, wide))]))
            continue
        p.setPen(QPen(fade("#ffffff", .95), .8))
        p.drawLine(QPointF(*at(root + 3, 0)), QPointF(*at(size - 1, 0)))
        p.setPen(QPen(QColor("#0b4a90"), .8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        s = 1 if sun > 0 else -1                             # only the shaded side gets a contour
        p.drawPolyline(QPolygonF([QPointF(*at(root, s * wide)), QPointF(*at(neck, s * wide * .86)), QPointF(*at(size, 0))]))


ICE = QPointF(64, 67)
ICE_SPIKES = (45, 55, 41, 50, 54, 40, 52, 43, 55, 41, 57, 45, 60, 42, 56, 47, 60, 43, 54, 60)   # longest on the left


def ice_crown(p, t, step):
    """Crystals round a core of deep ice. They freeze on clockwise from the top."""
    p.save()
    p.translate(ICE)
    r, n, spikes = random.Random(6), len(ICE_SPIKES), []
    for i, far in enumerate(ICE_SPIKES):
        a = math.radians((i + .5) * 360 / n - 90 + r.uniform(-4, 4))
        spikes.append((i, a, far, 4.6 + (far - 40) * .2))
    for i, a, far, wide in sorted(spikes, key=lambda s: -s[2]):   # long ones behind
        grown = min(max(step / 60 * n - i, 0), 1)
        ice_spike(p, a, 24, far, wide, grown)
    rim = [(32 * math.cos(a) * k, 32 * math.sin(a) * k) for a, k in ((math.radians(d), k) for d, k in (
        (-112, 1), (-64, 1.03), (-22, .99), (18, 1.04), (58, 1), (97, 1.02), (138, .99), (176, 1.03), (-148, 1)))]
    table = [(x * .83, y * .83) for x, y in rim]
    for i in range(9):
        a, b, c, d = rim[i], rim[(i + 1) % 9], table[(i + 1) % 9], table[i]
        sun = .5 - .5 * ((a[0] + b[0]) * .5 + (a[1] + b[1]) * .86) / 64
        ice_facet(p, [a, b, c, d], portal_mix("#0a4a8c", "#ffffff", sun), portal_mix("#1f7fcb", "#a6e3ff", sun), a, c)
        p.setPen(QPen(fade("#ffffff", .25 + .6 * sun), .8))
        p.drawLine(QPointF(*a), QPointF(*d))
    face = outline(table)
    deep = QLinearGradient(-16, -26, 14, 26)
    for at, color in ((0, "#2a86cc"), (.35, "#0f5a9e"), (.75, "#0a4681"), (1, "#1c7cc0")):
        deep.setColorAt(at, QColor(color))
    p.fillPath(face, deep)
    p.save()
    p.setClipPath(face, Qt.IntersectClip)
    for pts, a in (([(-30, -26), (-4, -30), (-26, 4)], .3), ([(30, 8), (30, 30), (2, 30)], .16), ([(30, 16), (26, 30), (12, 28)], .2)):
        p.fillPath(outline(pts), fade("#d6f4ff", a))         # planes inside the ice
    p.setBrush(Qt.NoBrush)
    for x, y, s in ((18, -14, 1.5), (14.5, -18, .9), (20.5, -9.5, .7), (-20, -7, .8)):
        p.setPen(QPen(fade("#e8faff", .75), .6))
        p.drawEllipse(QPointF(x, y), s, s)
    p.restore()
    p.setPen(QPen(fade("#eafaff", .85), .8))
    p.setBrush(Qt.NoBrush)
    p.drawPath(face)
    cap = ice_soft([(-32, -19), (-27, -27), (-15, -33), (0, -34), (13, -32), (20, -25), (19, -20), (14, -23), (8, -25), (4, -22), (0, -25), (-8, -26), (-12, -20), (-16, -23), (-22, -20), (-26, -11), (-29, -14)])
    ice_snow(p, cap, -34, -15)
    p.restore()


def ice_soft(points):
    """A closed shape with every corner rounded off."""
    path, pts = QPainterPath(), [QPointF(*q) for q in points]
    path.moveTo((pts[-1] + pts[0]) / 2)
    for a, b in zip(pts, pts[1:] + pts[:1]):
        path.quadTo(a, (a + b) / 2)
    return path


def ice_snow(p, snow, top, foot):
    p.fillPath(snow.translated(.6, 2), fade("#0b4a90", .45))  # its shadow on the ice
    g = QLinearGradient(0, top, 0, foot)
    for at, color in ((0, "#ffffff"), (.55, "#f1fbff"), (1, "#a3d6f3")):
        g.setColorAt(at, QColor(color))
    p.fillPath(snow, g)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor("#8cc6ea"), .6))
    p.drawPath(snow)


def ice_icicle(p, x, y, wide, long):
    ice_facet(p, [(x - wide, y), (x, y), (x + wide * .1, y + long)], "#ffffff", "#bfeaff", (x, y), (x, y + long))
    ice_facet(p, [(x, y), (x + wide, y), (x + wide * .1, y + long)], "#8fd3f7", "#3f9fe0", (x, y), (x, y + long))


def ice_fern(p, x, y, turn, long, a):
    """A frost feather."""
    p.save()
    p.translate(x, y)
    p.rotate(turn)
    p.setPen(QPen(fade("#ffffff", a), .9, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(0, 0), QPointF(long, 0))
    p.setPen(QPen(fade("#ffffff", a), .6, Qt.SolidLine, Qt.RoundCap))
    for i in range(1, int(long / 3)):
        s = (long - i * 3) * .45
        for side in (-1, 1):
            p.drawLine(QPointF(i * 3, 0), QPointF(i * 3 + s * .6, side * s))
    p.restore()


def ice_back(p, t, H, W, locked, opacity):
    """The slab of ice with its milky window, the snow and the icicles."""
    slab = [(40, 11), (150, 10), (W - 14, 11), (W - 3, 22), (W - 5, H * .55), (W - 3, H - 12), (W - 12, H - 3), (W * .6, H - 2), (12, H - 3), (3, H - 9), (5, 117), (22, 104)]
    pane = [(44, 18), (150, 17), (W - 18, 18), (W - 10, 27), (W - 11, H * .55), (W - 10, H - 16), (W - 17, H - 7), (W * .6, H - 6), (16, H - 7), (10, H - 11), (11, 121), (28, 108)]
    shape, window = outline(slab), outline(pane)
    milk = QLinearGradient(0, 10, W * .3, H)
    milk.setColorAt(0, QColor("#dcf4ff"))
    milk.setColorAt(1, t.deep)
    ground(p, t, shape, opacity, milk)
    portal_glow(p, window, QColor("#ffffff"), range(3, 32, 2), .045)   # the window is frosted towards its edge
    gloom = QRadialGradient(ICE + QPointF(4, 7), 66)         # what the crown takes from the light behind it
    gloom.setColorAt(.4, fade("#0f5cab", .5))
    gloom.setColorAt(1, fade("#0f5cab", 0))
    p.fillPath(shape, gloom)
    r, n = random.Random(2), len(slab)
    for i in range(n):                                       # the thick clear edge
        a, b, c, d = slab[i], slab[(i + 1) % n], pane[(i + 1) % n], pane[i]
        long = math.hypot(b[0] - a[0], b[1] - a[1])
        sun = .5 - .5 * ((b[1] - a[1]) * .5 + (a[0] - b[0]) * .86) / long
        for tri, k in (((a, b, c), sun), ((a, c, d), sun + r.uniform(-.25, .1))):
                ice_facet(p, tri, portal_mix("#0f5cab", "#7fd2fb", k), portal_mix("#3ba3e8", "#d8f4ff", k), tri[0], tri[2])
        p.setPen(QPen(fade("#ffffff", .8), .7))
        p.drawLine(QPointF(*a), QPointF(*d))
    for x, y, s in ((W - 7, 62, 1.5), (W - 8, 68, .9), (W - 6.5, 80, 1.1), (W - 7.5, 47, .8), (16, H - 5, 1), (70, H - 4.7, 1.1), (78, H - 4.5, .7)):
        p.setPen(QPen(fade("#ffffff", .9), .6))              # trapped air
        p.setBrush(fade("#0f5cab", .35))
        p.drawEllipse(QPointF(x, y), s, s)
    p.setPen(Qt.NoPen)
    chip = outline([(W, H - 40), (W - 12, H - 31), (W - 9, H - 22), (W - 20, H - 17), (W - 27, H - 6), (W - 38, H), (W, H)])
    p.fillPath(chip, fade("#ffffff", .55))                   # the corner that took the knock
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(fade("#ffffff", .95), .9))
    p.drawPath(chip)
    p.setPen(QPen(QColor("#3f9fe0"), .7))
    for pts in (((W - 3, H - 30), (W - 7, H - 22), (W - 5, H - 15), (W - 12, H - 9)), ((W - 7, H - 22), (W - 14, H - 16)), ((W - 12, H - 9), (W - 22, H - 5))):
        p.drawPolyline(QPolygonF([QPointF(*q) for q in pts]))
    for x, y, turn, long in ((W - 11, 26, 105, 26), (W - 11, 26, 140, 20), (W - 11, 26, 75, 14)):
        ice_fern(p, x, y, turn, long, .65)
    p.restore()
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(t.foam if locked else QColor("#2b7fc4"), 2.2 if locked else .9, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPath(shape)
    for x, wide, long in ((W - 12, 3.4, 20), (W - 18, 2.6, 12), (W - 23.5, 2.8, 16), (W - 30, 2, 7), (W - 46, 1.8, 5), (233, 1.7, 5), (181, 1.6, 4.5), (153, 1.8, 6), (116, 2.2, 8), (110.5, 1.8, 5)):
        ice_icicle(p, x, 13, wide, long)
    top = [(32, 12), (35, 6), (48, 5), (62, 2.5), (82, 3), (98, 6.5), (116, 7), (134, 3.5), (156, 2), (176, 4.5), (200, 7.5), (222, 6.5), (240, 3), (262, 1.5), (284, 3.5), (302, 2), (318, 2.5), (W - 1, 10)]
    under = [(W - 1, 19), (W - 5, 25), (W - 9, 20), (W - 15, 21), (W - 21, 16), (W - 32, 20), (W - 41, 15), (W - 52, 13), (W - 66, 16), (W - 76, 12.5), (W - 94, 12), (224, 13.5), (214, 12), (202, 18), (194, 16.5), (188, 12),
             (172, 12.5), (158, 11.5), (146, 15), (139, 20), (132, 19), (126, 13), (110, 12), (98, 14), (90, 12), (76, 16), (66, 19), (58, 14), (48, 15), (43, 21), (37, 20)]
    snow = ice_soft(top + under)
    ice_snow(p, snow, 3, 18)


def ice(p, t, v, locked, opacity, W):
    H, part = height(v), v["part"]
    kept(p, ("ice", locked, opacity), W, H, lambda q: ice_back(q, t, H, W, locked, opacity))
    step = 0 if part is None else round(part * 60) if part >= 1 else min(int(part * 60) + 1, 59) if part else 0
    kept(p, ("ice crown", step), W, 128, lambda q: ice_crown(q, t, step))
    white = QColor("#ffffff")
    words(p, ICE.x(), ICE.y() + 8, v["level"], font(25 if len(v["level"]) < 4 else 19, QFont.Black), white, None, None, .5)
    words(p, ICE.x(), ICE.y() + 20, v["percent"], font(11, QFont.Bold), QColor("#cdf2ff"), None, None, .5)
    kept(p, ("ice text", *(v[k] for k in PORTAL_TEXT)), W, 128, lambda q: lines(q, t, v, 131, W - 131 - 16, (37, 54, 68, 89, 104)))
    if locked:
        padlock(p, ICE.x() - 7, ICE.y() - 33.5, t.foam)
    strip(p, t, v, 21, W - 21, font(11.5, QFont.DemiBold), t.deep)


# Magma and Venom are lit from height maps: grey pictures that Qt blurs, adds and recolours quickly, a pixel loop would not.
def relief_map(W, H, k, draw, back=0):
    """A grey picture in device pixels; draw(painter) works in panel units."""
    m = QImage(math.ceil(W * k), math.ceil(H * k), QImage.Format_Grayscale8)
    m.fill(QColor(back, back, back))
    q = QPainter(m)
    q.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    q.scale(k, k)
    draw(q)
    q.end()
    return m


def relief_noise(W, H, k, cells, seed):
    """Soft grey noise, the sum of one layer for each (cell size, strength)."""
    r = random.Random(seed)

    def layers(q):
        for cell, strength in cells:
            w, h = math.ceil(W / cell) + 1, math.ceil(H / cell) + 1
            dots = r.randbytes(w * h)                        # named, as QImage only borrows it
            q.setOpacity(strength)
            q.drawImage(QRectF(0, 0, w * cell, h * cell), QImage(dots, w, h, w, QImage.Format_Grayscale8))
    return relief_map(W, H, k, layers, 128)


def relief_heap(q, path, steps):
    """Heights from the distance to an outline: steps are (distance, grey), farthest first."""
    for far, grey in steps:
        q.strokePath(path, QPen(QColor(grey, grey, grey), 2 * far, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))


def relief_curve(m, curve):
    """The picture with every grey changed by curve(grey)."""
    dots = m.constBits().tobytes().translate(bytes(min(max(round(curve(i)), 0), 255) for i in range(256)))
    return QImage(dots, m.width(), m.height(), m.bytesPerLine(), QImage.Format_Grayscale8).copy()


def relief_light(m, W, H, k, shift):
    """Light from the top left on a height map: 128 is flat, brighter faces the light."""
    def draw(q):
        q.drawImage(QRectF(-shift, -shift, W, H), m)
        flip = m.copy()
        flip.invertPixels()
        q.setOpacity(.5)
        q.drawImage(QRectF(shift, shift, W, H), flip)
    return relief_map(W, H, k, draw)


def relief_soft(m, size):
    """A blur, by making the picture smaller and large again."""
    for n in (size, max(size / 2, 1.01)):
        small = m.scaled(max(round(m.width() / n), 1), max(round(m.height() / n), 1), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        m = small.scaled(m.width(), m.height(), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    return m.convertToFormat(QImage.Format_Grayscale8)       # scaling may hand back a colour picture


def relief_ink(m, k, stops):
    """A grey picture as a brush, its greys turned into the colours of stops: (grey, colour) from 0 to 255."""
    table, stops = [], [(g, QColor(c)) for g, c in stops]
    for (a, c), (b, d) in zip(stops, stops[1:]):
        table += [QColor.fromRgbF(*(x + (y - x) * i / (b - a) for x, y in zip(c.getRgbF(), d.getRgbF()))).rgba() for i in range(b - a)]
    ink = QImage(m.constBits(), m.width(), m.height(), m.bytesPerLine(), QImage.Format_Indexed8)    # borrows m's dots
    ink.setColorTable(table + [stops[-1][1].rgba()])
    brush = QBrush(ink.convertToFormat(QImage.Format_ARGB32_Premultiplied))
    brush.setTransform(QTransform.fromScale(1 / k, 1 / k))
    return brush


def magma_chip(points, r, rough=.9, step=5):
    """A closed outline with the chipped sides of broken rock."""
    out = []
    for (x, y), (a, b) in zip(points, points[1:] + points[:1]):
        n = max(round(math.hypot(a - x, b - y) / step), 1)
        out += [(x + (a - x) * i / n + r.uniform(-rough, rough), y + (b - y) * i / n + r.uniform(-rough, rough)) for i in range(n)]
    return outline(out)


MAGMA_AT = QPointF(271, 64)


@lru_cache(8)
def magma_rock(W, H):
    """The panel's outline, all its rock, the slab for the number, and the gaps the lava shows in."""
    r, cx, cy = random.Random(5), MAGMA_AT.x(), MAGMA_AT.y()

    def ring(a, b, n, rough):
        spots = [(2 * math.pi * i / n, r.uniform(1 - rough, 1 + rough)) for i in range(n)]
        return [(cx + a * s * math.copysign(abs(math.sin(i)) ** .8, math.sin(i)), cy - b * s * math.copysign(abs(math.cos(i)) ** .8, math.cos(i)))
                for i, s in spots]

    def crack(x, y, angle, size, wide, thin):
        """A bent wedge from (x, y), angle clockwise from the top."""
        a, left, right = math.radians(angle), [], []
        for i in range(6):
            w, off, d = (wide + (thin - wide) * i / 5) / 2, r.uniform(-1.6, 1.6) * (i > 0), size * i / 5
            px, py = x + d * math.sin(a) + off * math.cos(a), y - d * math.cos(a) + off * math.sin(a)
            left.append((px + w * math.cos(a), py + w * math.sin(a)))
            right.append((px - w * math.cos(a), py - w * math.sin(a)))
        return outline(left + right[::-1])
    shape = magma_chip([(11, 3), (64, 1.5), (124, 4), (200, 2), (262, 3.5), (W - 13, 2), (W - 2, 12), (W - 3.5, H * .5), (W - 1.5, H - 15),
                        (W - 11, H - 2), (250, H - 1.5), (186, H - 3), (96, H - 1.5), (40, H - 2.5), (10, H - 1.5), (1.5, H - 13), (4, H * .55), (1.5, 15)], r, .5)
    inner = magma_chip([(15, 9), (70, 7.5), (128, 10), (190, 8), (W - 15, 9), (W - 8, 16), (W - 9, H - 14), (W - 14, H - 6.3),
                        (150, H - 6), (16, H - 6.3), (9, H - 14), (10, 60), (8, 16)], r, .5)
    rim = magma_chip([(232, 4), (W, 4), (W, 122), (300, 125), (262, 123), (236, 124), (219, 108), (212, 86), (209, 62), (213, 38), (221, 18)], r, 1.2)
    slab = magma_chip(ring(38, 32, 12, .03), r, .6)
    moat = magma_chip(ring(50.5, 48.5, 15, .035), r, 1)
    dam = magma_chip([(260, 8), (274, 8), (272, 36), (263, 36)], r, .8)
    gaps = QPainterPath()
    gaps.setFillRule(Qt.WindingFill)
    for angle, size, wide in ((34, 50, 6), (72, 40, 4), (112, 40, 5), (148, 44, 6), (196, 30, 4), (233, 21, 5.5), (262, 15, 3.5), (287, 16, 5), (322, 22, 5)):
        a = math.radians(angle)
        gaps.addPath(crack(cx + 46 * math.sin(a), cy - 45 * math.cos(a), angle, size, wide, .9 if angle < 180 else .1))
    for x in (52, 116, 176):
        gaps.addPath(crack(x, -1, 180 + r.uniform(-32, 32), 15, 3.6, 3))
    for x in (34, 95, 158):
        gaps.addPath(crack(x, H + 1, r.uniform(-32, 32), 12, 3.6, 3))
    for y in (.32, .74):
        gaps.addPath(crack(-1, H * y, 90 + r.uniform(-28, 28), 14, 3.6, 3))
    if H > 150:
        gaps.addPath(crack(W + 1, H - 30, 262, 13, 3.6, 3))
    flakes = QPainterPath()
    for angle in (20, 55, 63, 97, 128, 163, 181, 215, 249, 262, 303, 335):       # crust afloat on the lava
        a, s = math.radians(angle + r.uniform(-4, 4)), r.uniform(1.6, 4.4)
        x, y = cx + 44 * math.sin(a), cy - 40.5 * math.cos(a)
        flakes.addPath(magma_chip([(x + s * r.uniform(.8, 1.5) * math.cos(j), y + s * r.uniform(.7, 1.2) * math.sin(j)) for j in range(6)], r, .2))
    body = shape.subtracted(inner).united(rim.intersected(shape))
    rock = body.subtracted(moat.united(gaps)).united(slab).united(dam.intersected(shape)).united(flakes)
    hair = QPainterPath()                                    # fine dry cracks
    for x, y, angle in ((222, 46, 200), (216, 84, 20), (232, 110, 250), (246, 14, 120), (290, 9, 80), (322, 34, 200), (323, 88, 160),
                        (286, 118, 80), (76, 4, 170), (136, 5, 200), (5, H * .5, 80), (60, H - 3, 20), (170, H - 3, 340)):
        hair.moveTo(x, y)
        for i in range(4):
            a = math.radians(angle + r.uniform(-50, 50))
            x, y = x + 3.2 * math.sin(a), y - 3.2 * math.cos(a)
            hair.lineTo(x, y)
    return shape, rock, slab, moat.united(gaps).intersected(body), hair


def magma_ground(q, t, W, H):
    k = q.deviceTransform().m11()
    shape = magma_rock(W, H)[0]
    rough = relief_light(relief_noise(W, H, k, ((14, .6), (5, .4), (2, .25)), 3), W, H, k, .8)
    q.fillPath(shape, t.deep)
    q.fillPath(shape, relief_ink(rough, k, ((0, "#90000000"), (118, "#00000000"), (132, "#00604a40"), (255, "#a0604a40"))))


@lru_cache(4)
def magma_relief(W, H, k):
    """What no progress changes: the noise, the heat from bank to midstream, and the lit rock."""
    shape, rock, slab, gaps, hair = magma_rock(W, H)
    noise, grit = relief_noise(W, H, k, ((9, .55), (4, .4), (1.6, .3)), 8), relief_noise(W, H, k, ((5, .4), (2, .5), (1, .4)), 2)

    def heat(q):
        relief_heap(q, rock, ((6.5, 236), (4.6, 214), (3, 190), (1.9, 160), (.9, 118)))
        q.setCompositionMode(QPainter.CompositionMode_Overlay)
        q.setOpacity(.8)
        q.drawImage(QRectF(0, 0, W, H), noise)

    def heights(q):
        q.fillPath(rock, QColor(205, 205, 205))
        relief_heap(q, rock, ((3.4, 192), (2.3, 166), (1.3, 120), (.6, 60)))
        q.strokePath(hair, QPen(QColor(90, 90, 90), .8))
        q.setOpacity(.26)
        q.drawImage(QRectF(0, 0, W, H), grit)
    stone = relief_ink(relief_light(relief_map(W, H, k, heights), W, H, k, .6), k, (
        (0, "#000000"), (80, "#0b0706"), (122, "#1d1614"), (134, "#2b221f"), (160, "#6b584d"), (195, "#b09580"), (255, "#f2dcc8")))
    return noise, relief_map(W, H, k, heat, 246), stone


def magma_art(q, t, W, H, step, locked):
    k, black = q.deviceTransform().m11(), QColor(0, 0, 0)
    shape, rock, slab, gaps, hair = magma_rock(W, H)
    noise, heat, stone = magma_relief(W, H, k)
    hero = QRectF(205, 0, W - 205, 127)

    def front(q):                                            # how far the lava has come, with a ragged end
        if step:
            turn, end = QConicalGradient(MAGMA_AT, 90), 1 - (.03 + .93 * step / 60)
            for at, grey in ((0, 0), (max(end - .03, 0), 0), (end + .025, 255), (1, 255)):
                turn.setColorAt(at, QColor(grey, grey, grey))
            q.fillRect(hero, turn)
            if step < 60:
                q.setOpacity(.4)
                q.drawImage(QRectF(0, 0, W, H), noise)
    come = relief_curve(relief_map(W, H, k, front), lambda i: (i - 92) * 3.4)
    crust = relief_curve(noise, lambda i: 32 + 82 * max(1 - abs(i - 126) / 7, 0))      # cooled skin, still red in its cracks

    def melt(q):
        q.setClipRect(hero)
        q.drawImage(QRectF(0, 0, W, H), crust)
        q.setCompositionMode(QPainter.CompositionMode_Lighten)
        q.drawImage(QRectF(0, 0, W, H), come)
        q.setClipping(False)
        q.setCompositionMode(QPainter.CompositionMode_Multiply)
        q.drawImage(QRectF(0, 0, W, H), heat)
        q.setCompositionMode(QPainter.CompositionMode_SourceOver)
        hole = QPainterPath()
        hole.addRect(QRectF(0, 0, W, H))
        q.fillPath(hole.subtracted(gaps), black)
        q.fillPath(rock, black)
    fire = relief_map(W, H, k, melt, 205)
    wide, near = (relief_ink(relief_soft(fire, size * k), k, (
        (0, "#00ff4a08"), (40, fade("#ff4a08", .12 * a)), (130, fade("#ff6a14", .7 * a)), (255, fade("#ffb040", a)))) for size, a in ((11, .6), (3, .75)))
    q.fillPath(shape, wide)
    q.fillPath(gaps, relief_ink(fire, k, ((0, "#0c0403"), (38, "#2a0906"), (70, "#5d0d05"), (112, "#b81f07"), (152, "#ee450a"), (186, "#ff8410"),
                                          (218, "#ffc22a"), (238, "#ffe468"), (255, "#fffbd8"))))

    q.fillPath(rock, stone)
    q.save()
    q.setClipPath(rock)
    q.strokePath(hair, QPen(fade(black, .8), .8))
    q.restore()
    face = QRadialGradient(MAGMA_AT, 38)                     # a worn, calm middle for the number
    for at, a in ((0, .95), (.7, .85), (1, 0)):
        face.setColorAt(at, fade(t.deep, a))
    q.fillPath(slab, face)
    q.fillPath(rock, wide)                                   # the heat on the rock around
    q.fillPath(rock, near)
    q.setClipPath(shape)
    q.strokePath(shape, QPen(t.foam if locked else fade("#ffb890", .2), 3.6 if locked else 1))


def magma(p, t, v, locked, opacity, W):
    H, part = height(v), v["part"]
    step = part if part is None else int(min(part, 1) * 60)
    p.setOpacity(opacity / 100)
    kept(p, ("magma ground", H), W, H, lambda q: magma_ground(q, t, W, H))
    p.setOpacity(1)
    kept(p, ("magma", H, step, locked), W, H, lambda q: magma_art(q, t, W, H, step, locked))
    size = font(29 if len(v["level"]) < 4 else 25, QFont.Black)
    words(p, 271, 71, v["level"], size, QColor("#000000"), None, None, .5)
    words(p, 271, 72, v["level"], size, t.sail, None, None, .5)
    words(p, 271, 86, v["percent"], font(11.5, QFont.Bold), t.brass, None, None, .5)
    if locked:
        padlock(p, 311.5, 12, t.foam)
    lines(p, t, v, 18, 184, (32, 50, 65, 89, 105), big=17)
    strip(p, t, v, 18, W - 18, font(11.5, QFont.DemiBold), t.deep)


def sheen(x0, y0, x1, y1, *stops):
    """A gradient from one point to another, its colours evenly spread."""
    g = QLinearGradient(x0, y0, x1, y1)
    for i, c in enumerate(stops):
        g.setColorAt(i / (len(stops) - 1), QColor(c))
    return g


def mixed(a, b, n):
    """A colour n of the way from a to b."""
    a, b, n = QColor(a), QColor(b), min(max(n, 0), 1)
    return QColor.fromRgbF(*(x + (y - x) * n for x, y in zip(a.getRgbF(), b.getRgbF())))


def buddha_cloth(p, W, top, low, folds):
    """Draped saffron cloth between two curves (each four points). folds are the heights of its creases, 0 to 1."""
    def curve(n):
        return [QPointF(a[0] + (b[0] - a[0]) * n, a[1] + (b[1] - a[1]) * n) for a, b in zip(top, low)]
    def area(n):
        (a, b, c, d), (e, f, g, h) = curve(n), curve(1)
        path = QPainterPath(a)
        path.cubicTo(b, c, d)
        path.lineTo(h)
        path.cubicTo(g, f, e)
        path.closeSubpath()
        return path
    p.setPen(Qt.NoPen)
    for i in range(4):
        p.fillPath(area(0).translated(0, -i * .8), QColor(30, 6, 0, 36))
    ramp = ("#5c1a02", "#a63d05", "#e26f10", "#ff9b2e", "#ffd07a")
    bounds = (0, *folds, 1)
    for k, (a, b) in enumerate(zip(bounds, bounds[1:])):
        for i in range(10):                                  # each fold rolls from its lit crest into the crease below
            n = i / 10
            lit = (math.sin(math.pi * min(n / .36, 1) / 2) if n < .36 else math.cos(math.pi * (n - .36) / 1.28)) * (3.6 - .7 * k) + .1
            p.fillPath(area(a + (b - a) * n), mixed(ramp[int(lit)], ramp[int(lit) + 1], lit % 1))
    for x in (0, W):                                         # it turns away round the sides of the panel
        p.fillPath(area(0), sheen(x, 0, abs(x - 13), 0, fade("#3a0c00", .75), fade("#3a0c00", 0)))


def buddha_petal(p, x, y, long, wide, turn, lit, face=1.0):
    """One lotus petal: cupped, pale at the tip, warm at the base. lit runs from sleeping bronze to glowing."""
    p.save()
    p.translate(x, y)
    p.rotate(turn)
    path = QPainterPath(QPointF(0, 0))
    path.cubicTo(-wide * .95, -long * .22, -wide * .8, -long * .74, 0, -long)
    path.cubicTo(wide * .8, -long * .74, wide * .95, -long * .22, 0, 0)
    tone = lambda a, b: mixed(mixed("#3a1203", a, face), mixed("#a03a08", b, face), lit)
    p.setBrush(Qt.NoBrush)
    for w in (4, 2.6, 1.4):                                  # the shade it throws on the petals behind
        p.setPen(QPen(fade("#7a1c00", .16), w))
        p.drawPath(path)
    p.setPen(QPen(mixed("#3b1002", "#9a3c06", lit), .45))
    p.setBrush(sheen(0, 0, 0, -long, tone("#5a2206", "#c93404"), tone("#7d3f10", "#f76f14"), tone("#a5682a", "#ffb83f"), tone("#dba95c", "#fffbe4")))
    p.drawPath(path)
    p.setClipPath(path, Qt.IntersectClip)
    p.fillRect(QRectF(-wide, -long, 2 * wide, long), sheen(-wide * .7, 0, wide * .75, 0, fade("#fff6cf", .22), fade("#fff6cf", 0), fade("#a02c00", .5)))
    p.setBrush(Qt.NoBrush)
    for s in (-.42, 0, .42):                                 # veins meet at the base and the tip
        p.setPen(QPen(fade("#8a3503", .25 if s else .4), .45))
        vein = QPainterPath(QPointF(0, 0))
        vein.cubicTo(wide * s, -long * .25, wide * s, -long * .65, 0, -long * .93)
        p.drawPath(vein)
    p.restore()


def buddha_halo(p, t, step):
    """The halo and the lotus: light runs round the engraved ring from left to right while the flower opens."""
    cx, cy, r, part = 64, 60, 52, None if step is None else step / 60
    at = lambda a, d: QPointF(cx + d * math.sin(a), cy - d * math.cos(a))
    p.setPen(Qt.NoPen)
    metal = QConicalGradient(cx, cy, 62)
    for i, c in enumerate(("#fff6c4", "#e0a024", "#8c4f0c", "#d99a22", "#ffe894", "#b87414", "#6f3a08", "#c98a1c", "#ffeeaa", "#a8670f", "#f2bd3e", "#fff6c4")):
        metal.setColorAt(i / 11, QColor(c))
    dark = QConicalGradient(cx, cy, 242)
    for i, c in enumerate(("#ffe28a", "#8a4d0c", "#4a2204", "#8a4d0c", "#ffe28a")):
        dark.setColorAt(i / 4, QColor(c))
    for i in range(4):
        p.setBrush(QColor(20, 5, 0, 40))
        p.drawEllipse(QPointF(cx + .6, cy + 1.2), r + 2.5 - i * .6, r + 2.5 - i * .6)
    p.setBrush(metal)
    p.drawEllipse(QPointF(cx, cy), r, r)
    p.setBrush(dark)
    p.drawEllipse(QPointF(cx, cy), r - 2.6, r - 2.6)
    p.setBrush(QColor("#4b1e04"))
    p.drawEllipse(QPointF(cx, cy), r - 3.5, r - 3.5)
    n, span = 30, math.radians(284)
    if part:
        p.setBrush(Qt.NoBrush)
        for w, c in ((10.4, "#a8480a"), (6, "#e0780f")):
            p.setPen(QPen(QColor(c), w, Qt.SolidLine, Qt.FlatCap))
            p.drawArc(QRectF(cx - r + 8.7, cy - r + 8.7, 2 * r - 17.4, 2 * r - 17.4), round(16 * (90 + 142)), round(-16 * 284 * part))
        p.setPen(Qt.NoPen)
    for i in range(n):                                       # the ring of small petals that takes the light
        a = span * ((i + .5) / n - .5)
        lit = 0 if part is None else min(max(part * n - i, 0), 1)
        leaf = QPainterPath(at(a - .074, r - 14))
        leaf.cubicTo(at(a - .082, r - 8), at(a - .03, r - 6), at(a, r - 4.3))
        leaf.cubicTo(at(a + .03, r - 6), at(a + .082, r - 8), at(a + .074, r - 14))
        leaf.closeSubpath()
        o, e = at(a, r - 14), at(a, r - 4)
        p.fillPath(leaf, sheen(o.x(), o.y(), e.x(), e.y(), mixed("#6e360a", "#ff9a1f", lit), mixed("#8f5418", "#ffe382", lit), mixed("#b57a30", "#fffdf0", lit)))
    p.setBrush(metal)
    p.drawEllipse(QPointF(cx, cy), r - 13.6, r - 13.6)
    well = QRadialGradient(cx, cy + 16, r - 12)
    for i, c in enumerate(("#8a3d08", "#5a2205", "#351203")):
        well.setColorAt(i / 2, QColor(c))
    p.setBrush(well)
    p.drawEllipse(QPointF(cx, cy), r - 15.4, r - 15.4)
    light = QRadialGradient(cx, 104, 46)                     # the opening flower lights the bowl of the halo
    for i, a in enumerate((.75, .4, .12, 0)):
        light.setColorAt(i / 3, fade("#ffc040", a * (part or 0)))
    p.fillRect(QRectF(0, 0, 136, 128), light)
    open_, lit = part or 0, 0 if part is None else .45 + .55 * part ** .5
    spread = .62 + .38 * open_
    x, y = cx, 119
    for row, turns, long, wide, face in ((0, (-68, 68, -46, 46, -23, 23, 0), 33, 9, .72), (1, (-82, 82, -57, 57, -34, 34, -11, 11), 28, 8.6, .88),
                                         (2, (-70, 70, -44, 44, -21, 21, 0), 20, 8, 1)):
        for a in turns:
            buddha_petal(p, x + a * .13 * spread, y - abs(a) * .03, long * (1 + abs(a) * .002), wide, a * spread, lit, face)


def buddha_frame(p, t, H, W, locked):
    """Polished bars of gold round the panel, and the robe drawn over them through its ring."""
    def ring(d, c):
        path = QPainterPath()
        path.addRoundedRect(QRectF(d, d, W - 2 * d, H - 2 * d), c, c)
        return path
    gold = ("#fff8cf", "#f6c64a", "#b06d10", "#ffe48a", "#d8961f", "#7d4408", "#e9ae34", "#fff0a8", "#a8640e", "#5f3005")
    if locked:
        gold = [QColor.fromHsvF(t.foam.hueF(), .85 - .65 * n, .3 + .7 * n) for n in (QColor(c).lightnessF() * 1.3 - .25 for c in gold)]
    p.fillPath(ring(2, 15) - ring(7, 10), sheen(0, 0, W * .8, H * 1.5, *gold))
    p.setBrush(Qt.NoBrush)
    for d, c, pen in ((2.4, 14.6, QPen(QColor("#4a2303"), .8)), (3.4, 13.6, QPen(sheen(0, 0, 0, H, "#fffbe0", fade("#ffe9a0", .2), fade("#ffe9a0", .5)), .9)),
                      (4.9, 12.1, QPen(fade("#5f3005", .55), .6)), (6.6, 10.4, QPen(sheen(0, 0, 0, H, "#4a2303", "#a8640e", "#ffe48a"), .9))):
        p.setPen(pen)
        p.drawPath(ring(d, c))
    for top, low, folds in (
            (((299, 107), (308, 107), (320, 101), (W - 1, 95)), ((299, 118), (310, 126), (322, 127), (W - 1, 125)), (.38,)),
            (((1, 112), (90, 120), (200, 106), (299, 107)), ((1, 122), (90, 126), (220, 124), (299, 117)), (.42, .7)),
            (((1, 93), (40, 113), (130, 119), (252, 117)), ((1, 115), (60, 128), (160, 128), (252, 117)), (.36, .62))):
        buddha_cloth(p, W, top, low, folds)
    p.setBrush(Qt.NoBrush)
    p.setPen(Qt.NoPen)
    p.setBrush(sheen(291, 0, 308, 0, fade("#2a0800", 0), fade("#2a0800", .85), fade("#2a0800", .5)))
    p.drawEllipse(QPointF(299, 112.5), 8, 9)
    p.setBrush(Qt.NoBrush)
    for d, w, c in ((1.3, 5, QColor(40, 10, 0, 110)), (0, 4.6, QColor("#7d4408"))):
        p.setPen(QPen(c, w))
        p.drawEllipse(QPointF(299 + d * .5, 112.5 + d), 8.6, 9.6)
    p.setPen(QPen(sheen(290, 102, 308, 123, "#fffdee", "#ffeeb0", "#d8a23a", "#fff3c0"), 3.2))
    p.drawEllipse(QPointF(299, 112.5), 8.6, 9.6)


def buddha(p, t, v, locked, opacity, W):
    H, part = height(v), v["part"]
    step = None if part is None else round(part * 60)
    shape = QPainterPath()
    shape.addRoundedRect(QRectF(4, 4, W - 8, H - 8), 13, 13)
    ground(p, t, shape, opacity, sheen(0, 0, 0, H, t.hull, t.deep, t.deep))
    halo = QRadialGradient(64, 60, 112)
    for i, a in enumerate((.5, .32, .1, 0)):
        halo.setColorAt(i / 3, fade("#ffb52e", a))
    p.fillRect(QRectF(0, 0, 200, H), halo)
    p.restore()
    kept(p, ("buddha frame", locked), W, H, lambda q: buddha_frame(q, t, H, W, locked))
    kept(p, ("buddha halo", step), 136, 128, lambda q: buddha_halo(q, t, step))
    words(p, 64, 62, v["level"], font(28 if len(v["level"]) < 4 else 24, QFont.Black, family=BOOK), t.sail, None, None, .5)
    words(p, 64, 77, v["percent"], font(13, QFont.Bold, family=BOOK), t.brass, None, None, .5)
    if locked:
        padlock(p, W - 21, 13, t.foam)
    said = tuple(v[k] for k in ("head", "speed", "goal", "here", "next", "live", "move", "tip"))
    kept(p, ("buddha words", locked, said), W, 128, lambda q: lines(q, t, v, 130, W - 130 - (24 if locked else 18), (29, 46, 60, 79, 94), BOOK))
    strip(p, t, v, 18, W - 18, font(11.5, QFont.DemiBold, family=BOOK), t.deep)


CREATION_HUES = {                                            # degrees, unwrapped, at the corners: 0 0, 1 0, 1 1, 0 1
    "left": (278, 192, 148, 222), "right": (48, -22, 42, 138), "top": (314, 388, 440, 262), "floor": (196, 150, 160, 218)}


def creation_hue(degrees, alpha=1, light=0.0):
    """A neon colour; light bleaches it towards the white of a tube's core."""
    h = degrees % 360
    return QColor.fromHsvF(h / 360, (.8 if 200 < h < 300 else .88) * (1 - light), 1, alpha)


def creation_at(x, y, z):
    """Where a point of the cube lands on the panel. x runs right and y left, both towards you; z is up."""
    near, d = .788 * x + .616 * y, .891 * z
    k = 19 * 15 / (15 - .891 * near - .454 * z)
    return QPointF(66 + k * (.616 * x - .788 * y), 51.5 + k * (.454 * near - d))


def creation_ring(at, m, r):
    """The square at margin m of a face, with corners rounded by r, both as parts of the face."""
    a, b = m, 1 - m
    path = QPainterPath(at(a + r, a))
    for u, v, du, dv in ((b, a, -r, 0), (b, b, 0, -r), (a, b, r, 0), (a, a, 0, r)):
        path.lineTo(at(u + du, v + dv))
        path.quadTo(at(u, v), at(u + dv, v - du))
    path.closeSubpath()
    return path


def creation_side(side, x, y, z, s=1.0):
    """The map from a face of a block, 0 to 1 right and down, to the panel. x y z is the block's far bottom corner."""
    def at(u, v):
        i, j, k = {"top": (u, v, 1), "left": (u, 1, 1 - v), "right": (1, 1 - u, 1 - v)}[side]
        return creation_at(x + s * i - 1.5, y + s * j - 1.5, z + s * k - 1.5)
    return at


def creation_tint(side, x, y, z, u, v):
    """The hue at a point of a block's face. The colours flow on from block to block."""
    def mix(q):
        return (q[0] * (1 - g) + q[1] * g) * (1 - h) + (q[3] * (1 - g) + q[2] * g) * h
    if side != "top":
        g, h = (x + u if side == "left" else 2 - y + u) / 3, (2 - z + v) / 3
        return mix(CREATION_HUES[side])
    g, h = (x + u) / 3, (y + v) / 3
    return mix(CREATION_HUES["floor"]) * (2 - z) / 2 + mix(CREATION_HUES["top"]) * z / 2


def creation_mote(p, x, y, z, s, hue, alpha=1.0):
    """A small cube of solid light, the stuff the blocks are made of."""
    c, r = creation_at(x + s / 2 - 1.5, y + s / 2 - 1.5, z + s / 2 - 1.5), 24 * s
    glow = QRadialGradient(c, r)
    glow.setColorAt(0, creation_hue(hue, .5 * alpha))
    glow.setColorAt(1, creation_hue(hue, 0))
    p.fillRect(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r), glow)
    for side, white, dark in (("top", .72, 100), ("left", .16, 100), ("right", 0, 140)):
        at = creation_side(side, x, y, z, s)
        shade = QLinearGradient(at(0, 0), at(1, 1))
        shade.setColorAt(0, creation_hue(hue, alpha, white).darker(dark))
        shade.setColorAt(1, creation_hue(hue, alpha, white / 2).darker(dark + 12))
        p.fillPath(creation_ring(at, 0, .06), shade)
        p.setPen(QPen(creation_hue(hue, .85 * alpha, .85), .4))
        p.drawLine(at(.06, 0), at(.94, 0))


def creation_block(p, x, y, z, ghost=0):
    """A block of black glass in neon frames, or as a ghost only its place on the outside of the plan."""
    for side in ("top", "left", "right"):
        if ghost and {"top": z, "left": y, "right": x}[side] < 2:
            continue
        at = creation_side(side, x, y, z)
        near, far = creation_tint(side, x, y, z, 0, 0), creation_tint(side, x, y, z, 1, 1)

        def across(a, b, *stops):
            g = QLinearGradient(at(*a), at(*b))
            for spot, c in stops:
                g.setColorAt(spot, QColor(c))
            return g

        def tube(a, light=0.0):
            return across((0, 0), (1, 1), (0, creation_hue(near, a, light)), (1, creation_hue(far, a, light)))
        ring = creation_ring(at, .14, .09)
        if ghost:
            p.fillPath(ring, tube(.06))
            p.strokePath(ring, QPen(tube(ghost), .55))
            continue
        # the light comes from the upper left: bright top, half lit left, dark right
        lit, dark, rim, tint, sky = {"top": ("#39415c", "#151927", .75, .34, .6), "left": ("#272d42", "#0c0f19", .55, .24, .42),
                                     "right": ("#171b29", "#07090f", .3, .24, .24)}[side]
        face = creation_ring(at, .015, .05)
        p.fillPath(face, across((0, 0), (1, 1), (0, lit), (1, dark)))
        p.strokePath(face, QPen(fade("#03040a", .9), .5))
        p.setPen(QPen(across((0, 0), (1, 0), (0, fade("#dfe7ff", rim)), (1, fade("#dfe7ff", .08))), .6))
        p.drawLine(at(.05, .03), at(.95, .03))
        # black glass takes a tint from its tube and mirrors the sky, cut off along a slant
        p.fillPath(ring, across((0, 0), (1, 1), (0, QColor.fromHsvF(near % 360 / 360, .75, tint)), (.45, "#05060c"),
                                (1, QColor.fromHsvF(far % 360 / 360, .85, .2))))
        p.fillPath(outline([at(*q).toTuple() for q in ((.25, .25), (.7, .25), (.25, .7))]),
                   across((.2, .2), (.5, .5), (0, fade("#ffffff", sky)), (1, fade("#ffffff", .03))))
        for pen in (QPen(fade("#020206", .9), 2.6), QPen(tube(.13), 5), QPen(tube(.25), 3), QPen(tube(1), 1.5), QPen(tube(1, .8), .55)):
            p.strokePath(ring, pen)                          # channel, bloom, tube and hot core


def creation_cube(p, step):
    """The cube as far as it is built: step counts half blocks, None is the empty plan."""
    done = -1 if step is None else step // 2
    spots = [(x, y, z) for z in range(3) for s in range(5) for x in range(3) for y in range(3) if x + y == s]
    power = 0 if step is None else .25 + .75 * step / 54
    for x, y, rx, ry, h in ((40, 88, 34, 13, 222), (62, 99, 42, 13, 150), (94, 88, 30, 13, 30)):       # light spilled on the floor
        p.save()
        p.translate(x, y)
        p.scale(1, ry / rx)
        glow = QRadialGradient(QPointF(0, 0), rx)
        glow.setColorAt(0, creation_hue(h, .7 * power))
        glow.setColorAt(.5, creation_hue(h, .2 * power))
        glow.setColorAt(1, creation_hue(h, 0))
        p.fillRect(QRectF(-rx, -rx, 2 * rx, 2 * rx), glow)
        p.restore()
    foot = outline([creation_at(a, b, -1.58).toTuple() for a, b in ((-1.56, -1.56), (1.62, -1.56), (1.62, 1.62), (-1.56, 1.62))])
    p.fillPath(foot, fade("#04050b", .8))
    p.strokePath(foot, QPen(fade("#a6b1cf", .4), .5))
    p.setPen(QPen(fade("#c4d0f5", .4), .6))                  # the plan: the edges of the finished cube
    a, b = -1.5, 1.5
    for walk in (((a, a, b), (b, a, b), (b, b, b), (a, b, b), (a, a, b)), ((a, b, b), (a, b, a)), ((b, a, b), (b, a, a)), ((b, b, b), (b, b, a))):
        p.drawPolyline(QPolygonF([creation_at(*q) for q in walk]))
    for i, (x, y, z) in enumerate(spots):
        creation_block(p, x, y, z, 0 if i < done else .5 if step is None else .36)
        if i == done:                                        # eight motes make the next block
            hue = creation_tint("top", x, y, z, .5, .5)
            for m in range(6 if step % 2 else 3):
                creation_mote(p, x + .03 + .5 * (m % 2), y + .03 + .5 * (m // 2 % 2), z + .5 * (m // 4), .44, hue)
    if 0 <= done < 27:
        x, y, z = spots[done]
        for m in range(3):                                   # and the rest are on their way
            far = .35 + .5 * m
            creation_mote(p, x + .3 + far * .75, y + .3 - far * .75, z + .75 + far * .35, .4 - .08 * m, hue, 1 - .22 * m)


def creation_frame(p, t, locked, W, H):
    def cut(d, c):
        a, b, e = d, W - d, H - d
        return outline([(a + c, a), (b - c, a), (b, a + c), (b, e - c), (b - c, e), (a + c, e), (a, e - c), (a, a + c)])
    outer, inner = cut(1, 9), cut(6, 7)
    p.save()
    p.setClipPath(outer)
    metal = QLinearGradient(0, 0, W * .25, H)
    for at, c in ((0, "#4a5370"), (.3, "#2a3045"), (.7, "#171b28"), (1, "#242a3c")):
        metal.setColorAt(at, QColor(c))
    p.fillPath(outer.subtracted(inner), metal)
    p.strokePath(outer, QPen(QColor("#05060a"), 1.4))
    light = QLinearGradient(0, 0, 0, H)
    light.setColorAt(0, fade("#c9d4f5", .75))
    light.setColorAt(.35, fade("#c9d4f5", .12))
    light.setColorAt(1, fade("#c9d4f5", .05))
    p.strokePath(cut(2, 8.6), QPen(light, .6))
    p.strokePath(inner, QPen(QColor("#04050a"), 1))
    for a, b, hues in (((38, 3.5), (118, 3.5), (280, 330)), ((130, 3.5), (W - 38, 3.5), (345, 408)),
                       ((W - 3.5, 34), (W - 3.5, H - 34), (372, 345)),
                       ((W - 38, H - 3.5), (130, H - 3.5), (400, 500)), ((118, H - 3.5), (38, H - 3.5), (510, 548)),
                       ((3.5, H - 34), (3.5, 34), (200, 268))):
        a, b = QPointF(*a), QPointF(*b)                      # a neon bar let into each module
        for width, alpha, white in ((3.4, None, 0), (6, .18, 0), (1.5, 1, 0), (.6, .9, .75)):
            g = QLinearGradient(a, b)
            for i, h in enumerate(hues):
                g.setColorAt(i, QColor("#030408") if alpha is None else fade(QColor("#e4fff0") if white else t.foam, alpha) if locked
                             else creation_hue(h, alpha, white))
            p.setPen(QPen(g, width, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(a, b)
    for x in (30, 124, W - 30):                              # the joints between the modules
        for y in (1, H - 6):
            p.fillRect(QRectF(x - .5, y, .8, 5), QColor("#05060a"))
            p.fillRect(QRectF(x + .3, y, .6, 5), QColor("#7c89b5"))
    for y in (26, H - 26):
        for x in (1, W - 6):
            p.fillRect(QRectF(x, y - .5, 5, .8), QColor("#05060a"))
            p.fillRect(QRectF(x, y + .3, 5, .6), QColor("#7c89b5"))
    p.restore()


def creation(p, t, v, locked, opacity, W):
    H, part = height(v), v["part"]

    def back(q):
        shape = outline([(10, 1), (W - 10, 1), (W - 1, 10), (W - 1, H - 10), (W - 10, H - 1), (10, H - 1), (1, H - 10), (1, 10)])
        q.fillPath(shape, t.deep)
        sheen = QLinearGradient(0, 0, W * .3, H)
        sheen.setColorAt(0, fade(t.line, .55))
        sheen.setColorAt(.6, fade(t.line, 0))
        q.fillPath(shape, sheen)
        pool = QRadialGradient(QPointF(66, 56), 62)          # the cube's light on the wall behind it
        pool.setColorAt(0, QColor(64, 78, 170, 90))
        pool.setColorAt(1, QColor(64, 78, 170, 0))
        q.fillPath(shape, pool)
        tray = outline([(127, 12), (W - 17, 12), (W - 12, 17), (W - 12, 114), (W - 17, 119), (127, 119), (122, 114), (122, 17)])
        q.fillPath(tray, fade("#04050a", .45))
        q.strokePath(tray, QPen(fade(t.line, .7), .7))
    p.setOpacity(opacity / 100)
    kept(p, ("creation back",), W, H, back)
    p.setOpacity(1)
    step = None if part is None else min(int(part * 54), 54)

    def front(q):
        creation_frame(q, t, locked, W, H)
        creation_cube(q, step)
        sign = outline([(22, 99), (110, 99), (114, 103), (114, 115), (110, 119), (22, 119), (18, 115), (18, 103)])
        face = QLinearGradient(0, 99, 0, 119)               # the base carries the level
        for at, c in ((0, "#262c40"), (.25, "#121624"), (1, "#0a0c15")):
            face.setColorAt(at, QColor(c))
        q.fillPath(sign, face)
        rim = QLinearGradient(18, 0, 114, 0)
        for at, h in ((0, 222), (.5, 150), (1, 30)):
            rim.setColorAt(at, QColor("#6f7ca8") if not step else creation_hue(h, .9))
        q.strokePath(sign, QPen(QColor("#465070"), .7))
        q.setPen(QPen(rim, 1))
        q.drawLine(QPointF(23, 99), QPointF(109, 99))
    kept(p, ("creation", step, locked), W, H, front)
    big, small = font(19, QFont.Black), font(11.5, QFont.Bold)
    wide = QFontMetricsF(big).horizontalAdvance(v["level"])
    x = 66 - (wide + (5 + QFontMetricsF(small).horizontalAdvance(v["percent"]) if v["percent"] else 0)) / 2
    words(p, x, 115.5, v["level"], big, t.sail)
    words(p, x + wide + 5, 115.5, v["percent"], small, t.brass)
    if locked:
        padlock(p, W - 23, 15, t.foam)
    said = tuple(v[n] for n in ("head", "speed", "goal", "here", "next", "live", "move", "tip"))      # halos are slow to draw
    kept(p, ("creation words", said, locked), W, 128, lambda q: lines(q, t, v, 132, W - 132 - (25 if locked else 14), (31, 49, 64, 90, 106)))
    strip(p, t, v, 18, W - 18, font(11.5, QFont.DemiBold), t.deep)


def venom_slime(top, drops):
    """Slime hanging from the line y = top: drops are (x, length, width), left to right, over a thin uneven skin."""
    path = QPainterPath()
    path.setFillRule(Qt.WindingFill)
    for x, size, w in drops:
        y, end = top - 1, top + size
        one = QPainterPath(QPointF(x - w * 2.1, y))
        if size > 20:                                        # a long one thins out above its bead
            one.cubicTo(x - w * .9, y + 1, x - w * .42, y + size * .25, x - w * .4, y + size * .5)
            one.cubicTo(x - w * .4, end - w * 1.2, x - w * .62, end - w, x - w * .6, end - w * .55)
            one.cubicTo(x - w * .58, end + w * .12, x + w * .58, end + w * .12, x + w * .6, end - w * .55)
            one.cubicTo(x + w * .62, end - w, x + w * .4, end - w * 1.2, x + w * .4, y + size * .5)
            one.cubicTo(x + w * .42, y + size * .25, x + w * .9, y + 1, x + w * 2.1, y)
        else:
            one.cubicTo(x - w * .7, y, x - w * .8, end, x, end)
            one.cubicTo(x + w * .8, end, x + w * .7, y, x + w * 2.1, y)
        one.closeSubpath()
        path.addPath(one)
    return path


@lru_cache(8)
def venom_shapes(W, H):
    """The panel, its inside, the slime over it, and the jar's outside and inside."""
    shape, inner = QPainterPath(), QPainterPath()
    shape.addRoundedRect(QRectF(2.5, 4, W - 5, H - 5.5), 11, 11)
    inner.addRoundedRect(QRectF(8.5, 10, W - 17, H - 16.3), 6, 6)
    pool = QPainterPath(QPointF(215, 122))                    # what ran down around the jar's foot
    for a, b, c, d, x, y in ((219, 119, 226, 114, 234, 114.5), (246, 115.5, 250, 119, 266, 118.5), (284, 118, 292, 119, 300, 116), (310, 112, 321, 114, 325, 121),
                             (325, 126, 312, 124, 304, 123), (296, 122.5, 294, 127, 284, 127), (275, 127, 275, 122.5, 264, 123), (254, 123.5, 254, 126, 244, 126), (232, 126, 222, 126, 215, 122)):
        pool.cubicTo(a, b, c, d, x, y)
    whole = QPainterPath()
    whole.addRoundedRect(QRectF(1, 1, W - 2, H - 2), 12, 12)
    skin = QPainterPath(QPointF(1, 30))
    for a, b, c, d, x, y in ((1, 14, 1, 1.5, 14, 1.5), (60, .5, 80, 3, 120, 2.2), (170, 1, 200, 3.4, 236, 1.6), (270, .5, 300, .8, W - 14, 1.5),
                             (W - 1, 1.5, W - 1, 14, W - 1, 30), (W - 1, 46, W - 8, 24, W - 14, 15), (300, 15, 290, 19, 272, 17), (252, 19, 238, 15, 222, 13),
                             (200, 9, 186, 12.5, 164, 12), (140, 11.5, 130, 8.5, 110, 9.5), (84, 11, 70, 12.5, 50, 11), (30, 9, 16, 10, 12, 18),
                             (10, 26, 1, 46, 1, 30)):
        skin.cubicTo(a, b, c, d, x, y)
    slime = whole.intersected(skin.united(venom_slime(9, ((6.2, 78, 5.5), (13, 17, 4), (43, 10, 8), (62, 6, 6), (112, 9, 9), (159, 7, 6), (210, 50, 6.5), (222, 19, 7),
                                        (312, 27, 5), (W - 5.8, 60, 6.5)))).united(pool))
    jar, glass = [], None
    for s in (0, 3.2):                                       # the same curve, once for each side of the glass
        one = QPainterPath(QPointF(250 + s, 39))
        one.cubicTo(250 + s, 47, 249 + s, 49, 242 + s, 53)
        one.cubicTo(229 + s, 60, 225 + s, 71, 225 + s, 83)
        one.cubicTo(225 + s, 103, 234 + s * .7, 119 - s, 252, 119 - s)
        one.lineTo(292, 119 - s)
        one.cubicTo(310 - s * .7, 119 - s, 319 - s, 103, 319 - s, 83)
        one.cubicTo(319 - s, 71, 315 - s, 60, 302 - s, 53)
        one.cubicTo(295 - s, 49, 294 - s, 47, 294 - s, 39)
        one.closeSubpath()
        jar.append(one)
    return shape, inner, slime, *jar


def venom_ground(q, t, W, H):
    shape = venom_shapes(W, H)[0]
    q.fillPath(shape, t.deep)
    g = QRadialGradient(QPointF(W - 58, 78), 150)
    g.setColorAt(0, QColor("#a0501070"))
    g.setColorAt(1, QColor("#00501070"))
    q.fillPath(shape, g)


def venom_goo(q, W, H, k, path, shine=None):
    """Wet, half clear slime: dark where it is thick, bright where light leaves it again at the lower right."""
    dome = [(d, round(255 * math.sqrt(1 - (1 - d / 5.5) ** 2))) for d in (5, 4.2, 3.5, 2.8, 2.2, 1.6, 1.1, .6, .25)]
    m = relief_map(W, H, k, lambda q: (q.fillPath(path, QColor(255, 255, 255)), relief_heap(q, path, dome)))
    m = relief_soft(m, 1.5 * k) if k > .7 else m
    lit = relief_light(m, W, H, k, .8)
    q.fillPath(path.translated(1.2, 2.4), QColor(0, 0, 0, 110))
    q.fillPath(path, relief_ink(lit, k, ((0, "#ff7ccb"), (62, "#ee2f9f"), (104, "#a80d78"), (128, "#c3138a"), (165, "#f53aa8"), (215, "#ff8fd2"), (255, "#ffd9f1"))))
    deep = QLinearGradient(0, 2, 0, 30)
    deep.setColorAt(0, QColor("#a0480a6e"))
    deep.setColorAt(1, QColor("#00480a6e"))
    q.fillPath(path, deep)

    def wet(q):                                              # a hollow just inside the edge gives a line of light there
        relief_heap(q, path, ((2.8, 255), (2.1, 190), (1.4, 125), (.7, 60)))
        q.setCompositionMode(QPainter.CompositionMode_Multiply)
        if shine:
            return q.fillRect(QRectF(0, 0, W, H), shine)
        q.drawImage(QRectF(0, 0, W, H), relief_curve(relief_noise(W, H, k, ((17, .8), (6, .3)), 21), lambda i: (i - 88) * 4))
    lit = relief_light(relief_map(W, H, k, wet), W, H, k, .7)
    q.fillPath(path, relief_ink(lit, k, ((0, "#ffffffff"), (22, "#f0fff4fc"), (62, "#00ffc0e8"), (255, "#00ffc0e8"))))


def venom_fang(q, x, side):
    """A fang from the gum at (x, 10), bent towards the middle of the jar. side is 1 or -1, its way in."""
    path = QPainterPath(QPointF(x - 6.5 * side, 10))
    path.cubicTo(x - 7.5 * side, 26, x - 3 * side, 42, x + 7.5 * side, 54)
    path.cubicTo(x + 5 * side, 42, x + 6.5 * side, 28, x + 6.5 * side, 10)
    path.closeSubpath()
    g = QLinearGradient(x - 7, 0, x + 7, 0)
    for at, c in ((0, "#f6dfe0"), (.25, "#fffdf6"), (.55, "#f3dccb"), (.85, "#a5708e"), (1, "#d69ac4")):
        g.setColorAt(at, QColor(c))
    q.fillPath(path, g)
    g = QLinearGradient(0, 12, 0, 54)
    for at, c in ((.1, "#d0500a50"), (.45, "#00500a50"), (.85, "#00ff5cb8"), (1, "#a0ff5cb8")):
        g.setColorAt(at, QColor(c))
    q.fillPath(path, g)
    q.strokePath(path, QPen(QColor("#a02a0838"), .7))


def venom_art(q, t, W, H, step, locked):
    k = q.deviceTransform().m11()
    shape, inner, slime, jar, inside = venom_shapes(W, H)
    band = shape.subtracted(inner)

    def horn(q):
        relief_heap(q, band, ((3, 215), (2.3, 200), (1.6, 165), (1, 115), (.5, 60)))
    lit = relief_light(relief_map(W, H, k, horn), W, H, k, .7)
    tint = [(0, "#0b1404"), (110, "#2f5a12"), (140, "#5f9c26"), (190, t.foam), (255, "#f2ffd8")] if locked else [
        (0, "#0c0212"), (100, "#310a45"), (140, "#5a1a7c"), (190, "#a548d0"), (255, "#f6c8ff")]
    q.fillPath(band, relief_ink(lit, k, tint))
    q.setPen(Qt.NoPen)
    full = min((step or 0) / 60, 1)
    halo = QRadialGradient(QPointF(272, 88), 66)             # the venom lights the wall behind it
    halo.setColorAt(.3, fade("#ff3fae", .1 + .32 * full))
    halo.setColorAt(1, fade("#ff3fae", 0))
    q.fillPath(inner, halo)
    q.fillPath(inside, QColor("#d0120318"))
    q.setBrush(QColor("#ff58bd"))                            # a drop on its way down
    q.drawEllipse(QPointF(261.8, 59.5), 1.5, 2.1)
    if step:
        y = 115 - 60 * full
        cut = QPainterPath()
        cut.addRect(QRectF(200, y, 140, .5))
        half = max(inside.intersected(cut).boundingRect().width() / 2, 12)
        top = QRectF(272 - half, y - half * .1, 2 * half, half * .2)
        body, face = QPainterPath(), QPainterPath()
        body.addRect(QRectF(200, y, 140, 80))
        face.addEllipse(top)
        body = body.united(face).intersected(inside)
        g = QLinearGradient(0, 52, 0, 116)
        for at, c in ((0, "#ff58bd"), (.45, "#e2249b"), (.8, "#a80f86"), (1, "#f04ab8")):
            g.setColorAt(at, QColor(c))
        q.fillPath(body, g)
        g = QLinearGradient(228, 0, 316, 0)                  # glass bends the light: bright at the wall, then a dark line
        for at, c in ((0, "#c0ffb0e0"), (.05, "#50ff90d4"), (.1, "#703a0448"), (.3, "#003a0448"), (.7, "#003a0448"), (.9, "#903a0448"), (.96, "#60ff80cc"), (1, "#a0ffa0da")):
            g.setColorAt(at, QColor(c))
        q.fillPath(body, g)
        g = QLinearGradient(228, 0, 316, 0)
        for at, c in ((0, "#ffd6f0"), (.25, "#ff86d0"), (.7, "#f04cb4"), (1, "#ffb4e4")):
            g.setColorAt(at, QColor(c))
        q.fillPath(face.intersected(inside), g)
        q.setPen(QPen(QColor("#fff0fa"), .9))
        q.drawArc(top, 180 * 16, 180 * 16)
        for x, up, r in ((240, 8, 1.6), (246, 15, 1), (301, 10, 2.1), (306, 24, 1.2), (234, 27, 1.5), (262, 5, 1.2), (288, 6, .9), (310, 38, 1.5), (236, 41, 1)):
            if 115 - up > y + 7:
                q.setPen(QPen(QColor("#b0ffd0ee"), .6))
                q.setBrush(QColor("#50ffffff"))
                q.drawEllipse(QPointF(x, 115 - up), r, r)
    q.setPen(Qt.NoPen)
    wall = QLinearGradient(225, 50, 319, 116)
    for at, a in ((0, .75), (.18, .34), (.5, .16), (.8, .3), (1, .6)):
        wall.setColorAt(at, fade("#f0d8ff", a))
    q.fillPath(jar.subtracted(inside), wall)
    q.strokePath(jar, QPen(fade("#fdf0ff", .6), .8))
    shine = QPainterPath(QPointF(244, 57.5))                 # a window, bent round the glass
    shine.cubicTo(234, 63, 230, 72, 230.5, 84)
    shine.cubicTo(231, 90, 232, 95, 234, 99)
    shine.cubicTo(233.5, 84, 235, 70, 248, 59.5)
    shine.closeSubpath()
    g = QLinearGradient(0, 56, 0, 100)
    g.setColorAt(0, fade("#fbeeff", .1))
    g.setColorAt(.12, fade("#fbeeff", .85))
    g.setColorAt(1, fade("#f0b8ff", .05))
    q.fillPath(shine, g)
    back = QPainterPath(QPointF(313.5, 86))
    back.cubicTo(313, 98, 307, 108, 299, 112)
    back.cubicTo(306, 104, 310, 97, 313.5, 86)
    q.fillPath(back, fade("#ffd0f4", .7))
    venom_fang(q, 254, 1)
    venom_fang(q, 290, -1)
    for box, a in ((QRectF(246, 35.5, 52, 7.5), .95), (QRectF(249.5, 37, 45, 4.5), .4)):      # the rolled lip, its front before the fangs
        q.setBrush(Qt.NoBrush)
        q.setPen(QPen(fade("#f3dcff", a * .45), 2.6 if a > .5 else 1))
        q.drawEllipse(box)
        q.setPen(QPen(fade("#ffffff", a), .9))
        q.drawArc(box.adjusted(0, .6, 0, .6), 190 * 16, 90 * 16)
    q.setPen(Qt.NoPen)
    plate = QPainterPath()
    plate.addRoundedRect(QRectF(241, 65, 62, 39), 9, 9)
    q.fillPath(plate.translated(0, 1.8), QColor(20, 0, 30, 130))
    g = QLinearGradient(0, 65, 0, 104)
    g.setColorAt(0, QColor("#3a1050"))
    g.setColorAt(1, t.deep)
    q.fillPath(plate, g)
    g = QLinearGradient(241, 65, 290, 110)
    g.setColorAt(0, QColor("#ffd2f2"))
    g.setColorAt(.4, QColor("#b94fc8"))
    g.setColorAt(1, QColor("#5a1a7c"))
    q.strokePath(plate, QPen(QBrush(g), 1.2))
    venom_goo(q, W, H, k, slime)


def venom(p, t, v, locked, opacity, W):
    H, part = height(v), v["part"]
    step = part if part is None else int(min(part, 1) * 60)
    p.setOpacity(opacity / 100)
    kept(p, ("venom ground", H), W, H, lambda q: venom_ground(q, t, W, H))
    p.setOpacity(1)
    kept(p, ("venom", H, step, locked), W, H, lambda q: venom_art(q, t, W, H, step, locked))
    words(p, 272, 88, v["level"], font(25 if len(v["level"]) < 4 else 22, QFont.Black), t.sail, None, None, .5)
    words(p, 272, 100, v["percent"], font(11, QFont.Bold), t.foam, None, None, .5)
    if locked:
        padlock(p, 226, 36, t.foam)
    lines(p, t, v, 18, 184, (36, 53, 68, 91, 107), big=17)
    strip(p, t, v, 18, W - 18, font(11.5, QFont.DemiBold), t.deep)


def tiger_blade(curve, wide, share=1.0, grow=0.0, peak=1.0):
    """A sharp sliver along a curve of four points, up to a share of its length. peak above 1 moves its belly to the end, below 1 to the start."""
    left, right, n = [], [], 28
    for i in range(n + 1):
        u = share * i / n
        x, y = (sum(f * q[c] for f, q in zip(((1 - u) ** 3, 3 * u * (1 - u) ** 2, 3 * u * u * (1 - u), u ** 3), curve)) for c in (0, 1))
        dx, dy = (sum(f * (b[c] - a[c]) for f, a, b in zip(((1 - u) ** 2, 2 * u * (1 - u), u * u), curve, curve[1:])) for c in (0, 1))
        w = max(wide * math.sin(math.pi * u ** peak) + grow * min(u * 8, (1 - u) * 8, 1), 0) * (min((share - u) * 9, 1) if share < 1 else 1) / math.hypot(dx, dy)
        left.append((x + dy * w, y - dx * w))
        right.append((x - dy * w, y + dx * w))
    return outline(left + right[::-1])


def tiger_eye(p, W):
    """A tiger's eye in the dark. Each hair takes the colour of the coat at its root and leads away from the nose."""
    r, nose = random.Random(4), (222, 82)
    stripes = [(c, w, k) for w, k, *c in (
        (4.6, .8, (238, 33), (240, 18), (252, 8), (272, 0)), (4.4, .8, (262, 17), (274, 8), (288, 5), (304, -4)),
        (5, .85, (283, 20), (299, 12), (314, 11), (336, 1)), (4.6, .9, (305, 27), (315, 27), (325, 23), (338, 16)),
        (4.6, .9, (305, 42), (316, 44), (326, 41), (338, 34)), (5, .85, (291, 57), (306, 60), (320, 58), (338, 49)),
        (3, .8, (225, 50), (220, 36), (224, 22), (234, 8)))]
    inside = [tiger_blade(c, w, peak=k) for c, w, k in stripes]
    near = lambda x, y, cx, cy, rx, ry, turn: math.hypot(((x - cx) * math.cos(turn) + (y - cy) * math.sin(turn)) / rx, ((y - cy) * math.cos(turn) - (x - cx) * math.sin(turn)) / ry)
    hairs = [(x + r.uniform(-1.5, 1.5), y + r.uniform(-1.5, 1.5)) for x in range(206, 330, 3) for y in range(2, 100, 2)]
    p.setPen(Qt.NoPen)
    p.fillRect(QRectF(200, 0, W - 200, 100), QColor("#a84a0c"))
    for x, y in sorted(hairs, key=lambda q: -math.hypot(q[0] - nose[0], q[1] - nose[1])):
        pale = min(near(x, y, 262, 25, 21, 8.5, -.45), near(x, y, 270, 64, 24, 7.5, -.18), near(x, y, 236, 62, 10, 12, .5))
        tone = mixed("#fff6e6", "#ff941f", (pale - .8) * 2.2)
        tone = mixed(tone, "#c04c08", near(x, y, 272, 34, 66, 50, 0) - .6)
        if any(s.contains(QPointF(x, y)) for s in inside):
            tone = QColor("#10060a")
        else:
            tone = mixed(tone, "#ff2a9c", (x - 298) / 34)
        tone = tone.lighter(100 + r.randrange(-1, 2) * 9) if r.random() < .8 else tone.darker(122)
        a = math.atan2(y - nose[1], x - nose[0]) + r.uniform(-.14, .14) + .25
        long, w = r.uniform(5.5, 9), r.uniform(.6, 1)
        dx, dy = math.cos(a), math.sin(a)
        p.setBrush(tone)
        p.drawPolygon(QPolygonF([QPointF(x - dx * 2.5, y - dy * 2.5), QPointF(x - dy * w, y + dx * w), QPointF(x + dx * long, y + dy * long), QPointF(x + dy * w, y - dx * w)]))
    for c, w, k in stripes:
        p.fillPath(tiger_blade(c, w - 1.5, peak=k), QColor("#0c0408"))
    veil = QRadialGradient(0, 0, 1)                          # the coat sinks into the dark on every side but the right
    for at, a in ((0, 1), (.52, 1), (.68, .62), (.82, .28), (1, 0)):
        veil.setColorAt(at, QColor(0, 0, 0, round(255 * a)))
    brush = QBrush(veil)
    brush.setTransform(QTransform(88, 0, 0, 72, 285, 33))
    p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    p.fillRect(QRectF(0, 0, W, 128), brush)
    p.setCompositionMode(QPainter.CompositionMode_DestinationOver)
    p.fillRect(QRectF(196, 4, W - 200, 120), sheen(196, 0, 236, 0, fade("#12060c", 0), "#12060c"))
    p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    p.fillRect(QRectF(0, 0, W, 128), sheen(0, 108, 0, 127, "#000000", fade("#000000", 0)))
    p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    for w, *c in ((3.6, (250, 48), (240, 56), (236, 60), (229, 68)), (3.4, (290, 36), (300, 30), (306, 27), (314, 25))):
        p.fillPath(tiger_blade(c, w), QColor("#0c0408"))      # the dark line from the eye to the nose, and its outer corner
    eye = QPainterPath(QPointF(246, 52))
    eye.cubicTo(253, 36, 274, 25, 299, 32)
    eye.cubicTo(297, 50, 270, 64, 246, 52)
    for w, a in ((9, .3), (7.4, .5), (5.6, 1)):
        p.strokePath(eye, QPen(fade("#0c0408", a), w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.fillPath(eye, QColor("#2a0d06"))
    p.save()
    p.setClipPath(eye, Qt.IntersectClip)
    x, y, big = 273, 43, 17
    iris = QRadialGradient(x, y + 2, big)
    for at, c in ((0, "#fff3a0"), (.35, "#ffd23c"), (.7, "#f59410"), (.9, "#a34606"), (1, "#3a1204")):
        iris.setColorAt(at, QColor(c))
    p.setBrush(iris)
    p.drawEllipse(QPointF(x, y), big, big)
    for i in range(44):
        a = i * math.tau / 44 + r.uniform(-.05, .05)
        p.setPen(QPen(fade(("#7a2c02", "#fff0a0")[i % 2], .4), .5))
        p.drawLine(QPointF(x + 4 * math.cos(a), y + 5 * math.sin(a)), QPointF(x + 15 * math.cos(a), y + 15 * math.sin(a)))
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#080204"))
    p.drawEllipse(QPointF(x, y), 3, 12)
    p.fillRect(QRectF(240, 24, 64, 40), sheen(268, 30, 273, 44, fade("#0c0408", .85), fade("#0c0408", 0)))
    p.restore()
    p.setBrush(QColor("#ffffff"))
    p.drawEllipse(QPointF(x - 5.4, y - 4.2), 1.9, 2.1)
    p.setBrush(fade("#ff9ad0", .7))
    p.drawEllipse(QPointF(x + 6, y + 5.5), 1.5, 1)


TIGER_CUTS = [((228, 66), (256, 68), (290, 75), (320, 87)), ((215, 73), (246, 76), (284, 85), (317, 98)), ((210, 82), (234, 84), (262, 90), (286, 98))]


def tiger_fire(p, step):
    """Three claw cuts. Light runs along one after the other."""
    for i, cut in enumerate(TIGER_CUTS):
        share = min(max(step / 20 - i, 0), 1)
        p.fillPath(tiger_blade(cut, 2.7).translated(.2, .9), sheen(cut[0][0], 0, cut[3][0], 0, "#5a2a1c", "#d07a48", "#5a2a1c"))
        p.fillPath(tiger_blade(cut, 2.7), QColor("#040002"))
        if share:
            for k in range(10):
                p.fillPath(tiger_blade(cut, 2, share, 5 - k * .5), fade("#ff1484", .055))
            x0, x1 = cut[0][0], cut[3][0]
            for w, colors in ((2.7, ("#ffb040", "#ff5a3c", "#ff1f96")), (1.7, ("#ffffff", "#ffd870", "#ff8a5a"))):
                p.fillPath(tiger_blade(cut, w, share), sheen(x0, 0, x1, 0, *colors))


def tiger_frame(p, t, H, W, locked):
    shape = outline([(10, 6), (W - 4, 6), (W - 4, H - 10), (W - 10, H - 4), (4, H - 4), (4, 12)])
    a, b, c = (t.foam.lighter(130), t.foam, t.foam.darker(150)) if locked else ("#ffc25a", "#ff7a1f", "#e0188c")
    flat = lambda c, w: QPen(c, w, Qt.SolidLine, Qt.FlatCap, Qt.MiterJoin)
    p.strokePath(shape, flat(QColor("#12060c"), 5))
    p.strokePath(shape, flat(sheen(0, 0, W, H, a, b, c, b), 3.2))
    for x, y in ((26, H - 4), (33, H - 4), (40, H - 4), (176, 6), (183, 6), (190, 6)):  # three claw nicks through the bar, twice
        p.fillPath(outline([(x + 2.8, y - 2.4), (x + 4.8, y - 2.4), (x - 2, y + 2.4), (x - 3.2, y + 2.4)]), QColor("#1a070c"))
    p.strokePath(shape.translated(-.2, -.9), flat(sheen(0, 0, 0, H, fade("#fff6d8", .85), fade("#fff6d8", .1)), .7))


def tiger(p, t, v, locked, opacity, W):
    H, step = height(v), round((v["part"] or 0) * 60)
    shape = outline([(10, 6), (W - 4, 6), (W - 4, H - 10), (W - 10, H - 4), (4, H - 4), (4, 12)])
    ground(p, t, shape, opacity, sheen(0, 0, W, H, t.deep, t.deep, t.hull))
    kept(p, "tiger eye", W, 128, lambda q: tiger_eye(q, W))
    p.restore()
    kept(p, ("tiger fire", step), W, 128, lambda q: tiger_fire(q, step))
    kept(p, ("tiger frame", locked), W, H, lambda q: tiger_frame(q, t, H, W, locked))
    small, big = font(14, QFont.Black, True), font(23, QFont.Black, True)
    room = QFontMetricsF(small).horizontalAdvance(v["percent"])
    words(p, W - 15, 118, v["percent"], small, t.brass, None, t.deep, 1)
    words(p, W - 15 - (room + 6 if room else 0), 118, v["level"], big, t.sail, None, t.deep, 1)
    if locked:
        padlock(p, 196, 14, t.foam)
    said = tuple(v[k] for k in ("head", "speed", "goal", "here", "next", "live", "move", "tip"))
    kept(p, ("tiger words", locked, said), W, 128, lambda q: lines(q, t, v, 16, 178, (30, 49, 64, 87, 103), italic=True))
    strip(p, t, v, 16, W - 16, font(11.5, QFont.DemiBold), t.deep)


PAIN_CLOTH = ("#8f4549", "#d98c8b", "#f2b6b0", "#fbd3cd", "#fff1ec")
PAIN_LOCKED = ("#24614f", "#4fa88b", "#82d3b7", "#b5f0da", "#effff8")


def pain_shade(a, b, *stops):
    """A gradient from a to b; the stops are colours at even distances."""
    g = QLinearGradient(a, b)
    for i, c in enumerate(stops):
        g.setColorAt(i / (len(stops) - 1), QColor(c))
    return g


def pain_round(x, y, r):
    path = QPainterPath()
    path.addEllipse(QPointF(x, y), r, r)
    return path


def pain_frame(p, H, W, cloth):
    """A bandage wound around the edge of the panel, each turn lying on the one before."""
    ring = QPainterPath()
    ring.addRoundedRect(QRectF(5.2, 5.2, W - 10.4, H - 8.8), 10, 10)
    rnd, length, cuts = random.Random(5), ring.length(), [0]
    while cuts[-1] < length - 50:
        cuts.append(cuts[-1] + rnd.choice((15, 24, 30, 38, 46)))
    cuts.append(length)

    def spot(s, u):                                          # u: -1 on the outer side, 1 on the inner side
        k = s % length / length
        q, a = ring.pointAtPercent(k), math.radians(ring.angleAtPercent(k))
        half = 2.9 if q.y() > H - 9 else 4.3
        return QPointF(q.x() + math.sin(a) * half * u, q.y() + math.cos(a) * half * u)
    for a, b in zip(cuts, cuts[1:]):
        lean, n = rnd.uniform(3, 7), 14
        turn = [spot(a - 3 + lean * u + (b - a + 3) * i / n, u * (1 + .1 * math.sin(math.pi * i / n))) for u in (-1, 1) for i in range(n + 1)]
        piece = QPolygonF(turn[:n + 1] + turn[:n:-1])
        m = (a + b) / 2
        out, into = spot(m, -1), spot(m, 1)
        sun = -(out.x() - into.x()) * .5 - (out.y() - into.y()) * .8 > 0      # does the outer side face the light?
        for w, c in ((3.4, .16), (1.6, .3)):
            p.setPen(QPen(fade(QColor("#6e2030"), c), w, Qt.SolidLine, Qt.FlatCap))
            p.drawPolyline(QPolygonF([spot(a - 3.4 + lean * u, u) for u in (-.95, 0, .95)]))
        p.setPen(Qt.NoPen)
        p.setBrush(pain_shade(out, into, *(cloth[i] for i in ((3, 4, 3, 1) if sun else (0, 1, 2, 3)))))
        p.drawPolygon(piece)
        p.setBrush(pain_shade(spot(a, 0), spot(b, 0), fade(QColor("#ffffff"), .25), fade(QColor(cloth[2]), 0), fade(QColor(cloth[0]), .55)))
        p.drawPolygon(piece)
        weave = QPainterPath()
        for i in range(int((b - a) / 2.2)):
            weave.moveTo(spot(a + lean * .9 + i * 2.2, .95))
            weave.lineTo(spot(a - lean * .9 + i * 2.2, -.95))
        p.strokePath(weave, QPen(fade(QColor(cloth[0]), .2), .5))
        p.setPen(QPen(fade(QColor(cloth[0]), .6), .5))
        for u in (-.66, .66):                                # the woven hems
            p.drawPolyline(QPolygonF([spot(a - 2 + lean * u + (b - a) * i / 8, u) for i in range(9)]))
        p.setPen(QPen(fade(QColor(cloth[4]), .8), .6))
        p.drawPolyline(QPolygonF([spot(a - 2.6 + lean * u, u) for u in (-1, 0, 1)]))


def pain_ball(p, part, cloth):
    """The fruit in its bandages, open at the front: the red energy inside rises with your progress."""
    x, y, R = 60, 67, 46
    wx, wy, wr = x + 5.5, y + 4.5, 33                        # the opening
    hole, ink, dot = pain_round(wx, wy, wr), QColor("#1a0308"), QPointF(x, y)
    for r, a in ((6, .1), (3.5, .16), (1.5, .3)):            # the shadow it casts on the panel
        p.fillPath(pain_round(x + 2, y + 2.5, R + r), fade(ink, a))
    skin = QRadialGradient(QPointF(x + 4, y + 4), R, QPointF(x - 6, y - 8))
    for at, c in ((0, "#ffb3a2"), (.78, "#ff9a8a"), (.93, "#f2786b"), (1, "#b8434a")):
        skin.setColorAt(at, QColor(c))
    p.fillPath(pain_round(x, y, R), skin)
    p.strokePath(pain_round(wx, wy, wr + .9), QPen(pain_shade(QPointF(wx - 20, wy - 26), QPointF(wx + 20, wy + 26), "#7c1e2a", "#c4453f", "#ffd6c6"), 2.2))
    g = QRadialGradient(QPointF(wx, wy), wr, QPointF(wx + 6, wy + 12))
    for at, c in ((0, "#6d1624"), (.6, "#3e0b16"), (1, "#190308")):
        g.setColorAt(at, QColor(c))
    p.fillPath(hole, g)
    p.save()
    p.setClipPath(hole)
    top = wy + wr - 2 * wr * (part or 0)
    if part:
        p.save()
        p.setClipRect(QRectF(0, top, 130, 130), Qt.IntersectClip)
        g = QRadialGradient(QPointF(wx + 1, wy + 20), wr * 1.55)
        for at, c in ((0, "#ffb07e"), (.16, "#ff6a5a"), (.38, "#ee3447"), (.68, "#c5142f"), (1, "#7d0720")):
            g.setColorAt(at, QColor(c))
        p.fillRect(QRectF(0, 0, 130, 130), g)
        p.setBrush(Qt.NoBrush)
        rnd = random.Random(8)
        for i in range(22):                                  # currents that curl around the middle
            r, a = 10 + i * 1.15, rnd.randrange(360)
            p.setPen(QPen(fade(QColor("#ffc2a8" if i % 3 else "#6d0418"), rnd.uniform(.1, .3)), rnd.uniform(.6, 1.8), Qt.SolidLine, Qt.RoundCap))
            p.drawArc(QRectF(wx - r, wy + 2 - r * .8, 2 * r, r * 1.6), a * 16, rnd.randint(40, 110) * 16)
        p.restore()
        if part < 1:                                         # its surface
            half = math.sqrt(max(wr * wr - (top - wy) ** 2, 0))
            p.setPen(Qt.NoPen)
            for w, h, c, a in ((1.1, 11, "#ff4a42", .28), (1, 4, "#ff7a66", .75), (.9, 1.3, "#ffe0cc", .8)):
                p.setBrush(fade(QColor(c), a))
                p.drawEllipse(QPointF(wx, top), half * w, h * min(half / 24, 1))
    p.setBrush(Qt.NoBrush)
    for w, a in ((14, .12), (8, .2), (3.5, .35)):            # depth: shadow under the rim, light on the far side
        p.setPen(QPen(fade(ink, a), w))
        p.drawEllipse(QPointF(wx + 1.5, wy + 2), wr + 1.5, wr + 1.5)
    p.setPen(QPen(fade(QColor("#ffc4b2"), .7), 1.2, Qt.SolidLine, Qt.RoundCap))
    p.drawArc(QRectF(wx - wr + 3, wy - wr + 3, 2 * wr - 6, 2 * wr - 6), -72 * 16, 56 * 16)
    p.restore()
    below = pain_round(x, y, R)
    turns = ((20, 14.5), (14.6, 19), (9.4, 25.5), (4.4, 35))      # how far each turn reaches in, and how flat it lies
    for i, (thick, d) in enumerate(turns):
        mid, r = QPointF(x + d * .755, y + d * .655), R - thick + d
        layer = pain_round(x - .3 * i, y - .25 * i, R + .4 + .3 * i).subtracted(pain_round(mid.x(), mid.y(), r))
        p.save()
        p.setClipPath(below)
        for w, a in ((5, .12), (3, .2), (1.4, .5)):
            p.strokePath(layer, QPen(fade(QColor("#5e1d26"), a), w))
        p.restore()
        g = QRadialGradient(mid, r + 9)                      # each turn swells, then tucks under the next
        for at, c in ((r / (r + 9), cloth[3]), ((r + 1.4) / (r + 9), cloth[4]), ((r + 3.2) / (r + 9), cloth[3]), ((r + 5.2) / (r + 9), cloth[2]), (1, cloth[1])):
            g.setColorAt(at, QColor(c))
        p.fillPath(layer, g)
        p.save()
        p.setClipPath(layer)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(fade(QColor(cloth[0]), .45), .5))      # the woven hem
        p.drawEllipse(mid, r + 1.3, r + 1.3)
        p.restore()
        below = below.united(layer)
    p.save()                                                 # the whole ball turns away from the light
    p.setClipPath(below.subtracted(pain_round(wx, wy, wr + 2)))
    g = QRadialGradient(QPointF(x - 15, y - 20), 82)
    for at, c in ((0, fade(QColor("#ffffff"), .35)), (.3, fade(QColor("#ffffff"), 0)), (.6, fade(QColor("#8a2c38"), .06)), (1, fade(QColor("#5a1424"), .55))):
        g.setColorAt(at, c)
    p.fillRect(QRectF(0, 0, 130, 130), g)
    p.restore()
    p.strokePath(below, QPen(fade(QColor("#5a1a24"), .75), .8))


def pain_stem(p):
    """The curled brown stem."""
    for left in (False, True):
        path = QPainterPath(QPointF(57, 25))
        if left:
            path.cubicTo(56, 14, 52, 6, 43, 7)
            path.cubicTo(35, 8, 35, 18, 42, 17.5)
        else:
            path.cubicTo(57, 13, 64, 4, 74, 6)
            path.cubicTo(83, 8, 81, 19, 73, 17)
        for c, w, dx, dy in (("#1d0b0a", 7, 0, 0), ("#4b2c28", 5.2, 0, 0), ("#7d5249", 2.6, -.6, -.9), ("#c39a8a", .9, -.9, -1.6)):
            p.strokePath(path.translated(dx, dy), QPen(QColor(c), w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))


def pain_tail(p, cloth):
    """The loose end of the bandage."""
    for pts, tones in ((((24, 92), (16, 102), (12, 106), (5, 107), (9, 111), (8, 114), (20, 115), (30, 108), (36, 100)), (1, 2, 1, 0)),
                       (((28, 96), (24, 110), (18, 116), (8, 119), (14, 121), (15, 125), (30, 125), (42, 116), (46, 104)), (2, 4, 3, 1))):
        q = [QPointF(*a) for a in pts]
        path = QPainterPath(q[0])
        path.cubicTo(q[1], q[2], q[3])
        path.lineTo(q[4])
        path.lineTo(q[5])
        path.cubicTo(q[6], q[7], q[8])
        path.closeSubpath()
        p.fillPath(path.translated(1, 1.6), fade(QColor("#1a0508"), .4))
        p.fillPath(path, pain_shade(q[3], q[8], *(cloth[i] for i in tones)))
        p.strokePath(path, QPen(fade(QColor("#7a3438"), .55), .7))
        hem = QPainterPath((q[0] * 5 + q[8]) / 6)
        hem.cubicTo((q[1] * 5 + q[7]) / 6, (q[2] * 5 + q[6]) / 6, (q[3] * 4 + q[4]) / 5)
        p.strokePath(hem, QPen(fade(QColor(cloth[0]), .6), .5))


def pain(p, t, v, locked, opacity, W):
    H, part = height(v), v["part"]
    step = None if part is None else 60 if part >= 1 else min(round(part * 60), 59)
    cloth = PAIN_LOCKED if locked else PAIN_CLOTH

    def back(q):
        shape = QPainterPath()
        shape.addRoundedRect(QRectF(3, 3, W - 6, H - 6), 11, 11)
        q.fillPath(shape, t.deep)
        g = QRadialGradient(QPointF(66, 74), 96)
        g.setColorAt(.4, QColor("#8f1c30"))
        g.setColorAt(.65, fade(QColor("#5a1422"), .8))
        g.setColorAt(1, fade(t.deep, 0))
        q.fillPath(shape, g)

    def art(q):
        pain_ball(q, step and step / 60, PAIN_CLOTH)
        pain_tail(q, PAIN_CLOTH)
        pain_stem(q)
    p.setOpacity(opacity / 100)
    kept(p, ("pain", H), W, H, back)
    p.setOpacity(1)
    kept(p, ("pain frame", H, locked), W, H, lambda q: pain_frame(q, H, W, cloth))
    kept(p, ("pain", step), W, 128, art)

    def write(a, b):
        words(p, 65.5, 81, v["level"], font(26 if len(v["level"]) < 4 else 22, QFont.Black), a.sail, None, None, .5)
        words(p, 65.5, 95, v["percent"], font(11.5, QFont.Bold), a.sail, None, None, .5)
        lines(p, a, v, 122, W - 122 - 28, (35, 53, 68, 88, 103))
        strip(p, b, v, 22, W - 20, font(11.5, QFont.DemiBold))
    shadowed(p, t, write)
    if locked:
        padlock(p, W - 25, 15, t.foam)


def look(draw, colors, alt, pick, body=SANS, title=SERIF, light=False, corner=4):
    """alt and pick are the logbook's every-other-row and selected-row colours."""
    names = "deep hull line brass sail foam coral mist".split()
    return SimpleNamespace(draw=draw, alt=alt, pick=pick, body=body, title=title, light=light, corner=corner,
                           **{n: QColor(c) for n, c in zip(names, colors.split(), strict=True)})


# The borders of the guide pages. Each leaves the hole QRectF(24, 46, W - 48, H - 70) clear for the web page.
def border_clip(p, W, H, shape):
    """Keeps the painting inside the silhouette and out of the page."""
    page = QPainterPath()
    page.addRect(QRectF(24, 46, W - 48, H - 70))
    p.setClipPath(shape.subtracted(page))


def border_box(x, y, w, h, r):
    path = QPainterPath()
    path.addRoundedRect(QRectF(x, y, w, h), r, r)
    return path


def border_title(title, f, room):
    """The title cut to its room, and its width."""
    m = QFontMetricsF(f)
    title = m.elidedText(title, Qt.ElideRight, room)
    return title, m.horizontalAdvance(title)


def border_spread(a, b, step):
    """Even cells of about step wide from a to b: where each starts, and their width."""
    n = max(round((b - a) / step), 1)
    return [a + (b - a) * i / n for i in range(n)], (b - a) / n


def compass_rod(p, path, width):
    """A round brass rod along a path, lit from the upper left."""
    for k, c, d in ((1.25, "#1b1006", .5), (1, "#6e4315", 0), (.72, "#b57a2c", -.15), (.45, "#e2ac4b", -.3), (.16, "#fff0c0", -.5)):
        p.strokePath(path.translated(d * width * .3, d * width * .3), QPen(QColor(c), k * width, Qt.SolidLine, Qt.FlatCap, Qt.RoundJoin))


def compass_boss(p, x, y, r):
    """A turned brass disc, bright and dark by turns as it goes round."""
    p.setPen(Qt.NoPen)
    p.setBrush(fade("#03080b", .55))
    p.drawEllipse(QPointF(x + .8, y + 1.2), r + .8, r + .8)
    turn = QConicalGradient(QPointF(x, y), 20)
    for at, c in ((0, "#7c4d18"), (.12, "#e2ac4b"), (.28, "#fff0c0"), (.42, "#c98f38"), (.6, "#6e4315"), (.78, "#d09a44"), (.88, "#8a581e"), (1, "#7c4d18")):
        turn.setColorAt(at, QColor(c))
    p.setBrush(turn)
    p.setPen(QPen(QColor("#2a1806"), .7))
    p.drawEllipse(QPointF(x, y), r, r)


def compass_rose(p, x, y, r, t):
    """A wind rose: every point has a lit and a shaded half."""
    for turn, long, a, b in ((45, .66, "#9db6b9", "#3c5a63"), (135, .66, "#9db6b9", "#3c5a63"), (225, .66, "#9db6b9", "#3c5a63"),
                             (315, .66, "#9db6b9", "#3c5a63"), (0, 1, "#ffe7a8", "#a86d24"), (90, 1, "#ffe7a8", "#a86d24"),
                             (180, 1, "#ffe7a8", "#a86d24"), (270, 1, "#ffe7a8", "#a86d24")):
        p.save()
        p.translate(x, y)
        p.rotate(turn)
        w = r * .2
        p.fillPath(outline([(0, -r * long), (-w, -w), (0, 0)]), QColor(a))
        p.fillPath(outline([(0, -r * long), (w, -w), (0, 0)]), QColor(b))
        p.restore()


def compass_border(p, t, W, H, title):
    p.save()
    shape = border_box(1, 1, W - 2, H - 2, 23)
    for x in (12.5, W - 12.5):
        boss = QPainterPath()
        boss.addEllipse(QPointF(x, H - 12.5), 11.3, 11.3)
        shape = shape.united(boss)
    f = font(17, QFont.Bold, family=t.title)
    title, wide = border_title(title, f, W - 190)
    border_clip(p, W, H, shape)
    p.fillPath(shape, blend(0, 0, 0, H, "#1c3e4a", t.hull, t.deep, "#09151b"))
    p.fillPath(border_box(1, 1, W - 2, 22, 22), blend(0, 0, 0, 23, fade("#ffffff", .1), fade("#ffffff", .01)))
    m = 12                                                   # a chart's edge: full and hollow bars, with a fine scale beside them
    for a, b, flat, mid, side in ((wide + 112, W - 54, True, 23.5, 1), (30, W - 30, True, H - m, -1), (56, H - 30, False, m, 1), (56, H - 30, False, W - m, -1)):
        starts, cell = border_spread(a, b, 34)
        for i, s in enumerate(starts):
            bar = QRectF(s, mid - 2, cell, 4) if flat else QRectF(mid - 2, s, 4, cell)
            p.fillRect(bar, t.brass.darker(118) if i % 2 == 0 else QColor("#0a161c"))
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor("#8a6226"), .8))
            p.drawRect(bar)
            p.setPen(QPen(fade(t.brass, .75), .8))
            for n in range(5):
                q, long = s + cell * n / 5, 4.4 if n == 0 else 2.4
                p.drawLine(*((QPointF(q, mid + side * 3.4), QPointF(q, mid + side * (3.4 + long))) if flat else
                             (QPointF(mid + side * 3.4, q), QPointF(mid + side * (3.4 + long), q))))
    compass_rod(p, border_box(4, 4, W - 8, H - 8, 20), 5)
    compass_rod(p, border_box(21.3, 43.3, W - 42.6, H - 64.6, 2), 3.6)
    plate = border_box(62, 9.5, wide + 42, 28, 4)            # the name plate, screwed on
    p.fillPath(plate.translated(1, 2), fade("#02070a", .6))
    p.fillPath(plate, blend(0, 9, 0, 38, "#12252d", t.deep))
    compass_rod(p, plate, 2.4)
    for x in (70, 96 + wide):
        compass_boss(p, x, 23.5, 2.6)
        p.setPen(QPen(QColor("#3a2208"), .8))
        p.drawLine(QPointF(x - 1.5, 24.8), QPointF(x + 1.5, 22.2))
    words(p, 83, 29.5, title, f, t.sail)
    for x in (12.5, W - 12.5):
        compass_boss(p, x, H - 12.5, 10.5)
        p.setPen(QPen(QColor("#4a2c0c"), .8))
        p.setBrush(QColor("#102229"))
        p.drawEllipse(QPointF(x, H - 12.5), 7.6, 7.6)
        compass_rose(p, x, H - 12.5, 7.2, t)
    for x in (23.5, W - 23.5):                               # the dial on the left, its wind rose on the right
        compass_boss(p, x, 23.5, 22)
        face = QRadialGradient(QPointF(x - 5, 16), 26)
        face.setColorAt(0, QColor("#24505e"))
        face.setColorAt(1, t.deep)
        p.setBrush(face)
        p.setPen(QPen(QColor("#2a1806"), 1))
        p.drawEllipse(QPointF(x, 23.5), 18.4, 18.4)
        for i in range(32):
            a, big = math.radians(i * 11.25), i % 8 == 0
            p.setPen(QPen(t.brass if big else fade(t.mist, .8), 1.6 if big else .7))
            r0 = 13.6 if big else 15.4
            p.drawLine(QPointF(x + r0 * math.sin(a), 23.5 - r0 * math.cos(a)), QPointF(x + 17.2 * math.sin(a), 23.5 - 17.2 * math.cos(a)))
    compass_rose(p, W - 23.5, 23.5, 15, t)
    p.save()
    p.translate(23.5, 23.5)
    p.rotate(38)
    p.fillPath(outline([(0, -15), (-3.4, 0), (3.4, 0)]).translated(.8, 1), fade("#000000", .5))
    for tip, a, b in ((-15.5, t.coral, t.coral.darker(145)), (13, t.sail, t.mist.darker(130))):
        p.fillPath(outline([(0, tip), (-3.2, 0), (0, 0)]), a)
        p.fillPath(outline([(0, tip), (3.2, 0), (0, 0)]), b)
    p.restore()
    compass_boss(p, 23.5, 23.5, 2.6)
    for x in (23.5, W - 23.5):                               # the glass
        p.fillPath(outline([(x - 15, 15), (x - 6, 7), (x + 6, 6), (x - 16, 27)]), blend(x - 14, 8, x, 24, fade("#ffffff", .22), fade("#ffffff", .02)))
    p.restore()


def terminal_screw(p, x, y, turn):
    p.setPen(QPen(QColor("#050806"), .8))
    p.setBrush(blend(x - 3, y - 3, x + 3, y + 3, "#10160f", "#5a695f"))
    p.drawEllipse(QPointF(x, y), 4.2, 4.2)
    p.setBrush(blend(x - 2, y - 3, x + 2, y + 3, "#8b9a90", "#39463f"))
    p.drawEllipse(QPointF(x, y), 3.1, 3.1)
    a = math.radians(turn)
    p.setPen(QPen(QColor("#0a0f0c"), 1))
    for a in (a, a + math.pi / 2):
        d = QPointF(2 * math.cos(a), 2 * math.sin(a))
        p.drawLine(QPointF(x, y) - d, QPointF(x, y) + d)


def terminal_border(p, t, W, H, title):
    p.save()
    shape = border_box(1, 1, W - 2, H - 2, 15)
    border_clip(p, W, H, shape)
    p.fillPath(shape, blend(0, 0, 0, H, "#46544b", "#303b34", "#29332d", "#1a221d"))
    p.setOpacity(.1)                                         # the grain of moulded plastic
    grain = QBrush(speckle(128, 128, 4, "#dff5e4", 120))
    p.fillRect(QRectF(0, 0, W, H), grain)
    p.setOpacity(1)
    p.setBrush(Qt.NoBrush)
    p.strokePath(shape, QPen(QColor("#070a08"), 2))
    p.strokePath(border_box(2.5, 2.5, W - 5, H - 5, 13.5), QPen(blend(0, 0, 0, H, fade("#dfeee4", .6), fade("#dfeee4", .1), fade("#dfeee4", .05)), 1))
    l, u, r, d = 24, 46, W - 24, H - 24                      # the slope down to the tube: dark above, lit below
    k = 8
    for pts, a, b in ((((l - k, u - k), (r + k, u - k), (r, u), (l, u)), (0, u - k, 0, u), ("#0c110e", "#050806")),
                      (((l - k, d + k), (r + k, d + k), (r, d), (l, d)), (0, d + k, 0, d), ("#4b5a50", "#1c2620")),
                      (((l - k, u - k), (l, u), (l, d), (l - k, d + k)), (l - k, 0, l, 0), ("#1b241e", "#0a0f0c")),
                      (((r + k, u - k), (r, u), (r, d), (r + k, d + k)), (r + k, 0, r, 0), ("#323e36", "#121914"))):
        p.fillPath(outline(pts), blend(*a, *b))
    for w, a in ((9, .05), (5, .1), (2, .3)):                # the phosphor shines on the slope
        p.strokePath(outline([(l, u), (r, u), (r, d), (l, d)]), QPen(fade(t.brass, a), w))
    p.strokePath(outline([(l - k, u - k), (r + k, u - k), (r + k, d + k), (l - k, d + k)]), QPen(blend(0, u - k, 0, d + k, "#060907", "#0c110e", fade("#a9bdb0", .5)), 1))
    vent = W - 32 - 12 * 7                                   # the louvres, right of the message line
    for i in range(12):
        x = vent + 7 * i
        p.strokePath(outline([(x + 4, 11), (x, 29)]), QPen(fade("#a9bdb0", .35), 3.6, Qt.SolidLine, Qt.RoundCap))
        p.strokePath(outline([(x + 3.4, 11), (x - .6, 29)]), QPen(QColor("#060907"), 3, Qt.SolidLine, Qt.RoundCap))
    line = border_box(28, 7.5, vent - 28 - 16, 25, 4)
    p.fillPath(line, t.deep)
    p.save()
    p.setClipPath(line, Qt.IntersectClip)
    bloom(p, 90, 20, 130, t.brass, .17)
    for y in range(8, 33, 3):
        p.fillRect(QRectF(28, y, W, 1), fade("#000000", .28))
    p.restore()
    p.strokePath(line, QPen(blend(0, 7, 0, 33, "#050806", "#0a0f0c", "#7c8d82"), 1.4))
    f = font(15, QFont.Bold, family=MONO)
    title, wide = border_title(title, f, vent - 28 - 16 - 62)
    glow = QPainterPath()
    glow.addText(QPointF(37, 25.5), f, "> " + title)
    for w, a in ((6, .07), (3.5, .13)):
        p.strokePath(glow, QPen(fade(t.brass, a), w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    x = words(p, 37, 25.5, "> ", f, t.brass)
    x = words(p, x, 25.5, title, f, t.sail) + 4
    p.fillRect(QRectF(x, 13.5, 8, 14), t.brass)
    x += 18
    while x < vent - 28:
        p.fillRect(QRectF(x, 19.5, 3, 2), t.line)
        x += 7
    for i in range(2):                                       # two knobs, a row of slots and the power lamp
        x = 54 + 22 * i
        p.setPen(QPen(QColor("#050806"), 1))
        p.setBrush(blend(x - 5, H - 15, x + 5, H - 4, "#82948a", "#2a352e", "#161d19"))
        p.drawEllipse(QPointF(x, H - 9.5), 5.4, 5.4)
        p.setPen(QPen(t.brass, 1.3))
        a = math.radians(-50 + 75 * i)
        p.drawLine(QPointF(x + 1.5 * math.sin(a), H - 9.5 - 1.5 * math.cos(a)), QPointF(x + 4 * math.sin(a), H - 9.5 - 4 * math.cos(a)))
    starts, wide = border_spread(104, W - 84, 24)
    for x in starts:
        p.fillPath(border_box(x + 4, H - 11, wide - 8, 3, 1.5), QColor("#080c09"))
        p.fillRect(QRectF(x + 5, H - 7.8, wide - 10, .8), fade("#a9bdb0", .3))
    p.fillPath(border_box(W - 64, H - 13, 14, 7, 2), QColor("#070b08"))
    bloom(p, W - 57, H - 9.5, 15, t.brass, .6)
    p.fillPath(border_box(W - 62.5, H - 11.5, 11, 4, 1), blend(0, H - 12, 0, H - 7, t.sail, t.brass))
    for x, y, a in ((13, 13, 20), (W - 13, 13, 65), (13, H - 13, 50), (W - 13, H - 13, 5)):
        terminal_screw(p, x, y, a)
    p.restore()


POCKET_FRUIT = ("......###...", ".....#......", "..####.###..", ".#ooo##ooo#.", "#o**oooooo+#", "#o*oo##ooo+#",
                "#ooo#oo#oo+#", "#oooo#o#o++#", ".#ooooooo+#.", ".#+ooooo++#.", "..##++++##..", "....####....")


def pocket_border(p, t, W, H, title):
    """A handheld console in the four greens of its screen, drawn in squares of two pixels."""
    ink, dark, mid, shell, pale = t.sail, t.brass, t.line, t.hull, QColor("#e2efb0")
    p.save()
    p.setRenderHint(QPainter.Antialiasing, False)
    page = QPainterPath()
    page.addRect(QRectF(0, 0, W, H))
    border_clip(p, W, H, page)

    def box(x, y, w, h, c, steps=((6, 0), (4, 2), (2, 4), (0, 6))):      # stepped corners
        for a, b in steps:
            p.fillRect(QRectF(x + a, y + b, w - 2 * a, h - 2 * b), c)
    small = ((2, 0), (0, 2))
    box(0, 0, W, H, ink, ((10, 0), (6, 2), (4, 4), (2, 6), (0, 10)))
    box(2, 2, W - 4, H - 4, mid, ((8, 0), (6, 2), (4, 4), (2, 6), (0, 8)))
    box(2, 2, W - 8, H - 8, pale, ((8, 0), (6, 2), (4, 4), (2, 6), (0, 8)))
    box(4, 4, W - 10, H - 10, shell, ((6, 0), (4, 2), (2, 4), (0, 6)))
    for x in range(12, int(W) - 12, 4):                      # a checkered row between shell and shade
        p.fillRect(QRectF(x, H - 8, 2, 2), mid)
    for y in range(12, int(H) - 12, 4):
        p.fillRect(QRectF(W - 8, y, 2, 2), mid)
    box(14, 8, W - 28, H - 28, pale)                         # the dark glass round the screen
    box(14, 8, W - 30, H - 30, mid)
    box(16, 10, W - 32, H - 32, dark)
    box(20, 42, W - 40, H - 64, ink, small)
    for side in (7, W - 14):                                 # grips
        a = round((H * .5 - 44) / 2) * 2
        for i in range(12):
            p.fillRect(QRectF(side, a + 8 * i, 4, 2), mid)
            p.fillRect(QRectF(side, a + 8 * i + 2, 4, 2), pale)
    k = p.deviceTransform().m11()                            # as wide as pixel_words() will make the title
    room, big, low = W - 190, max(round(2.4 * k), 1) / k, max(round(1.2 * k), 1) / k
    fits = len(title) * 6 * big <= room
    wide = len(title) * 6 * big if fits else min(len(title) * 6 * low, room)
    left = round((W - wide - 32) / 4) * 2
    p.setPen(Qt.NoPen)
    for y, c in ((18, t.deep), (26, mid), (34, mid)):        # the stripes run up to the name
        p.fillRect(QRectF(44, y, left - 56, 2), c)
        p.fillRect(QRectF(left + 2 * round(wide / 2) + 44, y, W - 88 - left - 2 * round(wide / 2), 2), c)
    p.fillRect(QRectF(26, 22, 10, 10), ink)                  # the battery lamp
    p.fillRect(QRectF(28, 24, 6, 6), t.deep)
    p.fillRect(QRectF(28, 24, 2, 2), pale)
    for y, row in enumerate(POCKET_FRUIT):
        for x, c in enumerate(row):
            if c != ".":
                p.fillRect(QRectF(left + 2 * x, 14 + 2 * y, 2, 2), {"#": ink, "o": shell, "*": pale, "+": mid}[c])
    words(p, left + 32, 34 if fits else 30, title, 2, t.deep, room)
    y = H - 18                                               # the cross and the two buttons
    p.fillRect(QRectF(44, y, 4, 12), ink)
    p.fillRect(QRectF(40, y + 4, 12, 4), ink)
    p.fillRect(QRectF(44, y, 2, 2), dark)
    p.fillRect(QRectF(40, y + 4, 2, 2), dark)
    for x in (W - 70, W - 54):
        box(x, y, 12, 12, ink, small)
        box(x + 2, y + 2, 8, 6, dark, small)
        p.fillRect(QRectF(x + 4, y + 2, 2, 2), shell)
    for i in range(2):
        x = round(W / 4) * 2 - 30 + 34 * i
        box(x, y + 2, 26, 6, ink, small)
        p.fillRect(QRectF(x + 2, y + 4, 20, 2), dark)
    p.restore()


def sunset_neon(p, path, color, width=1.6):
    """A neon tube along a path, with its bloom."""
    p.setBrush(Qt.NoBrush)
    for k, c in ((8, fade(color, .05)), (6, fade(color, .07)), (4.2, fade(color, .1)), (2.4, fade(color, .25)), (1, color), (.35, QColor("#ffffff"))):
        p.strokePath(path, QPen(c, width * k, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))


def sunset_border(p, t, W, H, title):
    p.save()
    shape = outline([(18, 1), (W - 1, 1), (W - 1, H - 18), (W - 18, H - 1), (1, H - 1), (1, 18)])
    border_clip(p, W, H, shape)
    p.fillPath(shape, blend(0, 0, 0, H, t.deep, t.hull, t.deep))
    sky = blend(0, 0, 0, 42, "#150624", "#2a0b46", "#5a1668", "#b82a80")
    p.fillRect(QRectF(0, 0, W, 42), sky)
    rnd = random.Random(8)
    for _ in range(round(W / 16)):
        p.fillRect(QRectF(rnd.uniform(20, W - 20), rnd.uniform(4, 22), 1, 1), fade("#ffffff", rnd.uniform(.25, .8)))
    cx = W - 78
    bloom(p, cx, 36, 90, "#ff5c9a", .55)
    sun = blend(0, 7, 0, 42, "#fff07a", "#ffb53e", "#ff5f6a", "#e0369a")
    disc = QPainterPath()
    disc.addEllipse(QPointF(cx, 34), 27, 27)
    for i in range(5):
        cut = QPainterPath()
        cut.addRect(QRectF(cx - 30, 23 + i * 4, 60, .8 + i * .45))
        disc = disc.subtracted(cut)
    p.save()
    p.setClipRect(QRectF(0, 0, W, 42), Qt.IntersectClip)
    p.fillPath(disc, sun)
    x, ridge = -14, []                                       # low hills, every peak lit on the side of the sun
    while x < W + 40:
        peak, close = len(ridge) % 2, abs(x - cx) < 40
        ridge.append((x, rnd.uniform(36, 39) if peak and close else rnd.uniform(24, 34) if peak else rnd.uniform(38, 41)))
        x += rnd.uniform(9, 24)
    ridge = ridge[:len(ridge) // 2 * 2 - 1]
    p.fillPath(outline([(-14, 46), *ridge, (ridge[-1][0], 46)]), blend(0, 24, 0, 43, "#3b1264", "#16062a"))
    for i in range(1, len(ridge) - 1, 2):
        (x, y), side = ridge[i], ridge[i + 1] if ridge[i][0] < cx else ridge[i - 1]
        p.fillPath(outline([(x, y), side, (side[0], 43), (x + (side[0] - x) * .3, 43), (x + (side[0] - x) * .1, (y + 43) / 2)]),
                   blend(0, 24, 0, 43, "#b0348f", "#4a1470"))
    far = QPainterPath(QPointF(*ridge[0]))
    for q in ridge[1:]:
        far.lineTo(*q)
    p.strokePath(far, QPen(fade(t.brass, .8), .8))
    p.restore()
    p.fillRect(QRectF(0, 42, W, 4), t.deep)
    floor = H - 24                                           # the floor runs to a point behind the page
    p.fillRect(QRectF(0, floor, W, 24), blend(0, floor, 0, H, "#4a1470", "#1c0834"))
    lean, n = 90 / (W / 2), round(W / 2 / 26)
    p.setPen(QPen(fade(t.brass, .55), .9))
    for i in range(-n - 4, n + 5):
        q = i * 26
        p.drawLine(QPointF(W / 2 + q * (1 - lean), floor), QPointF(W / 2 + q, H))
    for y, a in ((3, .35), (7, .5), (13, .7), (21, .9)):
        p.setPen(QPen(fade(t.brass, a), .9))
        p.drawLine(QPointF(0, floor + y), QPointF(W, floor + y))
    for x in (0, W - 24):                                    # the sides: dark glass with a run of lights, pink to blue
        p.fillRect(QRectF(x, 46, 24, H - 70), blend(x, 0, x + 24, 0, "#1a0730", "#2f0f4e", "#1a0730"))
        starts, tall = border_spread(64, H - 42, 26)
        for i, y in enumerate(starts):
            c, k = mixed(t.brass, t.foam, i / max(len(starts) - 1, 1)), x + 12
            p.fillPath(outline([(k - 4, y + 5), (k + 4, y + 2), (k + 4, y + tall - 8), (k - 4, y + tall - 5)]), fade(c, .28))
            p.strokePath(outline([(k - 4, y + 5), (k + 4, y + 2), (k + 4, y + tall - 8), (k - 4, y + tall - 5)]), QPen(fade(c, .9), .8))
    tube = blend(0, 0, 0, H, t.brass, t.brass, "#b98cff", t.foam)
    rim = outline([(19, 4), (W - 4, 4), (W - 4, H - 19), (W - 19, H - 4), (4, H - 4), (4, 19)])
    p.strokePath(shape, QPen(t.deep, 5))
    for w, a in ((13, .05), (11, .05), (9, .06), (7, .08), (5, .12), (3.4, .2)):
        p.setOpacity(a)
        p.strokePath(rim, QPen(tube, w))
    p.setOpacity(1)
    p.strokePath(rim, QPen(tube, 2))
    p.strokePath(rim, QPen(fade("#ffffff", .75), .7))
    sunset_neon(p, outline([(22.5, 44.5), (W - 22.5, 44.5), (W - 22.5, H - 22.5), (22.5, H - 22.5)]), t.foam, 1)
    f = font(18, QFont.Black, True)
    title, wide = border_title(title, f, W - 190)
    plate = outline([(34, 9), (wide + 66, 9), (wide + 59, 36), (27, 36)])
    p.fillPath(plate, fade("#12041f", .92))
    sunset_neon(p, plate, t.brass, 1.1)
    words(p, 46.2, 29.9, title, f, QColor("#c2267f"))
    words(p, 45, 28.5, title, f, t.sail)
    p.restore()


def creation_mini(p, x, y, k, draw):
    """Draws part of the cube k times its size, with its middle at x y."""
    p.save()
    p.translate(x, y)
    p.scale(k, k)
    p.translate(-66, -51.5)
    draw(p)
    p.restore()


def creation_border(p, t, W, H, title):
    def cut(d, c, x=0, y=0, w=W, h=H):
        a, b, f, e = x + d, x + w - d, y + d, y + h - d
        return outline([(a + c, f), (b - c, f), (b, f + c), (b, e - c), (b - c, e), (a + c, e), (a, e - c), (a, f + c)])
    p.save()
    shape = cut(1, 13)
    border_clip(p, W, H, shape)
    p.fillPath(shape, blend(0, 0, W * .2, H, "#4a5370", "#2f3650", "#20263a", "#1a1f2e", "#272e42"))
    p.strokePath(shape, QPen(QColor("#05060a"), 2))
    p.strokePath(cut(2.5, 12.4), QPen(blend(0, 0, 0, H, fade("#c9d4f5", .8), fade("#c9d4f5", .15), fade("#c9d4f5", .08)), .9))
    lip = outline([(24, 46), (W - 24, 46), (W - 24, H - 24), (24, H - 24)])
    p.strokePath(lip, QPen(QColor("#05060a"), 5))
    p.strokePath(outline([(21, 43), (W - 21, 43), (W - 21, H - 21), (21, H - 21)]),
                 QPen(blend(0, 43, 0, H - 21, fade("#c9d4f5", .1), fade("#c9d4f5", .2), fade("#c9d4f5", .55)), .8))
    f = font(17, QFont.Bold)
    title, wide = border_title(title, f, W - 190)
    plate = 58 + wide + 36
    for a, b, mid, flat, hues in ((plate + 6, W - 50, 22, True, (300, 412)), (52, H - 30, W - 11.5, False, (385, 345)),
                                  (30, W - 30, H - 11.5, True, (548, 400)), (52, H - 30, 11.5, False, (278, 196))):
        starts, long = border_spread(a, b, 132)              # modules with a neon bar let into each; the colours run on
        for i, s in enumerate(starts):
            g, h = (hues[0] + (hues[1] - hues[0]) * (i + n) / len(starts) for n in (0, 1))
            if i:                                            # the joint
                for d, w, c in ((-.5, 1, "#05060a"), (.5, .8, "#7c89b5")):
                    p.fillRect(QRectF(s + d, 2 if mid < 30 else H - 21, w, 41 if mid < 30 else 19) if flat else
                               QRectF(2 if mid < 30 else W - 21, s + d, 19, w), QColor(c))
            line = [QPointF(q, mid) if flat else QPointF(mid, q) for q in (s + 11, s + long - 11)]
            tube = lambda a, light=0.0: QPen(blend(line[0].x(), line[0].y(), line[1].x(), line[1].y(), creation_hue(g, a, light), creation_hue(h, a, light)), 1)
            for width, pen in ((9.4, QPen(fade("#aebae0", .3), 1)), (8.4, QPen(QColor("#04050a"), 1)), (8, tube(.13)), (5, tube(.25)), (2.4, tube(1)), (.9, tube(1, .8))):
                pen.setWidthF(width)
                pen.setCapStyle(Qt.RoundCap)
                p.setPen(pen)
                p.drawLine(*line)
    for x, y, w, h in ((3, 3, 46, 41), (W - 47, 3, 44, 41), (3, H - 25, 23, 22), (W - 26, H - 25, 23, 22)):      # the corner bays
        bay = cut(0, 9 if w > 30 else 7, x, y, w, h)
        p.fillPath(bay, blend(x, y, x + w, y + h, "#05060c", "#10131f", "#1b2136"))
        p.strokePath(bay, QPen(blend(x, y, x, y + h, "#030408", "#5d6a94"), .9))
    sign = cut(0, 6, 56, 8, plate - 56, 29)                  # the name plate
    p.fillPath(sign.translated(0, 1.5), fade("#020308", .6))
    p.fillPath(sign, blend(0, 8, 0, 37, "#1c2233", "#0d101b", "#080a12"))
    p.strokePath(sign, QPen(QColor("#5d6a94"), .9))
    rim = blend(62, 0, plate - 6, 0, *(creation_hue(h) for h in (265, 300, 340, 385, 410)))
    for w, a in ((4, .25), (1.3, 1)):
        p.setOpacity(a)
        p.setPen(QPen(rim, w, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(62, 8), QPointF(plate - 6, 8))
    p.setOpacity(1)
    words(p, 74, 29, title, f, t.sail)
    bloom(p, 26, 24, 26, "#4a5cff", .5)
    creation_mini(p, 26, 24, .47, lambda q: [creation_block(q, x, y, z) for z in range(3) for x in range(3) for y in range(3) if 2 in (x, y, z)])
    for x, y, k, at, h in ((W - 25, 23, 1.02, (2, 1, 2), 20), (14.5, H - 14, .56, (0, 2, 0), 210), (W - 14.5, H - 14, .56, (2, 1, 0), 60)):
        bloom(p, x, y, 21 * k + 5, creation_hue(h), .45)     # one block of the cube in every other corner
        c = creation_at(at[0] - 1, at[1] - 1, at[2] - 1)
        creation_mini(p, x - (c.x() - 66) * k, y - (c.y() - 51.5) * k, k, lambda q: creation_block(q, *at))
    p.restore()


def dragon_tube(p, at, lit=0):
    """Scales, belly and fin along stations from tail to head: how far, x, y, direction x and y, radius, roll in degrees."""
    def spot(i, u, ahead=0.0):
        _, x, y, cx, cy, r, _ = at[i]
        return QPointF(x - cy * r * u + cx * ahead, y + cx * r * u + cy * ahead)
    last = len(at) - 1
    rim = lambda a, b, u: QPolygonF([spot(i, -u) for i in range(a, b + 1)] + [spot(i, u) for i in range(b, a - 1, -1)])
    gold = sum(k < lit for k, *_ in at) - 1
    p.setPen(QPen(fade(QColor("#000000"), .45), 3, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(dragon_tone(DRAGON_GREEN, 0))
    p.drawPolygon(rim(0, last, 1).translated(.6, 1.6))
    if gold > 0:
        p.setBrush(Qt.NoBrush)
        for w, a in ((14, .04), (11.5, .045), (9, .055), (6.5, .07), (4, .1), (2, .16)):
            p.setPen(QPen(fade(QColor("#ffb41e"), a), w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPolygon(rim(0, gold, 1))
    p.setPen(Qt.NoPen)
    for i in range(last):
        k, x, y, cx, cy, r, roll = at[i]
        on = i <= gold
        skin, fin = (DRAGON_GOLD, DRAGON_GOLD) if on else (DRAGON_GREEN, DRAGON_MANE)
        step = 1 + r * .42

        def tone(th):                                        # how much light falls on this side of the tube
            n, z = math.sin(th), math.cos(th)
            return round(6 + 15 * max(.5 * cy * n - .68 * cx * n + .54 * z, 0) + (3 if on else 0))
        p.setBrush(dragon_tone(skin, 3))
        p.drawPolygon(QPolygonF([spot(i, -1), spot(i + 1, -1), spot(i + 1, 1), spot(i, 1)]))
        for a in range(-165, 180, 30):
            th = math.radians(a + roll + 15 * (i % 2))
            if math.cos(th) < .08:
                continue
            far = abs((a + 15 * (i % 2) + 180) % 360 - 180)
            u, h = math.sin(th), .27 * math.cos(th) + .05
            if far > 128:                                    # belly plates
                p.setBrush(dragon_tone(DRAGON_GOLD if on else DRAGON_HORN, tone(th) + 2))
                p.drawPolygon(QPolygonF([spot(i, u - h, -step * .3), spot(i, u - h, step * .75), spot(i, u + h, step * .75), spot(i, u + h, -step * .3)]))
                continue
            for grow, tip, c in ((1.0, 1.25, 1), (.74, .9, tone(th))):
                p.setBrush(dragon_tone(skin, c))
                p.drawPolygon(QPolygonF([spot(i, u - h * grow, step * .7), spot(i, u - h * grow, -step * .25 * tip), spot(i, u - h * .5 * grow, -step * .85 * tip),
                                         spot(i, u, -step * 1.1 * tip), spot(i, u + h * .5 * grow, -step * .85 * tip), spot(i, u + h * grow, -step * .25 * tip),
                                         spot(i, u + h * grow, step * .7)]))
        if i % 2 == 0 and r > 1.5:                           # the fin along the back
            u = math.sin(math.radians(roll))
            tip = spot(i, u * 1.5, -step * 1.9)
            p.setBrush(dragon_tone(fin, 2))
            p.drawPolygon(QPolygonF([spot(i, u * .85, -step * .9), tip, spot(i, u * .85, step * 1.5)]))
            p.setBrush(dragon_tone(fin, 17))
            p.drawPolygon(QPolygonF([spot(i, u * .9, -step * .2), tip, spot(i, u * .9, step * 1.1)]))
    if 0 < gold < last - 1:                                  # the front of the energy
        c = spot(gold, 0)
        for r, a in ((15, .55), (6, .95)):
            g = QRadialGradient(c, r)
            g.setColorAt(0, fade(QColor("#fffbe0"), a))
            g.setColorAt(.4, fade(QColor("#ffd23c"), a * .5))
            g.setColorAt(1, fade(QColor("#ffb41e"), 0))
            p.setBrush(g)
            p.drawEllipse(c, r, r)


def dragon_medal(p, x, y, r):
    """A golden ring with a round eye, as on the rings around the fruit."""
    p.setPen(Qt.NoPen)
    p.setBrush(fade(QColor("#000000"), .4))
    p.drawEllipse(QPointF(x + .8, y + 1.4), r + .6, r + .6)
    for k, a, b in ((1, 0, 0), (.9, 24, 11), (.66, 5, 15), (.58, 1, 0), (.36, 24, 15)):
        p.setBrush(dragon_shade((x - r * k, y - r * k), (x + r * k, y + r * k), DRAGON_GOLD, a, b))
        p.drawEllipse(QPointF(x, y), r * k, r * k)


def dragon_border(p, t, W, H, title):
    """The dragon runs all around the page in a golden channel, from the tail at the name plate to the head on its other side."""
    f = font(19, QFont.Bold, family=BOOK)
    half = min(QFontMetricsF(f).horizontalAdvance(title) / 2 + 30, W / 2 - 122)
    mid, left, right = W / 2, W / 2 - half, W / 2 + half
    hole, case = QPainterPath(), QPainterPath()
    hole.addRect(QRectF(24, 46, W - 48, H - 70))
    case.addRoundedRect(QRectF(1, 1, W - 2, H - 2), 11, 11)
    case = case.subtracted(hole)
    p.save()
    p.setClipPath(case, Qt.IntersectClip)
    p.fillPath(case, dragon_shade((0, 0), (W * .4, H), DRAGON_GREEN, 4, 2, 1))
    p.setBrush(Qt.NoBrush)
    for i in range(int((W - 40) / 46)):                      # quiet cloud scrolls in the lacquer of the top band
        x, y = 30 + i * 46, 12 + i % 2 * 20
        p.setPen(QPen(fade(dragon_tone(DRAGON_GREEN, 11), .55), 1, Qt.SolidLine, Qt.RoundCap))
        for dx, r, a, n in ((0, 7, 0, 210), (0, 3.6, -60, 250), (13, 5, 10, 180), (-12, 4.5, -10, 190)):
            p.drawArc(QRectF(x + dx - r, y - r, 2 * r, 2 * r), a * 16, n * 16)
    for box, r, a, b in ((QRectF(2.6, 2.6, W - 5.2, H - 5.2), 9.5, 22, 7), (QRectF(21.9, 43.9, W - 43.8, H - 65.8), 2, 8, 22)):
        for w, lift in ((4.2, None), (2.8, 0), (1, 4)):      # the rims; the inner one catches the light on its far side
            g = dragon_shade((0, 0), (W, H), DRAGON_GOLD, a + (lift or 0), 12, b + (lift or 0))
            p.setPen(QPen(dragon_tone(DRAGON_GOLD, 0) if lift is None else g, w))
            p.drawRoundedRect(box, r, r)

    run = QPainterPath(QPointF(left - 6, 24))                # the way of the body, from tail to neck
    run.lineTo(30, 24)
    run.cubicTo(17, 24, 12, 30, 12, 46)
    run.lineTo(12, H - 36)
    run.cubicTo(12, H - 20, 20, H - 12, 36, H - 12)
    run.lineTo(W - 36, H - 12)
    run.cubicTo(W - 20, H - 12, W - 12, H - 20, W - 12, H - 36)
    run.lineTo(W - 12, 44)
    run.cubicTo(W - 12, 30, W - 18, 25, W - 32, 25)
    run.lineTo(right + 52, 27)
    long, at, s = run.length(), [], 0.0
    while s < long:
        k = s / long
        q, a = run.pointAtPercent(k), math.radians(run.angleAtPercent(k))
        cx, cy, r = math.cos(a), -math.sin(a), .6 + 7 * min(s / 330, 1) ** .7 + max(1 - (long - s) / 90, 0) * 1.8
        top = min(max((46 - q.y()) / 20, 0), 1) * min(s / 60, 1) * min((long - s) / 60, 1)
        sway = (.7 + 3.8 * top) * math.sin(s / 23)
        slope = (.7 + 3.8 * top) / 23 * math.cos(s / 23)
        at.append((k, q.x() - cy * sway, q.y() + cx * sway, cx - cy * slope, cy + cx * slope, r, 42 + 16 * math.sin(s / 71)))
        s += 1 + r * .42

    def strand(front):                                       # a ring of energy that winds around the body
        for lag, wide in ((0, 1.5), (2.5, .8)):
            path, on = QPainterPath(), False
            for i, (k, x, y, cx, cy, r, _) in enumerate(at):
                turn = k * long / 27 + lag
                if (math.sin(turn) >= 0) == front and 120 < k * long < long - 60:
                    u = 1.08 * r * math.cos(turn)
                    q = QPointF(x - cy * u, y + cx * u)
                    path.lineTo(q) if on else path.moveTo(q)
                    on = True
                else:
                    on = False
            for w, c, a in ((wide * 4, "#ffae1e", .16), (wide + 1, "#7a3600", .8), (wide, "#ffc93a", 1), (wide * .4, "#fffbd8", .95))[0 if front else 1:]:
                p.strokePath(path, QPen(fade(QColor(c), a if front else a * .6), w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    strand(False)
    dragon_tube(p, at)
    p.setBrush(Qt.NoBrush)
    strand(True)
    for x, y in ((12, H / 2 + 11), (W - 12, H / 2 + 11), (mid, H - 12)):
        dragon_medal(p, x, y, 10.5)

    plate = QPainterPath(QPointF(left + 9, 5))               # the name plate, with cusped corners
    for (ax, ay), (cx, cy), (bx, by) in (((right - 9, 5), (right - 7.5, 12.5), (right, 14)), ((right, 32), (right - 7.5, 33.5), (right - 9, 41)),
                                         ((left + 9, 41), (left + 7.5, 33.5), (left, 32)), ((left, 14), (left + 7.5, 12.5), (left + 9, 5))):
        plate.lineTo(ax, ay)
        plate.quadTo(cx, cy, bx, by)
    plate.closeSubpath()
    for d, a in ((3, .2), (1.6, .35)):
        p.strokePath(plate.translated(0, d), QPen(fade(QColor("#000000"), a), 4))
    p.fillPath(plate, dragon_shade((0, 5), (0, 41), DRAGON_GREEN, 1, 4, 7))
    for w, a, b in ((4, 0, 0), (2.6, 23, 8), (.9, 24, 16)):
        p.strokePath(plate, QPen(dragon_shade((left, 4), (left + 30, 44), DRAGON_GOLD, a, b), w))
    p.save()
    p.translate(mid, 23)
    p.scale(1 - 9 / half, .74)
    p.translate(-mid, -23)
    p.strokePath(plate, QPen(fade(dragon_tone(DRAGON_GOLD, 15), .55), .9))
    p.restore()
    words(p, mid, 30.5, title, f, fade(QColor("#000000"), .7), 2 * half - 44, None, .5)
    words(p, mid, 29.5, title, f, t.sail, 2 * half - 44, None, .5)
    p.translate(right + 6, 2)
    p.scale(.322, .322)
    dragon_head(p)
    p.restore()


def pain_rim(W, H):
    """Gives spot(s, u), clockwise from the top left; u runs from -1 on the outer edge to 1 at the hole. And the eight runs."""
    boxes = (2.2, 2.2, W - 2.2, H - 2.2, 15), (23.2, 45.2, W - 23.2, H - 23.2, 3)
    runs = [W - 64, 34, H - 92, 28, W - 54, 28, H - 92, 34]  # the sides with the corner that follows each

    def arc(box, j, f):
        x0, y0, x1, y1, r = box
        a = math.radians(90 * (j + f) - 90)
        return (x1 - r if j % 4 < 2 else x0 + r) + r * math.cos(a), (y0 + r if j % 4 in (0, 3) else y1 - r) + r * math.sin(a)

    def spot(s, u):
        s, i = s % sum(runs), 0
        while s > runs[i]:
            s -= runs[i]
            i += 1
        f, j, ends = s / runs[i], i // 2, []
        for box in boxes:
            if i % 2:
                ends.append(arc(box, j, f))
            else:
                (ax, ay), (bx, by) = arc(box, j - 1, 1), arc(box, j, 0)
                ends.append((ax + (bx - ax) * f, ay + (by - ay) * f))
        (ox, oy), (ix, iy) = ends
        k = (u + 1) / 2
        return QPointF(ox + (ix - ox) * k, oy + (iy - oy) * k)
    return spot, runs


def pain_wrap(p, spot, a, b, lean, cloth, rnd):
    """One turn of bandage across the border, from a to b. The cloth runs across, so folds and hem follow the seam."""
    def seam(s, lo=-.97, hi=.97, n=8):                       # it bows, as the border is padded
        return [spot(s + lean * u + 3.5 * (1 - u * u), u) for u in (lo + (hi - lo) * i / n for i in range(n + 1))]
    band = lambda s0, s1: QPolygonF(seam(s0) + seam(s1)[::-1])
    p.setPen(Qt.NoPen)
    for d, c in ((6, .12), (3.5, .2), (1.6, .36)):           # the shadow on the turn below
        p.setBrush(fade(QColor("#5a1420"), c))
        p.drawPolygon(band(a - d, a + 4))
    m = (a + b) / 2
    out, into = spot(m, -1), spot(m, 1)
    sun = (into.x() - out.x()) * .5 + (into.y() - out.y()) * .8 > 0
    piece = band(a, b + 4)
    p.setBrush(pain_shade(out, into, *(cloth[i] for i in ((2, 3, 4, 3, 2, 2, 1, 0) if sun else (0, 1, 2, 2, 3, 3, 2, 1)))))
    p.drawPolygon(piece)
    white, tuck = QColor("#ffffff"), QColor(cloth[0])
    p.setBrush(pain_shade(spot(a, 0), spot(b + 3, 0), fade(white, .35), fade(white, .1), fade(tuck, .06), fade(tuck, .5)))
    p.drawPolygon(piece)
    p.setPen(QPen(fade(tuck, .12), .5))
    for i in range(1, int((b - a) / 2.4)):
        p.drawPolyline(QPolygonF(seam(a + i * 2.4, n=5)))
    for at in (.34, .62):                                    # soft folds that start at one side and fade out
        at, far, left = a + (b - a) * (at + rnd.uniform(-.08, .08)), rnd.uniform(.75, 1.3), rnd.random() < .5
        fold = seam(at, -.97, -.97 + far) if left else seam(at, .97, .97 - far)
        for c, k, w, d in ((tuck, .3, 2.6, 0), (tuck, .5, .8, 0), (white, .7, 1, 1.3)):
            p.setPen(QPen(pain_shade(fold[0], fold[-1], fade(c, k), fade(c, k * .7), fade(c, 0)), w, Qt.SolidLine, Qt.RoundCap))
            p.drawPolyline(QPolygonF(fold).translated(d * .5, d * .8))
    p.setPen(QPen(fade(tuck, .7), .6))
    p.drawPolyline(QPolygonF(seam(a + 2.4)))                 # the woven hem
    p.setPen(QPen(QColor(cloth[4]), 1))
    p.drawPolyline(QPolygonF(seam(a + .3)))


def pain_border(p, t, W, H, title):
    """Broad bandages wound around the page. The red energy shows between them, in the name plate and in the fruit."""
    spot, runs = pain_rim(W, H)
    hole, case = QPainterPath(), QPainterPath()
    hole.addRect(QRectF(24, 46, W - 48, H - 70))
    case.addRoundedRect(QRectF(1, 1, W - 2, H - 2), 15, 15)
    case = case.subtracted(hole)
    p.save()
    p.setClipPath(case, Qt.IntersectClip)
    base = QPainterPath()
    base.addRoundedRect(QRectF(4, 4, W - 8, H - 8), 13, 13)
    p.fillPath(base, QColor("#a30f2a"))
    p.setPen(Qt.NoPen)
    rnd, s, turns = random.Random(4), 0, []
    for i, long in enumerate(runs):
        n = 2 if i % 2 else max(round(long / (38 if i else 42)), 1)
        cuts = [0] + [long * (j + rnd.uniform(-.17, .17) * (i % 2 == 0)) / n for j in range(1, n)] + [long]
        for a, b in zip(cuts, cuts[1:]):
            gap = rnd.uniform(5, 8) if i % 2 == 0 and a and rnd.random() < .26 else 0
            turns.append((s + a + gap, s + b, (rnd.uniform(6, 9), rnd.uniform(13, 17))[i == 0]))
        s += long
    p.save()
    p.setClipPath(base, Qt.IntersectClip)
    for a, b, lean in turns:
        mid, r = spot(a - 3, 0), 26                          # light in the gap the next turn leaves
        g = QRadialGradient(mid, r)
        g.setColorAt(0, QColor("#ffb07e"))
        g.setColorAt(.45, QColor("#ff4f50"))
        g.setColorAt(1, fade(QColor("#c5142f"), 0))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawEllipse(mid, r, r)
    p.restore()
    for a, b, lean in turns:
        pain_wrap(p, spot, a, b, lean, PAIN_CLOTH, rnd)
    p.setBrush(Qt.NoBrush)
    for box, c, w in ((QRectF(23.4, 45.4, W - 46.8, H - 68.8), "#3c0c16", 1.3), (QRectF(22, 44, W - 44, H - 66), "#7a3438", 1.4)):
        p.setPen(QPen(fade(QColor(c), .9 if w == 1.3 else .4), w))
        p.drawRect(box)

    f = font(19, QFont.ExtraBold)
    half = min(QFontMetricsF(f).horizontalAdvance(title) / 2 + 26, W / 2 - 62)
    mid = W / 2
    plate = QPainterPath()                                   # an opening in the bandages, with a rolled hem
    plate.addRoundedRect(QRectF(mid - half, 8.5, 2 * half, 29), 11, 11)
    for d, w, a in ((2.4, 11, .16), (1.6, 9, .22), (.8, 7.4, .4)):
        p.strokePath(plate.translated(0, d), QPen(fade(QColor("#5a1420"), a), w))
    p.strokePath(plate, QPen(pain_shade(QPointF(0, 4), QPointF(0, 42), *(PAIN_CLOTH[i] for i in (4, 3, 2, 1, 2))), 6.4))
    p.strokePath(plate, QPen(fade(QColor(PAIN_CLOTH[0]), .55), .6, Qt.DashLine))
    p.fillPath(plate, pain_shade(QPointF(0, 8), QPointF(0, 38), "#1b050b", "#3a0a16", "#8c1428"))
    p.save()
    p.setClipPath(plate, Qt.IntersectClip)
    p.translate(mid, 41)
    p.scale(half * 1.05, 17)
    g = QRadialGradient(QPointF(0, 0), 1)
    for at, c in ((0, fade(QColor("#ff6a5a"), .85)), (.5, fade(QColor("#e02a42"), .5)), (1, fade(QColor("#c5142f"), 0))):
        g.setColorAt(at, c)
    p.fillRect(QRectF(-1, -1, 2, 2), g)
    p.restore()
    p.strokePath(plate, QPen(pain_shade(QPointF(0, 8), QPointF(0, 38), "#5c1420", "#c4453f", "#ffc4b2"), 1.5))
    words(p, mid, 30.8, title, f, fade(QColor("#1a0308"), .8), 2 * half - 30, None, .5)
    words(p, mid, 29.6, title, f, QColor("#fff6f2"), 2 * half - 30, None, .5)
    p.save()                                                 # a loose end at the corner
    p.translate(W - 66, H - 74)
    p.scale(.6, .6)
    pain_tail(p, PAIN_CLOTH)
    p.restore()
    g = QRadialGradient(QPointF(25, 28), 40)                 # the fruit in the other corner, and its shadow
    g.setColorAt(.4, fade(QColor("#3c0612"), .8))
    g.setColorAt(1, fade(QColor("#5a1420"), 0))
    p.fillPath(base.subtracted(hole), g)
    p.scale(.395, .395)
    pain_ball(p, 1, PAIN_CLOTH)
    pain_tail(p, PAIN_CLOTH)
    pain_stem(p)
    p.restore()


# The borders are too large for one relief map, so each length of the frame gets its own, in the frame's coordinates.
def relief_bars(p, bars, draw):
    for x, y, w, h in bars:
        for i in range(0, max(w, h), 240):
            one = QRect(x + i, y, min(240, w - i), h) if w > h else QRect(x, y + i, w, min(240, h - i))
            p.save()
            p.setClipRect(one, Qt.IntersectClip)
            draw(QRectF(one).adjusted(-12, -12, 12, 12))         # wider, so light and glow run on from length to length
            p.restore()


def relief_part(box, k, draw):
    """A relief map of one box of the frame."""
    return relief_map(box.width(), box.height(), k, lambda q: (q.translate(-box.topLeft()), draw(q)))


def relief_lay(m, box, k, stops):
    brush = relief_ink(m, k, stops)
    brush.setTransform(QTransform(1 / k, 0, 0, 1 / k, box.x(), box.y()))
    return brush


def relief_weave(k, cells, seed, curve=None):
    """Noise as an endless brush: a tile and its mirrored copies, so that no edge shows."""
    one = relief_noise(160, 160, k, cells, seed)
    one = relief_curve(one, curve) if curve else one
    n = one.width()
    m = QImage(2 * n, 2 * n, QImage.Format_Grayscale8)
    q = QPainter(m)
    for x in (0, 1):
        for y in (0, 1):
            q.drawImage(x * n, y * n, one.mirrored(bool(x), bool(y)))
    q.end()
    brush = QBrush(m)
    brush.setTransform(QTransform.fromScale(1 / k, 1 / k))
    return brush


def magma_seams(W, H, plate, r):
    """Where the lava runs between the blocks: bent strips as (points of the middle line, their half widths)."""
    strips, pools = [], [(24, 25, 20), (W - 17, 20, 10), (14, H - 13, 9), (W - 14, H - 13, 10)]

    def strip_of(points, widths, wild):
        out = []
        for (x, y), (a, b) in zip(points, points[1:]):
            n = max(round(math.hypot(a - x, b - y) / 7), 1)
            out += [(x + (a - x) * i / n, y + (b - y) * i / n) for i in range(n)]
        out = [points[0]] + [(x + r.uniform(-wild, wild), y + r.uniform(-wild, wild)) for x, y in out[1:]] + [points[-1]]
        wide = [widths[0] + (widths[1] - widths[0]) * i / (len(out) - 1) for i in range(len(out))]
        return out, [wide[0]] + [w * r.uniform(.75, 1.3) for w in wide[1:-1]] + [wide[-1]]

    def run(x, y, a, b, lo, hi):
        """One side: a stream down the middle, and cracks from it to both edges. lo and hi are the distances to those."""
        size = math.hypot(a - x, b - y)
        n = max(round(size / 62), 1)
        ux, uy = (a - x) / size, (b - y) / size
        spot = lambda i, off: (x + ux * size * i / n - uy * off, y + uy * size * i / n + ux * off)
        line = [spot(i, r.uniform(-2.2, 2.2) * (0 < i < n)) for i in range(n + 1)]
        wide = [r.uniform(1.5, 4) for _ in line]
        strips.extend(strip_of(line[i:i + 2], wide[i:i + 2], .7) for i in range(n))
        for i in range(n):
            for far in (lo, hi) if i % 2 else (lo,) if r.random() < .5 else (hi,):
                at, lean = i + r.uniform(.25, .75), r.uniform(-.16, .16)
                strips.append(strip_of([spot(at, 0), spot(at + lean, far)], (2.1, .9), .9))
    left, right = plate
    run(40, 25, left, 24, -25, 22)
    run(W - 22, 23, right, 24, 25, -22)
    run(12.5, 40, 12.5, H - 16, 14, -12)
    run(W - 12.5, 26, W - 12.5, H - 16, 14, -12)
    run(20, H - 12, W - 20, H - 12, -12, 13)
    return strips, pools


def magma_border(p, t, W, H, title):
    k, r, black = p.deviceTransform().m11(), random.Random(31), QColor(0, 0, 0)
    f = font(15, QFont.Black, False, t.title, .4)
    title = QFontMetricsF(f).elidedText(title, Qt.ElideRight, W - 240)
    half = max(QFontMetricsF(f).horizontalAdvance(title) / 2 + 20, 70)
    cx = W / 2
    plate = magma_chip([(cx - half, 12), (cx - half + 9, 6), (cx + half - 12, 5), (cx + half, 13), (cx + half + 2, 27), (cx + half - 7, 39),
                        (cx - half + 11, 40), (cx - half - 2, 31)], r, .6)
    strips, pools = magma_seams(W, H, (cx - half, cx + half), r)

    def side(lo, hi, far, turn):                             # the broken outer edge, one side from lo to hi
        n = max(round((hi - lo) / 34), 1)
        return [(lo + (hi - lo) * i / n + r.uniform(-9, 9), far + r.uniform(-1.1, 1.1)) for i in range(n + 1)][::turn]
    shape = magma_chip([*side(20, W - 20, 2.6, 1), (W - 3, 12), *((x, y) for y, x in side(28, H - 24, W - 2.6, 1)), (W - 10, H - 3),
                        *side(24, W - 24, H - 2.6, -1), (3, H - 11), *((x, y) for y, x in side(28, H - 24, 2.6, -1)), (9, 4)], r, .4)
    whole, hole = QPainterPath(), QRectF(24, 46, W - 48, H - 70)
    whole.addRect(hole)
    shape = shape.subtracted(whole)
    blobs = [magma_chip([(x + s * r.uniform(.85, 1.1) * math.cos(j * .7), y + s * r.uniform(.85, 1.1) * math.sin(j * .7)) for j in range(9)], r, .5) for x, y, s in pools]
    levels = []                                              # the same seams, ever narrower and hotter
    for share, grey in ((1, 112), (.78, 158), (.55, 196), (.32, 228)):
        level = []
        for points, wide in strips:
            left, right = [], []
            for i, (x, y) in enumerate(points):
                (a, b), (c, d) = points[max(i - 1, 0)], points[min(i + 1, len(points) - 1)]
                s = wide[i] * share / (math.hypot(c - a, d - b) or 1)
                left.append((x - (d - b) * s, y + (c - a) * s))
                right.append((x + (d - b) * s, y - (c - a) * s))
            level.append(outline(left + right[::-1]))
        for (x, y, s), blob in zip(pools, blobs):
            z = 1 - (1 - share) * 8 / s
            level.append(QTransform(z, 0, 0, z, x * (1 - z), y * (1 - z)).map(blob))
        levels.append((grey, level, 3 * share))
    lumps = []                                               # crust afloat: thick on the great pool, as on the fruit
    for (x, y, s), spots in zip(pools, (((-12, -9, 6.5), (1, -13, 5), (-15, 5, 4.5), (-5, 2, 4.6), (8, -2, 5), (3, 12, 6), (-9, 14, 4), (14, 7, 4)),
                                        ((-3, -3, 3.4), (4, 3, 2.6)), ((1, -2, 3), (-4, 4, 2)), ((-3, 2, 3.4), (4, -3, 2.4)))):
        lumps += [magma_chip([(x + a + c * r.uniform(.7, 1.3) * math.cos(j), y + b + c * r.uniform(.7, 1.2) * math.sin(j)) for j in range(6)], r, .5) for a, b, c in spots]
    for points, wide in strips:
        if max(wide) > 3 and r.random() < .4:
            x, y = points[len(points) // 2]
            lumps.append(magma_chip([(x + 2.1 * r.uniform(.7, 1.3) * math.cos(j), y + 1.8 * r.uniform(.7, 1.3) * math.sin(j)) for j in range(6)], r, .2))
    noise, grit = relief_weave(k, ((9, .55), (4, .4), (1.6, .3)), 8), relief_weave(k, ((5, .4), (2, .5), (1, .4)), 2)

    moat = QPainterPathStroker(QPen(black, 6)).createStroke(plate)

    def bar(box):
        area = QPainterPath()
        area.addRect(box)
        here = shape.intersected(area)                       # a long outline is slow to stroke, even out of sight
        near = lambda paths: [i for i in paths if i.boundingRect().intersects(box)]
        seams, loose = QPainterPath(), QPainterPath()
        seams.setFillRule(Qt.WindingFill)
        loose.setFillRule(Qt.WindingFill)
        for i in near(levels[0][1]):
            seams.addPath(i)
        for i in near(lumps + [plate]):
            loose.addPath(i)

        def heat(q):
            q.strokePath(plate, QPen(QColor(112, 112, 112), 6))
            for grey, level, ring in levels:
                for i in near(level):
                    q.fillPath(i, QColor(grey, grey, grey))
                q.strokePath(plate, QPen(QColor(grey, grey, grey), 2 * ring))
            q.setCompositionMode(QPainter.CompositionMode_Overlay)
            q.setOpacity(.8)
            q.fillRect(box, noise)
            q.setOpacity(1)
            q.setCompositionMode(QPainter.CompositionMode_Multiply)
            cool = QLinearGradient(0, 0, W, H)               # hottest at the great pool, nearly set at the far corner
            for at, grey in ((0, 255), (.3, 235), (1, 165)):
                cool.setColorAt(at, QColor(grey, grey, grey))
            q.fillRect(box, cool)
            q.setCompositionMode(QPainter.CompositionMode_SourceOver)
            q.fillPath(loose, black)

        def heights(q):
            q.fillPath(here, QColor(205, 205, 205))
            relief = ((3.4, 192), (2.3, 166), (1.3, 120), (.6, 60))
            for far, grey in relief:
                pen = QPen(QColor(grey, grey, grey), 2 * far, Qt.SolidLine, Qt.FlatCap, Qt.BevelJoin)
                q.strokePath(here, pen)
                q.strokePath(seams, pen)
            q.fillPath(loose, QColor(205, 205, 205))
            relief_heap(q, loose, relief)
            q.setOpacity(.26)
            q.fillRect(box, grit)
        fire = relief_part(box, k, heat)
        lit = relief_light(relief_part(box, k, heights), box.width(), box.height(), k, .6)
        stone = relief_lay(lit, box, k, ((0, "#000000"), (80, "#0b0706"), (122, "#1d1614"), (134, "#2b221f"), (160, "#6b584d"), (195, "#b09580"), (255, "#f2dcc8")))
        glow = [relief_lay(relief_soft(fire, size * k), box, k, ((0, "#00ff4a08"), (40, fade("#ff4a08", .12 * a)), (130, fade("#ff6a14", .7 * a)), (255, fade("#ffb040", a))))
                for size, a in ((9, .5), (3, .75))]
        p.fillPath(here, stone)
        for i in glow:
            p.fillPath(here, i)
        p.setClipPath(here, Qt.IntersectClip)
        lava = relief_lay(fire, box, k, ((0, "#0c0403"), (38, "#2a0906"), (70, "#5d0d05"), (112, "#b81f07"), (152, "#ee450a"), (186, "#ff8410"),
                                        (218, "#ffc22a"), (238, "#ffe468"), (255, "#fffbd8")))
        for i in near(levels[0][1] + [moat]):                # one by one, as they wind both ways
            p.fillPath(i, lava)
        p.fillPath(loose, stone)
        p.fillPath(loose, glow[1])
    relief_bars(p, ((0, 0, W, 46), (0, H - 24, W, 24), (0, 46, 24, H - 70), (W - 24, 46, 24, H - 70)), bar)
    p.setBrush(Qt.NoBrush)
    for far, color, width in ((1.5, "#060302", 3), (1.5, "#3a2a24", 1), (.5, "#a0745a", 1)):      # the cut inner edge round the page
        p.setPen(QPen(QColor(color), width, Qt.SolidLine, Qt.SquareCap, Qt.MiterJoin))
        p.drawRect(hole.adjusted(-far, -far, far, far))
    magma_stem(p)
    face = QPainterPath()
    face.addRoundedRect(QRectF(cx - half + 7, 10, 2 * half - 14, 25), 7, 7)
    p.fillPath(face, fade(t.deep, .55))
    words(p, cx, 27.2, title, f, black, None, None, .5)
    words(p, cx, 28.2, title, f, t.sail, None, None, .5)


def magma_stem(p):
    """The fruit's curled stem on the great pool."""
    path = QPainterPath(QPointF(26, 17))
    path.cubicTo(25, 9, 29, 3.5, 36, 3.5)
    path.cubicTo(43, 3.5, 45, 11, 39.5, 12.5)
    path.cubicTo(35.5, 13, 35, 8.5, 38, 8)
    for color, width, dx in (("#070303", 5.6, 0), ("#2c1812", 3.4, -.3), ("#b06a44", 1, -1)):
        p.strokePath(path.translated(dx, dx), QPen(QColor(color), width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))


def venom_head(mirror):
    """A hydra's head from the side, looking along the top bar; its neck goes on down the frame. Returns the named shapes."""
    def curve(x, y, *parts):
        path = QPainterPath(QPointF(x, y))
        for i in parts:
            path.cubicTo(*i)
        path.closeSubpath()
        return mirror.map(path)
    return SimpleNamespace(
        skull=curve(2.5, 80, (1, 40, 3, 24, 14, 15), (21, 9, 30, 8, 37, 12), (42, 15, 46, 15.5, 52, 15), (60, 14.5, 68, 17, 71, 22), (73, 27, 70, 30, 66, 29.5),
                    (58, 28, 50, 29, 43, 31), (37, 33, 33, 35, 30, 38), (24, 42, 21, 46, 21, 54), (21, 60, 21, 70, 21, 80)),
        jaw=curve(24, 36, (34, 38, 46, 37.5, 60, 35.5), (65, 35, 66, 38.5, 62, 40.5), (54, 44.5, 42, 45.3, 31, 44.8), (24, 44.6, 20, 42, 24, 36)),
        mouth=curve(28, 40, (36, 30, 50, 27, 67, 28), (68, 32, 65, 36, 60, 38), (48, 41, 36, 42, 28, 40)),
        horns=[curve(17, 17, (11, 15, 4, 11, 3.5, 1.5), (9, 7, 18, 8, 27, 11)), curve(27, 12, (22, 9, 18, 6, 18, 1.2), (24, 5, 31, 6, 36, 12)),
               curve(12, 30, (7, 31, 3, 29, 1.5, 24), (6, 25, 11, 23, 16, 24)), curve(16, 39, (11, 41, 6, 40, 3, 36), (8, 36, 13, 33, 18, 33))],
        teeth=[curve(62, 28.5, (62, 32, 63.5, 35.5, 66.5, 38.5), (67.8, 34, 68, 31, 67.5, 28.5)), curve(53, 28.5, (53, 31, 54, 33.5, 56, 35), (57, 32.5, 57.5, 30.5, 57.5, 28.3)),
               curve(45.5, 30, (46, 32, 47, 33.5, 48.5, 34.3), (49, 32.5, 49.3, 31, 49, 29.5)), curve(57, 37, (57.2, 34.5, 58, 33, 59.3, 32), (60.2, 33.5, 60.8, 35, 60.8, 36.8))],
        socket=curve(35, 21, (38, 15.5, 45, 16.5, 51, 20.5), (47, 24.5, 39, 25, 35, 21)), eye=curve(38.5, 20.6, (41, 18, 45, 18.8, 48, 20.7), (45, 22.9, 41, 22.8, 38.5, 20.6)),
        slit=curve(43, 19, (43.8, 20, 43.8, 21.5, 43, 22.4), (42.3, 21.5, 42.3, 20, 43, 19)), nose=curve(63, 19.8, (64.5, 18.5, 67, 19, 68, 20.8), (66.3, 21.5, 64, 21.4, 63, 19.8)))


VENOM_HIDE = (0, "#07010c"), (70, "#1c0628"), (118, "#3d1056"), (140, "#5f1d84"), (172, "#9a3fc8"), (210, "#d98bf2"), (255, "#fbe2ff")
VENOM_BONE = (0, "#3a1040"), (80, "#7a4670"), (128, "#cfa4ae"), (165, "#f6e4d6"), (255, "#fffdf6")


def venom_lit(p, k, path, deep, stops, more=None):
    """A solid body: round up to deep from its edge, with more(painter) cut into its height map."""
    box = QRectF(path.boundingRect().adjusted(-4, -4, 4, 4).toAlignedRect())
    dome = [(deep * i / 6, round(235 * math.sqrt(1 - (1 - i / 6.6) ** 2))) for i in (6, 5, 4, 3, 2, 1, .4)]

    def heights(q):
        q.fillPath(path, QColor(235, 235, 235))
        relief_heap(q, path, dome)
        if more:
            more(q)
    p.fillPath(path, relief_lay(relief_light(relief_part(box, k, heights), box.width(), box.height(), k, .7), box, k, stops))


def venom_border(p, t, W, H, title):
    k, cx = p.deviceTransform().m11(), W / 2
    f = font(14, QFont.Black, False, t.title, .3)
    title = QFontMetricsF(f).elidedText(title, Qt.ElideRight, W - 236)
    half = max(QFontMetricsF(f).horizontalAdvance(title) / 2 + 18, 62)
    hole = QRectF(24, 46, W - 48, H - 70)
    body, page = QPainterPath(), QPainterPath()
    body.addRoundedRect(QRectF(2, 17, W - 4, H - 19), 20, 20)
    page.addRect(hole.adjusted(-3, -3, 3, 3))
    back, body = body, body.subtracted(page)
    outside = QRegion(0, 0, W, H).subtracted(QRegion(hole.toRect()))
    p.setClipRegion(outside, Qt.IntersectClip)
    mark, scutes = QPainterPath(QPointF(-9.5, 0)), QPainterPath(QPointF(4.5, 1.2))      # one ring of scales round the snake, belly to the page
    mark.cubicTo(-9, 5.5, -3.5, 5.5, -3, 0)
    mark.cubicTo(-2.5, 5.5, 3.5, 5.5, 4, 0)
    mark.moveTo(-12.5, 4)
    mark.cubicTo(-12, 9.5, -6.8, 9.5, -6.2, 4)
    mark.cubicTo(-5.5, 9.5, .2, 9.5, .6, 4)
    scutes.quadTo(7.5, 3, 10.5, 1.2)
    rings, bend = [], math.pi / 2 * 14
    down, along = H - 25.5 - 28, cx - 25.5
    n = round((down + bend + along) / 8)
    for i in range(n):                                       # from the left head down, round the corner, and on to the clasp
        s = (i + .5) * (down + bend + along) / n
        if s < down:
            x, y, a = 11.5, 28 + s, 0
        elif s < down + bend:
            a = (s - down) / 14
            x, y = 25.5 - 14 * math.cos(a), H - 25.5 + 14 * math.sin(a)
        else:
            x, y, a = 25.5 + s - down - bend, H - 11.5, math.pi / 2
        for flip in (1, -1):
            to = QTransform(flip * math.cos(a), -math.sin(a), flip * math.sin(a), math.cos(a), x if flip > 0 else W - x, y)
            rings.append((QPointF(to.dx(), y), to))
    pores = relief_weave(k, ((4, .5), (1.5, .4)), 6)
    r, drops, x = random.Random(4), [], 78
    while x < W - 70:                                        # drips of every size, none long enough to reach the page
        if abs(x - cx) > half + 8:
            drops.append((x, r.choice((6, 8, 11, 15, 19, 23)), r.uniform(5, 8)))
        x += r.uniform(12, 36)

    def bar(box):
        cut, belly = QPainterPath(), QPainterPath()
        for at, to in rings:
            if box.contains(at):
                cut.addPath(to.map(mark))
                belly.addPath(to.map(scutes))

        def heights(q):
            q.fillPath(body, QColor(235, 235, 235))
            relief_heap(q, body, ((9, 232), (7.5, 226), (6, 214), (4.5, 196), (3.2, 170), (2, 134), (1.1, 96), (.4, 55)))
            q.strokePath(cut, QPen(QColor(0, 0, 0, 120), 1.1))
            q.strokePath(belly, QPen(QColor(0, 0, 0, 150), 1))
            q.setOpacity(.12)
            q.fillRect(box, pores)
        p.fillPath(body, relief_lay(relief_light(relief_part(box, k, heights), box.width(), box.height(), k, .7), box, k, VENOM_HIDE))
    relief_bars(p, ((0, 0, W, 46), (0, H - 24, W, 24), (0, 46, 24, H - 70), (W - 24, 46, 24, H - 70)), bar)
    p.setBrush(Qt.NoBrush)
    p.setClipPath(body, Qt.IntersectClip)
    pale = QLinearGradient(0, 48, 0, 84)
    pale.setColorAt(0, fade("#ff9fd8", 0))
    pale.setColorAt(1, fade("#ff9fd8", .2))
    p.setPen(QPen(QBrush(pale), 5, Qt.SolidLine, Qt.SquareCap, Qt.MiterJoin))
    p.drawRect(hole.adjusted(-5.5, -5.5, 5.5, 5.5))          # a paler belly
    for width in (10, 6, 3):                                 # and a back that turns into shadow
        p.strokePath(back, QPen(fade("#08010e", .28), width))
    p.setClipRegion(outside)
    for grow, color, width in ((1.5, "#12031a", 3), (1.6, "#a548d0", 1.2), (.35, "#3a0d50", .7)):       # the cut inner edge round the page
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(color), width, Qt.SolidLine, Qt.SquareCap, Qt.MiterJoin))
        p.drawRect(hole.adjusted(-grow, -grow, grow, grow))
    skin, n = QPainterPath(QPointF(66, 21)), max(round((W - 132) / 46), 2)
    step = (W - 132) / n
    for i in range(n):                                       # the slime on the top bar, lumpy above and below
        x, y = 66 + step * i, 13 + 2.5 * math.sin(i * 1.7)
        skin.cubicTo(x + step * .3, y - 2, x + step * .7, y - 2, x + step, 15 + 2 * math.sin(i * 2.3) if i < n - 1 else 21)
    for i in range(n, 0, -1):
        x = 66 + step * i
        skin.cubicTo(x - step * .3, 24 + 3 * math.sin(i * 1.3), x - step * .7, 24 + 3 * math.cos(i * 1.9), x - step, 21 + (1.5 * math.sin(i * 2.9) if i > 1 else 0))
    slime = skin.united(venom_slime(21, drops))

    gloss = relief_weave(k, ((17, .8), (6, .3)), 21, lambda i: (i - 88) * 4)

    def wet(box):
        area = QPainterPath()
        area.addRect(box)
        shine = QBrush(gloss)
        shine.setTransform(gloss.transform() * QTransform.fromTranslate(-box.x(), -box.y()))
        p.translate(box.topLeft())
        venom_goo(p, box.width(), box.height(), k, slime.intersected(area).translated(-box.topLeft()), shine)
    relief_bars(p, ((0, 0, W, 46),), wet)
    for mirror in (QTransform(), QTransform(-1, 0, 0, 1, W, 0)):
        h = venom_head(mirror)
        for i in h.horns:
            venom_lit(p, k, i, 3, VENOM_BONE)
        p.save()
        p.setClipRect(QRectF(0, 0, W, 46), Qt.IntersectClip)
        for drop, a in ((2, .35), (3.5, .25)):
            p.fillPath(h.skull.united(h.jaw).translated(drop * .6, drop), fade("#08010e", a))
        p.restore()
        p.fillPath(h.mouth, QColor("#2a0418"))
        for i in h.teeth:
            venom_lit(p, k, i, 1.6, VENOM_BONE)
        venom_lit(p, k, h.jaw, 5, VENOM_HIDE)
        lines_ = QPainterPath()
        for at, to in rings:
            if at.y() < 84 and (at.x() < cx) == (mirror.m11() > 0):
                lines_.addPath(to.map(mark))
        brow = QPainterPath(QPointF(33, 18.5))
        brow.cubicTo(39, 13.5, 47, 15, 54, 19.5)
        lines_.addPath(mirror.map(brow))
        p.save()
        p.setClipRect(QRectF(0, 0, W, 54), Qt.IntersectClip)
        venom_lit(p, k, h.skull, 8.5, VENOM_HIDE, lambda q: q.strokePath(lines_, QPen(QColor(0, 0, 0, 120), 1.1)))
        p.restore()
        p.fillPath(h.socket, QColor("#0c0112"))
        p.fillPath(h.eye, QColor("#ff4fb8"))
        p.strokePath(h.eye, QPen(fade("#ffb0e4", .9), .6))
        p.fillPath(h.slit, QColor("#2a0418"))
        p.fillPath(h.nose, QColor("#0c0112"))
    venom_plate(p, t, k, cx, half)
    words(p, cx, 39, title, f, t.sail, None, None, .5)
    venom_clasp(p, k, cx, H)


def venom_plate(p, t, k, cx, half):
    """The name plate, with the third head looking over it."""
    plate = QPainterPath()
    plate.addRoundedRect(QRectF(cx - half, 21, 2 * half, 23.5), 8, 8)
    p.fillPath(plate.translated(0, 1), QColor(10, 0, 16, 150))
    g = QLinearGradient(0, 21, 0, 45)
    g.setColorAt(0, QColor("#3a1050"))
    g.setColorAt(1, t.deep)
    p.fillPath(plate, g)
    g = QLinearGradient(cx - half, 20, cx + half, 46)
    for at, c in ((0, "#ffd2f2"), (.4, "#c055d0"), (1, "#6a2290")):
        g.setColorAt(at, QColor(c))
    p.strokePath(plate, QPen(QBrush(g), 1.4))
    for s in (1, -1):
        for (a, b), (c, d), (e, g), (i, j), (m, n), (x, y) in (((8, 18), (14, 20), (20, 19), (25, 15), (19, 15.5), (9, 11)), ((5, 11), (15, 13.5), (23, 9), (24, 1), (19, 5), (5, 3))):
            horn = QPainterPath(QPointF(cx + a * s, b))
            horn.cubicTo(cx + c * s, d, cx + e * s, g, cx + i * s, j)
            horn.cubicTo(cx + m * s, n, cx + (x + 5) * s, y, cx + x * s, y)
            horn.closeSubpath()
            venom_lit(p, k, horn, 3, VENOM_BONE)
        fang = QPainterPath(QPointF(cx + 2.6 * s, 22))
        fang.cubicTo(cx + 2.8 * s, 25, cx + 3.2 * s, 27, cx + 4 * s, 28.5)
        fang.cubicTo(cx + 5.2 * s, 26.5, cx + 5.8 * s, 24, cx + 6 * s, 21)
        fang.closeSubpath()
        venom_lit(p, k, fang, 1.5, VENOM_BONE)
    face = QPainterPath(QPointF(cx, 1.5))
    for s in (1, -1):
        for i in (((5, 1, 10, 4, 12, 10), (12, 14, 8, 15, 6.5, 19), (6, 24, 3, 26, 0, 26)) if s > 0 else ((-3, 26, -6, 24, -6.5, 19), (-8, 15, -12, 14, -12, 10), (-10, 4, -5, 1, 0, 1.5))):
            face.cubicTo(*(v + cx if j % 2 == 0 else v for j, v in enumerate(i)))
    ridge = QPainterPath(QPointF(cx - 10, 8))
    ridge.cubicTo(cx - 6, 9, cx - 3, 11, cx - 2.2, 17)
    ridge.moveTo(cx + 10, 8)
    ridge.cubicTo(cx + 6, 9, cx + 3, 11, cx + 2.2, 17)
    p.fillPath(face.translated(1, 2), QColor(10, 0, 16, 130))
    venom_lit(p, k, face, 5, VENOM_HIDE, lambda q: q.strokePath(ridge, QPen(QColor(0, 0, 0, 130), 1.1)))
    for s in (1, -1):
        eye = QPainterPath(QPointF(cx + 3 * s, 14.5))
        eye.cubicTo(cx + 5 * s, 11.5, cx + 8 * s, 10.5, cx + 10 * s, 10)
        eye.cubicTo(cx + 9.5 * s, 13.5, cx + 6.5 * s, 15.5, cx + 3 * s, 14.5)
        p.strokePath(eye, QPen(QColor("#0c0112"), 1.6))
        p.fillPath(eye, QColor("#ff4fb8"))
        p.fillRect(QRectF(cx + 2.6 * s - .6, 21, 1.2, 1.2), QColor("#0c0112"))


def venom_clasp(p, k, cx, H):
    """Where the two tails meet: a glass bead of venom between horns."""
    y = H - 12
    for s in (1, -1):
        for a, b in ((-1, 1), (1, 1)):
            horn = QPainterPath(QPointF(cx + 6 * s, y + 9 * a))
            horn.cubicTo(cx + 16 * s, y + 9 * a, cx + 23 * s, y + 6 * a, cx + 27 * s, y + 1 * a)
            horn.cubicTo(cx + 20 * s, y + 3 * a, cx + 14 * s, y + 3 * a, cx + 7 * s, y + 2 * a)
            horn.closeSubpath()
            venom_lit(p, k, horn, 3, VENOM_BONE)
    p.setPen(QPen(QColor("#1a0424"), 1.4))
    g = QRadialGradient(QPointF(cx + 2, y + 4), 15)
    for at, c in ((0, "#ff86d0"), (.45, "#e2249b"), (.8, "#7a0a66"), (1, "#3a0448")):
        g.setColorAt(at, QColor(c))
    p.setBrush(g)
    p.drawEllipse(QPointF(cx, y), 12, 9.6)
    p.setPen(QPen(fade("#ffc8ee", .8), .8))
    p.setBrush(Qt.NoBrush)
    p.drawArc(QRectF(cx - 10.6, y - 8.2, 21.2, 16.4), 200 * 16, 120 * 16)
    p.setPen(Qt.NoPen)
    p.setBrush(fade("#ffffff", .85))
    p.drawEllipse(QPointF(cx - 4.5, y - 4.6), 3.6, 1.7)


def portal_fruit(p):
    """Stem, crystal shell and whirl, round the middle of the painter."""
    p.save()
    stem = QPainterPath(QPointF(0, -54))                     # the curled stem
    for s in (-1, 1):
        stem.moveTo(0, -54)
        stem.cubicTo(0, -62, s * 4, -65, s * 10, -65)
        stem.cubicTo(s * 17, -65, s * 17.5, -57.5, s * 12.5, -57.5)
        stem.cubicTo(s * 10, -57.5, s * 9, -60.5, s * 11.5, -61)
    portal_glow(p, stem, QColor("#0a4f9c"), (5,), 1)
    portal_glow(p, stem, QColor("#27d3f5"), (3.2,), 1)
    p.translate(-.5, -.7)
    portal_glow(p, stem, QColor("#d8ffff"), (1,), .9)
    p.translate(.5, .7)
    shell = outline(PORTAL_SHELL)
    portal_glow(p, shell, QColor("#22d8ff"), (7, 5, 3.4), .22)
    portal_facets(p, PORTAL_SHELL, [(x / math.hypot(x, y) * 47.5, y / math.hypot(x, y) * 47.5) for x, y in PORTAL_SHELL], 8, .2)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor("#4fe9ff"), 1.3, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPath(shell)
    o = QPointF(0, 0)
    lip = QLinearGradient(-34, -34, 34, 34)                  # the seat cut into the shell: dark where it faces away from the light
    lip.setColorAt(0, QColor("#05051d"))
    lip.setColorAt(1, QColor("#6f83f0"))
    p.setPen(QPen(lip, 1.6))
    p.setBrush(QColor("#060720"))
    p.drawEllipse(o, 48, 48)
    rift = QRadialGradient(o, 40)
    for at, color in ((0, "#02030f"), (.5, "#041038"), (.72, "#07408f"), (.9, "#0f9bd6"), (1, "#7df4ff")):
        rift.setColorAt(at, QColor(color))
    p.setPen(Qt.NoPen)
    p.setBrush(rift)
    p.drawEllipse(o, 40, 40)
    hole = QPainterPath()
    hole.addEllipse(o, 40, 40)
    p.setClipPath(hole, Qt.IntersectClip)
    r = random.Random(12)
    for i in range(26):                                      # the arms: broad ones first, then threads of light
        broad = i < 7
        a, turn = (i * 2 * math.pi / 7 if broad else r.uniform(0, 7)) , r.uniform(1.5, 1.9) if broad else r.uniform(1, 2.3)
        wide, deep = (r.uniform(.3, .42), .56) if broad else (r.uniform(.03, .09), r.uniform(.35, .6))
        edge_in, edge_out = [], []
        for j in range(15):
            k = j / 14
            rad, ang = 41 * (1 - deep * k), a + turn * k ** 1.25
            edge_in.append((rad * math.cos(ang), rad * math.sin(ang)))
            ang += wide * (1 - k) ** 1.3
            edge_out.append((rad * math.cos(ang), rad * math.sin(ang)))
        g = QRadialGradient(o, 41)
        g.setColorAt(1 - deep, fade("#1470c8", 0))
        g.setColorAt(.75, fade("#1fb4ec" if broad else "#8ff3ff", .45))
        g.setColorAt(1, fade("#c8fdff" if broad else "#ffffff", .8))
        p.fillPath(outline(edge_in + edge_out[::-1]), g)
    for _ in range(34):                                      # specks falling in, along the turn
        rad, ang = 40 * r.uniform(.5, 1) ** .7, r.uniform(0, 7)
        x, y, s = rad * math.cos(ang), rad * math.sin(ang), rad / 40
        p.setPen(QPen(fade("#ffffff", s * s * .9), .5 + s * .7, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(x, y), QPointF(x + (-y * .8 - x * .5) * .07 * s, y + (x * .8 - y * .5) * .07 * s))
    shade = QRadialGradient(QPointF(9, 12), 54)              # the near lip throws its shadow in from the upper left
    shade.setColorAt(.68, fade("#02031a", 0))
    shade.setColorAt(1, fade("#02031a", .85))
    p.fillPath(hole, shade)
    p.restore()


def portal_walk(W, H, d, cut, step, rough, seed):
    """A rough outline d inside W by H, clockwise, with cut corners and a break about every step."""
    r, out = random.Random(seed), []
    ends = [(d + cut, d), (W - d - cut, d), (W - d, d + cut), (W - d, H - d - cut), (W - d - cut, H - d), (d + cut, H - d), (d, H - d - cut), (d, d + cut)]
    for a, b in zip(ends, ends[1:] + ends[:1]):
        n = max(round(math.hypot(b[0] - a[0], b[1] - a[1]) / step), 1)
        out.append(a)
        for i in range(1, n):
            k, side = (i + r.uniform(-.25, .25)) / n, r.uniform(-rough, rough)
            flat = a[1] == b[1]
            out.append((a[0] + (b[0] - a[0]) * k + (0 if flat else side), a[1] + (b[1] - a[1]) * k + (side if flat else 0)))
    return out


def portal_inner(points, W, H, by):
    """The other lip of a bevel: the same corners moved inward, and slid along the run so that the cuts slant."""
    r, out = random.Random(len(points)), []
    for x, y in points:
        dx, dy = by if x < 20 else -by if x > W - 20 else 0, by if y < 20 else -by if y > H - 20 else 0
        out.append((x + (dx or r.uniform(-9, 9)), y + (dy or r.uniform(-9, 9))))
    return out


def portal_frame(p, W, H):
    """Keeps the painter off the page in the middle, whatever is drawn. Ends with restore()."""
    ring = QPainterPath()
    ring.addRect(QRectF(0, 0, W, H))
    ring.addRect(QRectF(24, 46, W - 48, H - 70))
    p.save()
    p.setClipPath(ring)


def portal_shard(p, x, y, turn, long, wide):
    """A crystal growing from x, y."""
    a, sun = math.radians(turn), .5 + .5 * math.sin(math.radians(turn) + .5)
    u, n = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
    at = lambda r, s: (x + u[0] * r + n[0] * s, y + u[1] * r + n[1] * s)
    lit = n[0] * .5 + n[1] * .86
    for s in (-1, 1):
        k = .5 - .5 * lit * s
        g = QLinearGradient(QPointF(*at(0, 0)), QPointF(*at(long, 0)))
        g.setColorAt(0, portal_mix("#0c0d3c", "#4b55d0", k))
        g.setColorAt(1, portal_mix("#2a3aa8", "#aebcff", k))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawPath(outline([at(0, 0), at(0, s * wide), at(long * .68, s * wide * .8), at(long, 0)]))
    p.setPen(QPen(fade("#dfe6ff", .8), .7))
    p.drawLine(QPointF(*at(2, 0)), QPointF(*at(long - 1, 0)))
    rim = QPainterPath()
    rim.addPolygon(QPolygonF([QPointF(*q) for q in (at(0, -wide), at(long * .68, -wide * .8), at(long, 0), at(long * .68, wide * .8), at(0, wide))]))
    portal_glow(p, rim, QColor("#22d8ff"), (2.6,), .25)
    portal_glow(p, rim, QColor("#4fe9ff"), (.8,), .9)


def portal_border(p, t, W, H, title):
    portal_frame(p, W, H)
    rough = portal_walk(W, H, 4, 13, 95, 1.3, 4)
    bed = QLinearGradient(0, 0, 0, H)
    bed.setColorAt(0, QColor("#1a2270"))
    bed.setColorAt(60 / H, QColor("#10143f"))
    bed.setColorAt(1, QColor("#0a0c2a"))
    p.fillPath(outline(rough), bed)
    portal_facets(p, rough, portal_inner(rough, W, H, 7), 5, .16)
    page = lambda d: [(24 - d, 46 - d), (W - 24 + d, 46 - d), (W - 24 + d, H - 24 + d), (24 - d, H - 24 + d)]
    portal_facets(p, page(0), page(4), 2, 0)                 # inside out, so the seat of the page is lit from below
    groove = outline([(14, 25), (W - 14, 25), (W - 14, H - 14), (14, H - 14)])
    portal_glow(p, groove, QColor("#04051a"), (3.4,), 1)     # the rift's light, led round the frame
    portal_glow(p, groove, QColor("#19c8ff"), (5, 3), .16)
    portal_glow(p, groove, QColor("#4fe9ff"), (1.1,), 1)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor("#5d62cf"), .9))
    p.drawPath(outline(rough))
    portal_glow(p, outline(page(1)), QColor("#2fb9ea"), (1,), .8)
    for x, y, turn, long, wide in (
            (W - 12, 30, 92, 60, 5), (W - 17, 25, 101, 40, 4), (W - 30, 14, 181, 66, 6), (W - 26, 24, 172, 46, 5), (W - 12, 12, 138, 26, 8),
            (13, H - 30, 269, 54, 5), (17, H - 22, 279, 36, 4), (30, H - 12, 1, 70, 5), (26, H - 17, -7, 44, 4),
            (W - 13, H - 30, 271, 54, 5), (W - 17, H - 22, 261, 36, 4), (W - 30, H - 12, 179, 70, 5), (W - 26, H - 17, 187, 44, 4),
            (13, 42, 89, 52, 5), (17, 40, 80, 34, 4), (46, 15, 0, 62, 6), (44, 27, 8, 44, 5)):
        portal_shard(p, x, y, turn, long, wide)
    for x, y, k in ((W - 21, 22, 1.1), (18, H - 18, .95), (W - 18, H - 18, .95)):   # the block each cluster grows from
        block = [(x + a * k, y + b * k) for a, b in ((-8, -15), (9, -16), (16, -7), (15, 9), (7, 16), (-9, 14), (-16, 6), (-15, -7))]
        table = [(x + (a - x) * .55, y + (b - y) * .55) for a, b in block]
        portal_glow(p, outline(block), QColor("#22d8ff"), (5, 3), .2)
        portal_facets(p, block, table, 6, .2)
        g = QLinearGradient(x - 8, y - 9, x + 8, y + 9)
        g.setColorAt(0, QColor("#8a97f8"))
        g.setColorAt(.5, QColor("#3a41b6"))
        g.setColorAt(1, QColor("#23298c"))
        p.fillPath(outline(table), g)
        portal_glow(p, outline(block), QColor("#4fe9ff"), (1,), 1)
    for left, right, x in ((178, 254, -176), (276, 330, W - 330)):   # the panel's mist, a bank in each lower corner
        p.save()
        p.translate(x, H - 128)
        p.setClipRect(QRectF(left, 0, right - left, 128), Qt.IntersectClip)
        kept(p, "portal mist", 330, 128, portal_mist)
        p.restore()
    f = font(17, QFont.Black, space=.4)
    wide = min(QFontMetricsF(f).horizontalAdvance(title), W - 290) / 2 + 20
    c = W / 2
    plate = [(c - wide, 5), (c, 3), (c + wide, 5), (c + wide + 15, 24), (c + wide, 42), (c, 43.5), (c - wide, 42), (c - wide - 15, 24)]
    inner = [(c + (x - c) * (1 - 6 / wide), 23.5 + (y - 23.5) * .74) for x, y in plate]
    portal_glow(p, outline(plate), QColor("#22d8ff"), (6, 4), .2)
    portal_facets(p, plate, inner, 7, .12)
    face = QLinearGradient(0, 8, 0, 40)
    face.setColorAt(0, QColor("#070920"))
    face.setColorAt(1, QColor("#172a78"))
    p.fillPath(outline(inner), face)
    portal_glow(p, outline(plate), QColor("#4fe9ff"), (1.2,), 1)
    words(p, c, 30, title, f, t.sail, 2 * wide - 34, t.deep, .5)
    p.translate(27, 25.3)
    p.scale(.375, .375)
    portal_fruit(p)
    core = QRadialGradient(QPointF(0, 0), 26)                # no number here, so the far side shines through
    for at, color, a in ((0, "#ffffff", 1), (.3, "#aef8ff", .95), (.6, "#22c4f0", .5), (1, "#0f6fc0", 0)):
        core.setColorAt(at, fade(color, a))
    p.setPen(Qt.NoPen)
    p.setBrush(core)
    p.drawEllipse(QPointF(0, 0), 26, 26)
    p.translate(-PORTAL)
    portal_ring(p, t, 60)
    p.restore()


def ice_drift(W, step, seed, top, low, high):
    """Points of a soft snow edge from x 0 to W."""
    r, n = random.Random(seed), max(round(W / step), 2)
    return [((i + (r.uniform(-.28, .28) if 0 < i < n else 0)) * W / n, top + (low if i % 2 else high) * r.uniform(.5, 1)) for i in range(n + 1)]


def ice_border(p, t, W, H, title):
    portal_frame(p, W, H)
    r = random.Random(3)
    rough = portal_walk(W, H, 3, 12, 110, 1.2, 9)
    shape = outline(rough)
    body = QLinearGradient(0, 0, 0, H)
    for at, color in ((0, "#a9e1fb"), (50 / H, "#5ab4ec"), (1, "#2f8ad2")):
        body.setColorAt(at, QColor(color))
    p.fillPath(shape, body)
    p.save()
    p.setClipPath(shape, Qt.IntersectClip)
    for run, flat in ((W, True), (H, False)):                # planes, cracks and trapped air inside the slab
        for far in (False, True):
            for i in range(max(round(run / 74), 1)):
                a = (i + r.uniform(.1, .9)) * 74
                long, lean, side = r.uniform(18, 52), r.uniform(-16, 16), (H - 24 if flat else W - 24) if far else 0
                deep = 46 if flat and not far else 24
                q = [(a, side), (a + long, side), (a + long + lean, side + deep), (a + lean * 1.8, side + deep)]
                q = q if flat else [(y, x) for x, y in q]
                p.fillPath(outline(q), fade("#ffffff" if i % 2 else "#0f5cab", r.uniform(.1, .26)))
                p.setPen(QPen(fade("#ffffff", .6), .7))
                p.drawLine(QPointF(*q[1]), QPointF(*q[2]))
                p.setBrush(fade("#0f5cab", .3))
                for _ in range(3):
                    x, y, s = a + r.uniform(-4, 4) - 12, side + deep * r.uniform(.35, .75), r.uniform(.6, 1.6)
                    p.drawEllipse(QPointF(x, y) if flat else QPointF(y, x), s, s)
    p.restore()
    inner, n = portal_inner(rough, W, H, 6), len(rough)
    page = [(24, 46), (W - 24, 46), (W - 24, H - 24), (24, H - 24)]
    seat = [(19, 41), (W - 19, 41), (W - 19, H - 19), (19, H - 19)]
    for out, into, k0 in ((rough, inner, 0), (seat, page, 1)):   # the outer bevel, and the one that dips to the page
        for i in range(len(out)):
            a, b, c, d = out[i], out[(i + 1) % len(out)], into[(i + 1) % len(out)], into[i]
            sun = .5 - .5 * ((b[1] - a[1]) * .5 + (a[0] - b[0]) * .86) / math.hypot(b[0] - a[0], b[1] - a[1])
            sun = 1 - sun if k0 else sun
            ice_facet(p, [a, b, c, d], portal_mix("#0f5cab", "#b9ebff", sun), portal_mix("#3ba3e8", "#effbff", sun), a, c)
            p.setPen(QPen(fade("#ffffff", .75), .7))
            p.drawLine(QPointF(*a), QPointF(*d))
    p.setBrush(Qt.NoBrush)
    for path, color, w in ((outline(inner), fade("#ffffff", .7), .8), (outline(seat), fade("#ffffff", .9), 1), (shape, QColor("#1f74bd"), 1)):
        p.setPen(QPen(color, w))
        p.drawPath(path)
    for x, y, sx in ((0, H, 1), (W, H, -1)):                 # crystals thrown out of the lower corners
        for turn, far, wide in ((-3, 96, 6), (-87, 84, 6.5), (-9, 72, 5.5), (-80, 60, 5.5), (-20, 46, 6), (-70, 40, 6)):
            p.save()
            p.translate(x + sx * 11, y - 11)
            p.scale(sx, 1)
            ice_spike(p, math.radians(turn), 0, far, wide, 1)
            p.restore()
    for i in range(round(W / 36)):                           # icicles in loose groups under the snow
        x = (i + r.uniform(.1, .9)) * 36
        if r.random() < .75:
            for dx, k in ((0, 1), (4.4, .55), (-4, .4))[:r.randint(1, 3)]:
                ice_icicle(p, x + dx, 12, 1.5 + k * 1.3, (8 + r.uniform(0, 17)) * k + 4)
    for x, turns in ((W - 5, (96, 168, 130)),):
        for turn, long in zip(turns, (40, 38, 16)):
            ice_fern(p, x, 20, turn, long, .6)
    top = [(x * (W - 4) / W + 2, y) for x, y in ice_drift(W, 41, 5, .8, .4, 4.5)]
    under = [(x * (W - 4) / W + 2, y) for x, y in ice_drift(W, 19, 8, 9.5, 1.5, 11)]
    ice_snow(p, ice_soft(top + under[::-1]), 2, 18)
    for x, sx in ((0, 1), (W, -1)):                          # a drift banked up in each lower corner
        for bank in (((30, 2.5), (34, 11), (46, 15), (58, 13), (70, 8), (84, 9), (98, 5), (116, 2.5)),
                     ((3, 2.5), (.5, 16), (3, 29), (14, 31), (23, 23), (30, 15), (42, 17), (52, 11), (60, 2.5))):
            ice_snow(p, ice_soft([(x + sx * a, H - b) for a, b in bank]), H - 28, H)
    f = font(17, QFont.Black, space=.3)
    wide, c = min(QFontMetricsF(f).horizontalAdvance(title), W - 290) / 2 + 20, W / 2
    plate = [(c - wide, 8), (c + wide * .3, 7), (c + wide, 8), (c + wide + 12, 22), (c + wide + 3, 42), (c - wide * .2, 43), (c - wide - 3, 42), (c - wide - 12, 24)]
    face = [(c + (x - c) * (1 - 6 / wide), 25 + (y - 25) * .76) for x, y in plate]
    p.fillPath(outline(plate).translated(1, 2.5), fade("#0b4a90", .5))
    for i in range(8):
        a, b, q, d = plate[i], plate[(i + 1) % 8], face[(i + 1) % 8], face[i]
        sun = .5 - .5 * ((b[1] - a[1]) * .5 + (a[0] - b[0]) * .86) / math.hypot(b[0] - a[0], b[1] - a[1])
        ice_facet(p, [a, b, q, d], portal_mix("#0f5cab", "#ffffff", sun), portal_mix("#3ba3e8", "#d8f4ff", sun), a, q)
    milk = QLinearGradient(0, 12, 0, 40)
    milk.setColorAt(0, QColor("#f2fbff"))
    milk.setColorAt(1, QColor("#bfe7fa"))
    p.fillPath(outline(face), milk)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor("#1f74bd"), .9))
    p.drawPath(outline(plate))
    words(p, c, 32, title, f, t.sail, 2 * wide - 34, None, .5)
    cap = [(c - wide - 9, 12), (c - wide - 4, 5), (c - wide * .55, 3.5), (c - wide * .1, 5), (c + wide * .4, 2.5), (c + wide, 3.5), (c + wide + 11, 12), (c + wide + 8, 19), (c + wide - 2, 13),
           (c + wide * .5, 14), (c + wide * .2, 11.5), (c - wide * .3, 13), (c - wide * .7, 11.5), (c - wide + 4, 17), (c - wide - 6, 18)]
    ice_snow(p, ice_soft(cap), 3, 16)
    p.translate(27, 24)
    p.scale(.42, .42)
    p.translate(-ICE)
    ice_crown(p, t, 60)
    p.restore()


def buddha_rosette(p, x, y, r):
    """A gold boss: a turned ring with an open flower raised in it."""
    def metal(turn):
        g = QConicalGradient(x, y, turn)
        for i, c in enumerate(("#fff6c4", "#d99a22", "#7d4408", "#e0a024", "#ffeeaa", "#a8670f", "#6f3a08", "#d99a22", "#fff6c4")):
            g.setColorAt(i / 8, QColor(c))
        return g
    p.setPen(Qt.NoPen)
    for size, fill, drop in ((1.14, QColor(25, 6, 0, 90), 1.2), (1.06, QColor("#3a1603"), 0), (1, metal(62), 0), (.84, metal(242), 0), (.76, QColor("#3f1703"), 0)):
        p.setBrush(fill)
        p.drawEllipse(QPointF(x, y + drop), r * size, r * size)
    for i in range(20):
        long = r * (.7 if i < 10 else .5)
        buddha_petal(p, x, y, long, long * .36, i * 36 + (18 if i < 10 else 0), 1, .7 if i < 10 else 1)
    core = QRadialGradient(x - r * .06, y - r * .08, r * .2)
    core.setColorAt(0, QColor("#fffbe0"))
    core.setColorAt(1, QColor("#c9781a"))
    p.setPen(Qt.NoPen)
    p.setBrush(core)
    p.drawEllipse(QPointF(x, y), r * .17, r * .17)


def buddha_frieze(p, x, y, turn, long, tall):
    """A run of engraved petals standing on a line that starts at x, y."""
    n = max(round(long / 9), 1)
    s, path, vein = long / n, QPainterPath(), QPainterPath()
    for i in range(n):
        m = (i + .5) * s
        path.moveTo(m - s * .42, 0)
        path.cubicTo(m - s * .5, -tall * .55, m - s * .16, -tall * .8, m, -tall)
        path.cubicTo(m + s * .16, -tall * .8, m + s * .5, -tall * .55, m + s * .42, 0)
        vein.moveTo(m, -1)
        vein.lineTo(m, -tall * .66)
    p.save()
    p.translate(x, y)
    p.rotate(turn)
    p.fillPath(path.translated(.5, .9), QColor("#1d0700"))
    p.fillPath(path, sheen(0, 0, 0, -tall, "#8a4a10", "#cf8f2c", "#ffe9a0"))
    p.strokePath(vein, QPen(QColor("#6e3408"), .7))
    p.restore()


def buddha_border(p, t, W, H, title):
    """A shrine frame: gold bars round a lacquer channel of petals, the halo and its lotus beside the name, the robe draped below."""
    hole = QRectF(24, 46, W - 48, H - 70)
    def block(d, c):
        path = QPainterPath()
        path.addRoundedRect(QRectF(d, d, W - 2 * d, H - 2 * d), c, c)
        return path
    def sill(d):
        path = QPainterPath()
        path.addRect(hole.adjusted(-d, -d, d, d))
        return path
    gold = ("#fff8cf", "#f6c64a", "#b06d10", "#ffe48a", "#d8961f", "#7d4408", "#e9ae34", "#fff0a8", "#a8640e", "#5f3005")
    p.setClipPath(block(0, 0) - sill(0))
    p.fillPath(block(3, 15), sheen(0, 0, 0, H, t.hull, t.deep, "#2c0e02"))
    for turn, x, y, long in ((90, 9, 48, H - 74), (-90, W - 9, H - 26, H - 74)):
        buddha_frieze(p, x, y, turn, long, 9)
    buddha_frieze(p, 30, 41, 0, W - 60, 11)
    buddha_frieze(p, W - 30, 9, 180, W - 60, 11)
    p.setPen(QPen(QColor("#d9a03a"), 2.2, Qt.CustomDashLine, Qt.RoundCap))
    beads = p.pen()
    beads.setDashPattern([.01, 4.1])
    p.setPen(beads)
    p.drawLine(QPointF(40, 25), QPointF(W - 46, 25))
    for i in range(3):                                       # the bars throw a little shade into the channel
        p.fillPath(block(8, 10) - block(9 + i, 9), QColor(20, 4, 0, 60))
        p.fillPath(sill(6 + i * .8) - sill(5), QColor(20, 4, 0, 40))
    p.fillPath(block(2, 16) - block(8.5, 10), sheen(0, 0, W, H, *gold, *gold[1:]))
    p.fillPath(sill(5) - sill(0), sheen(W, 0, 0, H, *gold[::-1], *gold[1:]))
    p.setBrush(Qt.NoBrush)
    dark, pale = QColor("#4a2303"), lambda a, b: sheen(0, 0, 0, H, fade("#fffbe0", a), fade("#ffe9a0", .25), fade("#ffe9a0", b))
    for path, pen in ((block(2.4, 15.6), QPen(dark, .9)), (block(3.5, 14.5), QPen(pale(1, .4), 1)), (block(5.6, 12.4), QPen(fade("#5f3005", .6), .7)),
                      (block(8.1, 10.4), QPen(pale(.2, .9), .9)), (sill(4.6), QPen(pale(.9, .3), .9)), (sill(2.4), QPen(fade("#5f3005", .6), .7)),
                      (sill(.5), QPen(QColor("#3a1603"), 1))):
        p.strokePath(path, pen)
    n = max(round((W - 52) / 250), 1)                        # the robe hangs in even swags from ring to ring
    wide = (W - 52) / n
    for i in range(n):
        a = 26 + i * wide
        for k, (top, low, folds) in enumerate((((19, 14, 14, 19), (9, 1, 1, 9), (.3, .62)), ((21, 20, 8, 9), (16, 7, 0, 9), (.45,)))):
            b = wide * (1, .8)[k]
            buddha_cloth(p, W, *([(a + b * u, H - d) for u, d in zip((0, .3, .7, 1), row)] for row in (top, low)), folds)
    for i in range(1, n):
        x, y = 26 + i * wide, H - 13
        for d, w, c in ((1.1, 4.4, QColor(40, 10, 0, 120)), (0, 4.2, QColor("#7d4408")), (0, 2.8, sheen(x - 7, y - 8, x + 7, y + 8, "#fffdee", "#ffeeb0", "#d8a23a", "#fff3c0"))):
            p.setPen(QPen(c, w))
            p.setBrush(QColor(60, 18, 2, 150) if w == 4.2 else Qt.NoBrush)
            p.drawEllipse(QPointF(x + d * .4, y + d), 6.4, 7.6)
    for x, y, r in ((14, H - 14, 11.5), (W - 14, H - 14, 11.5), (W - 24, 24, 19), (13.5, H / 2 + 10, 8.5), (W - 13.5, H / 2 + 10, 8.5)):
        buddha_rosette(p, x, y, r)
    f = font(17, QFont.Bold, family=BOOK)
    room = min(QFontMetricsF(f).horizontalAdvance(title) + 2, W - 190)
    x0, x1 = 34, 34 + room + 62
    def plate(d):                                            # square shoulders, scooped corners
        a, b, y0, y1, c = x0 + d, x1 - d, 7 + d, 43 - d, 8
        path = QPainterPath(QPointF(a, y0))
        path.lineTo(b - c, y0)
        path.quadTo(b - c, y0 + c, b, y0 + c)
        path.lineTo(b, y1 - c)
        path.quadTo(b - c, y1 - c, b - c, y1)
        path.lineTo(a, y1)
        path.closeSubpath()
        return path
    for i in range(4):
        p.fillPath(plate(-i * .7).translated(.8, 1), QColor(20, 4, 0, 50))
    p.fillPath(plate(0), sheen(x0, 0, x1, 60, *gold))
    p.strokePath(plate(.6), QPen(pale(1, 1), .8))
    p.fillPath(plate(3), sheen(0, 10, 0, 40, "#2e0f02", "#5a2205", "#6e2c08"))
    p.strokePath(plate(3), QPen(QColor("#3a1603"), 1))
    p.strokePath(plate(5), QPen(fade("#ffcc4d", .45), .7))
    words(p, x0 + 36, 31, title, f, t.sail, room, QColor("#3a1403"))
    p.translate(1.4, -1.1)
    p.scale(.38, .38)
    buddha_halo(p, t, 60)
    buddha_rosette(p, 64, 55, 27)


def tiger_fur(p, long, tall):
    """A brush of striped fur that repeats along a run without a seam. Its outer side is at the top."""
    r, k = random.Random(9), p.deviceTransform().m11()
    m = QImage(round(long * k), round(tall * k), QImage.Format_ARGB32_Premultiplied)
    m.fill(QColor("#9a4209"))
    q = QPainter(m)
    q.setRenderHint(QPainter.Antialiasing)
    q.scale(m.width() / long, m.height() / tall)
    bars, x = [], 4
    while x < long - 16:                                     # stripes come in from both sides by turns
        w, lean, up = r.uniform(.9, 1.25) * (2.6 + tall * .06), r.uniform(5, 9) + tall * .12, len(bars) % 2
        y0, y1 = (tall + 4, tall * r.uniform(.12, .3)) if up else (-4, tall * r.uniform(.72, .95))
        bars.append(([(x, y0), (x - 1, y0 + (y1 - y0) * .35), (x + lean * .3, y0 + (y1 - y0) * .7), (x + lean, y1)], w))
        x += r.uniform(17, 25)
    shifted = [([(a + d, b) for a, b in c], w) for c, w in bars for d in (-long, 0, long)]
    inside = [tiger_blade(c, w, peak=.6) for c, w in shifted]
    spots = [(x + r.uniform(-1.6, 1.6), y + r.uniform(-1.2, 1.2)) for x in range(0, long, 3) for y in range(-1, tall + 2, 2)]
    q.setPen(Qt.NoPen)
    for x, y in spots[::-1]:
        x %= long
        tone = QColor("#10060a") if any(s.contains(QPointF(x, y)) for s in inside) else mixed("#ffa632", "#dd6a10", r.random() ** 1.6)
        a, size, w = r.uniform(.3, .7), r.uniform(5, 7.5), r.uniform(.6, 1)
        dx, dy = math.cos(a), math.sin(a)
        q.setBrush(tone)
        hair = QPolygonF([QPointF(x - dx * 2.5, y - dy * 2.5), QPointF(x - dy * w, y + dx * w), QPointF(x + dx * size, y + dy * size), QPointF(x + dy * w, y - dx * w)])
        q.drawPolygon(hair)
        if x > long - 10 or x < 3:
            q.drawPolygon(hair.translated(-long if x > 3 else long, 0))
    for c, w in shifted:
        q.fillPath(tiger_blade(c, w - .7, peak=.6), QColor("#0c0408"))
    q.end()
    return m


def tiger_claw(p, x, y, turn, flip=1):
    """One ivory claw, hooked, lying along the frame from its dark root."""
    p.save()
    p.translate(x, y)
    p.rotate(turn)
    p.scale(1, flip)
    claw = QPainterPath(QPointF(0, -5.5))
    claw.cubicTo(13, -7, 27, -3, 35, 6)
    claw.cubicTo(25, 2, 12, 3, 0, 5)
    claw.closeSubpath()
    for i in range(3):
        p.fillPath(claw.translated(.6 + i * .4, 1 + i * .7), QColor(8, 2, 5, 90))
    p.fillPath(claw, sheen(0, -7, 1, 7, "#fffdf2", "#fff3d8", "#f0c690", "#9c5a30"))
    p.setClipPath(claw, Qt.IntersectClip)
    p.fillRect(QRectF(0, -8, 20, 16), sheen(0, 0, 12, 0, "#1a080c", fade("#7a3418", .5), fade("#7a3418", 0)))
    shine = QPainterPath(QPointF(6, -4.2))
    shine.cubicTo(15, -5, 24, -2.6, 30, 2)
    p.strokePath(shine, QPen(fade("#ffffff", .85), .9, Qt.SolidLine, Qt.RoundCap))
    p.restore()


def tiger_border(p, t, W, H, title):
    """Striped fur set between two lit bars, claws at the corners, the eye watching from the top right, three hot cuts below."""
    def block(d, c=13):
        a, b, e, c = d, W - d, H - d, c - d * .4
        return outline([(a + c, a), (b - c, a), (b, a + c), (b, e - c), (b - c, e), (a + c, e), (a, e - c), (a, a + c)])
    def sill(d):
        path = QPainterPath()
        path.addRect(QRectF(24 - d, 46 - d, W - 48 + 2 * d, H - 70 + 2 * d))
        return path
    whole = QPainterPath()
    whole.addRect(QRectF(0, 0, W, H))
    p.setClipPath(whole - sill(0))
    p.fillPath(block(1), QColor("#12060c"))
    k = p.deviceTransform().m11()
    p.save()
    p.setClipPath(block(4), Qt.IntersectClip)
    thin, thick = tiger_fur(p, 210, 16), tiger_fur(p, 210, 38)
    for m, x, y, turn, long, tall, cut in (
            (thick, 5, 5, 0, W - 10, 38, [(0, 0), (W - 10, 0), (W - 29, 38), (19, 38)]), (thin, W - 5, H - 5, 180, W - 10, 16, [(0, 0), (W - 10, 0), (W - 26, 16), (16, 16)]),
            (thin, 5, H - 5, -90, H - 10, 16, [(0, 0), (H - 10, 0), (H - 49, 16), (16, 16)]), (thin, W - 5, 5, 90, H - 10, 16, [(0, 0), (H - 10, 0), (H - 26, 16), (39, 16)])):
        p.save()
        p.translate(x, y)
        p.rotate(turn)
        brush = QBrush(m)
        s = long / max(round(long / 210), 1) / m.width()     # a whole number of repeats, hardly stretched
        brush.setTransform(QTransform.fromScale(s, tall / m.height()))
        p.fillPath(outline(cut), brush)
        p.fillPath(outline(cut), sheen(0, 0, 0, tall, fade("#14040a", .75), fade("#14040a", 0), fade("#14040a", 0), fade("#14040a", .7)))
        p.restore()
    p.fillPath(block(1), sheen(0, 0, W, H, fade("#ffe0a0", .16), fade("#3a0618", .12), fade("#3a0618", .5)))
    p.restore()
    p.save()                                                 # the eye looks out of the dark at the right end
    p.setClipPath(block(5), Qt.IntersectClip)
    p.fillRect(QRectF(W - 24, 44, 24, 40), sheen(0, 44, 0, 84, "#12060c", fade("#12060c", 0)))
    p.fillRect(QRectF(W - 190, 0, 190, 46), sheen(W - 190, 0, W - 96, 0, fade("#12060c", 0), "#12060c"))
    eye = QImage(round(112 * k), round(46 * k), QImage.Format_ARGB32_Premultiplied)
    eye.fill(Qt.transparent)
    q = QPainter(eye)
    q.setRenderHints(QPainter.Antialiasing)
    q.scale(k * .66, k * .66)
    q.translate(-163, -5)
    tiger_eye(q, 330)
    q.end()
    p.setClipRect(QRectF(0, 0, W, 45), Qt.IntersectClip)
    p.drawImage(QRectF(W - 115, 1, 112, 46), eye)
    p.restore()
    a, b, c = "#ffc25a", "#ff7a1f", "#e0188c"
    flat = lambda c, w: QPen(c, w, Qt.SolidLine, Qt.FlatCap, Qt.MiterJoin)
    for path, w in ((block(3.5), 3.4), (sill(1.9), 1.8)):
        p.strokePath(path, flat(QColor("#12060c"), w + 2))
        p.strokePath(path, flat(sheen(0, 0, W, H, a, b, c, b), w))
        p.strokePath(path.translated(-.2, -w * .3), flat(sheen(0, 0, 0, H, fade("#fff6d8", .9), fade("#fff6d8", .15)), .7))
    f = font(18, QFont.Black, True)
    room = min(QFontMetricsF(f).horizontalAdvance(title) + 2, W - 250)
    x1 = 30 + room + 34
    plate = lambda d: outline([(18 + d * .6, 8 + d), (x1 - d, 8 + d), (x1 - 17 - d, 42 - d), (8 + d, 42 - d), (8 + d, 18 + d * .6)])
    for i in range(4):
        p.fillPath(plate(-i * .8).translated(1, 1), QColor(8, 2, 5, 60))
    p.fillPath(plate(0), sheen(0, 8, 0, 42, "#2c1019", "#170910", "#0e0509"))
    p.strokePath(plate(.8), flat(sheen(8, 0, x1, 0, a, b, c), 1.5))
    for i in range(3):                                       # three slashes end the name plate
        p.fillPath(tiger_blade([(x1 + 7 + i * 8, 7), (x1 + 2 + i * 8, 18), (x1 - 5 + i * 8, 31), (x1 - 12 + i * 8, 43)], 2.9), QColor("#0c0408"))
        p.fillPath(tiger_blade([(x1 + 6.4 + i * 8, 9), (x1 + 2 + i * 8, 18), (x1 - 5 + i * 8, 31), (x1 - 11 + i * 8, 41)], 1.5), sheen(0, 8, 0, 42, a, b, c))
    words(p, 26, 31, title, f, t.sail, room, t.deep)
    for x, y, turn, flip in ((22, H - 13, 0, 1), (13, H - 22, -90, -1), (W - 22, H - 13, 180, -1), (W - 13, H - 22, -90, 1)):
        tiger_claw(p, x, y, turn, flip)
    for x, s in ((0, 1), (W, -1)):                           # dark caps hold the claws
        cap = lambda d: outline([(x + s * (2 + d), H - 25 + d), (x + s * (23 - d), H - 25 + d), (x + s * (25 - d), H - 23 + d), (x + s * (25 - d), H - 2 - d),
                                 (x + s * (13 + d * .4), H - 2 - d), (x + s * (2 + d), H - 13 - d * .4)])
        p.fillPath(cap(-1.2), QColor("#0c0408"))
        p.fillPath(cap(0), sheen(0, H - 25, 0, H, a, b, c))
        p.fillPath(cap(1.5), sheen(0, H - 25, 0, H, "#0c0408", "#2a1019"))
        p.fillPath(cap(3.4), sheen(x, H - 24, x + s * 26, H, *("#6b3448", "#2c1019", "#0e0509")[::s]))
        for i in range(3):
            y = H - 18 + i * 4.6
            p.fillPath(tiger_blade([(x + s * 8, y), (x + s * 11, y + .6), (x + s * 16, y + 2), (x + s * 20, y + 4.6)], 1), QColor("#ff9a3a"))
    cuts = [[(82 + i * 21, H - 23), (98 + i * 21, H - 20), (118 + i * 21, H - 13), (134 + i * 21, H - 3)] for i in range(3)]
    for cut in cuts:
        for i in range(10):
            p.fillPath(tiger_blade(cut, 1.8, 1, 4.5 - i * .45), fade("#ff1484", .06))
    for cut in cuts:
        p.fillPath(tiger_blade(cut, 2.9), QColor("#1a0410"))
        p.fillPath(tiger_blade(cut, 2.2), QColor("#ff2f96"))
        p.fillPath(tiger_blade(cut, 1.6), sheen(cut[0][0], 0, cut[3][0], 0, "#ffc04a", "#ff7a3a", "#ff3f8a"))
        p.fillPath(tiger_blade(cut, .9), sheen(cut[0][0], 0, cut[3][0], 0, "#ffffff", "#ffe9a8", "#ffb070"))


def frame_ring(W, H):
    """The room for a border round a guide page: the whole area but the hole, and the hole itself."""
    hole, path = QRectF(24, 46, W - 48, H - 70), QPainterPath()
    path.addRect(QRectF(0, 0, W, H))
    path.addRect(hole)                                       # odd-even: the second rectangle is cut out
    return path, hole


def frame_title(title, f, room):
    """The title cut to its room, and its width."""
    m = QFontMetricsF(f)
    title = m.elidedText(title, Qt.ElideRight, room)
    return title, m.horizontalAdvance(title)


def ps2_border(p, t, W, H, title):
    """Two glass pillars hold the page over a city of small towers, with a cube of glass on every corner."""
    ring, hole = frame_ring(W, H)
    case, r = QPainterPath(), random.Random(14)
    case.addRoundedRect(QRectF(1, 1, W - 2, H - 2), 7, 7)
    p.save()
    p.setClipPath(ring.intersected(case))
    p.fillRect(QRectF(0, 0, W, H), blend(0, 0, 0, H, "#060a2a", "#070d33", "#0c1a56"))
    for x, y, s, a in ((20, 20, 150, .75), (W - 20, 20, 150, .75), (0, H, 170, .9), (W, H, 170, .9), (W / 2, 50, 190, .5)):
        bloom(p, x, y, s, "#2c62dc", a)
    p.setOpacity(.3)
    p.drawImage(QRectF(0, 0, W, 60), speckle(W // 34, 4, 5, "#7ba6ff", 90))
    p.setOpacity(1)
    for x in (0, W - 24):                                    # a pillar: bright rims, a dark heart, light bent along the inside
        p.fillRect(QRectF(x, 44, 24, H), blend(x, 0, x + 24, 0, fade("#8fd6ff", .55), fade("#2f62d8", .5), fade("#0a1448", .75), fade("#16297c", .6), fade("#4b8cf2", .6)))
        p.fillRect(QRectF(x, 44, 24, H), blend(0, 44, 0, H, fade("#bfe8ff", .32), fade("#3b6fe0", .05), fade("#4fa8ff", .4)))
        p.fillRect(QRectF(x + 5, 46, 2.4, H), blend(0, 46, 0, H, fade("#ffffff", .75), fade("#cfeaff", .28), fade("#ffffff", .5)))
        p.fillRect(QRectF(x + 9, 46, .8, H), fade("#bfe4ff", .3))
        y = 120 + r.uniform(0, 40)
        while y < H - 70:                                    # lights that climb inside it
            n = r.uniform(26, 54)
            p.fillRect(QRectF(x + 13.6, y, .9, n), blend(0, y, 0, y + n, fade("#d8f2ff", .85), fade("#6fc4ff", 0)))
            bloom(p, x + 14, y, 6, r.choice(("#6fd0ff", "#6fd0ff", "#b6a4ff")), .8)
            bloom(p, x + 14, y, 1.8, "#ffffff", 1)
            y += r.uniform(120, 210)
        p.fillPath(outline(((x + 2, 45), (x + 5, 40), (x + 20, 40), (x + 23, 45))), blend(x, 0, x + 24, 0, "#ffffff", "#9fdcff"))       # its lid, under the cube
        bloom(p, x + 12, 42, 22, "#8fd8ff", .5)
    for side in (1, -1):                                     # the city, tallest at the corners, low in the middle
        p.save()
        if side < 0:
            p.translate(W, 0)
            p.scale(-1, 1)
        row, x = [], W - 26
        while x > W / 2 + 7:
            near = math.exp((x - W + 26) / 130)
            w = 6 + 7 * near
            row.append((x - w, w, H - 9 - (6.5 + 7.5 * near) * r.uniform(.62, 1)))
            x -= w * 1.44
        for x, w, top in reversed(row):
            ps2_tower(p, x, w, top, H - 5, 0 if r.random() < .22 else 1, t)
        p.restore()
    p.fillRect(QRectF(0, H - 6, W, 6), blend(0, H - 6, 0, H, fade("#0a1448", 0), fade("#0a1448", .8)))
    for _ in range(W // 110):                                # sparks that drift across the top, each with its streak
        x, y, c, n = r.uniform(60, W - 60), r.uniform(7, 40), r.choice(("#9fe3ff", "#ffffff", "#c9b6ff")), r.uniform(10, 26)
        p.setPen(QPen(blend(x, 0, x - n, 0, fade(c, .6), fade(c, 0)), .8))
        p.drawLine(QPointF(x, y), QPointF(x - n, y + n * .12))
        bloom(p, x, y, 4.5, c, .9)
    f = font(17, QFont.DemiBold, space=.4)
    title, wide = frame_title(title, f, W - 210)
    plate = QRectF(W / 2 - wide / 2 - 24, 8, wide + 48, 29)
    for x0, x1 in ((54, plate.left() - 8), (W - 54, plate.right() + 8)):                                   # light runs from the cubes to the title
        if abs(x1 - x0) > 12:
            for y, a in ((16, .35), (23, .9), (30, .35)):
                p.setPen(QPen(blend(x0, 0, x1, 0, fade("#8fdcff", .1), fade("#8fdcff", a)), 1.1 if y == 23 else .6))
                p.drawLine(QPointF(x0, y), QPointF(x1, y))
            bloom(p, x1, 23, 11, "#6fd0ff", .9)
            bloom(p, x1, 23, 3, "#ffffff", 1)
    glass = QPainterPath()
    glass.addRoundedRect(plate, 4, 4)
    soft(p, plate.adjusted(-14, -8, 14, 14), 3, lambda s: s.fillPath(glass, fade("#3f8dff", .7)))
    p.fillPath(glass, blend(0, 8, 0, 37, "#1c3a92", "#0b1750", "#070f3a", "#12297a"))
    gloss = QPainterPath()
    gloss.addRoundedRect(plate.adjusted(1.6, 1.4, -1.6, -15.5), 3, 3)
    p.fillPath(gloss, blend(0, 9, 0, 22, fade("#ffffff", .3), fade("#ffffff", .04)))
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(blend(plate.left(), 8, plate.right(), 37, "#eafaff", t.brass, "#3a63c8", t.brass), 1.1))
    p.drawPath(glass)
    for x, y, s, turn in ((25, 22, 17, 32), (W - 25, 22, 17, 58), (13, H - 13, 8.5, 58), (W - 13, H - 13, 8.5, 32)):
        ps2_cube(p, x, y, s, turn, 27)
    p.setBrush(Qt.NoBrush)                                   # the inner sill, then the lit outer rim
    for d, pen in ((2.6, QPen(fade("#02030f", .8), 2)), (.6, QPen(blend(0, 46, 0, H, "#d5f2ff", t.brass, "#5f96f0"), 1.2))):
        p.setPen(pen)
        p.drawRect(hole.adjusted(-d, -d, d, d))
    p.setPen(QPen(fade("#01020c", .7), 1))
    p.drawRoundedRect(QRectF(2.8, 2.8, W - 5.6, H - 5.6), 5.6, 5.6)
    p.restore()
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(blend(0, 0, W, H, "#eafaff", t.brass, "#3a63c8", t.brass), 1.4))
    p.drawRoundedRect(QRectF(1.4, 1.4, W - 2.8, H - 2.8), 7, 7)
    words(p, W / 2, 29, title, f, t.sail, side=.5)


# The three swords of the guide border: cord, what shows between it, fittings, guard shape, and the blade's back, flat, edge, temper line and waves.
KATANA_SWORDS = (
    SimpleNamespace(cord=("#ffffff", "#ece6d8", "#b9ae96", "#847a64"), skin=("#3a2f22", "#1c150d", "#0c0805"), knot="#8a6f45", metal=("#fff0c0", "#e6b04c", "#8a5a1c", "#d09a3e"),
                    guard="round", back=("#59636f", "#a9b4bf", "#4a535e"), flat=("#a3aeb9", "#dfe5ea", "#b4bec8"), edge=("#ffffff", "#ffffff"), line="#ffffff", calm=.8, wave=((.05, 15),)),
    SimpleNamespace(cord=("#5a5f6c", "#23262f", "#0f1116", "#050608"), skin=("#e0483a", "#a81a14", "#5a0a08"), knot="#ff9b84", metal=("#ff9a80", "#b3251b", "#5c0d0b", "#8f1a14"),
                    guard="square", back=("#0d0f14", "#3c414c", "#0a0b0f"), flat=("#1b1e26", "#4a505d", "#22252e"), edge=("#8f1510", "#f2482a"), line="#ffc9a0", calm=.66, wave=((.11, 7), (.05, 3.1))),
    SimpleNamespace(cord=("#55679a", "#2b3862", "#141b34", "#0b0f20"), skin=("#fffaf0", "#e5dcc6", "#8d8269"), knot="#ffffff", metal=("#b9e6d6", "#3f8f78", "#14463a", "#2f7461"),
                    guard="lobed", back=("#1c2b4a", "#6079a8", "#1a2742"), flat=("#6c86b0", "#b9cbe2", "#7e98c0"), edge=("#d9f7ee", "#f4fffb"), line="#ffffff", calm=.64, wave=((.13, 13), (.05, 5.3))),
)


def katana_sword(p, L, s):
    """One of the three, level, 104 + L long: the grip runs to the left of 0 and the blade L to the right. Only the blade stretches."""
    def at(x, q):
        u = (x - L + 20) / 20
        return QPointF(x, -6 + 2.4 * math.sin(math.pi * x / L) + 11.6 * (1 - .14 * x / L) * q * (math.sqrt(max(1 - u * u, 0)) ** 1.1 if u > 0 else 1))

    temper = lambda x: s.calm + sum(a * math.sin(x / n + n) for a, n in s.wave)
    xs = [L * i / max(int(L / 2.5), 1) for i in range(int(L / 2.5) + 1)]
    band = lambda a, b: outline([at(x, a(x)).toTuple() for x in xs] + [at(x, b(x)).toTuple() for x in reversed(xs)])
    line = lambda q, color, w: (p.setPen(QPen(QColor(color), w)), p.drawPolyline([at(x, q(x)) for x in xs]))

    def along(a, *colors):                                   # reflections that repeat, so a long blade is not a stretched one
        g = blend(0, 0, a, 0, *colors)
        g.setSpread(QLinearGradient.ReflectSpread)
        return g
    whole = band(lambda x: 0, lambda x: 1)
    soft(p, QRectF(-108, -16, L + 116, 36), 2.2, lambda q: (q.fillPath(whole.translated(1, 3.4), fade("#1a130c", .55)), q.fillRect(QRectF(-96, -3, 90, 12.5), fade("#1a130c", .55))))
    p.save()
    p.setClipPath(whole, Qt.IntersectClip)
    p.fillPath(whole, along(70, *s.flat))
    p.fillPath(band(lambda x: 0, lambda x: .35), along(46, *s.back))
    p.setOpacity(.2)
    p.drawImage(QRectF(0, -8, L, 20), speckle(max(int(L / 12), 1), 50, 8, "#10161d", 90))
    p.setOpacity(1)
    g = blend(0, -1, 0, 6, *s.edge)
    p.fillPath(band(lambda x: temper(x) - .09, lambda x: 1), fade(s.edge[0], .35))
    p.fillPath(band(temper, lambda x: 1), g)
    line(temper, fade(s.line, .9), .8)
    line(lambda x: .35, fade("#0c1016", .6), .7)
    line(lambda x: .3, fade("#ffffff", .75), .6)
    line(lambda x: .04, fade("#ffffff", .5), .7)
    a, b = at(L - 20, .33), at(L - 20, 1)
    p.setPen(QPen(fade("#ffffff", .8), .7))
    p.drawLine(a, b)
    p.restore()
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(fade("#0c1016", .8), .7))
    p.drawPath(whole)

    grip = QRectF(-84, -5.8, 74, 11.6)                       # the grip: skin, two crossing cords, and a round shade over both
    shape = QPainterPath()
    shape.addRoundedRect(grip, 2, 2)
    p.save()
    p.setClipPath(shape, Qt.IntersectClip)
    p.fillRect(grip, blend(0, -5.8, 0, 5.8, *s.skin))
    r = random.Random(3)
    p.setPen(Qt.NoPen)
    for _ in range(200):
        x, y, k = r.uniform(-84, -10), r.uniform(-5, 5), r.uniform(.3, .6)
        p.setBrush(fade(s.knot, .7))
        p.drawEllipse(QPointF(x, y), k, k)
    p.setBrush(blend(-60, -3, -38, 3, s.metal[0], s.metal[1], s.metal[2]))
    p.drawEllipse(QRectF(-58, -2.4, 20, 4.8))
    for i in range(10):
        x = -82 + i * 8.2
        for way in ((1, -1) if i % 2 else (-1, 1)):
            x0, x1 = x - 4.6 * way, x + 4.6 * way
            cord = outline(((x0 - 1.9, -6), (x0 + 1.9, -6), (x1 + 1.9, 6), (x1 - 1.9, 6)))
            p.fillPath(cord.translated(.5, .7), fade("#05070f", .45))
            p.fillPath(cord, blend(0, -6, 0, 6, *s.cord))
            p.setPen(QPen(fade("#05070f", .4), .35))
            p.drawLine(QPointF(x0 + .6, -6), QPointF(x1 + .6, 6))
            p.setPen(Qt.NoPen)
    p.fillRect(grip, blend(0, -5.8, 0, 5.8, fade("#ffffff", .2), fade("#ffffff", 0), fade("#000000", .1), fade("#000000", .35)))
    p.restore()
    metal = blend(0, -7, 0, 7, *s.metal)
    p.setPen(QPen(fade("#120a04", .6), .5))
    p.setBrush(metal)
    p.drawRoundedRect(QRectF(-92, -6.8, 10, 13.6), 3, 3)     # pommel, sleeve, collar
    p.drawRect(QRectF(-17, -6.5, 6, 13))
    p.drawPath(outline(((-1, -7), (9.6, -6.4), (11, 0), (9.6, 6.6), (-1, 7))))
    for x in (-89, -85.6, 1.6, 4, 6.4):
        p.drawLine(QPointF(x, -6), QPointF(x, 6))
    p.setPen(QPen(blend(0, -13, 0, 13, *s.metal), 1.3))      # the guard, each with its own outline
    p.setBrush(blend(-10, -13, 0, 13, "#6f7988", "#2b323d", "#12161d", "#2c3440"))
    plate = QPainterPath()
    if s.guard == "round":
        plate.addEllipse(QPointF(-5.6, 0), 4.7, 13)
    elif s.guard == "square":
        plate.addRoundedRect(QRectF(-10, -12.8, 8.8, 25.6), 2.4, 2.4)
    else:
        plate.setFillRule(Qt.WindingFill)
        for y in (-8.2, 0, 8.2):
            plate.addEllipse(QPointF(-5.6, y), 4.7, 4.9)
        plate = plate.simplified()
    p.drawPath(plate)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(s.metal[0]))
    for y in (-7.8, 7.8):
        p.drawEllipse(QPointF(-5.4, y), 1.1, 2)


def katana_fitting(p, way):
    """A brass corner plate with a scalloped rim, engraved with waves. Drawn for the top left; way says how it is flipped."""
    plate = poster_curve(((4, 4), (40, 3.6), (82, 4), (76, 11), (79, 18), (67, 22), (68, 31), (56, 33), (54, 42), (42, 43), (36, 52), (28, 56), (23, 68), (21, 84), (13, 92), (4, 96), (3.6, 50)))
    p.fillPath(plate.translated(1.2 * way[0], 2 * way[1]), fade("#2a1c0c", .4))
    light = (4, 4, 70, 60) if way[1] > 0 else (4, 60, 70, 4)
    p.fillPath(plate, blend(*light, "#f2d593", "#cfa254", "#a87a35", "#c89a4c", "#8f6428"))
    p.save()
    p.setClipPath(plate, Qt.IntersectClip)
    p.setBrush(Qt.NoBrush)
    for row in range(17):                                    # waves, row over row
        for i in range(8):
            x, y = i * 12 + 6 * (row % 2), row * 6 + 4
            for s in (5.6, 3.4, 1.4):
                for d, c in ((.5 * way[1], fade("#ffeebc", .5)), (0, fade("#5b3b12", .6))):
                    p.setPen(QPen(c, .5))
                    p.drawArc(QRectF(x - s, y - s + d, 2 * s, 2 * s), 0, 180 * 16 * way[1])
    p.restore()
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor("#5b3b12"), 1.5))
    p.drawPath(plate)
    p.setPen(QPen(blend(*light, "#fff3cf", "#e0b45e", "#7a5220"), .7))
    p.drawPath(plate)
    p.setPen(Qt.NoPen)
    for x, y in ((70, 11), (47, 36)):
        bloom(p, x + .6 * way[0], y + way[1], 4, "#2a1804", .7)
        p.setBrush(blend(x - 2, y - 2 * way[1], x + 2, y + 2 * way[1], "#fff6d8", "#d09a3e", "#6b4412"))
        p.drawEllipse(QPointF(x, y), 2.2, 2.2)


def katana_border(p, t, W, H, title):
    """Three swords guard the page: a white one on the left, a black one on the right, a blue one below."""
    ring, hole = frame_ring(W, H)
    sheet, r = torn(W, H, .9, 5, 3), random.Random(21)
    p.save()
    p.setClipPath(ring.intersected(sheet))
    p.fillRect(QRectF(0, 0, W, H), blend(0, 0, W * .3, H, "#faf6ea", t.deep, "#ece4d0"))
    for a, w, h, seed in ((.12, W // 13, H // 12, 2), (.12, W // 9, H, 3)):                                # mottling, then long fibres
        p.setOpacity(a)
        p.drawImage(QRectF(0, 0, W, H), speckle(w, h, seed, "#8f7a4d", 120))
    p.setOpacity(1)
    p.setBrush(Qt.NoBrush)
    for i in range((W + H) // 4):
        on_top, far = r.random() < W / (W + H), r.random() < .5
        x, y = (r.uniform(0, W), r.uniform(0, 46) if far else H - r.uniform(0, 24)) if on_top else (r.uniform(0, 24) + (W - 24) * far, r.uniform(0, H))
        a, n = r.uniform(0, 6.3), r.uniform(6, 18)
        path = QPainterPath(QPointF(x, y))
        path.quadTo(x + n * math.cos(a), y + n * math.sin(a), x + n * 1.6 * math.cos(a + r.uniform(-.9, .9)), y + n * 1.6 * math.sin(a + .5))
        p.setPen(QPen(fade("#ffffff", .5) if i % 3 else fade("#8a7448", .25), r.uniform(.3, .7)))
        p.drawPath(path)
    for seed, top, a in ((1.3, 12, .34), (2.9, 22, .4), (5.1, 32, .5)):                                    # hills in thinned ink along the top
        ridge = [(W, 50), (0, 50)] + [(x, top + 7 * math.sin(x / 61 + seed) + 4 * math.sin(x / 23 + seed * 3) + 1.4 * math.sin(x / 7 + seed)) for x in range(0, W + 6, 5)]
        soft(p, QRectF(0, 0, W, 50), 1.4, lambda s: s.fillPath(outline(ridge), blend(0, top - 8, 0, 50, fade("#43525f", a), fade("#43525f", a * .3), fade("#43525f", 0))))
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(fade("#b8a987", .55), 2.5))
    p.drawPath(sheet)
    for x, y in ((0, 0), (1, 0), (0, 1), (1, 1)):             # brass fittings under the hilts and points
        p.save()
        p.translate(W * x, H * y)
        p.scale(1 - 2 * x, 1 - 2 * y)
        katana_fitting(p, (1 - 2 * x, 1 - 2 * y))
        p.restore()
    p.setBrush(Qt.NoBrush)
    for d, w, c in ((2.2, 4.4, "#16100c"), (4.4, .9, "#d09a3e"), (.5, 1, "#8a5a1c"), (2.9, .6, "#6d5a4c")):  # a lacquered sill with gold lines
        p.setPen(QPen(QColor(c), w))
        p.drawRect(hole.adjusted(-d, -d, d, d))
    k = .8                                                   # left: point up; right: point down; below: point to the left
    for s, x, y, turn, flip, run in ((KATANA_SWORDS[2], W - 82, H - 13.4, 0, (-1, 1), W - 82 - 30), (KATANA_SWORDS[0], 11.4, H - 82, -90, (1, 1), H - 82 - 12),
                                     (KATANA_SWORDS[1], W - 11.8, 82, 90, (1, -1), H - 82 - 32)):
        p.save()
        p.translate(x, y)
        p.rotate(turn)
        p.scale(k * flip[0], k * flip[1])
        katana_sword(p, run / k, s)
        p.restore()

    f = font(18, QFont.Bold, family=BOOK, space=.5)          # the title on a lacquered board, signed with the seal
    title, wide = frame_title(title, f, W - 290)
    mid = W / 2 - 18                                         # board and seal are centred together
    board = QRectF(mid - wide / 2 - 32, 6.5, wide + 64, 31)
    cut = lambda b, c: outline(((b.left() + c, b.top()), (b.right() - c, b.top()), (b.right(), b.top() + c), (b.right(), b.bottom() - c),
                                (b.right() - c, b.bottom()), (b.left() + c, b.bottom()), (b.left(), b.bottom() - c), (b.left(), b.top() + c)))
    soft(p, board.adjusted(-8, -6, 10, 12), 2.4, lambda s: s.fillPath(cut(board.translated(1.4, 3.4), 6), fade("#1a130c", .7)))
    p.fillPath(cut(board, 6), blend(0, 6, 0, 38, "#4a3a31", "#231a15", "#120d0a", "#1d1511"))
    p.fillPath(cut(board.adjusted(2, 1.6, -2, -18), 5), blend(0, 8, 0, 20, fade("#ffffff", .2), fade("#ffffff", .02)))
    p.setBrush(Qt.NoBrush)
    for b, c, w in ((board, 6, 1.5), (board.adjusted(3.4, 3.4, -3.4, -3.4), 5, .6)):
        p.setPen(QPen(blend(board.left(), 6, board.right(), 38, "#ffe7a6", "#c58d33", "#7a4e18", "#e6b04c"), w))
        p.drawPath(cut(b, c))
    for x in (board.left() + 14, board.right() - 14):        # gold studs
        bloom(p, x + .6, 23, 5, "#000000", .6)
        p.setBrush(blend(x - 3, 19, x + 3, 25, "#fff0c0", "#d09a3e", "#6b4412"))
        p.drawPath(outline([(x + 3.6 * math.cos(i * math.pi / 4), 22 + 3.6 * math.sin(i * math.pi / 4)) for i in range(8)]))
    words(p, mid, 28.5, title, f, "#f8f0dc", side=.5)
    katana_seal(p, t, board.right() + 10, 5, False)
    p.restore()


def poster_rope(p, ink, pale, x0, y0, x1, y1):
    """An engraved rope between two points, strand by strand; its pitch gives a little so that it ends on a whole strand."""
    n, turn = math.hypot(x1 - x0, y1 - y0), math.degrees(math.atan2(y1 - y0, x1 - x0))
    count = max(round(n / 7), 1)
    s, h = n / count, 3.6
    p.save()
    p.translate(x0, y0)
    p.rotate(turn)
    p.setClipRect(QRectF(0, -5, n, 10), Qt.IntersectClip)
    p.fillRect(QRectF(0, -h, n, 2 * h), ink)
    strand = QPainterPath(QPointF(-.35 * s, h - .5))
    strand.cubicTo(.1 * s, h - .4, .35 * s, 1, .6 * s, -1.4)
    strand.cubicTo(.75 * s, -h + .6, 1 * s, -h + .2, 1.25 * s, -h + .6)
    strand.cubicTo(1.3 * s, -1, .95 * s, 1.6, .7 * s, h - .8)
    strand.cubicTo(.4 * s, h, 0, h, -.35 * s, h - .5)
    for i in range(-1, count + 1):
        p.fillPath(strand.translated(i * s, 0), pale)
        p.setPen(QPen(ink, .45))
        for d in (.32, .56):                                 # the fibres, on the shaded side only
            p.drawLine(QPointF((i + d + .12) * s, h - .9), QPointF((i + d + .42) * s, -.6))
    p.restore()


def poster_star(p, ink, pale, x, y, s):
    """A compass star, each point half in shade."""
    p.setPen(Qt.NoPen)
    p.setBrush(ink)
    p.drawEllipse(QPointF(x, y), s * .6, s * .6)
    p.setBrush(pale)
    p.drawEllipse(QPointF(x, y), s * .5, s * .5)
    for n in (1, 0):
        for i in range(4):
            a, b = (i + n / 2) * math.pi / 2 - math.pi / 2, s * (.72 if n else 1)
            tip = (x + b * math.cos(a), y + b * math.sin(a))
            for way, c in ((-1, pale), (1, ink)):
                side = (x + s * .26 * math.cos(a + way * math.pi / 4), y + s * .26 * math.sin(a + way * math.pi / 4))
                p.setBrush(c)
                p.setPen(QPen(ink, .45))
                p.drawPolygon(QPolygonF([QPointF(x, y), QPointF(*tip), QPointF(*side)]))


def poster_border(p, t, W, H, title):
    """The page is pasted on old parchment: burnt round the outside, an engraved rope round the page, the captain in the corner."""
    ring, hole = frame_ring(W, H)
    r, ink, pale = random.Random(6), t.sail, QColor("#f0dcae")
    sheet, x = torn(W, H, 1.3, 4, 8), 150
    while x < 2 * (W + H) - 90:                              # bites burnt out of the edge, well clear of the corners
        for side, n in enumerate((W, H, W, H)):
            if x < n:
                break
            x -= n
        s = r.uniform(3, 5)
        bx, by = ((x, 1), (W - 1, x), (W - x, H - 1), (1, H - x))[side]
        if 60 < x < n - 60:
            sheet = sheet.subtracted(poster_curve([(bx + s * r.uniform(.8, 1.25) * math.cos(a * .7), by + s * r.uniform(.8, 1.25) * math.sin(a * .7)) for a in range(9)]))
        x += r.uniform(140, 260) + sum((W, H, W, H)[:side])
    p.save()
    p.setClipPath(ring)
    p.fillPath(sheet.translated(.6, 1.2), fade("#1a0d04", .5))
    p.setClipPath(ring.intersected(sheet))
    p.fillRect(QRectF(0, 0, W, H), blend(0, 0, W, H, "#ecd6a2", t.deep, "#dabd86"))
    for a, w, h, seed, low in ((.2, W // 24, H // 21, 1, 110), (.13, W // 11, H, 3, 110), (.12, W, H, 4, 150)):
        p.setOpacity(a)
        p.drawImage(QRectF(0, 0, W, H), speckle(w, h, seed, "#6f4415", low))
    p.setOpacity(1)

    p.setBrush(Qt.NoBrush)
    for w, c, a in ((20, "#8a5418", .17), (15, "#7a4614", .2), (11, "#6b3a10", .24), (7.5, "#4e280c", .32), (4.5, "#2f1608", .45), (2.2, "#1d0c04", .7)):
        p.setPen(QPen(fade(c, a), w))                        # burnt: thin coats, darker toward the edge
        p.drawPath(sheet)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor("#2b1207"), 1))
    p.drawPath(sheet)
    p.setPen(QPen(ink, 1.6))                                 # printed rules, thick and thin, and the sunken edge of the page
    p.drawRect(hole.adjusted(-2, -2, 2, 2))
    p.setPen(QPen(ink, .6))
    p.drawRect(hole.adjusted(-4.4, -4.4, 4.4, 4.4))
    p.setPen(QPen(fade("#3a1c08", .45), 1.2))
    p.drawRect(hole.adjusted(-.6, -.6, .6, .6))

    f = font(19, QFont.Black, family=BOOK, space=1.2)
    title, wide = frame_title(title, f, W - 250)
    plate = QRectF(W / 2 - wide / 2 - 26, 7, wide + 52, 31)
    y = 22.5
    for a in ((12, 46, 12, H - 24), (W - 12, H - 24, W - 12, 40), (24, H - 12, W - 24, H - 12), (48, y, plate.left() - 4, y), (plate.right() + 4, y, W - 48, y)):
        if abs(a[2] - a[0]) + abs(a[3] - a[1]) > 14:
            poster_rope(p, ink, pale, *a)
    for x in (12.5, W - 12.5):
        poster_star(p, ink, pale, x, H - 12.5, 11)

    ticket = QPainterPath()                                  # the title's ticket, its corners punched out
    ticket.addRect(plate)
    for x in (plate.left(), plate.right()):
        for yy in (plate.top(), plate.bottom()):
            punch = QPainterPath()
            punch.addEllipse(QPointF(x, yy), 5, 5)
            ticket = ticket.subtracted(punch)
    soft(p, plate.adjusted(-6, -5, 8, 10), 2, lambda s: s.fillPath(ticket.translated(1, 2.4), fade("#2a1204", .6)))
    p.fillPath(ticket, blend(0, 7, 0, 38, "#f8ebc8", "#f0dcae", "#e2c68e"))
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(ink, 1.5))
    p.drawPath(ticket)
    p.setPen(QPen(ink, .6))
    p.drawLine(QPointF(plate.left() + 8, 10), QPointF(plate.right() - 8, 10))
    p.drawLine(QPointF(plate.left() + 8, 35), QPointF(plate.right() - 8, 35))
    for x in (plate.left() + 11, plate.right() - 11):
        p.fillPath(outline(((x - 4, y), (x, y - 5), (x + 4, y), (x, y + 5))), t.coral)
    word = QPainterPath()
    word.addText(QPointF(W / 2 - wide / 2, 29), f, title)
    p.fillPath(word.translated(.5, .7), fade("#ffffff", .7))
    p.fillPath(word, blend(0, 14, 0, 31, "#8a3513", t.brass, "#5a1c08"))
    p.save()                                                 # worn letters: the ticket shows through
    p.setClipPath(word, Qt.IntersectClip)
    p.setOpacity(.4)
    p.drawImage(plate, speckle(int(plate.width()), 30, 7, "#f0dcae", 190))
    p.restore()

    frame = QRectF(7, 5, 37, 37)                             # the captain
    p.fillRect(frame.adjusted(-2.4, -2.4, 2.4, 2.4), QColor("#f3e4bf"))
    p.drawImage(frame, poster_engraving(max(p.deviceTransform().m11(), 1) * 1.0, ink.name()))
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(ink, 1.5))
    p.drawRect(frame)
    p.setPen(QPen(ink, .5))
    p.drawRect(frame.adjusted(-2.2, -2.2, 2.2, 2.2))
    x, y = W - 25, 23                                        # a wax seal holds the other corner
    blob = poster_curve([(x + (16.5 + r.uniform(-1.6, 1.4)) * math.cos(i * math.pi / 7), y + (16 + r.uniform(-1.6, 1.2)) * math.sin(i * math.pi / 7)) for i in range(14)])
    soft(p, QRectF(x - 22, y - 20, 46, 46), 2, lambda s: s.fillPath(blob.translated(1.4, 2.6), fade("#2a0a04", .7)))
    g = QRadialGradient(QPointF(x - 6, y - 8), 30)
    for at, c in ((0, "#e8604a"), (.3, "#b3251b"), (.75, "#7a100b"), (1, "#4a0805")):
        g.setColorAt(at, QColor(c))
    p.fillPath(blob, g)
    p.setPen(QPen(blend(x - 11, y - 11, x + 11, y + 11, "#4a0805", "#8f1a14", "#f08a70"), 1.6))
    p.drawEllipse(QPointF(x, y), 11, 11)
    poster_star(p, QColor("#5f0d07"), QColor("#d9503c"), x, y, 9.5)
    p.restore()


#                      deep    hull    line    brass   sail    foam    coral   mist
THEMES = {
    "Compass": look(compass, "#0c1b22 #15303a #2c5160 #e2ac4b #f3e9d0 #6fd0b9 #ff7d5c #9db6b9", "#11262f", "#1f4350"),
    "PS2": look(ps2, "#04061a #0d1440 #2c3c86 #7fd0ff #eaf5ff #78ecc0 #ff9a94 #a9b8e6", "#080d2b", "#1d2c70", title=SANS, corner=2),
    "Terminal": look(terminal, "#03140a #0a2916 #1f5c34 #5dff8f #d2ffdd #5dff8f #ffc24d #58c47c", "#071d10", "#14482a",
                     MONO, MONO, corner=0),
    "Pocket": look(pocket, "#c8da8e #b2c774 #6f8a48 #2f5028 #10260f #2f5028 #10260f #2f5028", "#bdd082", "#9fb662",
                   MONO, MONO, True, 0),
    "Sunset Drive": look(sunset, "#150624 #260d40 #7a2f9c #ff7ccb #fff0fb #4df3ff #ffb54f #cfaeea", "#1d0a32", "#4a1a6e",
                         title=SANS, corner=0),
    "Katana": look(katana, "#f4efe2 #e7dfcb #a89c82 #2b3f6b #17130f #1d5a48 #b0201a #544b3f", "#ece5d4", "#d3c7ab",
                   BOOK, BOOK, True, 1),
    "Wanted": look(poster, "#e6cd99 #dabb80 #a17f49 #74290c #26170a #28491b #94170d #523820", "#dfc48c", "#c9a568",
                   BOOK, BOOK, True, 0),
    "Dragon": look(dragon, "#05170f #0d2c20 #256650 #ffcb4d #f8f4dd #7df2d0 #c9a2ff #abcdbb", "#0a2118", "#1d5843", title=BOOK, corner=5),
    "Portal": look(portal, "#090b24 #171a4a #343b94 #a9a4ff #f0f2ff #5fe6ff #ff8fb8 #b1b6e2", "#10133a", "#2a2f80", title=SANS, corner=9),
    "Ice": look(ice, "#c9ebfb #b4e0f6 #6fb2d8 #0a4f8c #082038 #00625c #a81840 #2b4f68", "#d2ecf6", "#a5d5ea", title=SANS, light=True, corner=0),
    "Magma": look(magma, "#120c0b #2a1d1a #59423a #ffb03b #fff1e0 #8fe08a #ff6a2b #cdb3a6", "#1d1412", "#5c2713", title=SANS, corner=1),
    "Buddha": look(buddha, "#431803 #5e2506 #8f4a12 #ffcc4d #fff4d2 #a5ecae #ffa385 #edc995", "#4f1e05", "#7d3708", title=BOOK, corner=12),
    "Creation": look(creation, "#080a12 #151a29 #333d5e #ffc94a #f4f7ff #5ff0a6 #ff8d92 #a6b1cf", "#0e111c", "#2a3358", title=SANS, corner=2),
    "Venom": look(venom, "#17051f #300c40 #6d1f8f #e78bff #fbeaff #a6f04a #ff7ab8 #cda2dc", "#22092e", "#551a70", title=SANS, corner=8),
    "Tiger": look(tiger, "#170910 #2c1019 #6b2440 #ffa63a #fff1dc #86e6a6 #ff7fa8 #d9b3a8", "#200d16", "#5e1a3c", title=SANS, corner=2),
    "Pain": look(pain, "#260a11 #3f151d #85404a #ffb5a4 #fff2ed #8cf0cc #ff8074 #e0b6b2", "#32101a", "#70283a", title=SANS, corner=10),
}


def paint(p, theme, v, locked, opacity, W):
    """Draws the whole panel. The painter is already scaled and antialiased; only the background takes the opacity."""
    p.save()
    theme.draw(p, theme, v, locked, opacity, W)
    p.restore()


STYLE = """
QWidget { background: @deep; color: @sail; font-family: @body; font-size: 13px; }
QTabWidget::pane { border: 0; border-top: 1px solid @line; }
QTabBar::tab { background: transparent; color: @mist; padding: 9px 10px; font-family: @title; font-size: 14px; }
QTabBar::tab:selected { color: @brass; border-bottom: 2px solid @brass; }
QTableWidget { background: @deep; alternate-background-color: @alt; border: 0; outline: 0; gridline-color: transparent; }
QTableWidget::item { padding: 3px 8px; }
QTableWidget::item:selected { background: @pick; color: @sail; }
QHeaderView::section { background: @deep; color: @mist; border: 0; border-bottom: 1px solid @line; padding: 5px 11px; }
QPushButton { background: @hull; border: 1px solid @line; border-radius: @corner; padding: 6px 13px; }
QPushButton:hover { border-color: @brass; }
QPushButton:focus, QLineEdit:focus, QSpinBox:focus, QComboBox:focus { border-color: @foam; }
QLineEdit, QSpinBox, QComboBox { background: @hull; border: 1px solid @line; border-radius: @corner; padding: 5px 8px; min-height: 18px; }
QLineEdit { placeholder-text-color: @mist; }
QPushButton:disabled, QSpinBox:disabled { background: @deep; color: @mist; }
QComboBox { combobox-popup: 0; }
QComboBox QAbstractItemView { background: @hull; selection-background-color: @chosen; }
QComboBox QAbstractItemView::item { padding: 4px 8px; }
QComboBox QAbstractItemView::item:selected { background: @chosen; color: @sail; }
QSlider::groove:horizontal { height: 4px; background: @line; border-radius: 2px; }
QSlider::handle:horizontal { width: 14px; margin: -6px 0; border-radius: 7px; background: @brass; }
QSpinBox::up-button, QSpinBox::down-button { width: 0; border: 0; }
QComboBox::drop-down { border: 0; width: 24px; }
QComboBox::down-arrow { image: url("ART/down.png"); width: 12px; height: 12px; }
QTableWidget::indicator { width: 14px; height: 14px; border: 1px solid @mist; border-radius: 3px; background: @deep; }
QTableWidget::indicator:checked { background: @brass; border-color: @brass; image: url("ART/tick.png"); }
QCheckBox::indicator { width: 14px; height: 14px; border: 1px solid @mist; border-radius: 3px; background: @deep; }
QCheckBox::indicator:checked { background: @brass; border-color: @brass; image: url("ART/tick.png"); }
QCheckBox:focus { color: @foam; }
QLabel#quiet { color: @mist; }
QLabel#say { font-family: @title; font-size: 15px; font-weight: bold; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 0; }
QScrollBar::handle:vertical { background: @line; border-radius: 5px; min-height: 30px; }
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page { background: transparent; height: 0; }
QToolTip { background: @hull; color: @sail; border: 1px solid @brass; }
QMenu { border: 1px solid @line; } QMenu::item { padding: 6px 20px; } QMenu::item:selected { background: @chosen; }
""".replace("ART", (core.HERE / "art").as_posix())
# the two pictures are a gold arrow and a dark tick, so on light paper they need the opposite ground
ON_PAPER = """QComboBox::drop-down { background: @sail; }
QTableWidget::indicator:checked, QCheckBox::indicator:checked { background: #ffffff; border-color: @sail; }
"""


HOLE = 24, 46, -24, -24            # what a border leaves free: left, top, right, bottom


def border(p, name, W, H, title):
    """The frame round a guide, in the look called name. Everything inside HOLE stays empty."""
    t = THEMES[name]
    p.save()
    draw = globals().get(t.draw.__name__ + "_border")
    draw(p, t, W, H, title) if draw else words(p, W / 2, 31, title, font(16, QFont.Bold), t.sail, W - 60, None, .5)
    p.restore()


def style(theme):
    css = STYLE + (ON_PAPER if theme.light else "")
    chosen = theme.pick if theme.light or theme is not THEMES["Compass"] else theme.line.name()
    for name, value in dict(chosen=chosen, corner=f"{theme.corner}px", alt=theme.alt, pick=theme.pick,
                            body=", ".join(f"'{f}'" for f in theme.body), title=", ".join(f"'{f}'" for f in theme.title),
                            **{n: getattr(theme, n).name() for n in "deep hull line brass sail foam coral mist".split()}).items():
        css = css.replace("@" + name, value)
    return css

