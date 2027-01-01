"""Reads the EXP line ("391,149/1,594,054 (2x ends in 0:01:40:20)") from a picture of the game.

It only looks at pixels that are already on the screen. It never touches Sober, Roblox, their memory or their network
traffic, and it never sends keys or clicks.
"""
import json
import re
import time
from collections import Counter, namedtuple
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
BASE = (1920, 1080)                 # the text was measured on a game window of this size
LINE = (0, 878, 400, 908)           # where the EXP line sits there: left, top, right, bottom
BAR = (8, 5, 377, 24)               # the bar inside that strip, without the scenery around it
AREAS = (BAR, (8, 4, 377, 24), (7, 6, 378, 25))     # tried in turn: big text starts above the bar, but so can bright scenery
TALL = 14                           # how tall the learned characters are
GLYPH = (18, 12)                    # every character is compared at this size
Reading = namedtuple("Reading", "level exp need boosted boost_left sure")
TEXT = re.compile(r"^(\d{1,3}(?:,\d{3})*)/(\d{1,3}(?:,\d{3})*)(.*)$")
CLOCK = re.compile(r"(\d+):(\d\d):(\d\d):(\d\d)")


def pieces(mask):
    """Connected white shapes, left to right, with dots joined to the letter they belong to (i and :)."""
    h, w = mask.shape
    todo, found = mask.copy(), []
    for x in range(w):
        for y in np.flatnonzero(todo[:, x]):
            if not todo[y, x]:
                continue
            todo[y, x] = False
            stack, box, n = [(y, x)], [x, y, x, y], 0
            while stack:
                a, c = stack.pop()
                n += 1
                box = [min(box[0], c), min(box[1], a), max(box[2], c), max(box[3], a)]
                for p in range(max(a - 1, 0), min(a + 2, h)):
                    for q in range(max(c - 1, 0), min(c + 2, w)):
                        if todo[p, q]:
                            todo[p, q] = False
                            stack.append((p, q))
            if n >= 3:
                found.append([box[0], box[1], box[2] + 1, box[3] + 1])
    found.sort()
    joined = []
    for b in found:
        if joined:
            a = joined[-1]
            both = min(a[2], b[2]) - max(a[0], b[0])
            if both >= 0.6 * min(a[2] - a[0], b[2] - b[0]) and min(a[2] - a[0], b[2] - b[0]) <= 5:
                joined[-1] = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]
                continue
        joined.append(b)
    return joined


def shape(gray, box, top, height):
    """One character as a small fixed-size picture, plus its width and where it sits on the line."""
    from PIL import Image
    x0, y0, x1, y1 = box
    small = Image.fromarray(gray[y0:y1, x0:x1]).resize((GLYPH[1], GLYPH[0]), Image.BILINEAR)
    v = np.asarray(small, float)
    v = (v - v.min()) / max(np.ptp(v), 1)
    extra = np.array([(x1 - x0) / height, (y1 - y0) / height, (y0 - top) / height])
    return v.ravel(), extra


def pink_end(rgb, bar=BAR):
    """The column where the pink, filled part of the bar stops."""
    x0, y0, x1, y1 = bar
    c = rgb[y0 + round((y1 - y0) * 3 / 19):y0 + round((y1 - y0) * 15 / 19)].astype(int)
    pink = ((c[:, :, 0] - c[:, :, 1] > 60) & (c[:, :, 2] - c[:, :, 1] > 90)).sum(0) >= 3
    found = np.flatnonzero(pink[x0:x1])
    return x0 + 1 + int(found[-1]) if len(found) else x0


