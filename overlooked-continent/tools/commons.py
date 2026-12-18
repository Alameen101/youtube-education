"""Find and download freely licensed pictures from Wikimedia Commons, with credits.

  python commons.py list "Category:Isle Royale National Park" out.json [depth]
  python commons.py fetch out.json DEST_DIR [width]

Only public domain, CC0 and CC BY files are kept (no share-alike, no non-commercial).
One request at a time with pauses, per Wikimedia's API etiquette.
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse

API = "https://commons.wikimedia.org/w/api.php"
UA = "OverlookedContinentBot/1.0 (educational documentary; low volume)"
OK = re.compile(r"^(public domain|pd|cc0|cc by \d|cc-by-\d|cc by \d\.\d|cc-by \d)", re.I)


def get(params):
    url = API + "?" + urllib.parse.urlencode({**params, "format": "json"})
    for k in range(6):
        r = subprocess.run(["curl", "-sS", "-m", "60", "-A", UA, url], capture_output=True, text=True)
        try:
            d = json.loads(r.stdout)
        except json.JSONDecodeError:
            time.sleep(10 * (k + 1))
            continue
        if "error" in d:
            time.sleep(15 * (k + 1))
            continue
        return d
    raise RuntimeError("Commons API failed: " + r.stdout[:200])


def members(cat, depth):
    files, cats, seen = [], [cat], set()
    for level in range(depth + 1):
        nxt = []
        for c in cats:
            if c in seen:
                continue
            seen.add(c)
            cont = {}
            while True:
                d = get({"action": "query", "list": "categorymembers", "cmtitle": c, "cmlimit": "500",
                         "cmtype": "file|subcat", **cont})
                for m in d["query"]["categorymembers"]:
                    (nxt if m["ns"] == 14 else files).append(m["title"])
                time.sleep(1.5)
                if "continue" not in d:
                    break
                cont = d["continue"]
        cats = nxt
    return sorted(set(files))


def info(titles):
    out = []
    for i in range(0, len(titles), 40):
        d = get({"action": "query", "prop": "imageinfo", "titles": "|".join(titles[i:i + 40]),
                 "iiprop": "url|size|extmetadata|mime", "iiurlwidth": "1920"})
        for p in d["query"]["pages"].values():
            ii = (p.get("imageinfo") or [{}])[0]
            md = ii.get("extmetadata", {})
            val = lambda k: re.sub(r"<[^>]+>", "", md.get(k, {}).get("value", "")).strip()
            out.append({"title": p["title"], "url": ii.get("thumburl") or ii.get("url"),
                        "page": ii.get("descriptionurl"), "w": ii.get("width"), "h": ii.get("height"),
                        "mime": ii.get("mime"), "license": val("LicenseShortName"), "artist": val("Artist"),
                        "desc": val("ImageDescription")[:200], "date": val("DateTimeOriginal")[:40]})
        time.sleep(1.5)
    return out


if __name__ == "__main__":
    if sys.argv[1] == "list":
        depth = int(sys.argv[4]) if len(sys.argv) > 4 else 1
        titles = members(sys.argv[2], depth)
        rows = [r for r in info(titles) if r["mime"] in ("image/jpeg", "image/png", "image/tiff")]
        keep = [r for r in rows if OK.match(r["license"] or "") and "sa" not in (r["license"] or "").lower()
                and (r["w"] or 0) >= 1200]
        json.dump(keep, open(sys.argv[3], "w"), indent=1)
        print(f"{len(titles)} files, {len(rows)} images, {len(keep)} usable (PD/CC0/CC BY, 1200px+)")
    elif sys.argv[1] == "fetch":
        rows = json.load(open(sys.argv[2]))
        os.makedirs(sys.argv[3], exist_ok=True)
        for r in rows:
            name = re.sub(r"[^\w.-]+", "_", r["title"].replace("File:", ""))[:90]
            dest = os.path.join(sys.argv[3], name if name.lower().endswith((".jpg", ".jpeg", ".png")) else name + ".jpg")
            if not os.path.exists(dest):
                subprocess.run(["curl", "-sS", "-m", "120", "-A", UA, "-o", dest, r["url"]], check=False)
                time.sleep(1.5)
            r["file"] = os.path.basename(dest)
        json.dump(rows, open(sys.argv[2], "w"), indent=1)
        print("downloaded", len(rows))


def search(query, limit=40):
    d = get({"action": "query", "list": "search", "srsearch": query, "srnamespace": "6", "srlimit": str(limit)})
    time.sleep(1.5)
    return [r["title"] for r in d["query"]["search"]]


if __name__ == "__main__" and sys.argv[1] == "search":
    # python commons.py search out.json "query one" "query two" ...
    titles, by_q = [], {}
    for q in sys.argv[3:]:
        t = search(q)
        by_q[q] = t
        titles += t
    rows = [r for r in info(sorted(set(titles))) if r["mime"] in ("image/jpeg", "image/png", "image/tiff")]
    keep = [r for r in rows if OK.match(r["license"] or "") and "sa" not in (r["license"] or "").lower()
            and (r["w"] or 0) >= 1200]
    for r in keep:
        r["queries"] = [q for q, t in by_q.items() if r["title"] in t]
    json.dump(keep, open(sys.argv[2], "w"), indent=1)
    print(f"{len(set(titles))} found, {len(keep)} usable")
