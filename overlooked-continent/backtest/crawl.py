"""Backtest crawl for the North American places lane.

Stage 1 (search): ~75 lane keywords, YouTube search sorted by UPLOAD DATE with the
"this month" filter. Sorting by date, not relevance, pulls in channels whatever
their views, so failures are counted too.

Stage 2 (channels): each channel that had a video of 8+ minutes naming a US or
Canadian place in stage 1. Reads
the public /videos page: subscribers, video count and the latest ~30 long videos
(title, views, age, length).

  python crawl.py search
  python crawl.py channels

Output: data/search.jsonl, data/channels.jsonl (append-only, resumable).
Public pages only, one request at a time, 2-4 s pause between requests.
"""
import json
import os
import re
import sys
import urllib.parse

import yt
from analyze import is_place

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

KEYWORDS = [
    # formats and themes of the lane
    "ghost town history", "abandoned town history documentary", "town underwater reservoir history",
    "flooded town history", "weird state borders explained", "state border history", "border dispute history america",
    "us geography explained", "canada geography explained", "american geography documentary",
    "national park history documentary", "island history documentary america", "great lakes history",
    "lake history documentary", "river history documentary", "mississippi river history",
    "why nobody lives here america", "most remote town in america", "remote places in canada",
    "what is life like in alaska", "living in rural america", "small town history documentary",
    "forgotten history america", "hidden history of town", "salt flats history", "desert history documentary america",
    "canyon history documentary", "mountain town history", "places documentary america", "geography of canada",
    "geography of the united states", "border town history", "island with no roads", "lost towns america",
    # states and provinces
    "appalachia history documentary", "alaska history documentary", "texas history documentary",
    "california history documentary", "new england history documentary", "midwest history documentary",
    "michigan history documentary", "ohio history documentary", "pennsylvania history documentary",
    "new york state history documentary", "florida history documentary", "colorado history documentary",
    "utah history documentary", "nevada history documentary", "arizona history documentary",
    "oregon history documentary", "washington state history documentary", "idaho history documentary",
    "wyoming history documentary", "montana history documentary", "minnesota history documentary",
    "wisconsin history documentary", "louisiana history documentary", "kentucky history documentary",
    "west virginia history documentary", "maine history documentary", "tennessee history documentary",
    "oklahoma history documentary", "new mexico history documentary", "north dakota history",
    "kansas history documentary", "yukon history documentary", "newfoundland history documentary",
    "british columbia history documentary", "ontario history documentary", "quebec history documentary",
    "manitoba history", "nova scotia history documentary", "alberta history documentary",
]


def done_keys(path, key):
    if not os.path.exists(path):
        return set()
    with open(path) as f:
        return {json.loads(l)[key] for l in f if l.strip()}


def search():
    out = os.path.join(DATA, "search.jsonl")
    done = done_keys(out, "keyword")
    sp = yt.search_sp(sort_upload=True, upload=4)
    for i, kw in enumerate(KEYWORDS):
        if kw in done:
            continue
        url = (f"https://www.youtube.com/results?search_query={urllib.parse.quote(kw)}"
               f"&sp={urllib.parse.quote(sp)}&hl=en&gl=US")
        try:
            d = yt.initial_data(yt.fetch(url))
        except Exception as e:  # noqa: BLE001
            print("search failed", kw, e, flush=True)
            yt.pause(10, 15)
            continue
        vids = []
        for v in yt.walk(d, "videoRenderer"):
            run = (v.get("ownerText") or {}).get("runs", [{}])[0]
            vids.append({
                "video_id": v.get("videoId"),
                "title": yt.text(v.get("title")),
                "channel": run.get("text"),
                "channel_id": run.get("navigationEndpoint", {}).get("browseEndpoint", {}).get("browseId"),
                "length_s": yt.parse_length(yt.text(v.get("lengthText"))),
                "views": yt.parse_count(yt.text(v.get("viewCountText"))),
                "published": yt.text(v.get("publishedTimeText")),
            })
        with open(out, "a") as f:
            f.write(json.dumps({"keyword": kw, "videos": vids}) + "\n")
        print(f"search {i + 1}/{len(KEYWORDS)} {kw!r}: {len(vids)} videos", flush=True)
        yt.pause()


