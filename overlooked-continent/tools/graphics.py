"""Overlooked Continent graphics: maps (real coastlines), chapter cards, number cards.

Maps use basemap's GSHHS coastline and lake data (pip install basemap basemap-data-hires).
Everything is drawn by us; no third-party imagery.
"""
import math
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.patheffects as pe  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from mpl_toolkits.basemap import Basemap  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter, ImageFont  # noqa: E402

W, H = 1920, 1080
WATER = "#16263a"
LAND = "#2f3d33"
COAST = "#5f7a63"
GOLD = "#f0ba5c"
CREAM = "#f3ecdd"
RED = "#d9573f"
NAVY = (16, 26, 38)
FONT_DIR = "/usr/share/fonts/opentype/inter"

for f in ("Inter-Regular.otf", "Inter-SemiBold.otf", "Inter-Bold.otf", "Inter-Black.otf"):
    p = os.path.join(FONT_DIR, f)
    if os.path.exists(p):
        font_manager.fontManager.addfont(p)
plt.rcParams["font.family"] = "Inter"


def font(weight, size):
    name = {"regular": "Inter-Regular.otf", "semibold": "Inter-SemiBold.otf", "bold": "Inter-Bold.otf",
            "black": "Inter-Black.otf"}[weight]
    return ImageFont.truetype(os.path.join(FONT_DIR, name), int(size))


# ------------------------------------------------------------------ places
PLACES = {
    "Isle Royale": (48.00, -88.90),
    "Rock Harbor": (48.09, -88.53),
    "Windigo": (47.91, -89.15),
    "Thunder Bay": (48.38, -89.25),
    "Grand Portage": (47.96, -89.68),
    "Copper Harbor": (47.47, -87.89),
    "Houghton": (47.12, -88.57),
    "Michipicoten Island": (47.74, -85.80),
}

STROKE = [pe.withStroke(linewidth=5, foreground=WATER)]


def box169(lat_c, lon_c, lon_span):
    """Lower-left and upper-right corners of a 16:9 Mercator view."""
    xs = math.radians(lon_span)
    ys = xs * H / W
    yc = math.log(math.tan(math.pi / 4 + math.radians(lat_c) / 2))
    lat = lambda y: math.degrees(2 * math.atan(math.exp(y)) - math.pi / 2)
    return (lat(yc - ys / 2), lon_c - lon_span / 2), (lat(yc + ys / 2), lon_c + lon_span / 2)


def base_map(ll, ur, res="h", states=True, countries=True):
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    m = Basemap(projection="merc", llcrnrlon=ll[1], llcrnrlat=ll[0], urcrnrlon=ur[1], urcrnrlat=ur[0],
                resolution=res, ax=ax)
    m.drawmapboundary(fill_color=WATER, linewidth=0)
    m.fillcontinents(color=LAND, lake_color=WATER)
    m.drawcoastlines(color=COAST, linewidth=0.7)
    if countries:
        m.drawcountries(color=GOLD, linewidth=1.4, linestyle=(0, (5, 4)))
    return fig, ax, m


def label(ax, m, text, lat, lon, size=22, color=CREAM, weight="semibold", ha="center", dx=0, dy=0, alpha=1.0):
    x, y = m(lon, lat)
    ax.text(x + dx, y + dy, text, color=color, fontsize=size, fontweight=weight, ha=ha, va="center",
            path_effects=STROKE, alpha=alpha, zorder=10)


def dot(ax, m, lat, lon, color=GOLD, size=90):
    x, y = m(lon, lat)
    ax.scatter([x], [y], s=size, color=color, edgecolors=WATER, linewidths=2, zorder=11)


def arrow(ax, m, a, b, color=GOLD, text=None, rad=0.2, lw=3.5, size=22, tdx=0, tdy=0):
    xa, ya = m(a[1], a[0])
    xb, yb = m(b[1], b[0])
    ax.annotate("", xy=(xb, yb), xytext=(xa, ya), zorder=9,
                arrowprops=dict(arrowstyle="-|>", color=color, lw=lw, mutation_scale=28,
                                connectionstyle=f"arc3,rad={rad}", shrinkA=8, shrinkB=10))
    if text:
        ax.text((xa + xb) / 2 + tdx, (ya + yb) / 2 + tdy, text, color=color, fontsize=size, fontweight="bold",
                ha="center", va="center", path_effects=STROKE, zorder=10)


