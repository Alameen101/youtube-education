"""Channel art for Overlooked Continent: banner, logo, watermark.

  python overlooked-continent/tools/make_channel_art.py

Everything is drawn with code (no stock images, no AI art). The drawing helpers
are shared with english-channel/tools/scenes.py.
"""
import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(os.path.dirname(ROOT), "english-channel", "tools"))

import common as C  # noqa: E402  (fonts)
from scenes import Canvas, finish, hexc, radial, vgradient  # noqa: E402

NAME = "Overlooked Continent"
TAGLINE = "True stories of real places in the U.S. and Canada"
SUBLINE = "Borders  ·  Lost towns  ·  Islands  ·  Rivers  ·  Wild places"
PINE = (20, 36, 30)
GOLD = (240, 186, 92)
FOREST = (22, 48, 40)


def peaks(seed, base, amp, n, x0=-40, x1=1960, jag=0.25):
    """Mountain ridge: random peaks and saddles joined by slightly rough lines."""
    rng = random.Random(seed)
    xs = np.linspace(x0, x1, n * 2 + 1)
    ys = []
    for i, x in enumerate(xs):
        if i % 2:   # saddle
            ys.append(base - amp * rng.uniform(0.05, 0.35))
        else:       # peak
            ys.append(base - amp * rng.uniform(0.55, 1.0))
    fx = np.linspace(x0, x1, 900)
    fy = np.interp(fx, xs, ys)
    fy += np.convolve(np.random.default_rng(seed).normal(0, amp * jag * 0.08, len(fx)), np.ones(5) / 5, "same")
    return fx, fy


def fill_ridge(cv, xs, ys, top, bottom, y_bot):
    mask = Image.new("L", (cv.w, cv.h), 0)
    pts = cv.pts(list(zip(xs, ys)) + [(xs[-1], 1100), (xs[0], 1100)])
    ImageDraw.Draw(mask).polygon(pts, fill=255)
    y0 = float(ys.min())
    grad = vgradient(cv.w, cv.h, [(0, top), (y0 / 1080, top), (min(1, y_bot / 1080), bottom), (1, bottom)])
    layer = cv.layer()
    layer.paste(grad, (0, 0), mask)
    cv.put(layer)


def snow_caps(cv, xs, ys, line, color):
    """Snow on the parts of a ridge above `line`, following the slopes down."""
    layer = cv.layer()
    d = ImageDraw.Draw(layer)
    rng = np.random.default_rng(9)
    seg = []
    for x, y in list(zip(xs, ys)) + [(xs[-1], line + 1)]:
        if y < line:
            seg.append((x, y))
        elif seg:
            if len(seg) > 2:
                bottom = [(x2, y2 + (line - y2) * rng.uniform(0.35, 0.75)) for x2, y2 in seg[::3]]
                d.polygon(cv.pts(seg + bottom[::-1]), fill=color)
            seg = []
    cv.put(layer, blur=1.2)


def pine(d, cv, x, y, h, color):
    """Pine tree silhouette standing at (x, y), height h."""
    w = h * 0.36
    tiers = 6
    for i in range(tiers):
        t0 = i / tiers
        top = y - h + h * t0 * 0.82
        bot = top + h * 0.34
        half = w * (0.25 + 0.75 * (i + 1) / tiers) / 2
        d.polygon(cv.pts([(x, top), (x - half, bot), (x + half, bot)]), fill=color)
    d.rectangle(cv.pts([(x - h * 0.02, y - h * 0.1), (x + h * 0.02, y)]), fill=color)