def clean(rgb, flat, bar=BAR):
    """Only the text of the EXP bar. Everything outside the bar is blanked, so bright scenery cannot melt into the first
    digit. flat: also takes away the bar itself (pink and dark), so it looks the same behind every digit."""
    gray = rgb.min(2)
    out = np.zeros_like(gray)
    left, y0, right, y1 = bar
    out[y0:y1, left:right] = gray[y0:y1, left:right]
    if flat:
        end = pink_end(rgb, bar)
        for x0, x1 in ((left, end), (end, right)):
            if x1 - x0 >= 12:
                part = gray[y0:y1, x0:x1].astype(float)
                back = np.minimum(np.percentile(part, 4, axis=1), 200)[:, None]     # the bar's own shade in each row
                out[y0:y1, x0:x1] = np.clip((part - back) / (255 - back) * 255, 0, 255)
    return out


def lines(gray, level=170):
    """Every shape on the EXP line (and whether it can be a character), or nothing when there is no such line."""
    boxes = pieces(gray > level)
    tall = [b for b in boxes if 9 <= b[3] - b[1] <= 20]
    if len(tall) < 3:
        return [], 0, 0
    top = float(np.median([b[1] for b in tall]))
    height = float(np.median([b[3] - b[1] for b in tall]))
    return [(b, b[1] >= top - 0.35 * height and b[3] <= top + 1.45 * height and b[2] - b[0] <= 1.3 * height)
            for b in boxes], top, height


class Reader:
    def __init__(self, data, templates=HERE / "templates.json"):
        self.levels = data.levels_by_need
        self.data = data
        self.sets = []
        for flat, t in json.loads(Path(templates).read_text(encoding="utf-8")):
            self.sets.append((flat, np.array([c for c, _, _ in t]), np.array([v for _, v, _ in t]), np.array([e for _, _, e in t])))

    def text(self, rgb, level=170, which=0, bar=BAR):
        """The line as text. A shape that is not clearly one character becomes "?", so it is never silently left out."""
        flat, chars, shapes, extras = self.sets[which]
        gray = clean(rgb, flat, bar)
        boxes, top, height = lines(gray, level)
        out, worst = "", 0.0
        for b, fits in boxes:
            if not fits:
                out += "?"
                continue
            v, e = shape(gray, b, top, height)
            d = ((shapes - v) ** 2).mean(1) + 1.5 * ((extras - e) ** 2).sum(1)
            i = d.argmin()
            second = d[chars != chars[i]].min()
            clear = d[i] < 0.10 and d[i] < 0.60 * second      # close to one character and clearly not another
            out += chars[i] if clear else "?"
            if "(" not in out:
                worst = max(worst, float(d[i]))
        return out, worst

    def read(self, rgb, size=BASE):
        """rgb: the picture of the EXP line. size: width and height of the whole game window."""
        found, seen = {}, {}
        for area in AREAS:
            for picture, bar in self.fits(rgb, size, area):
                for which in range(len(self.sets)):
                    for level in (170, 200, 185 if which else 145):     # below 170 the untreated pink fills a 6 into a 0
                        text, worst = self.text(picture, level, which, bar)
                        seen.setdefault(len(text), []).append(text)
                        r = self.parse(text, worst)
                        if r:
                            twin = found.setdefault((r.exp, r.need), r)
                            if twin is not r:               # one try alone can lose or mistake a digit; two do not agree by accident
                                return r if twin.boost_left is None else twin
            # no two tries got every character: put together what they did get, as long as none of them disagree
            for texts in seen.values():
                spots = [Counter(spot) for spot in zip(*texts)]
                r = self.parse("".join(next(iter(s)) if len(s) == 1 and s.total() > 1 else "?"
                                       for s in (spot - Counter({"?": spot["?"]}) for spot in spots)))
                if r and not found.keys() - {(r.exp, r.need)}:
                    return r
        return None

    @staticmethod
    def fits(rgb, size, area=BAR):
        """The picture resized so that its text is as tall as the learned characters, and where the bar is in it.
        The bar is as wide as the window allows and as high as its height allows. The text fills the bar: the long line with
        the 2x timer is held back by the width, the short line without it by the height. So its size is measured."""
        from PIL import Image
        h, w, _ = rgb.shape

        def resized(f):
            if abs(f - 1) < 0.02:
                f, im = 1, rgb
            else:
                im = np.asarray(Image.fromarray(rgb).resize((round(w * f), round(h * f)), Image.LANCZOS))
            x, y = f * size[0] / BASE[0], f * size[1] / BASE[1]
            return im, (round(area[0] * x), round(area[1] * y), round(area[2] * x), round(area[3] * y))

        done = []
        for f in (BASE[0] / size[0], BASE[1] / size[1]):
            im, bar = resized(f)
            height = lines(clean(im, True, bar))[2]
            if not height:
                continue
            if height != TALL:
                f *= TALL / height
                im, bar = resized(f)
            if all(abs(f / g - 1) > 0.02 for g in done):
                done.append(f)
                yield im, bar

    def parse(self, text, worst=0.0):
        m = TEXT.match(text)
        if not m:
            return None
        exp, need = (int(m[i].replace(",", "")) for i in (1, 2))
        if exp > need or worst > 0.09 or m[3][:1] not in ("", "("):
            return None
        level = self.levels.get(need)     # the "needed" number belongs to exactly one level, so it checks itself
        clock = CLOCK.search(m[3])
        left = None
        if clock:
            d, h, mi, s = map(int, clock.groups())
            left = d * 86400 + h * 3600 + mi * 60 + s if h < 24 and mi < 60 and s < 60 else None
        return Reading(level, exp, need, "(2" in m[3], left, level is not None)


