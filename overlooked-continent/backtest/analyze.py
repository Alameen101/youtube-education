"""Analyse the backtest crawl: outcomes of channels in the North American places lane by age.

  python analyze.py            -> prints tables, writes data/results.json

Watch hours are ESTIMATED: YouTube does not publish them. Each long video's views
x min(30% of its length, 12 min). Sensitivity at 20% and 40% is reported too.
"""
import json
import math
import os
import re
import statistics as st
from datetime import date, datetime

CRAWL_DATE = date(2026, 12, 17)

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

STATES = """Alabama Alaska Arizona Arkansas California Colorado Connecticut Delaware Florida Georgia Hawaii Idaho
Illinois Indiana Iowa Kansas Kentucky Louisiana Maine Maryland Massachusetts Michigan Minnesota Mississippi Missouri
Montana Nebraska Nevada Ohio Oklahoma Oregon Pennsylvania Tennessee Texas Utah Vermont Virginia Washington
Wisconsin Wyoming""".split() + ["New Hampshire", "New Jersey", "New Mexico", "New York", "North Carolina",
                                "North Dakota", "Rhode Island", "South Carolina", "South Dakota", "West Virginia"]
PROVINCES = ["Alberta", "British Columbia", "Manitoba", "New Brunswick", "Newfoundland", "Labrador", "Nova Scotia",
             "Ontario", "Prince Edward Island", "Quebec", "Québec", "Saskatchewan", "Yukon", "Nunavut",
             "Northwest Territories"]
REGIONS = ["America", "American", "USA", "U.S.", "United States", "Canada", "Canadian", "Great Lakes",
           "Lake Superior", "Lake Michigan", "Lake Huron", "Lake Erie", "Appalachia", "Appalachian", "Midwest",
           "New England", "Rocky Mountains", "Rockies", "Yellowstone", "Yosemite", "Grand Canyon", "Death Valley",
           "Niagara", "Hudson", "Chesapeake", "Ozarks", "Great Plains", "Pacific Northwest", "Mojave", "Sierra Nevada",
           "Cascades", "Everglades", "Bonneville", "Isle Royale", "Quabbin", "Toledo", "Klondike", "Route 66",
           "Detroit", "Chicago", "Los Angeles", "San Francisco", "Seattle", "Portland", "Denver", "Phoenix",
           "Las Vegas", "Houston", "Dallas", "Austin", "Miami", "Boston", "Philadelphia", "Pittsburgh", "Cleveland",
           "St. Louis", "New Orleans", "Nashville", "Memphis", "Atlanta", "Baltimore", "Minneapolis", "Milwaukee",
           "Salt Lake", "Albuquerque", "Anchorage", "Honolulu", "Toronto", "Montreal", "Vancouver", "Calgary",
           "Edmonton", "Winnipeg", "Ottawa", "Halifax", "Manhattan", "Brooklyn", "Alcatraz", "Mount Rushmore"]
PLACE_RE = re.compile(r"\b(" + "|".join(re.escape(p) for p in STATES + PROVINCES + REGIONS) + r")\b")
US_RE = re.compile(r"(?<![A-Za-z])US(?![A-Za-z])")
HYPE = re.compile(r"\b(shocking|insane|terrifying|creepy|scientists|nobody|everything we know|changing everything|"
                  r"you won't believe|hiding|mystery|secret|we drained|banned)\b", re.I)


def is_place(title):
    return bool(PLACE_RE.search(title) or US_RE.search(title))


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - r) / d, (c + r) / d)


def load():
    rows = {}
    with open(os.path.join(DATA, "channels.jsonl")) as f:
        for line in f:
            r = json.loads(line)
            if "error" not in r:
                rows[r["channel_id"]] = r
    return list(rows.values())


def load_about():
    out = {}
    path = os.path.join(DATA, "about.jsonl")
    if os.path.exists(path):
        for line in open(path):
            r = json.loads(line)
            if r.get("joined"):
                try:
                    r["join_age"] = (CRAWL_DATE - datetime.strptime(r["joined"], "%b %d, %Y").date()).days
                except ValueError:
                    r["join_age"] = None
            out[r["channel_id"]] = r
    return out


def hours(videos, share):
    t = 0.0
    for v in videos:
        if v["views"] is not None and v["length_s"]:
            t += v["views"] * min(v["length_s"] * share, 720) / 3600
    return t


