"""Refine the lon/lat <-> pixel fit with a smooth 2nd-degree polynomial warp.

The hand-drawn map distorts regions differently, so a plain affine fit is off
by up to 60 px in places. A quadratic warp absorbs most of that curvature.
"""

import itertools
import json

import numpy as np
from scipy import optimize

DT = np.load("/tmp/dt.npy")
LAND = np.load("/tmp/land_mask.npy")
H, W = DT.shape
LAT = np.arange(-89.75, 90, 0.5)
LON = np.arange(-180, 180, 0.5)

edge = np.zeros_like(LAND)
edge[1:, :] |= LAND[1:, :] != LAND[:-1, :]
edge[:, 1:] |= LAND[:, 1:] != LAND[:, :-1]
edge[:3, :] = edge[-3:, :] = False
la, lo = np.nonzero(edge)
CLAT, CLON = LAT[la], LON[lo]

rng = np.random.default_rng(1)
idx = rng.choice(len(CLAT), size=6000, replace=False)
SLAT, SLON = CLAT[idx], CLON[idx]
u = SLON / 180.0
v = SLAT / 90.0
TERMS = [(i, j) for i in range(3) for j in range(3) if i + j <= 2]
BASIS = np.stack([u ** i * v ** j for i, j in TERMS], axis=1)


def score(px, py):
    xi = np.rint(px).astype(int)
    yi = np.rint(py).astype(int)
    ok = (xi >= 0) & (xi < W) & (yi >= 0) & (yi < H)
    if ok.mean() < 0.9:
        return 1e9
    val = np.minimum(DT[yi[ok], xi[ok]], 22.0)
    return float(np.mean(val) + (1 - ok.mean()) * 40)


a, c, d, f = 3.623712344002139, 585.9307555680296, 5.071689457283128, 510.21108102608486
px0 = a * SLON + c
py0 = f - d * SLAT
print("affine cost", score(px0, py0))

p0 = np.zeros(2 * len(TERMS))
p0[[TERMS.index((0, 0))]] = c
p0[len(TERMS) + TERMS.index((0, 0))] = f
p0[TERMS.index((1, 0))] = a * 180
p0[len(TERMS) + TERMS.index((0, 1))] = -d * 90


def unpack(p):
    px = BASIS @ p[:len(TERMS)]
    py = BASIS @ p[len(TERMS):]
    return px, py


def cost(p):
    px, py = unpack(p)
    # keep the warp gentle: penalise large off-affine components
    pen = 0.0
    return score(px, py)


res = optimize.minimize(cost, p0, method="Powell", options={"maxiter": 60000, "xtol": 1e-6, "ftol": 1e-7})
print(res.message, res.nfev, res.fun)
px, py = unpack(res.x)
print("quadratic cost", score(px, py))
json.dump({"terms": TERMS, "coef": res.x.tolist()}, open("/tmp/warp.json", "w"), indent=1)