def title_band(fig, text, sub=None):
    fig.text(0.04, 0.925, text, color=CREAM, fontsize=34, fontweight="bold", ha="left", va="center",
             path_effects=[pe.withStroke(linewidth=6, foreground=WATER)])
    if sub:
        fig.text(0.04, 0.875, sub, color=GOLD, fontsize=20, fontweight="semibold", ha="left", va="center",
                 path_effects=[pe.withStroke(linewidth=5, foreground=WATER)])


def save(fig, path):
    fig.savefig(path, dpi=100, facecolor=WATER)
    plt.close(fig)


def highlight_island(ax, m, color=GOLD):
    """Fill Isle Royale itself: the GSHHS 'island in a lake' polygon (type 3) that contains its centre."""
    import numpy as np
    from matplotlib.patches import Polygon
    from matplotlib.path import Path
    x0, y0 = m(PLACES["Isle Royale"][1], PLACES["Isle Royale"][0])
    for c, t in zip(m.coastpolygons, m.coastpolygontypes):
        xy = np.array(c).T
        if t == 3 and Path(xy).contains_point((x0, y0)):
            ax.add_patch(Polygon(xy, closed=True, facecolor=color, edgecolor=color, alpha=0.95, zorder=8))
            return


# ------------------------------------------------------------------ maps
def map_continent(path):
    fig, ax, m = base_map(*box169(41.000, -93.000, 70.00), res="i")
    x0, y0 = m(-92.3, 46.3)
    x1, y1 = m(-84.3, 49.1)
    ax.add_patch(plt.Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, edgecolor=GOLD, lw=3, zorder=9))
    label(ax, m, "LAKE SUPERIOR", 50.4, -88.3, size=26, color=GOLD, weight="bold")
    label(ax, m, "CANADA", 55.5, -100, size=30, alpha=0.75, weight="bold")
    label(ax, m, "UNITED STATES", 39, -100, size=30, alpha=0.75, weight="bold")
    save(fig, path)


def map_lake(path, title=None, sub=None):
    fig, ax, m = base_map(*box169(47.700, -88.100, 9.00))
    highlight_island(ax, m)
    label(ax, m, "ISLE ROYALE", 48.35, -88.25, size=30, color=GOLD, weight="black")
    label(ax, m, "ONTARIO, CANADA", 49.1, -87.0, size=24, alpha=0.85)
    label(ax, m, "MINNESOTA", 47.35, -91.6, size=22, alpha=0.85)
    label(ax, m, "MICHIGAN", 46.45, -87.0, size=22, alpha=0.85)
    label(ax, m, "WISCONSIN", 46.15, -90.9, size=20, alpha=0.8)
    label(ax, m, "LAKE SUPERIOR", 47.2, -86.2, size=26, color="#9fb4c8", weight="bold")
    dot(ax, m, *PLACES["Thunder Bay"])
    label(ax, m, "Thunder Bay", 48.38, -89.55, size=19, ha="right")
    if title:
        title_band(fig, title, sub)
    save(fig, path)


def map_distances(path):
    fig, ax, m = base_map(*box169(47.950, -88.750, 3.70), res="f")
    highlight_island(ax, m)
    label(ax, m, "ISLE ROYALE", 47.78, -88.55, size=28, color=GOLD, weight="black")
    label(ax, m, "ONTARIO, CANADA", 48.75, -88.3, size=24)
    label(ax, m, "MICHIGAN", 47.05, -88.0, size=24)
    label(ax, m, "MINNESOTA", 47.55, -90.25, size=22)
    arrow(ax, m, (48.13, -89.06), (48.33, -89.20), color=CREAM, rad=0, lw=2.5, text="≈ 15 miles", size=22,
          tdx=-90000, tdy=0)
    arrow(ax, m, (47.86, -88.50), (47.42, -87.95), color=CREAM, rad=0, lw=2.5, text="≈ 56 miles", size=22,
          tdx=95000, tdy=0)
    title_band(fig, "Closer to Canada, but part of Michigan", "The 1783 treaty put it on the American side")
    save(fig, path)


