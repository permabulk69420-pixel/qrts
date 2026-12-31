"""Draw the apartment's paper goods, worn carpet pattern and two original framed prints."""

import math
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFont

rng = random.Random(217)
atlas = Image.new("RGB", (2048, 2048), "#bbab8a")
ink = "#33332b"
paper = "#ddd0ac"
root = "/usr/share/fonts/truetype/dejavu/DejaVu"


def letter(x, y, t, size, fill=ink, font="Serif-Bold"):
    d.text((x, y), t, font=ImageFont.truetype(root + font + ".ttf", size), fill=fill)


def rect(x, y, w, h, col):
    d.rectangle((x, y, x + w, y + h), fill=col)


def sheet(i, col):
    global d, im
    im = Image.new("RGB", (512, 512), col)
    d = ImageDraw.Draw(im)
    atlas.paste(im, ((i % 4) * 512, (i // 4) * 512))


def save(i):
    atlas.paste(im, ((i % 4) * 512, (i // 4) * 512))


# Two faded woodcuts of the same shore at different times of day.
for i, colors in enumerate(
    [
        ["#b5b5a2", "#d3bea0", "#9a9785", "#646f65", "#3f5047", "#323c33", "#9f9e8c"],
        ["#ad9883", "#e2b98b", "#a88261", "#77644e", "#615948", "#453d32", "#b7a17b"],
    ]
):
    sheet(i, colors[0])
    for j in range(24):
        rect(
            0,
            100 + j * 9,
            512,
            9,
            Image.blend(
                Image.new("RGB", (1, 1), colors[0]), Image.new("RGB", (1, 1), colors[1]), j / 24
            ).getpixel((0, 0)),
        )
    d.ellipse((344, 115, 432, 203), fill="#e8d3a5")
    for j in range(3):
        pts = [
            (
                x,
                202
                + j * 59
                + math.cos(x / 57 + j * 2.1) * 33
                + math.sin(x / 20 + j) * 8
                + rng.randrange(-4, 4),
            )
            for x in range(0, 514, 2)
        ]
        d.polygon(pts + [(512, 512), (0, 512)], fill=colors[2 + j])
    rect(0, 339, 512, 173, colors[6])
    for k in range(520):
        rect(
            rng.randrange(512),
            rng.randrange(340, 512),
            rng.randrange(5, 48),
            rng.randrange(1, 4),
            rng.choice([colors[2], colors[3], colors[1]]),
        )
    for x0, y0, w in [(0, 345, 240), (484, 393, 133), (46, 468, 156)]:
        d.ellipse((x0 - w, y0 - 10, x0 + w, y0 + 7), fill=colors[5])
        for _ in range(65):
            x = x0 + rng.randint(-w, w)
            h = int(rng.randrange(36, 250) * (1 - abs(x - x0) / w))
            for j in range(8):
                spread = h * 0.019 * (j + 1)
                y = y0 - h + j * h * 0.11
                d.polygon(
                    [(x - spread, y + h * 0.23), (x, y), (x + spread, y + h * 0.23)], fill=colors[5]
                )
    for k in range(9):
        x, y = rng.randrange(165, 330), rng.randrange(53, 150)
        d.line([(x - 8, y - 4), (x, y), (x + 8, y - 3)], fill=colors[4], width=2)
    save(i)

sheet(2, paper)
letter(14, 8, "Evening Post", 60)
rect(16, 89, 480, 4, ink)
letter(16, 96, "WATER CUTS RETURN", 36)
letter(15, 147, "Residents left waiting", 28)
for i in range(3):
    for j in range(52):
        rect(16 + i * 162, 202 + j * 5, rng.randrange(108, 152), 2, "#675a49")
d.rectangle((15, 198, 329, 384), fill=ink)
im.paste(atlas.crop((0, 0, 512, 512)).resize((303, 173)), (21, 204))
save(2)
sheet(3, "#7a3b31")
rect(9, 10, 494, 492, paper)
letter(30, 19, "OCTOBER", 46)
letter(374, 24, "1993", 38)
rect(19, 96, 473, 43, ink)
for i, day in enumerate("SMTWTFS"):
    letter(42 + i * 67, 100, day, 21, paper)
for n in range(31):
    x = 38 + (n + 5) % 7 * 67
    y = 160 + (n + 5) // 7 * 53
    letter(x, y, str(n + 1), 24, "#8a3d33" if (n + 5) % 7 == 0 else ink)
    if n < 16:
        d.line((x - 5, y + 27, x + 33, y - 2), fill="#8a3d33", width=4)
    if n == 16:
        d.ellipse((x - 7, y - 9, x + 42, y + 41), outline="#873027", width=6)
save(3)

for i, title, base in [
    (4, "WESTERN", "#4c5e56"),
    (5, "SEA SALT", "#3e4e5a"),
    (6, "COFFEE", "#723931"),
    (7, "SOAP", "#847353"),
    (8, "CASSETTE", "#34302b"),
    (9, "TENANCY", "#807b62"),
    (10, "TUNER", "#252321"),
    (11, "WEEKEND", "#663f38"),
]:
    sheet(i, base)
    d.rectangle((22, 21, 490, 491), outline=paper, width=4)
    letter(52, 65, title, 62 if len(title) < 7 else 56, paper)
    rect(52, 148, 408, 6, paper)
    if i in (4, 11):
        im.paste(atlas.crop((512, 0, 1024, 512)).resize((415, 255)), (50, 182))
    elif i in (5, 6, 7):
        d.ellipse((145, 180, 367, 402), fill=paper)
        letter(192, 199, title[0], 132, base)
        letter(145, 425, "NET WT.  350 g", 24, paper)
    else:
        for j in range(13):
            rect(55, 202 + j * 18, rng.randrange(210, 407), 7, paper)
    save(i)
# Coordinate-woven medallions. The long edge aligns with the seating.
rug = Image.new("RGB", (2048, 512), "#6e3931")
d = ImageDraw.Draw(rug)
for inset, col, w in [
    (1, "#382e26", 15),
    (15, "#caac7e", 3),
    (24, "#283734", 30),
    (55, "#ceac79", 4),
    (68, "#312f28", 6),
    (85, "#bb8050", 2),
]:
    d.rectangle((inset * 3, inset, 2047 - inset * 3, 511 - inset), outline=col, width=w)


def flower(x, y, r, pal):
    for n in range(7):
        a = r * (1 - 0.14 * n)
        pts = []
        for i in range(32):
            t = i * math.pi / 16
            k = a * (0.76, 0.93, 0.82, 1)[i % 4]
            pts.append((x + 3 * k * math.cos(t), y + k * math.sin(t)))
        d.polygon(pts, fill=pal[n % len(pal)])


pal = ["#9d603c", "#bca371", "#343532", "#9c5c48", "#382e2a"]
for i in range(1, 18):
    for j in (39, 473):
        flower(i * 113, j, 17, pal)
for j in range(2, 10):
    for i in (85, 1963):
        flower(i, j * 43 + 16, 16, pal)
for i in range(9):
    for j in range(5):
        flower(325 + 175 * i, 123 + 66 * j, 24 if (i + j) % 2 else 33, pal)
flower(1024, 256, 164, pal)
flower(1024, 256, 62, list(reversed(pal)))
atlas.paste(rug, (0, 1536))
# Fine paper grain, faded ink.
data = np.array(atlas, dtype=np.float32)
noise = np.random.default_rng(345).normal(0, 8.0, data.shape[:2])
data += noise[:, :, None]
Image.fromarray(data.clip(0, 255).astype("uint8")).save("art/prints.jpg", quality=94)
