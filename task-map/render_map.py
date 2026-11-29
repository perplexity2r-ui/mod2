"""Render the completed contour map: continents, oceans and city labels.

Dot positions come from detect_dots.py; each dot was identified by comparing
the drawn coastline with a locally fitted lon/lat transform (georef.py) plus
visual checks of bays, peninsulas and islands.  City labels are placed
automatically: every label tries a ring of candidate offsets and takes the
first one that overlaps neither another label nor a drawn coastline.
"""

import json
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SRC = "assets/contour-map.png"
OUT_DIR = "result"
SCALE = 1.6

FONT_DIR = "/usr/share/fonts/truetype/dejavu"
F_BOLD = os.path.join(FONT_DIR, "DejaVuSans-Bold.ttf")
F_REG = os.path.join(FONT_DIR, "DejaVuSans.ttf")

# id -> (label, weight); "main" = the 8 cities the exercise names explicitly
CITIES = {
    9:  ("Лондон", "main"),
    18: ("Париж", "main"),
    12: ("Москва", "main"),
    34: ("Пекин", "main"),
    36: ("Эдо (Токио)", "main"),
    40: ("Дели", "main"),
    38: ("Каир", "main"),
    71: ("Рио-де-Жанейро", "main"),
    27: ("Нью-Йорк", "extra"),
    24: ("Сан-Франциско", "extra"),
    60: ("Кито", "extra"),
    67: ("Лима", "extra"),
    84: ("Кейптаун", "extra"),
    30: ("Стамбул", "extra"),
    44: ("Мумбаи", "extra"),
    46: ("Гонконг", "extra"),
    69: ("Джакарта", "extra"),
    85: ("Сидней", "extra"),
    47: ("Гонолулу", "extra"),
}

CONTINENTS = [
    ("СЕВЕРНАЯ АМЕРИКА", 240, 214, 18),
    ("ЮЖНАЯ АМЕРИКА", 316, 552, 17),
    ("ЕВРОПА", 757, 258, 12),
    ("АЗИЯ", 930, 287, 24),
    ("АФРИКА", 646, 474, 21),
    ("АВСТРАЛИЯ", 1042, 690, 15),
    ("АНТАРКТИДА", 620, 902, 20),
]

OCEANS = [
    ("ТИХИЙ ОКЕАН", 128, 566, 21),
    ("ТИХИЙ ОКЕАН", 1262, 238, 19),
    ("АТЛАНТИЧЕСКИЙ ОКЕАН", 447, 352, 16),
    ("ИНДИЙСКИЙ\nОКЕАН", 812, 502, 18),
    ("СЕВЕРНЫЙ ЛЕДОВИТЫЙ\nОКЕАН", 556, 96, 14),
]

CONT_COLOR = (150, 30, 30)
OCEAN_COLOR = (25, 70, 150)
CITY_COLOR = (170, 20, 20)
CITY_EXTRA = (55, 55, 55)

INK = None  # ink bitmap at render scale, filled in main()


def fit_font(path, text, size, max_width):
    while size > 6:
        f = ImageFont.truetype(path, size)
        if f.getbbox(text)[2] <= max_width:
            return f
        size -= 1
    return ImageFont.truetype(path, size)


def draw_block_label(base, xy, text, font, color):
    """Centered multi-line label with a soft white plate behind it."""
    lines = text.split("\n")
    tmp = ImageDraw.Draw(base)
    widths = [tmp.textbbox((0, 0), ln, font=font)[2] for ln in lines]
    lh = int(font.size * 1.18)
    total_h = lh * len(lines)
    total_w = max(widths)
    cx, cy = xy
    x0 = cx - total_w / 2 - 8
    y0 = cy - total_h / 2 - 5
    halo = Image.new("RGBA", base.size, (0, 0, 0, 0))
    ImageDraw.Draw(halo).rounded_rectangle(
        [x0, y0, x0 + total_w + 16, y0 + total_h + 10], radius=7,
        fill=(255, 255, 255, 235))
    base.alpha_composite(halo.filter(ImageFilter.GaussianBlur(1.2)))
    d = ImageDraw.Draw(base)
    for i, ln in enumerate(lines):
        d.text((cx - widths[i] / 2, y0 + 5 + i * lh), ln, font=font, fill=color + (255,))
    return (x0, y0, x0 + total_w + 16, y0 + total_h + 10)


def boxes_overlap(a, b, pad=2):
    return not (a[2] + pad < b[0] or b[2] + pad < a[0]
                or a[3] + pad < b[1] or b[3] + pad < a[1])


def ink_in(box):
    x0, y0, x1, y1 = [int(max(0, v)) for v in box]
    x1 = min(x1, INK.shape[1] - 1)
    y1 = min(y1, INK.shape[0] - 1)
    if x1 <= x0 or y1 <= y0:
        return 10 ** 6
    return int(INK[y0:y1, x0:x1].sum())