def describe(r, about=None):
    vids = [v for v in r["videos"] if (v["length_s"] or 0) >= 480 and v["age"]]
    if len(vids) < 3:
        return None
    titles = [v["title"] for v in vids]
    ascii_share = sum(sum(c.isascii() for c in t) / max(1, len(t)) > 0.95 for t in titles) / len(titles)
    place = sum(is_place(t) for t in titles) / len(titles)
    complete = len(r["videos"]) < 30
    oldest = max(v["age"] for v in vids)
    newest = min(v["age"] for v in vids)
    age = (oldest[0] + oldest[1]) / 2
    join_age = (about or {}).get("join_age")
    age_source = "first long video"
    if not complete:
        if join_age is None:
            return None
        age, age_source = join_age, "join date (upper bound)"
    span_weeks = max(1.0, (age - (newest[0] + newest[1]) / 2) / 7)
    return {
        "channel_id": r["channel_id"], "channel": r["channel"], "subs": r["subs"],
        "join_age": join_age, "age_source": age_source,
        "new_account": join_age is not None and join_age <= 365,
        "n_long": len(vids), "complete": complete, "age_days": age, "age_is_lower_bound": not complete,
        "place_share": place, "english": ascii_share >= 0.8,
        "long_views": sum(v["views"] or 0 for v in vids),
        "best_views": max(v["views"] or 0 for v in vids),
        "hours20": hours(vids, 0.20), "hours30": hours(vids, 0.30), "hours40": hours(vids, 0.40),
        "median_len_min": st.median(v["length_s"] for v in vids) / 60,
        "uploads_per_week": len(vids) / span_weeks,
        "hype_share": sum(bool(HYPE.search(t)) for t in titles) / len(titles),
        "sample_titles": titles[:3],
    }


COHORTS = [(0, 30), (31, 60), (61, 90), (91, 180), (181, 365)]


def table(chs, label):
    print(f"\n### {label}\n")
    print("| First long video | Channels | 1,000+ subs | 4,000+ est. hours | Both (old rule) | 1,000 subs + 8,000 hrs"
          " (new rule) | Under 100 subs | Best video 10K+ | Best video 50K+ |")
    print("|---|---|---|---|---|---|---|---|---|")
    out = []
    for lo, hi in COHORTS:
        c = [x for x in chs if lo <= x["age_days"] <= hi and x["subs"] is not None]
        n = len(c)

        def cell(k):
            if n == 0:
                return "–"
            a, b = wilson(k, n)
            return f"{k} ({100 * k / n:.0f}%, {100 * a:.0f}–{100 * b:.0f}%)"
        subs1k = sum(x["subs"] >= 1000 for x in c)
        h4 = sum(x["hours30"] >= 4000 for x in c)
        both = sum(x["subs"] >= 1000 and x["hours30"] >= 4000 for x in c)
        both8 = sum(x["subs"] >= 1000 and x["hours30"] >= 8000 for x in c)
        flop = sum(x["subs"] < 100 for x in c)
        b10 = sum(x["best_views"] >= 10000 for x in c)
        b50 = sum(x["best_views"] >= 50000 for x in c)
        print(f"| {lo}–{hi} days ago | {n} | {cell(subs1k)} | {cell(h4)} | {cell(both)} | {cell(both8)} | "
              f"{cell(flop)} | {cell(b10)} | {cell(b50)} |")
        out.append({"cohort": [lo, hi], "n": n, "subs1k": subs1k, "hours4k": h4, "both": both, "both8k": both8,
                    "under100": flop, "best10k": b10, "best50k": b50,
                    "both_hours20": sum(x["subs"] >= 1000 and x["hours20"] >= 4000 for x in c),
                    "both_hours40": sum(x["subs"] >= 1000 and x["hours40"] >= 4000 for x in c)})
    return out


