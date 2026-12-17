"""Read YouTube's public web pages (no API, no login) politely and parse ytInitialData."""
import base64
import json
import random
import re
import subprocess
import time

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def fetch(url, tries=3):
    for k in range(tries):
        r = subprocess.run(["curl", "-sS", "-m", "40", "-A", UA, "-H", "Accept-Language: en-US,en;q=0.9",
                            "-b", "CONSENT=YES+1", "-w", "\n%{http_code}", url], capture_output=True, text=True)
        body, _, code = r.stdout.rpartition("\n")
        if code == "200" and "ytInitialData" in body:
            return body
        time.sleep(5 * (k + 1))
    raise RuntimeError(f"fetch failed {code} {url}")


def pause(a=2.0, b=4.0):
    time.sleep(random.uniform(a, b))


def initial_data(page):
    m = re.search(r"var ytInitialData = (\{.*?\});</script>", page, re.S)
    if not m:
        m = re.search(r'ytInitialData"\] = (\{.*?\});', page, re.S)
    return json.loads(m.group(1))


def walk(o, key):
    """Yield every dict stored under `key` anywhere in the JSON tree."""
    stack = [o]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            for k, v in x.items():
                if k == key:
                    yield v
                stack.append(v)
        elif isinstance(x, list):
            stack.extend(reversed(x))


def text(t):
    if not t:
        return ""
    if "simpleText" in t:
        return t["simpleText"]
    if "runs" in t:
        return "".join(r.get("text", "") for r in t["runs"])
    if "content" in t:
        return t["content"]
    return ""


def search_sp(sort_upload=True, upload=4, video_only=True):
    """Build the 'sp' filter: sort by upload date, upload date this month (4) / week (3)."""
    inner = bytes([0x08, upload]) + (bytes([0x10, 0x01]) if video_only else b"")
    raw = (bytes([0x08, 0x02]) if sort_upload else b"") + bytes([0x12, len(inner)]) + inner
    return base64.b64encode(raw).decode()


def parse_count(s):
    """'1.2K subscribers', '9.55 thousand subscribers', '3,456 views', 'No views' -> int."""
    s = (s or "").replace(",", "").strip()
    if s.lower().startswith("no "):
        return 0
    m = re.match(r"([\d.]+)\s*(K|M|B|thousand|million|billion)?\b", s, re.I)
    if not m:
        return None
    mult = {"": 1, "k": 1e3, "thousand": 1e3, "m": 1e6, "million": 1e6, "b": 1e9, "billion": 1e9}
    return int(round(float(m.group(1)) * mult[(m.group(2) or "").lower()]))


def parse_length(s):
    parts = [int(p) for p in (s or "").split(":") if p.isdigit()]
    v = 0
    for p in parts:
        v = v * 60 + p
    return v or None


def age_days(s):
    """'3 weeks ago', '2w ago', '12d ago', '3mo ago' -> (low, high) days."""
    s = (s or "").lower()
    m = re.search(r"(\d+)\s*(seconds?|minutes?|hours?|days?|weeks?|months?|years?|mo|min|s|m|h|d|w|y)\b\s*ago", s)
    if not m:
        return None
    n, u = int(m.group(1)), m.group(2)
    if u.startswith(("sec", "min", "hour")) or u in ("s", "m", "h", "min"):
        return (0, 1)
    if u.startswith("day") or u == "d":
        return (n, n + 1)
    if u.startswith("week") or u == "w":
        return (7 * n, 7 * n + 7)
    if u.startswith("mo"):
        return (30 * n, 30 * n + 30)
    return (365 * n, 365 * n + 365)