def place_label(d, text, font, px, py, color, boxes, ring):
    """Pick the first candidate offset whose plate is clear; return its box."""
    b = d.textbbox((0, 0), text, font=font)
    tw, th = b[2] - b[0], b[3] - b[1]
    best = None
    for dist in ring:
        for ang in range(-90, 271, 30):
            rad = np.deg2rad(ang)
            gx = px + dist * np.cos(rad) + (0 if abs(np.cos(rad)) < .3 else
                                            (tw / 2 + 8) * np.sign(np.cos(rad)))
            gy = py + dist * np.sin(rad) + (0 if abs(np.sin(rad)) < .3 else
                                            (th / 2 + 6) * np.sign(np.sin(rad)))
            box = (gx - tw / 2 - 5, gy - th / 2 - 5,
                   gx + tw / 2 + 5, gy + th / 2 + 5)
            if any(boxes_overlap(box, ob) for ob in boxes):
                continue
            coll = ink_in(box)
            score = coll
            if best is None or score < best[0]:
                best = (score, box, gx, gy)
            if coll == 0:
                break
        if best and best[0] == 0:
            break
    score, box, gx, gy = best
    # plate + text
    halo = Image.new("RGBA", (d._image.size[0], d._image.size[1]), (0, 0, 0, 0))
    ImageDraw.Draw(halo).rounded_rectangle(list(box), radius=4, fill=(255, 255, 255, 228))
    d._image.alpha_composite(halo.filter(ImageFilter.GaussianBlur(1.0)))
    d2 = ImageDraw.Draw(d._image)
    d2.text((gx - tw / 2, gy - th / 2 - b[1]), text, font=font, fill=color + (255,))
    return box


def main():
    global INK
    os.makedirs(OUT_DIR, exist_ok=True)
    src = Image.open(SRC).convert("RGBA")
    W, H = src.size
    sw, sh = int(W * SCALE), int(H * SCALE)
    img = src.resize((sw, sh), Image.LANCZOS)

    # ink bitmap for collision tests
    gray = np.array(src.convert("L").resize((sw, sh), Image.LANCZOS))
    INK = (gray < 150).astype(np.uint8)
    # keep only line art: erase the dots themselves so labels may touch them
    dots = {d["id"]: d for d in json.load(open("assets/dots.json"))["dots"]}
    for p in dots.values():
        x, y = int(p["x"] * SCALE), int(p["y"] * SCALE)
        INK[max(0, y - 9):y + 10, max(0, x - 9):x + 10] = 0

    d = ImageDraw.Draw(img)
    boxes = []

    # ---------------- continents / oceans first (big plates, fixed spots)
    for text, x, y, size in OCEANS:
        font = fit_font(F_BOLD, max(text.split("\n"), key=len), size * SCALE, 250 * SCALE)
        boxes.append(draw_block_label(img, (x * SCALE, y * SCALE), text, font, OCEAN_COLOR))
    for text, x, y, size in CONTINENTS:
        font = fit_font(F_BOLD, max(text.split("\n"), key=len), size * SCALE, 215 * SCALE)
        boxes.append(draw_block_label(img, (x * SCALE, y * SCALE), text, font, CONT_COLOR))

    # ---------------- cities: main ones first so they win the good spots
    order = sorted(CITIES.items(), key=lambda kv: 0 if kv[1][1] == "main" else 1)
    for cid, (label, weight) in order:
        p = dots[cid]
        x, y = p["x"] * SCALE, p["y"] * SCALE
        is_main = weight == "main"
        r = 4.0 if is_main else 3.0
        d = ImageDraw.Draw(img)
        d.ellipse([x - r, y - r, x + r, y + r],
                  fill=(CITY_COLOR if is_main else CITY_EXTRA) + (255,))
        font = ImageFont.truetype(F_BOLD if is_main else F_REG,
                                  20 if is_main else 15)
        box = place_label(d, label, font, x, y,
                          CITY_COLOR if is_main else CITY_EXTRA, boxes,
                          ring=(14, 22, 32, 44, 58, 74, 92))
        boxes.append(box)

    # ---------------- legend
    lg = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(lg)
    lf = ImageFont.truetype(F_REG, 15)
    lb = ImageFont.truetype(F_BOLD, 16)
    x0, y0 = 30 * SCALE, 762 * SCALE
    ld.rounded_rectangle([x0, y0, x0 + 300 * SCALE, y0 + 74 * SCALE],
                         radius=8, fill=(255, 255, 255, 238), outline=(120, 120, 120, 200))
    ld.ellipse([x0 + 14, y0 + 15, x0 + 24, y0 + 25], fill=CITY_COLOR + (255,))
    ld.text((x0 + 32, y0 + 10), "— 8 городов из задания", font=lb, fill=(30, 30, 30, 255))
    ld.ellipse([x0 + 17, y0 + 45, x0 + 23, y0 + 51], fill=CITY_EXTRA + (255,))
    ld.text((x0 + 32, y0 + 40), "— другие города-точки", font=lf, fill=(60, 60, 60, 255))
    img.alpha_composite(lg)

    # ---------------- title plate
    pad = 26
    sheet = Image.new("RGBA", (img.width + 2 * pad, img.height + 2 * pad + 54),
                      (255, 255, 255, 255))
    sheet.alpha_composite(img, (pad, pad))
    sd = ImageDraw.Draw(sheet)
    sd.rectangle([pad - 1, pad - 1, pad + img.width, pad + img.height],
                 outline=(60, 60, 60, 255), width=2)
    cap_font = ImageFont.truetype(F_BOLD, 24)
    title = "Контурная карта: «Вокруг света во времена капитана Кука»"
    b = sd.textbbox((0, 0), title, font=cap_font)
    sd.text(((sheet.width - (b[2] - b[0])) / 2, img.height + pad + 8), title,
            font=cap_font, fill=(30, 30, 30, 255))

    out = os.path.join(OUT_DIR, "karta-kuka-zapolnennaya.png")
    sheet.convert("RGB").save(out, quality=95)
    print("saved", out, sheet.size)
    prev = sheet.convert("RGB")
    prev.thumbnail((1500, 1500), Image.LANCZOS)
    prev.save(os.path.join(OUT_DIR, "preview.png"))
    print("saved preview", prev.size)


if __name__ == "__main__":
    main()