def channel_queue():
    seen, queue = set(), []
    with open(os.path.join(DATA, "search.jsonl")) as f:
        for line in f:
            for v in json.loads(line)["videos"]:
                cid = v["channel_id"]
                if cid and cid not in seen and (v["length_s"] or 0) >= 480 and is_place(v["title"]):
                    seen.add(cid)
                    queue.append((cid, v["channel"]))
    return queue


def parse_channel(d):
    js = json.dumps(d)
    subs, subs_text = None, None
    m = re.search(r'"accessibilityLabel": "([^"]*?subscribers?)', js)
    if m:
        subs_text = m.group(1).split(",")[-1].strip()
        subs = yt.parse_count(subs_text)
    vc = None
    m = re.search(r'([\d,]+) videos?"', js)
    if m:
        vc = int(m.group(1).replace(",", ""))
    videos = []
    for lk in yt.walk(d, "lockupViewModel"):
        meta = lk.get("metadata", {}).get("lockupMetadataViewModel", {})
        title = (meta.get("title") or {}).get("content", "")
        parts = []
        for row in meta.get("metadata", {}).get("contentMetadataViewModel", {}).get("metadataRows", []):
            for p in row.get("metadataParts", []):
                parts.append((p.get("text") or {}).get("content", ""))
        length = None
        for b in yt.walk(lk, "thumbnailBadgeViewModel"):
            length = yt.parse_length(b.get("text", "")) or length
        views = yt.parse_count(parts[0]) if parts else None
        age = yt.age_days(parts[1]) if len(parts) > 1 else None
        videos.append({"id": lk.get("contentId"), "title": title, "views": views, "views_text": parts[0] if parts else None,
                       "age": age, "length_s": length})
    return {"subs": subs, "subs_text": subs_text, "video_count": vc, "videos": videos}


def channels(reverse=False):
    out = os.path.join(DATA, "channels.jsonl")
    queue = channel_queue()
    if reverse:
        queue = queue[::-1]
    print(f"{len(queue)} channels in queue", flush=True)
    n = 0
    for cid, name in queue:
        if cid in done_keys(out, "channel_id"):
            continue
        url = f"https://www.youtube.com/channel/{cid}/videos?hl=en&gl=US"
        try:
            rec = parse_channel(yt.initial_data(yt.fetch(url)))
        except Exception as e:  # noqa: BLE001
            rec = {"error": str(e)[:200]}
        rec.update({"channel_id": cid, "channel": name})
        with open(out, "a") as f:
            f.write(json.dumps(rec) + "\n")
        n += 1
        if n % 20 == 0:
            print(f"channels: {n} fetched this run", flush=True)
        yt.pause()


def about(reverse=False, everyone=False):
    """Join date and total views (for channels whose /videos page did not show their whole history,
    or for every channel with everyone=True)."""
    out = os.path.join(DATA, "about.jsonl")
    rows = [json.loads(l) for l in open(os.path.join(DATA, "channels.jsonl"))]
    queue = [r["channel_id"] for r in rows if "error" not in r and (everyone or len(r["videos"]) >= 30)]
    if reverse:
        queue = queue[::-1]
    print(f"{len(queue)} channels in queue", flush=True)
    for cid in queue:
        if cid in done_keys(out, "channel_id"):
            continue
        rec = {"channel_id": cid}
        try:
            page = yt.fetch(f"https://www.youtube.com/channel/{cid}/about?hl=en&gl=US")
            m = re.search(r'"joinedDateText":\{"content":"Joined ([^"]+)"', page)
            rec["joined"] = m.group(1) if m else None
            m = re.search(r'"viewCountText":"([\d,]+) views?"', page)
            rec["total_views"] = int(m.group(1).replace(",", "")) if m else None
        except Exception as e:  # noqa: BLE001
            rec["error"] = str(e)[:200]
        with open(out, "a") as f:
            f.write(json.dumps(rec) + "\n")
        yt.pause()


if __name__ == "__main__":
    os.makedirs(DATA, exist_ok=True)
    {"search": search, "channels": channels, "channels-reverse": lambda: channels(True),
     "about": about, "about-reverse": lambda: about(True),
     "about-all": lambda: about(False, True), "about-all-reverse": lambda: about(True, True)}[sys.argv[1]]()
