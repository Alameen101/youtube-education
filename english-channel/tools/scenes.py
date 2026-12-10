"""Original scene illustrations, drawn with code (no stock images, no AI art).

Every scene is laid out in 1920x1080 "design units" and rendered at any size.
The text panel in the video covers roughly y > 700, so the important parts of
each scene (here: the train) sit above that line.
"""
import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def hexc(h, a=255):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def mix(c1, c2, t):
    return tuple(int(round(a + (b - a) * t)) for a, b in zip(c1, c2))


class Canvas:
    """RGBA image plus a scale factor from design units to pixels."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.s = h / 1080.0
        self.img = Image.new("RGBA", (w, h), (0, 0, 0, 255))

    def p(self, v):
        return v * self.s

    def pts(self, pts):
        return [(x * self.s, y * self.s) for x, y in pts]

    def layer(self):
        return Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))

    def put(self, layer, blur=0):
        if blur:
            layer = layer.filter(ImageFilter.GaussianBlur(blur * self.s))
        self.img.alpha_composite(layer)


# ------------------------------------------------------------------ helpers
def vgradient(w, h, stops):
    ys = np.linspace(0, 1, h)
    arr = np.zeros((h, 4))
    for c in range(4):
        arr[:, c] = np.interp(ys, [s[0] for s in stops], [s[1][c] for s in stops])
    return Image.fromarray(np.repeat(arr[:, None, :], w, axis=1).astype(np.uint8), "RGBA")


def radial(w, h, cx, cy, r, color, strength=1.0, power=2.0):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / r
    a = np.clip(1 - d, 0, 1) ** power * strength
    arr = np.zeros((h, w, 4), np.uint8)
    arr[..., :3] = color[:3]
    arr[..., 3] = (a * 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def ridge(seed, base, amp, x0=-20, x1=1940, n=400,
          octaves=((0.8, 1.0), (1.9, 0.55), (4.3, 0.25), (9.7, 0.1), (21.0, 0.04))):
    rng = random.Random(seed)
    xs = np.linspace(x0, x1, n)
    t = (xs - x0) / (x1 - x0)
    y = np.zeros_like(xs)
    for f, a in octaves:
        y += a * np.sin(t * f * 2 * math.pi + rng.uniform(0, 2 * math.pi))
    y /= sum(a for _, a in octaves)
    return xs, base - amp * y


def fill_gradient_poly(cv, poly, top_color, bottom_color, y_top, y_bot):
    mask = Image.new("L", (cv.w, cv.h), 0)
    ImageDraw.Draw(mask).polygon(cv.pts(poly), fill=255)
    grad = vgradient(cv.w, cv.h, [(0, top_color), (max(0.001, y_top / 1080), top_color),
                                  (min(1, y_bot / 1080), bottom_color), (1, bottom_color)])
    layer = cv.layer()
    layer.paste(grad, (0, 0), mask)
    cv.put(layer)


def hill(cv, xs, ys, top, bottom, y_bot=1080):
    poly = list(zip(xs, ys)) + [(xs[-1], 1100), (xs[0], 1100)]
    fill_gradient_poly(cv, poly, top, bottom, float(ys.min()), y_bot)


# ------------------------------------------------------------------ pieces
def clouds(cv, rng, haze):
    """Soft, layered rain clouds: a grey underside with lighter tops."""
    banks = [(120, 120, 560, 1.0), (760, 70, 700, 1.1), (1340, 150, 520, 0.8),
             (1830, 95, 480, 0.9), (430, 255, 420, 0.7), (1050, 280, 380, 0.6)]
    for shade, dy, alpha, blur, k in [("#8c99a6", 26, 120, 34, 1.0), ("#b4bec7", 8, 190, 24, 0.92),
                                       (None, 0, 170, 18, 0.78)]:
        layer = cv.layer()
        d = ImageDraw.Draw(layer)
        r2 = random.Random(5)
        col = haze[:3] if shade is None else hexc(shade)[:3]
        for cx, cy, width, size in banks:
            for _ in range(34):
                x = cx + r2.gauss(0, width / 3.2)
                y = cy + r2.gauss(0, 18) - (shade is None) * 10
                rx = r2.uniform(70, 160) * size * k
                ry = r2.uniform(40, 75) * size * k
                d.ellipse(cv.pts([(x - rx, y - ry + dy), (x + rx, y + ry + dy)]), fill=col + (alpha,))
        cv.put(layer, blur=blur)


def sun_rays(cv, sx, sy):
    layer = cv.layer()
    d = ImageDraw.Draw(layer)
    for ang in (100, 112, 121, 133, 147, 158):
        a1, a2 = math.radians(ang - 2.5), math.radians(ang + 2.5)
        L = 1400
        d.polygon(cv.pts([(sx, sy), (sx + L * math.cos(a1), sy + L * math.sin(a1)),
                          (sx + L * math.cos(a2), sy + L * math.sin(a2))]), fill=(255, 240, 200, 38))
    cv.put(layer, blur=22)


def village(cv, hx, hy, haze_t, haze):
    """Houses and a church sitting on a ridge (hx, hy = ridge lookup)."""
    layer = cv.layer()
    d = ImageDraw.Draw(layer)
    rng = random.Random(7)

    def c(h):
        return mix(hexc(h), haze, haze_t)

    def house(x, w, h, wall, roof):
        y = float(np.interp(x + w / 2, hx, hy)) + 6
        d.rectangle(cv.pts([(x, y - h), (x + w, y)]), fill=c(wall))
        d.polygon(cv.pts([(x - 3, y - h), (x + w / 2, y - h - w * 0.45), (x + w + 3, y - h)]), fill=c(roof))
        for wx in (x + w * 0.22, x + w * 0.62):
            d.rectangle(cv.pts([(wx, y - h * 0.62), (wx + w * 0.16, y - h * 0.38)]), fill=c("#f3d58c"))

    # trees behind
    for x in range(250, 640, 34):
        y = float(np.interp(x, hx, hy)) + 4
        r = rng.uniform(13, 22)
        d.ellipse(cv.pts([(x - r, y - 2.2 * r), (x + r, y)]), fill=c("#3f5e3a"))
    walls = ["#efe4cf", "#e6d3b3", "#f4ecdc", "#d9c2a0"]
    roofs = ["#8e4b3b", "#6e4a3d", "#9a5a42", "#5d4a45"]
    xs = [292, 326, 372, 452, 494, 532, 578]
    for i, x in enumerate(xs):
        house(x, rng.uniform(26, 36), rng.uniform(18, 26), walls[i % 4], roofs[(i * 3) % 4])
    # church: nave, tower, spire
    x = 405
    y = float(np.interp(x + 20, hx, hy)) + 6
    d.rectangle(cv.pts([(x, y - 30), (x + 46, y)]), fill=c("#e2d6c0"))
    d.polygon(cv.pts([(x - 2, y - 30), (x + 23, y - 46), (x + 48, y - 30)]), fill=c("#6b5b55"))
    d.rectangle(cv.pts([(x + 34, y - 62), (x + 52, y)]), fill=c("#d8cbb3"))
    d.polygon(cv.pts([(x + 32, y - 62), (x + 43, y - 112), (x + 54, y - 62)]), fill=c("#5b4d49"))
    d.rectangle(cv.pts([(x + 40, y - 52), (x + 46, y - 44)]), fill=c("#3b3430"))
    cv.put(layer)


def fields(cv, xs, ys, rng):
    """Patchwork fields with hedges on the near hill."""
    layer = cv.layer()
    d = ImageDraw.Draw(layer)
    greens = ["#7fa257", "#93b263", "#6e9a4e", "#a7b86a", "#86a85c"]
    bands = [0, 26, 58, 96, 140]
    hedge = cv.layer()
    h = ImageDraw.Draw(hedge)
    for i in range(len(bands) - 1):
        top = list(zip(xs, ys + bands[i]))
        bot = list(zip(xs, ys + bands[i + 1]))
        # split each band into fields with slanted borders
        cuts = sorted(rng.uniform(-50, 1970) for _ in range(5)) + [1980]
        prev = -60
        for j, cx in enumerate(cuts):
            col = greens[(i * 2 + j) % len(greens)]
            seg_t = [(x, y) for x, y in top if prev <= x <= cx]
            seg_b = [(x, y) for x, y in bot if prev - 18 <= x <= cx - 18]
            if len(seg_t) > 1 and len(seg_b) > 1:
                d.polygon(cv.pts(seg_t + seg_b[::-1]), fill=hexc(col))
                bx0, by0 = seg_t[-1]
                bx1, by1 = seg_b[-1]
                h.line(cv.pts([(bx0, by0), (bx1, by1)]), fill=hexc("#3c5a30"), width=max(1, int(cv.p(5))))
            prev = cx
        # hedge along the band edge: a bumpy line of small bushes
        if i > 0:
            k = 0
            while k < len(top):
                x, y = top[k]
                r = rng.uniform(4.5, 8.5) * (0.8 + 0.25 * i)
                col = rng.choice(["#3f5f33", "#476a38", "#36552d"])
                h.ellipse(cv.pts([(x - r * 1.4, y - r * 1.3), (x + r * 1.4, y + r * 0.5)]), fill=hexc(col))
                k += rng.choice((1, 1, 2))
        # a few trees on the hedge
        for _ in range(4):
            k = rng.randrange(len(top))
            x, y = top[k]
            r = rng.uniform(14, 22)
            h.ellipse(cv.pts([(x - r, y - 2 * r), (x + r, y + 2)]), fill=hexc("#355530"))
            h.ellipse(cv.pts([(x - r * 0.6, y - 2 * r), (x + r * 0.3, y - r)]), fill=hexc("#4c7040"))
    cv.put(layer)
    cv.put(hedge, blur=0.6)


def cow(d, cv, x, y, s, facing=1):
    """Black-and-white cow standing with hooves at (x, y). s = scale."""
    def P(px, py):
        return (x + px * s * facing, y + py * s)

    def box(a, b, c, e):
        (x0, y0), (x1, y1) = P(a, b), P(c, e)
        return cv.pts([(min(x0, x1), min(y0, y1)), (max(x0, x1), max(y0, y1))])

    black, white = hexc("#262626"), hexc("#f4f1ea")
    for lx in (-22, -14, 12, 20):
        d.rectangle(box(lx - 2.5, -20, lx + 2.5, 0), fill=black if lx in (-14, 20) else hexc("#3a3a3a"))
    d.rounded_rectangle(box(-28, -44, 26, -18), radius=cv.p(9 * s), fill=white)
    d.ellipse(box(-20, -42, -2, -26), fill=black)
    d.ellipse(box(6, -40, 20, -22), fill=black)
    d.line(cv.pts([P(-28, -40), P(-33, -22)]), fill=black, width=max(1, int(cv.p(1.6 * s))))
    d.rounded_rectangle(box(22, -50, 40, -30), radius=cv.p(5 * s), fill=black)
    d.rectangle(box(31, -48, 35, -32), fill=white)
    d.ellipse(box(20, -53, 26, -47), fill=black)
    d.ellipse(box(36, -53, 42, -47), fill=black)


def poles_and_wires(cv, y_base, xs):
    layer = cv.layer()
    d = ImageDraw.Draw(layer)
    col = hexc("#4a3b31")
    w = max(1, int(cv.p(5)))
    tops = []
    for x in xs:
        d.line(cv.pts([(x, y_base), (x + 2, y_base - 150)]), fill=col, width=w)
        d.line(cv.pts([(x - 16, y_base - 140), (x + 20, y_base - 140)]), fill=col, width=max(1, int(cv.p(4))))
        tops.append((x + 2, y_base - 140))
    for (x0, y0), (x1, y1) in zip(tops, tops[1:]):
        for dx in (-12, 14):
            pts = []
            for i in range(21):
                t = i / 20
                pts.append((x0 + dx + (x1 - x0) * t, y0 + (y1 - y0) * t + 16 * math.sin(math.pi * t)))
            d.line(cv.pts(pts), fill=hexc("#3b3b3b", 170), width=max(1, int(cv.p(1.6))))
    cv.put(layer)


def train(cv, x0, y_rail, cars=3):
    """Red passenger train heading left; locomotive at x0."""
    body_h, car_w, gap = 74, 236, 10
    top = y_rail - 16 - body_h
    red, red_d, red_l = hexc("#b9332a"), hexc("#8f241f"), hexc("#d4483b")

    shadow = cv.layer()
    ImageDraw.Draw(shadow).ellipse(cv.pts([(x0 - 30, y_rail - 8), (x0 + 230 + cars * (car_w + gap) + 30, y_rail + 22)]),
                                   fill=(20, 30, 20, 120))
    cv.put(shadow, blur=10)

    glow = cv.layer()
    gd = ImageDraw.Draw(glow)
    layer = cv.layer()
    d = ImageDraw.Draw(layer)

    def car_body(x, w, loco=False):
        # underframe and wheels
        d.rectangle(cv.pts([(x + 8, top + body_h - 4), (x + w - 8, y_rail - 7)]), fill=hexc("#2a2a2c"))
        for bx in (x + 36, x + w - 36):
            for wx in (bx - 14, bx + 14):
                d.ellipse(cv.pts([(wx - 10, y_rail - 20), (wx + 10, y_rail)]), fill=hexc("#1b1b1d"))
                d.ellipse(cv.pts([(wx - 4, y_rail - 14), (wx + 4, y_rail - 6)]), fill=hexc("#6b6b70"))
        # body with light top, darker skirt
        if loco:
            nose = 64
            d.polygon(cv.pts([(x + nose, top), (x + w, top), (x + w, top + body_h), (x, top + body_h),
                              (x + 4, top + body_h * 0.55)]), fill=red)
            d.polygon(cv.pts([(x + nose + 6, top + 8), (x + nose + 44, top + 8), (x + nose + 44, top + 34),
                              (x + 16, top + 34)]), fill=hexc("#2c3e50"))
            d.polygon(cv.pts([(x + nose + 10, top + 11), (x + nose + 22, top + 11), (x + 30, top + 30),
                              (x + 22, top + 30)]), fill=hexc("#7f97ad", 200))
            hx, hy = x + 12, top + body_h - 18
            d.ellipse(cv.pts([(hx - 7, hy - 7), (hx + 7, hy + 7)]), fill=hexc("#fff4c2"))
            gd.ellipse(cv.pts([(hx - 40, hy - 30), (hx + 40, hy + 30)]), fill=(255, 236, 170, 150))
        else:
            d.rounded_rectangle(cv.pts([(x, top), (x + w, top + body_h)]), radius=cv.p(10), fill=red)
        d.rectangle(cv.pts([(x + (40 if loco else 4), top + 3), (x + w - 4, top + 9)]), fill=red_l)
        d.rectangle(cv.pts([(x + 3, top + body_h - 14), (x + w - 3, top + body_h)]), fill=red_d)
        d.rectangle(cv.pts([(x + 4, top + body_h - 22), (x + w - 4, top + body_h - 18)]), fill=hexc("#f2e6c9"))
        # roof
        d.rounded_rectangle(cv.pts([(x + (58 if loco else 6), top - 9), (x + w - 6, top + 3)]),
                            radius=cv.p(6), fill=hexc("#5f6368"))

    def windows(x, w, start=18):
        wx = x + start
        while wx + 30 < x + w - 12:
            d.rounded_rectangle(cv.pts([(wx, top + 16), (wx + 28, top + 40)]), radius=cv.p(4), fill=hexc("#ffdf8e"))
            d.rectangle(cv.pts([(wx + 2, top + 18), (wx + 26, top + 23)]), fill=hexc("#fff1c4"))
            gd.rounded_rectangle(cv.pts([(wx - 10, top + 6), (wx + 38, top + 50)]), radius=cv.p(10),
                                 fill=(255, 214, 120, 110))
            wx += 38

    loco_w = 230
    car_body(x0, loco_w, loco=True)
    windows(x0, loco_w, start=120)
    d.rectangle(cv.pts([(x0 + 100, top + 14), (x0 + 112, top + body_h - 22)]), outline=red_d, width=max(1, int(cv.p(2))))
    x = x0 + loco_w + gap
    for i in range(cars):
        d.rectangle(cv.pts([(x - gap - 2, top + 14), (x + 2, top + body_h - 10)]), fill=hexc("#2a2a2c"))
        car_body(x, car_w)
        windows(x, car_w)
        for dx in (64, car_w - 76):
            d.rectangle(cv.pts([(x + dx, top + 12), (x + dx + 14, top + body_h - 22)]), outline=red_d,
                        width=max(1, int(cv.p(2))))
        x += car_w + gap
    cv.put(glow, blur=8)
    cv.put(layer)


def track(cv, y_rail):
    layer = cv.layer()
    d = ImageDraw.Draw(layer)
    # embankment
    d.polygon(cv.pts([(-20, y_rail - 4), (1940, y_rail - 4), (1940, y_rail + 34), (-20, y_rail + 38)]),
              fill=hexc("#7c6f5c"))
    d.rectangle(cv.pts([(-20, y_rail - 4), (1940, y_rail + 6)]), fill=hexc("#8d8477"))
    for x in range(-20, 1940, 22):
        d.rectangle(cv.pts([(x, y_rail - 1), (x + 12, y_rail + 6)]), fill=hexc("#5a4a3c"))
    d.line(cv.pts([(-20, y_rail - 1), (1940, y_rail - 1)]), fill=hexc("#4b4f55"), width=max(1, int(cv.p(3))))
    d.line(cv.pts([(-20, y_rail + 4), (1940, y_rail + 4)]), fill=hexc("#5b6066"), width=max(1, int(cv.p(3))))
    cv.put(layer)


def meadow(cv, y_top, rng, cows=()):
    fill_gradient_poly(cv, [(-20, y_top), (1940, y_top), (1940, 1100), (-20, 1100)],
                       hexc("#7da24f"), hexc("#46692f"), y_top, 1080)
    layer = cv.layer()
    d = ImageDraw.Draw(layer)
    for cx, cy, s, f in cows:
        cow(d, cv, cx, cy, s, f)
    greens = ["#5d8a3a", "#6e9a45", "#4e7832", "#88ad55", "#3f6428", "#9cbc62"]
    n = 5200
    for _ in range(n):
        x = rng.uniform(-20, 1940)
        t = rng.random() ** 0.6
        y = y_top + 6 + t * (1100 - y_top)
        L = 10 + 46 * t * rng.uniform(0.5, 1.2)
        bend = rng.uniform(-0.35, 0.25)
        pts = [(x, y), (x + bend * L * 0.5, y - L * 0.5), (x + bend * L, y - L)]
        w = max(1, int(cv.p(1 + 2.2 * t)))
        d.line(cv.pts(pts), fill=hexc(rng.choice(greens), 230), width=w)
    flowers = [("#fffaf0", 0.5), ("#f6d55c", 0.3), ("#e58fa8", 0.1), ("#b9a7e6", 0.1)]
    for _ in range(520):
        x = rng.uniform(0, 1920)
        t = rng.random() ** 0.8
        y = y_top + 18 + t * (1080 - y_top)
        col = rng.choices([f[0] for f in flowers], [f[1] for f in flowers])[0]
        r = 1.6 + 3.2 * t
        d.ellipse(cv.pts([(x - r, y - r), (x + r, y + r)]), fill=hexc(col))
    cv.put(layer)


def rain(cv, rng, count=1700, alpha=(40, 95)):
    layer = cv.layer()
    d = ImageDraw.Draw(layer)
    ang = math.radians(104)
    for _ in range(count):
        x, y = rng.uniform(-100, 2000), rng.uniform(-60, 1080)
        L = rng.uniform(14, 46)
        a = int(rng.uniform(*alpha))
        d.line(cv.pts([(x, y), (x + L * math.cos(ang), y + L * math.sin(ang))]),
               fill=(235, 240, 245, a), width=max(1, int(cv.p(rng.choice((1.2, 1.6, 2.2))))))
    cv.put(layer, blur=0.5)


def finish(cv, grain=5.0, vignette=0.32, seed=3):
    arr = np.asarray(cv.img.convert("RGB")).astype(np.float32)
    h, w = arr.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2) / math.sqrt(2)
    arr *= (1 - vignette * np.clip(d - 0.35, 0, 1) ** 1.6 / 0.65 ** 1.6)[..., None]
    noise = np.random.default_rng(seed).normal(0, grain, (h, w, 1)).astype(np.float32)
    arr = np.clip(arr + noise, 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


# ------------------------------------------------------------------ scenes
def the_wrong_train(w=1920, h=1080, supersample=2):
    """Rainy countryside, a village, black and white cows, a red train."""
    cv = Canvas(w * supersample, h * supersample)
    rng = random.Random(11)
    haze = hexc("#d9dde0")

    sky = vgradient(cv.w, cv.h, [(0, hexc("#6f8aa3")), (0.30, hexc("#a9b8c4")),
                                  (0.48, hexc("#e8dcc6")), (1, hexc("#efe3cc"))])
    cv.img.alpha_composite(sky)
    sx, sy = 1480, 190
    cv.put(radial(cv.w, cv.h, cv.p(sx), cv.p(sy), cv.p(620), (255, 236, 196), 0.85, 1.6))
    clouds(cv, rng, haze)
    cv.put(radial(cv.w, cv.h, cv.p(sx), cv.p(sy), cv.p(150), (255, 248, 226), 0.9, 1.3))
    sun_rays(cv, sx, sy)

    # far to near hills, each a little less hazy
    for seed, base, amp, top, bot in [
        (1, 395, 60, "#a7b5c0", "#b9c3c4"),
        (2, 440, 48, "#8fa39f", "#a3b09f"),
    ]:
        xs, ys = ridge(seed, base, amp)
        hill(cv, xs, ys, hexc(top), hexc(bot), 600)
    xs, ys = ridge(3, 488, 34)
    hill(cv, xs, ys, hexc("#7f9a74"), hexc("#8ea575"), 620)
    village(cv, xs, ys, 0.32, haze)
    xs, ys = ridge(4, 530, 22, octaves=((0.6, 1.0), (1.7, 0.4), (3.9, 0.15)))
    hill(cv, xs, ys, hexc("#86a35d"), hexc("#7b9a52"), 640)
    fields(cv, xs, ys, rng)
    layer = cv.layer()
    d = ImageDraw.Draw(layer)
    for cx, cs in [(160, 0.7), (215, 0.66), (690, 0.62), (742, 0.6)]:
        cy = float(np.interp(cx, xs, ys)) + 60
        cow(d, cv, cx, cy, cs, 1 if cx % 2 else -1)
    cv.put(layer)

    # warm light falling from the right
    cv.put(radial(cv.w, cv.h, cv.p(1700), cv.p(300), cv.p(900), (255, 226, 170), 0.22, 1.2))

    y_rail = 648
    poles_and_wires(cv, y_rail - 6, [120, 380, 640, 900, 1160, 1420, 1680, 1940])
    track(cv, y_rail)
    train(cv, 820, y_rail, cars=3)
    meadow(cv, y_rail + 30, rng)
    rain(cv, rng)
    out = finish(cv)
    return out.resize((w, h), Image.LANCZOS) if supersample != 1 else out


SCENES = {"the_wrong_train": the_wrong_train}
