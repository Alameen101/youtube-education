"""Video frame, thumbnail, channel banner and logo layouts."""
import math

from PIL import Image, ImageDraw, ImageFilter

import common as C


def _shadowed_panel(base, box, radius, fill, shadow_alpha=90, blur=18, offset=8):
    x0, y0, x1, y1 = box
    sh = Image.new("RGBA", base.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((x0, y0 + offset, x1, y1 + offset), radius, fill=(0, 0, 0, shadow_alpha))
    base.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)))
    panel = Image.new("RGBA", base.size, (0, 0, 0, 0))
    ImageDraw.Draw(panel).rounded_rectangle(box, radius, fill=fill)
    base.alpha_composite(panel)


def _pill(base, xy, text, fnt, fg, bg, pad=(22, 10), anchor="left"):
    d = ImageDraw.Draw(base)
    w = fnt.getlength(text)
    asc, desc = fnt.getmetrics()
    x, y = xy
    if anchor == "right":
        x -= w + 2 * pad[0]
    box = (x, y, x + w + 2 * pad[0], y + asc + desc + 2 * pad[1])
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).rounded_rectangle(box, (box[3] - box[1]) // 2, fill=bg)
    base.alpha_composite(layer)
    d.text((x + pad[0], y + pad[1]), text, font=fnt, fill=fg)
    return box


class FrameMaker:
    """Draws one 1920x1080 video frame per caption over the episode scene."""

    W, H = 1920, 1080
    PANEL = (150, 712, 1770, 1012)

    def __init__(self, scene, episode):
        self.ep = episode
        self.base = scene.convert("RGBA").resize((self.W, self.H))
        # title pill, drawn once
        f_title = C.font("bold", 34)
        f_meta = C.font("medium", 30)
        d = ImageDraw.Draw(self.base)
        title = episode["title"]
        meta = f"  ·  {episode['level']}  ·  Slow English"
        w = f_title.getlength(title) + f_meta.getlength(meta)
        layer = Image.new("RGBA", self.base.size, (0, 0, 0, 0))
        ImageDraw.Draw(layer).rounded_rectangle((48, 40, 48 + w + 52, 40 + 64), 32, fill=(20, 28, 38, 165))
        self.base.alpha_composite(layer)
        d.text((74, 51), title, font=f_title, fill=(255, 255, 255))
        d.text((74 + f_title.getlength(title), 54), meta, font=f_meta, fill=(225, 230, 236))
        _shadowed_panel(self.base, self.PANEL, 30, (255, 255, 255, 236))
        self.f_prev = C.font("regular", 30)
        self.f_sec = C.font("semibold", 26)

    def _fit(self, text, max_w, max_lines=3):
        for size in (62, 56, 50, 44, 40):
            fnt = C.font("semibold", size)
            lines = C.wrap(C.tokens(text), fnt, max_w)
            if len(lines) <= max_lines:
                return fnt, lines
        return fnt, lines[:max_lines]

    def frame(self, cap, prev=None, progress=0.0):
        im = self.base.copy()
        d = ImageDraw.Draw(im)
        x0, y0, x1, y1 = self.PANEL
        inner = x1 - x0 - 120
        # section label (top right)
        _pill(im, (self.W - 48, 44), cap.section, C.font("semibold", 28), (255, 255, 255),
              (20, 28, 38, 165), anchor="right")
        # previous sentence, small and grey, one line
        if prev is not None:
            t = prev.plain
            while self.f_prev.getlength(t) > inner and len(t) > 4:
                t = t[:-4].rstrip() + "…"
            d.text(((x0 + x1) / 2, y0 + 44), t, font=self.f_prev, fill=C.MUTED, anchor="mm")
        # current sentence
        color = C.SPEAKER_B if cap.speaker == "B" else C.INK
        fnt, lines = self._fit(cap.text, inner)
        asc, desc = fnt.getmetrics()
        lh = int((asc + desc) * 1.18)
        area_top, area_bot = y0 + 78, y1 - 44
        top = (area_top + area_bot) / 2 - len(lines) * lh / 2 + 4
        if cap.speaker == "B":
            d.text((x0 + 40, y0 + 92), "B", font=self.f_sec, fill=C.SPEAKER_B)
        for i, line in enumerate(lines):
            w = C.line_width(line, fnt)
            C.draw_rich_line(d, line, fnt, (x0 + x1) / 2 - w / 2, top + i * lh, color, C.ACCENT)
        # progress bar along the bottom of the panel
        bx0, bx1, by = x0 + 60, x1 - 60, y1 - 30
        d.rounded_rectangle((bx0, by, bx1, by + 8), 4, fill=(226, 229, 233))
        if progress > 0:
            d.rounded_rectangle((bx0, by, bx0 + max(8, (bx1 - bx0) * min(1, progress)), by + 8), 4, fill=C.ACCENT)
        return im.convert("RGB")


def _outlined_text(d, xy, text, fnt, fill, stroke, width):
    d.text(xy, text, font=fnt, fill=fill, stroke_width=width, stroke_fill=stroke)


def thumbnail(scene, episode, minutes):
    W, H = 1280, 720
    im = scene.convert("RGBA").resize((W, H), Image.LANCZOS)
    # darken the left side so the title reads
    shade = Image.new("L", (W, 1))
    for x in range(W):
        shade.putpixel((x, 0), int(170 * max(0, 1 - x / (W * 0.62)) ** 1.3))
    dark = Image.new("RGBA", (W, H), (12, 18, 28, 255))
    dark.putalpha(shade.resize((W, H)))
    im.alpha_composite(dark)
    d = ImageDraw.Draw(im)
    _pill(im, (56, 52), f"LEVEL {episode['level']}", C.font("black", 40), C.INK, C.GOLD + (255,), pad=(24, 10))
    d.text((60, 136), "SLOW ENGLISH STORY", font=C.font("bold", 40), fill=(255, 255, 255),
           stroke_width=3, stroke_fill=(15, 20, 28))
    fnt = C.font("black", 118)
    y = 200
    for line in episode["thumb_lines"]:
        _outlined_text(d, (54, y), line, fnt, (255, 255, 255), (15, 20, 28), 8)
        y += 128
    _pill(im, (W - 40, H - 92), f"{minutes} MIN", C.font("black", 38), (255, 255, 255), C.ACCENT + (255,),
          pad=(22, 8), anchor="right")
    return im.convert("RGB")


def banner(scene):
    """2560x1440 channel banner; text kept inside the 1546x423 safe area."""
    W, H = 2560, 1440
    im = scene.convert("RGBA").resize((W, H), Image.LANCZOS)
    sx0, sy0, sx1, sy1 = (W - 1546) // 2, (H - 423) // 2, (W + 1546) // 2, (H + 423) // 2
    box = (sx0 - 20, sy0 + 10, sx1 + 20, sy1 - 10)
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle(box, 40, fill=255)
    frosted = im.filter(ImageFilter.GaussianBlur(28))
    im.paste(frosted, (0, 0), mask)
    tint = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(tint).rounded_rectangle(box, 40, fill=(16, 26, 40, 150))
    im.alpha_composite(tint)
    d = ImageDraw.Draw(im)
    cx = W / 2
    d.text((cx, sy0 + 130), C.CHANNEL_NAME, font=C.font("black", 120), fill=(255, 255, 255), anchor="mm")
    d.text((cx, sy0 + 240), C.CHANNEL_TAGLINE, font=C.font("medium", 54), fill=(232, 236, 240), anchor="mm")
    f = C.font("bold", 44)
    line = f"Levels A1–B1   ·   New stories {C.UPLOAD_DAYS}"
    d.text((cx, sy0 + 330), line, font=f, fill=C.GOLD, anchor="mm")
    return im.convert("RGB")


def logo(size=800):
    """Headphones around an open book: listening + reading. Reads at small sizes."""
    S = size * 2
    u = S / 800
    im = Image.new("RGBA", (S, S), C.NAVY + (255,))
    d = ImageDraw.Draw(im)
    cx, cy = S / 2, 430 * u          # headphone centre line
    R = 255 * u
    # headband
    d.arc((cx - R, cy - R, cx + R, cy + R), 180, 360, fill=C.GOLD, width=int(36 * u))
    # open book between the ear cups
    top, bot, half = 400 * u, 590 * u, 195 * u
    for side in (-1, 1):
        pts = []
        for i in range(31):
            t = i / 30
            pts.append((cx + side * t * half, top - 22 * u * math.sin(math.pi * t) + 14 * u * t))
        pts += [(cx + side * half, bot + 12 * u), (cx, bot)]
        d.polygon(pts, fill=C.CREAM)
        for k in range(3):
            y0 = top + 48 * u + k * 38 * u
            d.line([(cx + side * 38 * u, y0), (cx + side * 160 * u, y0 + 10 * u)], fill=(190, 198, 209),
                   width=int(12 * u))
    d.line([(cx, top + 4 * u), (cx, bot)], fill=(190, 198, 209), width=int(8 * u))
    # ear cups
    for side in (-1, 1):
        x = cx + side * R
        d.rounded_rectangle((x - 46 * u, cy - 40 * u, x + 46 * u, cy + 120 * u), int(34 * u), fill=C.ACCENT)
        d.rounded_rectangle((x - 46 * u + (24 * u if side < 0 else 0), cy - 22 * u,
                             x + 46 * u - (24 * u if side > 0 else 0), cy + 102 * u), int(24 * u),
                            fill=(160, 44, 33))
    return im.resize((size, size), Image.LANCZOS).convert("RGB")