class Screen:
    """Finds the Sober window and copies the small strip of screen that holds the EXP line."""

    def __init__(self):
        from Xlib import X, display
        self.X = X
        self.d = display.Display()
        self.root = self.d.screen().root
        self.stack = self.d.intern_atom("_NET_CLIENT_LIST_STACKING")

    def close(self):
        try:
            self.d.close()
        except Exception:
            pass                            # the connection was already gone

    def inside(self, box):
        """Is this whole box on the desktop? Reading past its edge would fail."""
        g = self.root.get_geometry()
        return box[0] >= 0 and box[1] >= 0 and box[0] + box[2] <= g.width and box[1] + box[3] <= g.height

    def covered(self, plate, spot):
        """Is any visible window above ours, at the same place?"""
        over = False
        for w in reversed(self.root.query_tree().children):
            if w.id == plate:
                return over
            try:
                if w.get_attributes().map_state == self.X.IsViewable and overlaps(self.rect(w), spot):
                    over = True
            except Exception:
                continue
        return False

    def rect(self, w):
        g = w.get_geometry()
        t = w.translate_coords(self.root, 0, 0)
        return -t.x, -t.y, g.width, g.height

    def find(self):
        """Returns (window rectangle or None, is it on screen, rectangles of windows above it)."""
        p = self.root.get_full_property(self.stack, self.X.AnyPropertyType)
        game, above = None, []
        for i in p.value if p else ():
            w = self.d.create_resource_object("window", int(i))
            try:
                seen = w.get_attributes().map_state == self.X.IsViewable
                if any("sober" in c.lower() for c in (w.get_wm_class() or ())):
                    game, above = (self.rect(w), seen), []
                elif game and seen:
                    above.append(self.rect(w))
            except Exception:
                continue                    # the window closed while we were looking
        return (game[0], game[1], above) if game else (None, False, [])

    @staticmethod
    def strip(rect):
        """Where the EXP line is on the whole desktop, for a game window at rect."""
        x, y, w, h = rect
        f, g = w / BASE[0], h / BASE[1]
        return (x + round(LINE[0] * f), y + round(LINE[1] * g), round((LINE[2] - LINE[0]) * f),
                round((LINE[3] - LINE[1]) * g))

    def grab(self, box):
        x, y, w, h = box
        im = self.root.get_image(x, y, w, h, self.X.ZPixmap, 0xFFFFFFFF)
        return np.frombuffer(im.data, np.uint8).reshape(h, w, 4)[:, :, 2::-1]


def overlaps(a, b):
    return a[0] < b[0] + b[2] and a[0] + a[2] > b[0] and a[1] < b[1] + b[3] and a[1] + a[3] > b[1]
