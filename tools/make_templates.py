"""Builds templates.json (what each character looks like) from pictures whose text is known."""
import json, sys
from pathlib import Path
import numpy as np
from PIL import Image
P = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(P))
from reader import Reader, clean, lines, shape
labels = json.loads((P / "tests/labels.json").read_text())
sets = []
shots = []
for name in labels["learn"]:            # also a little larger and smaller: resizing changes how thick the strokes look
    im = Image.open(P / "tests/shots" / name).convert("RGB")
    for f in (1, 1.25, 0.9):
        shots.append((name, np.asarray(im.resize((round(400 * f), round(30 * f)), Image.BICUBIC)), (round(1920 * f), round(1080 * f)), labels["shots"][name]))
for name in labels["learn_windows"]:
    size = tuple(map(int, name.split("_")[1].split("x")))
    shots.append((name, np.asarray(Image.open(P / "tests/shots" / name).convert("RGB")), size, labels["windows"][name]))
for flat in (True, False):
    kept, used = {}, set()
    for name, rgb, size, text in shots:
        text = text.replace(" ", "")
        for im, bar in Reader.fits(rgb, size):
            for level in (170, 185, 200):
                gray = clean(im, flat, bar)
                boxes, top, h = lines(gray, level)
                if len(boxes) != len(text):         # two characters melted together at this size or brightness
                    continue
                used.add(name)
                for (b, _), c in zip(boxes, text):
                    v, e = shape(gray, b, top, h)
                    if all(((v - a) ** 2).mean() + 1.5 * ((e - g) ** 2).sum() > 0.008 for a, g in kept.get(c, [])):
                        kept.setdefault(c, []).append((v, e))
    if len(used) < len(labels["learn"] + labels["learn_windows"]):
        print("not usable:", sorted({s[0] for s in shots} - used))
    sets.append([flat, [[c, np.round(v, 2).tolist(), np.round(e, 3).tolist()] for c, g in sorted(kept.items()) for v, e in g]])
(P / "templates.json").write_text(json.dumps(sets))
print("learned", "".join(sorted({c for c, *_ in sets[0][1]})), [len(t) for _, t in sets])
