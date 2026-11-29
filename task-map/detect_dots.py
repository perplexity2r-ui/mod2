"""Detect city-point markers (filled discs) on the contour map.

The map is line art with 1-2 px coast lines plus filled black discs marking
cities. A 3x3 erosion removes everything that is thinner than 3 px, so only
disc centres (and a few thick line crossings) survive. Discs leave a compact
core of 4+ pixels; crossings leave isolated 1-3 pixel specks.
"""

import json
from collections import deque

import numpy as np
from PIL import Image

SRC = "assets/contour-map.png"
OUT = "assets/dots.json"
THRESH = 120
MIN_CORE = 4


def erode3(m):
    return (m[1:-1, 1:-1] & m[:-2, 1:-1] & m[2:, 1:-1] & m[1:-1, :-2] & m[1:-1, 2:]
            & m[:-2, :-2] & m[:-2, 2:] & m[2:, :-2] & m[2:, 2:])


img = Image.open(SRC).convert("L")
w, h = img.size
dark = np.array(img) < THRESH

mask = np.zeros_like(dark)
mask[1:-1, 1:-1] = erode3(dark)

seen = np.zeros_like(mask)
comps = []
for y0, x0 in zip(*np.nonzero(mask)):
    if seen[y0, x0]:
        continue
    q = deque([(y0, x0)])
    seen[y0, x0] = True
    pts = []
    while q:
        y, x = q.popleft()
        pts.append((x, y))
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                ny, nx = y + dy, x + dx
                if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    q.append((ny, nx))
    if len(pts) >= MIN_CORE:
        comps.append(pts)

dots = []
for pts in comps:
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    n = len(pts)
    dots.append({"x": round(float(sum(xs) / n), 1), "y": round(float(sum(ys) / n), 1),
                 "n": int(n), "w": int(max(xs) - min(xs) + 1), "h": int(max(ys) - min(ys) + 1)})

dots.sort(key=lambda d: (round(d["y"] / 40), d["x"]))
for i, d in enumerate(dots):
    d["id"] = i

print(f"image {w}x{h}, markers: {len(dots)}")
with open(OUT, "w") as f:
    json.dump({"width": w, "height": h, "dots": dots}, f, indent=1)
for d in dots:
    print(f"  id={d['id']:2d} x={d['x']:7.1f} y={d['y']:6.1f} n={d['n']:2d} box={d['w']}x{d['h']}")