def dusk_lake(w=1920, h=1080, supersample=2):
    """Mountain lake at dusk, framed by pines: the channel's look."""
    cv = Canvas(w * supersample, h * supersample)
    rng = random.Random(4)
    horizon = 640
    sky = [(0, hexc("#1c2c47")), (0.25, hexc("#3b4a6b")), (0.45, hexc("#a8697a")),
           (0.55, hexc("#e8956a")), (horizon / 1080, hexc("#f7c98c"))]
    cv.img.alpha_composite(vgradient(cv.w, cv.h, sky + [(1, hexc("#f7c98c"))]))
    sx, sy = 1180, 600
    cv.put(radial(cv.w, cv.h, cv.p(sx), cv.p(sy), cv.p(700), (255, 210, 150), 0.75, 1.5))
    cv.put(radial(cv.w, cv.h, cv.p(sx), cv.p(sy), cv.p(110), (255, 240, 205), 0.95, 1.2))
    # thin evening clouds
    layer = cv.layer()
    d = ImageDraw.Draw(layer)
    for cy, col in [(250, (255, 190, 170, 90)), (330, (255, 205, 160, 110)), (410, (255, 214, 170, 90))]:
        for _ in range(9):
            x = rng.uniform(-100, 2000)
            L = rng.uniform(180, 420)
            y = cy + rng.uniform(-30, 30)
            d.ellipse(cv.pts([(x - L, y - 9), (x + L, y + 9)]), fill=col)
    cv.put(layer, blur=10)

    # mountains: far to near
    xs, ys = peaks(1, 560, 260, 6)
    fill_ridge(cv, xs, ys, hexc("#8a7390"), hexc("#b78a8a"), horizon)
    snow_caps(cv, xs, ys, 390, (238, 214, 220, 200))
    xs2, ys2 = peaks(2, 600, 190, 9)
    fill_ridge(cv, xs2, ys2, hexc("#5d5677"), hexc("#7e6a7e"), horizon)
    xs3, ys3 = peaks(3, 640, 120, 14, jag=0.6)
    fill_ridge(cv, xs3, ys3, hexc("#3a3f56"), hexc("#4a4a5e"), horizon)

    # lake: reflected sky with shimmer
    lake = cv.layer()
    water = vgradient(cv.w, int(cv.p(1080 - horizon)), [(0, hexc("#e6a57c")), (0.18, hexc("#9b6f7f")),
                                                        (0.6, hexc("#3a4766")), (1, hexc("#1a2638"))])
    lake.paste(water, (0, int(cv.p(horizon))))
    cv.put(lake)
    # mirrored mountains, faint
    refl = cv.img.crop((0, int(cv.p(horizon - 300)), cv.w, int(cv.p(horizon)))).transpose(Image.FLIP_TOP_BOTTOM)
    refl = refl.filter(ImageFilter.GaussianBlur(cv.p(3)))
    mask = Image.linear_gradient("L").resize(refl.size).point(lambda v: int((255 - v) * 0.45))
    tmp = cv.layer()
    tmp.paste(refl, (0, int(cv.p(horizon))), mask)
    cv.put(tmp)
    sh = cv.layer()
    d = ImageDraw.Draw(sh)
    for _ in range(260):
        y = horizon + rng.random() ** 1.6 * 300
        x = sx + rng.gauss(0, 60 + (y - horizon) * 0.9)
        L = rng.uniform(8, 40) * (1 + (y - horizon) / 150)
        d.line(cv.pts([(x - L, y), (x + L, y)]), fill=(255, 226, 180, int(rng.uniform(60, 170))),
               width=max(1, int(cv.p(1.5))))
    cv.put(sh, blur=0.8)

    # far shore with a line of small pines
    layer = cv.layer()
    d = ImageDraw.Draw(layer)
    d.rectangle(cv.pts([(-20, horizon - 4), (1940, horizon + 6)]), fill=(44, 50, 62, 255))
    x = -20
    while x < 1940:
        pine(d, cv, x, horizon + 4, rng.uniform(18, 40), (40, 48, 58, 255))
        x += rng.uniform(6, 16)
    cv.put(layer)

    # near shores: dark pine forests framing left and right
    layer = cv.layer()
    d = ImageDraw.Draw(layer)
    left = [(-40, 760), (300, 800), (520, 880), (700, 1000), (760, 1100), (-40, 1100)]
    right = [(1980, 720), (1600, 770), (1420, 860), (1330, 980), (1300, 1100), (1980, 1100)]
    d.polygon(cv.pts(left), fill=PINE + (255,))
    d.polygon(cv.pts(right), fill=PINE + (255,))
    for side, (xa, xb), base_y in [(-1, (-40, 520), 800), (1, (1420, 1980), 780)]:
        x = xa
        while x < xb:
            edge = (x - xa) / (xb - xa)
            hgt = rng.uniform(220, 520) * (1.15 - 0.75 * (edge if side < 0 else 1 - edge))
            yy = base_y + (60 * edge if side < 0 else 60 * (1 - edge)) + rng.uniform(0, 40)
            pine(d, cv, x, yy, hgt, PINE + (255,))
            x += rng.uniform(22, 48)
    cv.put(layer)
    out = finish(cv, grain=4.0, vignette=0.38)
    return out.resize((w, h), Image.LANCZOS) if supersample != 1 else out


