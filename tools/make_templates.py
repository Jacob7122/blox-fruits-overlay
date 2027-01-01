"""Builds templates.json (what each character looks like) from pictures whose text is known."""
import json, sys
from pathlib import Path
import numpy as np
from PIL import Image
P = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(P))
from reader import clean, lines, shape
labels = json.loads((P / "tests/labels.json").read_text())
sets = []
for flat in (True, False):
    got = {}
    for name in labels["learn"]:
        gray = clean(np.asarray(Image.open(P / "tests/shots" / name).convert("RGB")), flat)
        text = labels["shots"][name].replace(" ", "")
        boxes, top, h = lines(gray)
        if len(boxes) != len(text):
            sys.exit(f"{name}: found {len(boxes)} characters, expected {len(text)}")
        for (b, _), c in zip(boxes, text):
            got.setdefault(c, []).append(shape(gray, b, top, h))
    sets.append([flat, [[c, np.round(np.mean([v for v, _ in g], 0), 3).tolist(),
                         np.round(np.mean([e for _, e in g], 0), 3).tolist()] for c, g in sorted(got.items())]])
(P / "templates.json").write_text(json.dumps(sets))
print("learned", "".join(c for c, *_ in sets[0][1]))
