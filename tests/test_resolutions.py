"""Draws the EXP bar as the game does at many window sizes, and reads it back. The bar's width follows the window's width,
its height the window's height; the text fills the bar with the 2x timer and is bigger and centred without it.
Measured on real 1920x1200, 1728x1080 and 1920x1080 pictures, simulated elsewhere. Run: python3 tests/test_resolutions.py [how many]"""
import collections, sys
import numpy as np
from PIL import Image
from test_digits import D, DARK, PINK, R, glyphs, usual
from reader import Screen
SIZES = [(1280, 720), (1366, 768), (1600, 900), (1600, 1200), (1680, 1050), (1728, 1080), (1920, 1080), (1920, 1121), (1920, 1200),
         (2560, 1080), (2560, 1440), (2560, 1600), (3440, 1440), (3840, 2160)]
def write(text, rng):
    """The text alone at the learned size: digits 14 tall, on rows 7 to 21."""
    ink, pen, last = np.zeros((30, 600), np.uint8), 8, None
    for c in text:
        if c == " ": pen += 6; last = None; continue
        if last: pen += max(usual.get((last, c), 1), 1) + 1        # + 1: as wide as the real text
        off, g = glyphs[c][rng.integers(len(glyphs[c]))]; w = g.shape[1]
        ink[:, pen - off:pen - off + w] = np.maximum(ink[:, pen - off:pen - off + w], g); pen += w - off - (1 if w > off + 1 else 0); last = c
    return (np.clip((ink[:, 7:pen + 1] - 50.0) / 205, 0, 1) * 255).astype(np.uint8)        # without the faint rest of the old bar
def draw(text, part, size, rng):
    w, h = size; _, _, sw, sh = Screen.strip((0, 0, w, h)); k = h / 1080
    out = np.empty((sh, sw, 3)); out[:] = rng.integers(0, 256, 3)
    x0, x1, y0, y1, edge = round(7 / 1920 * w), round(378 / 1920 * w), round(.155 * sh), round(.78 * sh), max(round(2.6 * k), 1)
    out[y0:y1, x0:x1] = 0; x0 += edge; x1 -= edge; y0 += edge; y1 -= edge; out[y0:y1, x0:x1] = DARK
    end, mid = x0 + int((x1 - x0) * part), (y0 + y1) // 2; out[y0:mid, x0:end] = PINK[0]; out[mid:y1, x0:end] = PINK[1]
    ink = write(text, rng); big = 19 / 1200 * h / 14; f = min(big, 366 / 1920 * w / ink.shape[1])
    im = Image.fromarray(ink).resize((round(ink.shape[1] * f), round(30 * f)), Image.BICUBIC)
    full = Image.new("L", (sw, sh)); full.paste(im, (round(190 / 1920 * w - im.width / 2), round((y0 + y1) / 2 - 15 * f)))      # digits sit 1 row above the middle
    a = np.asarray(full)[:, :, None] / 255; return (a * 255 + (1 - a) * out).round().astype(np.uint8)
def main(count):
    rng, bad = np.random.default_rng(1), False
    for size in SIZES:
        said = []
        for timer in (True, False):
            score = collections.Counter()
            for _ in range(count):
                need = D.need(int(rng.integers(3, 2800))); exp = int(need * rng.random()); h, m, s = rng.integers(0, 3), *rng.integers(0, 60, 2)
                text = f"{exp:,}/{need:,}" + (f" (2x ends in 0:{h:02d}:{m:02d}:{s:02d})" if timer else ""); got = R.read(draw(text, exp / need, size, rng), size)
                k = "skipped" if not got else "right" if (got.exp, got.need) == (exp, need) else "wrong" if got.sure else "unsure"; score[k] += 1
                if k == "wrong": print("  WRONG", size, text, got)
            bad |= score["wrong"] > 0 or size[1] >= 900 and score["right"] < .5 * count        # these drawings are blurrier than the game
            said.append(f"{'2x timer' if timer else 'no timer'}: right {score['right']} skipped {score['skipped'] + score['unsure']} wrong {score['wrong']}")
        print(f"{size[0]}x{size[1]}".ljust(10), "   ".join(said), flush=True)
    return bad
if __name__ == "__main__": sys.exit(main(int(sys.argv[1]) if len(sys.argv) > 1 else 40))
