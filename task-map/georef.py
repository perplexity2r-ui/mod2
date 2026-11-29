"""Snap real-world coastline to the drawn line art, then invert per dot.

Steps
1. real coast samples (lon/lat) -> rough pixel position (global affine)
2. ICP-ish snapping: each sample jumps to the nearest drawn ink pixel
3. local affine fit (lon,lat -> snapped pixel) using samples near each dot
4. invert that local affine to read off lat/lon of the dot
"""

import json

import numpy as np
from scipy import ndimage

DT = np.load("/tmp/dt.npy")  # distance to nearest ink
LAND = np.load("/tmp/land_mask.npy")
H, W = DT.shape
LAT = np.arange(-89.75, 90, 0.5)
LON = np.arange(-180, 180, 0.5)

# nearest ink pixel for every pixel of the canvas
_, (NY, NX) = ndimage.distance_transform_edt(DT > 0, return_indices=True)

edge = np.zeros_like(LAND)
edge[1:, :] |= LAND[1:, :] != LAND[:-1, :]
edge[:, 1:] |= LAND[:, 1:] != LAND[:, :-1]
edge[:3, :] = edge[-3:, :] = False
la, lo = np.nonzero(edge)
CLAT, CLON = LAT[la].astype(float), LON[lo].astype(float)

A = dict(a=3.623712344002139, c=585.9307555680296, d=5.071689457283128, f=510.21108102608486)
X0 = A["a"] * CLON + A["c"]
Y0 = A["f"] - A["d"] * CLAT

# iterate snapping a few times: re-fit globally, re-project, re-snap
M = np.column_stack([CLON, CLAT, np.ones_like(CLON)])
X, Y = X0.copy(), Y0.copy()
for it in range(4):
    xi = np.clip(np.rint(X).astype(int), 0, W - 1)
    yi = np.clip(np.rint(Y).astype(int), 0, H - 1)
    sx = NX[yi, xi].astype(float)
    sy = NY[yi, xi].astype(float)
    keep = np.hypot(sx - X, sy - Y) < 60  # reject wild jumps (landlocked samples)
    Wx, *_ = np.linalg.lstsq(M[keep], sx[keep], rcond=None)
    Wy, *_ = np.linalg.lstsq(M[keep], sy[keep], rcond=None)
    X = Wx[0] * CLON + Wx[1] * CLAT + Wx[2]
    Y = Wy[0] * CLON + Wy[1] * CLAT + Wy[2]
    print(f"iter {it}: rx={Wx[0]:.4f},{Wx[1]:.4f},{Wx[2]:.1f} ry={Wy[0]:.4f},{Wy[1]:.4f},{Wy[2]:.1f} keep={keep.mean():.2f}")

# final snapped positions of real coast
xi = np.clip(np.rint(X).astype(int), 0, W - 1)
yi = np.clip(np.rint(Y).astype(int), 0, H - 1)
SX = NX[yi, xi].astype(float)
SY = NY[yi, xi].astype(float)

dots = json.load(open("assets/dots.json"))["dots"]
out = []
for d in dots:
    dist = np.hypot(SX - d["x"], SY - d["y"])
    radius = 150
    sel = dist < radius
    while sel.sum() < 60 and radius < 700:
        radius += 100
        sel = dist < radius
    # weight closer samples more
    w = 1.0 / (1.0 + (dist[sel] / 60.0) ** 2)
    Mw = M[sel] * w[:, None]
    xs, ys = SX[sel], SY[sel]
    Wx = np.linalg.lstsq(Mw, xs * w, rcond=None)[0]
    Wy = np.linalg.lstsq(Mw, ys * w, rcond=None)[0]
    Amat = np.array([[Wx[0], Wx[1]], [Wy[0], Wy[1]]])
    b = np.array([d["x"] - Wx[2], d["y"] - Wy[2]])
    try:
        ll = np.linalg.solve(Amat, b)
    except np.linalg.LinAlgError:
        ll = np.array([np.nan, np.nan])
    out.append({**d, "lon": round(float(ll[0]), 2), "lat": round(float(ll[1]), 2),
                "nsamp": int(sel.sum()), "radius": radius})

json.dump(out, open("assets/dots_geo.json", "w"), indent=1)
for o in out:
    print(f"id={o['id']:2d} px=({o['x']:6.1f},{o['y']:6.1f}) lat={o['lat']:6.1f} lon={o['lon']:8.1f} n={o['nsamp']:4d}")