def banner(scene):
    W, H = 2560, 1440
    im = scene.convert("RGBA").resize((W, H), Image.LANCZOS)
    sx0, sy0, sx1, sy1 = (W - 1546) // 2, (H - 423) // 2, (W + 1546) // 2, (H + 423) // 2
    box = (sx0 - 20, sy0 + 10, sx1 + 20, sy1 - 10)
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle(box, 40, fill=255)
    im.paste(im.filter(ImageFilter.GaussianBlur(26)), (0, 0), mask)
    tint = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(tint).rounded_rectangle(box, 40, fill=(14, 22, 30, 150))
    im.alpha_composite(tint)
    d = ImageDraw.Draw(im)
    cx = W / 2
    d.text((cx, sy0 + 135), NAME, font=C.font("black", 124), fill=(255, 255, 255), anchor="mm")
    d.text((cx, sy0 + 248), TAGLINE, font=C.font("medium", 52), fill=(236, 238, 242), anchor="mm")
    d.text((cx, sy0 + 330), SUBLINE, font=C.font("bold", 40), fill=GOLD, anchor="mm")
    return im.convert("RGB")


def logo(size=800):
    """Compass needle over a mountain: real places, found and explained."""
    S = size * 2
    u = S / 800
    im = Image.new("RGBA", (S, S), FOREST + (255,))
    d = ImageDraw.Draw(im)
    cx, cy = S / 2, 400 * u
    # ring with tick marks
    R = 290 * u
    d.ellipse((cx - R, cy - R, cx + R, cy + R), outline=GOLD, width=int(18 * u))
    for k in range(16):
        a = k * math.pi / 8
        r0 = R - (46 if k % 4 == 0 else 28) * u
        d.line([(cx + r0 * math.sin(a), cy - r0 * math.cos(a)), (cx + (R - 12 * u) * math.sin(a),
                cy - (R - 12 * u) * math.cos(a))], fill=GOLD, width=int((12 if k % 4 == 0 else 6) * u))
    # mountains in the lower part of the ring
    clip = Image.new("L", (S, S), 0)
    ImageDraw.Draw(clip).ellipse((cx - R + 20 * u, cy - R + 20 * u, cx + R - 20 * u, cy + R - 20 * u), fill=255)
    m = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    md = ImageDraw.Draw(m)
    md.polygon([(cx - 320 * u, 660 * u), (cx - 170 * u, 500 * u), (cx - 80 * u, 570 * u), (cx + 60 * u, 455 * u),
                (cx + 320 * u, 660 * u)], fill=(232, 226, 210))
    md.polygon([(cx - 320 * u, 660 * u), (cx - 120 * u, 590 * u), (cx + 60 * u, 640 * u), (cx + 320 * u, 590 * u),
                (cx + 320 * u, 760 * u), (cx - 320 * u, 760 * u)], fill=(58, 96, 78))
    im.paste(m, (0, 0), Image.composite(m.getchannel("A"), Image.new("L", (S, S), 0), clip))
    # compass needle above the mountains, outlined so it reads on any colour
    ny = 330 * u
    north = [(cx, ny - 190 * u), (cx - 36 * u, ny), (cx + 36 * u, ny)]
    south = [(cx, ny + 110 * u), (cx - 36 * u, ny), (cx + 36 * u, ny)]
    d.polygon(north, fill=(204, 72, 52), outline=FOREST, width=int(8 * u))
    d.polygon(south, fill=(246, 240, 228), outline=FOREST, width=int(8 * u))
    d.ellipse((cx - 16 * u, ny - 16 * u, cx + 16 * u, ny + 16 * u), fill=GOLD)
    return im.resize((size, size), Image.LANCZOS).convert("RGB")


if __name__ == "__main__":
    out = os.path.join(ROOT, "channel")
    os.makedirs(out, exist_ok=True)
    banner(dusk_lake(2560, 1440, supersample=1)).save(os.path.join(out, "banner.jpg"), quality=92)
    lg = logo()
    lg.save(os.path.join(out, "logo.png"))
    lg.resize((150, 150), Image.LANCZOS).save(os.path.join(out, "watermark.png"))
    print("Saved banner.jpg, logo.png, watermark.png in", out)
