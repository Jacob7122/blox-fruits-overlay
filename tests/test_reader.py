"""Reads every saved picture of the real game and compares with what a person read. Run: python3 tests/test_reader.py"""
import json, sys, time
from pathlib import Path
import numpy as np
from PIL import Image
P = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(P))
from core import GameData
from reader import Reader, pink_end
L = json.loads((P / "tests/labels.json").read_text())
r, data = Reader(GameData()), GameData()
def pic(n): return np.asarray(Image.open(P / "tests/shots" / n).convert("RGB"))
def run(names, change=lambda a: (a, (1920, 1080))):
    right = skipped = 0; wrong = []; clock_wrong = 0
    for n in names:
        want = L["shots"][n]; exp, need = (int(v.replace(",", "")) for v in want.split(" ")[0].split("/"))
        got = r.read(*change(pic(n)))
        if got is None: skipped += 1; continue
        if (got.exp, got.need, got.level) == (exp, need, 368): right += 1
        else: wrong.append((n, want, got))
        h, m, s = map(int, want[:-1].split(":")[-3:])
        clock_wrong += got.boost_left not in (None, h * 3600 + m * 60 + s)
    return right, skipped, wrong, clock_wrong
def windows():          # real pictures from a Windows PC with a 16:10 screen, with and without the 2x timer
    right = skipped = 0; wrong = []; data = GameData().levels_by_need
    for n, want in L["windows"].items():
        if n in L["learn_windows"]: continue
        exp, need = (int(v.replace(",", "")) for v in want.split(" ")[0].split("/")); got = r.read(pic(n), tuple(map(int, n.split("_")[1].split("x"))))
        left = sum(int(v) * k for v, k in zip(want[:-1].split(":")[-3:], (3600, 60, 1))) if "(" in want else None
        if got is None: skipped += 1
        elif (got.exp, got.need, got.level) == (exp, need, data[need]) and got.boost_left in (None, left): right += 1
        else: wrong.append((n, want, got))
    return right, skipped, wrong
new = [n for n in L["shots"] if n not in L["learn"]]
t = time.time(); res = run(new); ms = (time.time() - t) * 1000 / len(new)
print(f"pictures not used for learning: {len(new)}  right {res[0]}  skipped {res[1]}  wrong {len(res[2])}  timer wrong {res[3]}  ({ms:.0f} ms each)")
for w in res[2]: print("  WRONG", w)
win = windows(); print(f"pictures from Windows not used for learning: right {win[0]}  skipped {win[1]}  wrong {len(win[2])}", *win[2])
def scaled(h):
    def f(a):
        im = Image.fromarray(a); k = h / 1080
        return np.asarray(im.resize((round(im.width * k), round(im.height * k)), Image.BICUBIC)), (round(1920 * k), h)
    return f
bad = len(res[2]) + len(win[2]) + (win[0] < 0.9 * sum(win[:2]))
for h in (1440, 900, 720):
    x = run(new, scaled(h)); bad += len(x[2]); print(f"same pictures resized to a {h}-tall window (simulated): right {x[0]} skipped {x[1]} wrong {len(x[2])}")
rng = np.random.default_rng(1)
def washed(a): return (a * 0.7 + np.array([90, 200, 255]) * 0.3).astype(np.uint8), (1920, 1080)
def noisy(a): return np.clip(a + rng.normal(0, 25, a.shape), 0, 255).astype(np.uint8), (1920, 1080)
for name, f in (("washed out by a bright effect", washed), ("grainy", noisy)):
    x = run(new, f); bad += len(x[2]); print(f"made worse on purpose, {name}: right {x[0]} skipped {x[1]} wrong {len(x[2])}")
def left(a): a = a.copy(); a[:, :7] = (235, 240, 245); return a, (1920, 1080)
def white(a): a = a.copy(); a[:6] = 255; a[25:] = 255; a[:, :7] = 255; a[:, 378:] = 255; return a, (1920, 1080)
def filled(part):       # the pink bar reaches further to the right, as it does when you are close to a level
    def f(a):
        a = a.astype(float); start, x = pink_end(a.astype(np.uint8)), 7 + int(367 * part)
        for y in range(9, 21):
            row = a[y, 7:start]; k = (row[:, 0] - row[:, 1] > 60) & (row[:, 2] - row[:, 1] > 90)
            if k.sum() < 3: continue
            pink = np.percentile(row[k], 10, axis=0); dark = np.percentile(a[y, start:370], 5, axis=0)
            see = np.clip((a[y, start:x] - dark) / (255 - dark), 0, 1).min(1)[:, None]
            a[y, start:x] = see * 255 + (1 - see) * pink
        return a.round().astype(np.uint8), (1920, 1080)
    return f
for name, f in [("bright scenery on the left", left), ("white all around", white)] + [(f"EXP bar {int(p * 100)}% full", filled(p)) for p in (.35, .6, .9)]:
    x = run(new, f); bad += len(x[2]); print(f"real pictures changed to show {name}: right {x[0]} skipped {x[1]} wrong {len(x[2])}")
    bad += x[0] < 0.8 * len(new)
for text in ("20/110?831,193", "20/110831,193", "5/3?"):
    bad += r.parse(text) is not None
junk = sum(r.read(rng.integers(0, 256, (30, 400, 3), np.uint8)) is not None for _ in range(20))
print("random noise read as a number:", junk, "of 20")
if "--save" in sys.argv: Image.fromarray(np.vstack([filled(p)(pic("still_02.png"))[0] for p in (.13, .35, .6, .9)])).resize((1200, 360)).save(sys.argv[-1])
sys.exit(1 if bad or junk or res[0] < 0.9 * len(new) else 0)