def map_island(path):
    fig, ax, m = base_map(*box169(48.015, -88.875, 1.05), res="f", countries=False)
    highlight_island(ax, m, color="#4a6650")
    label(ax, m, "Rock Harbor end", 48.02, -88.55, size=22)
    label(ax, m, "Windigo end", 47.84, -89.12, size=22)
    label(ax, m, "No roads · no cars · about 45 miles long", 47.84, -88.70, size=24, color=GOLD, weight="bold")
    title_band(fig, "Isle Royale National Park", "The main island and about 450 smaller ones")
    save(fig, path)


def map_ice(path, title, sub, wolves=True):
    fig, ax, m = base_map(*box169(47.950, -88.750, 3.70), res="f")
    # translucent ice sheet between the Ontario shore and the island (illustration)
    import numpy as np
    from matplotlib.patches import Polygon
    # soft-edged ice sheet between the Ontario shore and the island (illustration)
    cx, cy = m(-89.12, 48.18)
    rx, ry = m(-88.62, 48.18)[0] - cx, m(-89.12, 48.40)[1] - cy
    t = np.linspace(0, 2 * np.pi, 120)
    rot = math.radians(-28)
    for k in range(10):
        sc = 1.0 - k * 0.035
        ex, ey = rx * sc * np.cos(t), ry * sc * np.sin(t)
        xs = cx + ex * math.cos(rot) - ey * math.sin(rot)
        ys = cy + ex * math.sin(rot) + ey * math.cos(rot)
        ax.add_patch(Polygon(np.c_[xs, ys], closed=True, facecolor="#e8f1f8", edgecolor="none", alpha=0.07,
                             zorder=7))
    highlight_island(ax, m)
    label(ax, m, "ONTARIO, CANADA", 48.75, -88.3, size=24)
    label(ax, m, "ISLE ROYALE", 47.72, -88.55, size=26, color=GOLD, weight="black")
    if wolves:
        arrow(ax, m, (48.32, -89.30), (48.05, -89.0), color=RED, rad=0.15, lw=3.5)
    fig.text(0.96, 0.05, "Illustration: ice extent not to scale", color="#9fb4c8", fontsize=14, ha="right")
    title_band(fig, title, sub)
    save(fig, path)


def map_relocation(path):
    fig, ax, m = base_map(*box169(47.700, -88.100, 9.00))
    highlight_island(ax, m)
    label(ax, m, "ISLE ROYALE", 48.35, -88.25, size=26, color=GOLD, weight="black")
    target = (48.0, -88.9)
    dot(ax, m, *PLACES["Grand Portage"], color=CREAM)
    label(ax, m, "Grand Portage, MN", 47.75, -90.6, size=20)
    arrow(ax, m, PLACES["Grand Portage"], target, color=GOLD, rad=-0.25, text="4 wolves · fall 2018", size=20,
          tdx=-20000, tdy=-75000)
    dot(ax, m, *PLACES["Michipicoten Island"], color=CREAM)
    label(ax, m, "Michipicoten Island", 47.45, -85.8, size=20)
    label(ax, m, "& Ontario mainland", 47.27, -85.8, size=18, alpha=0.85)
    arrow(ax, m, PLACES["Michipicoten Island"], (48.05, -88.6), color=GOLD, rad=0.2,
          text="11 wolves · winter 2019", size=20, tdx=60000, tdy=-60000)
    dot(ax, m, 46.65, -89.3, color=CREAM)
    label(ax, m, "Michigan's Upper Peninsula", 46.35, -89.3, size=20)
    arrow(ax, m, (46.75, -89.2), (47.85, -88.95), color=GOLD, rad=0.15, text="4 wolves · fall 2019", size=20,
          tdx=150000, tdy=0)
    title_band(fig, "19 wolves moved to Isle Royale", "Fall 2018 to fall 2019")
    save(fig, path)