def main():
    about = load_about()
    raw = load()
    rows = [d for d in (describe(r, about.get(r["channel_id"])) for r in raw) if d]
    lane_all = [x for x in rows if x["english"] and x["place_share"] >= 0.30]
    lane = [x for x in lane_all if x["new_account"]]
    print(f"Channels read: {len(raw)}; usable (3+ long videos, age known): {len(rows)}; in the lane (English, 30%+"
          f" titles name a US/Canada place): {len(lane_all)}; of those, accounts created in the last year: {len(lane)}"
          f" (older accounts left out: {len(lane_all) - len(lane)})")
    res = {"lane": table(lane, "North American places lane"), "all_english": table(
        [x for x in rows if x["english"] and x["new_account"]], "All English new accounts found (any topic), for comparison")}
    print("\nSensitivity (lane): channels with 1,000 subs and estimated 4,000 hours if viewers watch 20% / 30% / 40%"
          " of each video:")
    for c in res["lane"]:
        if c["n"]:
            print(f"- {c['cohort'][0]}–{c['cohort'][1]} days: {c['both_hours20']} / {c['both']} / {c['both_hours40']}"
                  f" of {c['n']}")

    # what separates winners from the rest (lane, 31-365 days)
    pool = [x for x in lane if 31 <= x["age_days"] <= 365 and x["subs"] is not None]
    win = [x for x in pool if x["best_views"] >= 50000 or x["subs"] >= 1000]
    rest = [x for x in pool if x not in win]
    print(f"\n### Winners vs the rest (lane, first video 31–365 days ago): {len(win)} vs {len(rest)}\n")
    print("| Measure (median) | Winners | Rest |")
    print("|---|---|---|")
    for k, lab in [("n_long", "Long videos"), ("median_len_min", "Video length (min)"),
                   ("uploads_per_week", "Long uploads per week"), ("hype_share", "Titles with hype words"),
                   ("place_share", "Titles naming a place"), ("subs", "Subscribers"), ("long_views", "Long views")]:
        f = (lambda v: f"{v:.0%}") if "share" in k else (lambda v: f"{v:,.1f}" if v < 100 else f"{v:,.0f}")
        mw = st.median(x[k] for x in win) if win else float("nan")
        mr = st.median(x[k] for x in rest) if rest else float("nan")
        print(f"| {lab} | {f(mw)} | {f(mr)} |")
    subs_per_1k = [1000 * x["subs"] / x["long_views"] for x in pool if x["long_views"] >= 5000]
    if subs_per_1k:
        print(f"\nSubscribers per 1,000 long views (channels with 5K+ views, n={len(subs_per_1k)}): median "
              f"{st.median(subs_per_1k):.1f}, middle half {st.quantiles(subs_per_1k, n=4)[0]:.1f}–"
              f"{st.quantiles(subs_per_1k, n=4)[2]:.1f}")
    print("\nTop young channels in the lane:")
    for x in sorted([x for x in lane if x["age_days"] <= 180], key=lambda x: -(x["subs"] or 0))[:12]:
        print(f"- {x['channel']}: {x['subs']} subs, {x['n_long']} long videos, best {x['best_views']:,}, "
              f"~{x['age_days']:.0f} days ({x['age_source']}), joined {x['join_age']} days ago; e.g. {x['sample_titles'][0]!r}")
    # pace: subscribers per day since the first long video
    young_pool = [x for x in lane if 14 <= x["age_days"] <= 180 and x["subs"] is not None]
    if young_pool:
        rates = sorted(x["subs"] / x["age_days"] for x in young_pool)
        n = len(young_pool)
        print(f"\n### Pace (lane, first video 14–180 days ago, n={n})\n")
        print("| Subscribers per day so far | Channels | Meaning |")
        print("|---|---|---|")
        for lo, hi, meaning in [(0, 1, "under 1 a day: 1,000 subs would take 3+ years"),
                                (1, 5.5, "1–5 a day: 1,000 subs in 6 months to 3 years"),
                                (5.5, 11.1, "5–11 a day: 1,000 subs in 3–6 months"),
                                (11.1, 33.3, "11–33 a day: 1,000 subs in 1–3 months"),
                                (33.3, 1e9, "33+ a day: 1,000 subs inside a month")]:
            k = sum(lo <= r < hi for r in rates)
            a, b = wilson(k, n)
            print(f"| {lo:g}–{hi:g} | {k} ({100 * k / n:.0f}%, {100 * a:.0f}–{100 * b:.0f}%) | {meaning} |")
        res["pace"] = {"n": n, "median_subs_per_day": st.median(rates)}
        print(f"\nMedian: {st.median(rates):.2f} subscribers a day.")
    res["winners"] = len(win)
    res["rest"] = len(rest)
    with open(os.path.join(DATA, "results.json"), "w") as f:
        json.dump({"summary": res, "lane_channels": lane}, f, indent=1)


if __name__ == "__main__":
    main()
