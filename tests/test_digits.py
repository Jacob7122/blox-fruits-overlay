"""Builds new EXP lines out of characters cut from real pictures (ones not used for learning) and reads them back.
Run: python3 tests/test_digits.py [how many] [seed]"""
import collections, json, sys
from pathlib import Path
import numpy as np
from PIL import Image
P = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(P))
from core import GameData
from reader import Reader, clean, lines
L = json.loads((P / "tests/labels.json").read_text()); D = GameData(); R = Reader(D)
glyphs, gaps = collections.defaultdict(list), collections.defaultdict(list)
for n, t in L["shots"].items():
    if n in L["learn"] or n == "play_14126.png": continue      # that one is washed out by an effect
    ink = clean(np.asarray(Image.open(P / "tests/shots" / n).convert("RGB")), True); boxes = [b for b, _ in lines(ink)[0]]; t = t.replace(" ", "")
    if len(boxes) != len(t): continue
    for i, (b, c) in enumerate(zip(boxes, t)):
        l = max(b[0] - 1, boxes[i - 1][2] if i else 0); r = min(b[2] + 1, boxes[i + 1][0] if i + 1 < len(boxes) else 400)
        glyphs[c].append((b[0] - l, ink[:, l:r])); 
        if i: gaps[t[i - 1], c].append(b[0] - boxes[i - 1][2])
usual = {k: round(np.mean(v)) for k, v in gaps.items()}; PINK, DARK = np.array([(228, 125, 255), (211, 34, 255)]), 47
def draw(text, part, rng):
    bar = np.zeros((30, 400, 3)); bar[9:22, 7:374] = DARK; x = 7 + int(367 * part); bar[9:15, 7:x] = PINK[0]; bar[15:22, 7:x] = PINK[1]
    ink, pen, last = np.zeros((30, 400)), 7, None
    for c in text:
        if c == " ": pen += 4; last = None; continue
        if last: pen += max(usual.get((last, c), 1), 1)
        off, g = glyphs[c][rng.integers(len(glyphs[c]))]; w = g.shape[1]
        if pen - off + w > 400: break
        ink[:, pen - off:pen - off + w] = np.maximum(ink[:, pen - off:pen - off + w], g); pen += w - off - (1 if w > off + 1 else 0); last = c
    a = (ink / 255)[:, :, None]; out = a * 255 + (1 - a) * bar; back = rng.integers(0, 256, 3)
    mask = np.ones((30, 400), bool); mask[6:25, 7:378] = False; out[mask] = back; return out.round().astype(np.uint8)
def main(count, seed):
    rng = np.random.default_rng(seed); score, wrong = collections.Counter(), []; seen = collections.Counter()
    for i in range(count):
        need = D.need(int(rng.integers(3, 2800))); exp = int(need * rng.random()) if i % 5 else int(rng.integers(0, min(need, 2000)))
        h, m, s = rng.integers(0, 3), *rng.integers(0, 60, 2); text = f"{exp:,}/{need:,}" + ("" if i % 3 == 0 else f" (2x ends in 0:{h:02d}:{m:02d}:{s:02d})")
        got = R.read(draw(text, exp / need, rng)); k = "skipped" if not got else "right" if (got.exp, got.need) == (exp, need) else "wrong" if got.sure else "unsure"
        score[k] += 1; seen.update(str(exp))
        if k == "wrong": wrong.append((text, got))
    print(f"seed {seed}: {count} new numbers {dict(score)}; each digit used at least {min(seen.values())} times"); [print("  WRONG", *w) for w in wrong[:5]]
    if seed == 1: Image.fromarray(np.vstack([draw(t, p, rng) for t, p in (("1,086,275/2,263,908 (2x ends in 0:00:58:36)", .48), ("7/8,745", 0), ("61,597,283/72,079,591 (2x ends in 0:02:06:49)", .85))])).resize((1200, 270)).save(P / "tests/made_up_sample.png")
    return bool(wrong) or score["right"] < .9 * count
if __name__ == "__main__": sys.exit(main(int(sys.argv[1]) if len(sys.argv) > 1 else 800, int(sys.argv[2]) if len(sys.argv) > 2 else 1))