def map_walk_home(path):
    fig, ax, m = base_map(*box169(48.000, -89.300, 2.20), res="f")
    highlight_island(ax, m)
    label(ax, m, "ISLE ROYALE", 47.82, -88.75, size=26, color=GOLD, weight="black")
    dot(ax, m, *PLACES["Grand Portage"], color=CREAM)
    label(ax, m, "Grand Portage, MN", 47.80, -89.95, size=20)
    arrow(ax, m, (47.95, -89.20), (47.98, -89.62), color=RED, rad=0.25, text="Late January 2019", size=22,
          tdx=0, tdy=-38000)
    title_band(fig, "One wolf walks home", "Across an ice bridge, back to the mainland")
    save(fig, path)


def map_ferries(path):
    fig, ax, m = base_map(*box169(47.600, -88.700, 3.80), res="f")
    highlight_island(ax, m)
    label(ax, m, "ISLE ROYALE", 47.86, -88.45, size=26, color=GOLD, weight="black")
    for name, (lat, lon), dx in [("Grand Portage", PLACES["Grand Portage"], -50000),
                                 ("Copper Harbor", PLACES["Copper Harbor"], 60000),
                                 ("Houghton", PLACES["Houghton"], 50000)]:
        dot(ax, m, lat, lon, color=CREAM)
        label(ax, m, name, lat - 0.09, lon, size=20, dx=dx)
    for src, dst in [(PLACES["Grand Portage"], PLACES["Windigo"]), (PLACES["Copper Harbor"], PLACES["Rock Harbor"]),
                     (PLACES["Houghton"], PLACES["Rock Harbor"])]:
        xa, ya = m(src[1], src[0])
        xb, yb = m(dst[1], dst[0])
        ax.plot([xa, xb], [ya, yb], color=GOLD, lw=2.5, ls=(0, (6, 5)), zorder=9)
    title_band(fig, "Getting there", "Summer ferries from Michigan and Minnesota, or seaplane")
    save(fig, path)


# ------------------------------------------------------------------ cards
def _bg(seed=1):
    import numpy as np
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt(((xx - W * 0.5) / W) ** 2 + ((yy - H * 0.45) / H) ** 2)
    g = np.clip(1 - d * 1.3, 0, 1)
    arr = np.zeros((H, W, 3), np.float32)
    top, bot = np.array([28, 44, 62]), np.array([12, 20, 30])
    arr[:] = bot + (top - bot) * g[..., None]
    rng = np.random.default_rng(seed)
    arr += rng.normal(0, 3, (H, W, 1))
    return Image.fromarray(arr.clip(0, 255).astype("uint8"))


def chapter_card(path, number, title):
    im = _bg(number)
    d = ImageDraw.Draw(im)
    d.text((W / 2, H / 2 - 70), f"PART {number}", font=font("bold", 40), fill=GOLD, anchor="mm")
    d.line([(W / 2 - 60, H / 2 - 25), (W / 2 + 60, H / 2 - 25)], fill=GOLD, width=3)
    words, lines, cur = title.upper().split(), [], ""
    f = font("black", 84)
    for w in words:
        t = (cur + " " + w).strip()
        if f.getlength(t) > W * 0.8 and cur:
            lines.append(cur)
            cur = w
        else:
            cur = t
    lines.append(cur)
    for i, ln in enumerate(lines):
        d.text((W / 2, H / 2 + 50 + i * 100), ln, font=f, fill=CREAM, anchor="mm")
    im.save(path)


def number_card(path, big, small, sub=None, color=GOLD):
    im = _bg(hash(big) % 100)
    d = ImageDraw.Draw(im)
    d.text((W / 2, H / 2 - 60), big, font=font("black", 220), fill=color, anchor="mm")
    d.text((W / 2, H / 2 + 110), small, font=font("bold", 56), fill=CREAM, anchor="mm")
    if sub:
        d.text((W / 2, H / 2 + 185), sub, font=font("regular", 36), fill="#9fb4c8", anchor="mm")
    im.save(path)


def text_card(path, lines, sub=None):
    im = _bg(len(lines))
    d = ImageDraw.Draw(im)
    f = font("black", 92)
    y0 = H / 2 - (len(lines) - 1) * 60 - (40 if sub else 0)
    for i, ln in enumerate(lines):
        d.text((W / 2, y0 + i * 120), ln, font=f, fill=CREAM if i else GOLD, anchor="mm")
    if sub:
        d.text((W / 2, y0 + len(lines) * 120 + 10), sub, font=font("regular", 40), fill="#9fb4c8", anchor="mm")
    im.save(path)


def _arrow(d, p0, p1, color, width=6, head=26):
    d.line([p0, p1], fill=color, width=width)
    ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    l = (p1[0] - head * math.cos(ang - 0.45), p1[1] - head * math.sin(ang - 0.45))
    r = (p1[0] - head * math.cos(ang + 0.45), p1[1] - head * math.sin(ang + 0.45))
    d.polygon([p1, l, r], fill=color)


def family_card(path):
    im = _bg(7)
    d = ImageDraw.Draw(im)
    d.text((W / 2, 170), "THE LAST TWO WOLVES", font=font("black", 70), fill=GOLD, anchor="mm")
    for cx, name in [(W / 2 - 340, "FATHER"), (W / 2 + 340, "DAUGHTER")]:
        d.ellipse((cx - 190, 340, cx + 190, 720), outline=CREAM, width=8)
        d.text((cx, 530), name, font=font("black", 50), fill=CREAM, anchor="mm")
    d.line([(W / 2 - 150, 530), (W / 2 + 150, 530)], fill=GOLD, width=6)
    d.text((W / 2, 810), "and also half brother and half sister", font=font("bold", 50), fill=CREAM, anchor="mm")
    d.text((W / 2, 890), "Isle Royale, 2016 to 2018 · Source: National Park Service", font=font("regular", 30),
           fill="#9fb4c8", anchor="mm")
    im.save(path)


def seesaw_card(path):
    im = _bg(9)
    d = ImageDraw.Draw(im)
    d.text((W / 2, 120), "THE SEESAW", font=font("black", 74), fill=GOLD, anchor="mm")
    cx, cy = W / 2, H / 2 + 50
    boxes = {"More moose": (cx, cy - 280), "More wolves": (cx + 520, cy), "Fewer moose": (cx, cy + 280),
             "Fewer wolves": (cx - 520, cy)}
    bw, bh = 200, 58
    for t, (x, y) in boxes.items():
        d.rounded_rectangle((x - bw, y - bh, x + bw, y + bh), 30, fill=(34, 52, 72), outline=CREAM, width=3)
        d.text((x, y), t, font=font("bold", 46), fill=CREAM, anchor="mm")
    order = ["More moose", "More wolves", "Fewer moose", "Fewer wolves", "More moose"]
    for a_, b_ in zip(order, order[1:]):
        (x0, y0), (x1, y1) = boxes[a_], boxes[b_]
        # leave each box from its side facing the next box
        sx = x0 + (bw if x1 > x0 else -bw if x1 < x0 else 0)
        sy = y0 + (bh if y1 > y0 and x1 == x0 else -bh if y1 < y0 and x1 == x0 else 0)
        ex = x1 + (-bw * 0.2 if x1 > x0 else bw * 0.2 if x1 < x0 else 0)
        ey = y1 + (-bh - 8 if y1 > y0 else bh + 8)
        if x0 == cx:  # leaving top/bottom box sideways
            sx, sy = x0 + (bw if x1 > x0 else -bw), y0
        _arrow(d, (sx, sy), (ex, ey), GOLD)
    d.text((W / 2, cy), "and round again", font=font("regular", 36), fill="#9fb4c8", anchor="mm")
    im.save(path)


def end_card(path):
    im = _bg(3)
    d = ImageDraw.Draw(im)
    d.text((W / 2, H / 2 - 90), "Which place should we explore next?", font=font("black", 76), fill=CREAM,
           anchor="mm")
    d.text((W / 2, H / 2 + 20), "Tell us in the comments", font=font("bold", 50), fill=GOLD, anchor="mm")
    d.text((W / 2, H / 2 + 120), "OVERLOOKED CONTINENT", font=font("bold", 36), fill="#9fb4c8", anchor="mm")
    im.save(path)


def build_all(out, only=None):
    os.makedirs(out, exist_ok=True)
    if only:
        jobs = {"island": lambda: map_island(f"{out}/map_island.png"),
                "ferries": lambda: map_ferries(f"{out}/map_ferries.png"),
                "ice": lambda: (map_ice(f"{out}/map_ice_1940s.png", "The ice bridge", "A hard winter in the late 1940s"),
                                map_ice(f"{out}/map_ice_1997.png", "1997: a new wolf walks in", "Across the ice from Ontario"),
                                map_ice(f"{out}/map_ice_fewer.png", "Fewer ice bridges",
                                        "Warmer winters, fewer chances to cross", wolves=False))}
        jobs["minong"] = lambda: text_card(f"{out}/t_minong.png", ["Minong", "the Ojibwe name for the island"])
        for o in only:
            jobs[o]()
        return
    map_continent(f"{out}/map_continent.png")
    map_lake(f"{out}/map_lake.png")
    map_distances(f"{out}/map_distances.png")
    map_island(f"{out}/map_island.png")
    map_ice(f"{out}/map_ice_1940s.png", "The ice bridge", "A hard winter in the late 1940s")
    map_ice(f"{out}/map_ice_1997.png", "1997: a new wolf walks in", "Across the ice from Ontario")
    map_ice(f"{out}/map_ice_fewer.png", "Fewer ice bridges", "Warmer winters, fewer chances to cross", wolves=False)
    map_relocation(f"{out}/map_relocation.png")
    map_walk_home(f"{out}/map_walk_home.png")
    map_ferries(f"{out}/map_ferries.png")
    for n, t in [(2, "An island cut off from everything"), (3, "The wolves walk in"),
                 (4, "The crash, and the wolf who changed everything"), (5, "Down to two"), (6, "The rescue")]:
        chapter_card(f"{out}/chapter_{n}.png", n, t)
    number_card(f"{out}/n_50.png", "50", "wolves", "1980: the highest count ever recorded")
    number_card(f"{out}/n_12.png", "≈12", "wolves", "about two years later")
    number_card(f"{out}/n_2.png", "2", "wolves", "the winter count of 2016", color=RED)
    number_card(f"{out}/n_1600.png", "≈1,600", "moose", "2017: about three times as many as a decade earlier")
    number_card(f"{out}/n_1958.png", "1958", "the study begins", "the longest running predator-prey study in the world")
    number_card(f"{out}/n_6500.png", "6,500+", "years", "age of copper tools from this region")
    number_card(f"{out}/n_1940.png", "1940", "a national park")
    number_card(f"{out}/n_34.png", "34", "pups fathered by M93", "by 2008, more than half the wolves were his descendants")
    number_card(f"{out}/n_19.png", "19", "wolves moved to the island", "fall 2018 to fall 2019")
    number_card(f"{out}/n_28.png", "≈28", "wolves", "after the winter study of 2022")
    number_card(f"{out}/n_2018.png", "June 7, 2018", "the decision", "wolves will be brought from the mainland")
    text_card(f"{out}/t_parvo.png", ["Canine parvovirus", "a dog disease reached the island"], "early 1980s")
    text_card(f"{out}/t_question.png", ["Step in?", "Or step back?"], "Isle Royale is a protected wilderness")
    text_card(f"{out}/t_m93.png", ["M93", "\u201cOld Gray Guy\u201d"], "arrived 1997 from Ontario")
    text_card(f"{out}/t_nobears.png", ["No bears", "on Isle Royale"], "bears sleep through the one season the lake freezes")
    text_card(f"{out}/t_questions.png", ["How did they get there?", "Why did they almost vanish?",
                                         "Why did people step in?"])
    text_card(f"{out}/t_minong.png", ["Minong", "the Ojibwe name for the island"])
    family_card(f"{out}/family.png")
    seesaw_card(f"{out}/seesaw.png")
    end_card(f"{out}/end.png")


if __name__ == "__main__":
    import sys
    build_all(sys.argv[1], sys.argv[2:] or None)
