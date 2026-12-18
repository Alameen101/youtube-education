"""Build an Overlooked Continent documentary from six voiceover parts, a shot list and media.

  python tools/build_doc_video.py videos/01-isle-royale            # full build
  python tools/build_doc_video.py videos/01-isle-royale --part 01  # one part only (check)

Episode folder:
  audio/01.mp3 ... 06.mp3        voiceover parts
  voiceover_parts/NN - *.txt     the text of each part (for timing and subtitles)
  shots.json                     [sentence, asset] per part
  media/img, media/nps, media/gfx and their credits

Output in <episode>/output: video.mp4, subtitles.en.srt, chapters.txt, credits.txt
"""
import argparse
import glob
import json
import math
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "english-channel", "tools"))
from build_video import align, find_pauses, load_pcm  # noqa: E402  (pause detection + sentence alignment)

W, H = 1920, 1080
FPS = 30
XF = 0.5           # crossfade length, seconds
LEAD = 1.6         # chapter card before parts 2-6
TAIL = 0.5         # breath after each part
END_HOLD = 8.0     # end card after the last part (YouTube end screen needs 5-20 s)
FONT = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"
ON_SCREEN_CREDITS = False   # credits go in the video description instead (required for CC BY photos)


class Sent:
    def __init__(self, text):
        self.text = text
        self.plain = text


def sentences(text):
    t = re.sub(r"\s+", " ", text.strip())
    return [s for s in re.split(r'(?<=[.!?])\s+(?=[A-Z"])', t) if s]


def dur(path):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                                capture_output=True, text=True).stdout)


# ------------------------------------------------------------------ credits
def load_credits(ep):
    cred = {}
    sel = os.path.join(ep, "media", "selected.json")
    if os.path.exists(sel):
        for r in json.load(open(sel)):
            artist = re.sub(r"\s+", " ", r.get("artist") or "").strip()
            artist = re.sub(r" from [A-Z][\w ,.-]+$", "", artist)
            artist = artist.replace("National Park Service Digital Image Archives", "NPS").strip(" ;,")
            if not artist or "unknown" in artist.lower():
                artist = "Wikimedia Commons"
            lic = r.get("license") or ""
            short = "" if lic.lower().startswith(("public", "pd")) else f" ({lic})"
            cred[f"img:{r["key"]}"] = {"line": f"Image: {artist[:60]}{short}", "title": r["title"][5:],
                                       "page": r.get("page"), "license": lic, "artist": artist}
    npsc = os.path.join(ep, "media", "nps", "credits.json")
    if os.path.exists(npsc):
        for r in json.load(open(npsc)):
            cred[f"nps:{r["file"]}"] = {"line": f"Image: {r["credit"]}", "title": r["desc"], "page": r["source"],
                                        "license": r["license"], "artist": r["credit"]}
    return cred


def asset_path(ep, asset):
    kind, name = asset.split(":", 1)
    if kind == "img":
        return os.path.join(ep, "media", "img", name + ".jpg")
    if kind == "nps":
        return os.path.join(ep, "media", "nps", name)
    return os.path.join(ep, "media", "gfx", name + ".png")


# ------------------------------------------------------------------ stills
def make_still(src, out, credit=None, graphic=False, scale=2):
    """Write a (W*scale x H*scale) still: cover-crop for good landscape photos, framed otherwise."""
    SW, SH = W * scale, H * scale
    im = Image.open(src).convert("RGB")
    ar = im.width / im.height
    if graphic:
        canvas = im.resize((SW, SH), Image.LANCZOS)
    elif 1.2 <= ar <= 2.2 and im.width >= 1400:
        if ar > W / H:
            nw = int(im.height * W / H)
            x0 = (im.width - nw) // 2
            im = im.crop((x0, 0, x0 + nw, im.height))
        else:
            nh = int(im.width * H / W)
            y0 = int((im.height - nh) * 0.45)
            im = im.crop((0, y0, im.width, y0 + nh))
        canvas = im.resize((SW, SH), Image.LANCZOS)
    else:
        bg = im.copy()
        bar = bg.width / bg.height
        if bar > W / H:
            nw = int(bg.height * W / H)
            bg = bg.crop(((bg.width - nw) // 2, 0, (bg.width + nw) // 2, bg.height))
        else:
            nh = int(bg.width * H / W)
            bg = bg.crop((0, (bg.height - nh) // 2, bg.width, (bg.height + nh) // 2))
        bg = bg.resize((SW // 4, SH // 4)).filter(ImageFilter.GaussianBlur(18)).resize((SW, SH))
        bg = Image.blend(bg, Image.new("RGB", bg.size, (10, 16, 24)), 0.55)
        fg = im.copy()
        fg.thumbnail((int(SW * 0.86), int(SH * 0.86)), Image.LANCZOS)
        if fg.width < SW * 0.45 and fg.height < SH * 0.6:     # tiny source: enlarge a little
            k = min(SW * 0.6 / fg.width, SH * 0.75 / fg.height)
            fg = fg.resize((int(fg.width * k), int(fg.height * k)), Image.LANCZOS)
        x, y = (SW - fg.width) // 2, (SH - fg.height) // 2
        sh = Image.new("L", bg.size, 0)
        ImageDraw.Draw(sh).rectangle((x + 20, y + 30, x + fg.width + 20, y + fg.height + 30), fill=170)
        bg.paste(Image.new("RGB", bg.size, (0, 0, 0)), (0, 0), sh.filter(ImageFilter.GaussianBlur(40)))
        bg.paste(fg, (x, y))
        canvas = bg
    if credit:
        d = ImageDraw.Draw(canvas)
        f = ImageFont.truetype(FONT, 22 * scale)
        tx, ty = 110 * scale, SH - 100 * scale
        d.text((tx, ty), credit, font=f, fill=(235, 235, 235), stroke_width=3 * scale // 2, stroke_fill=(0, 0, 0))
    canvas.save(out, quality=93)


# ------------------------------------------------------------------ motion clips
MOTIONS = ["in", "right", "out", "left", "in", "up"]


def render_clip(still, out, seconds, motion, graphic=False):
    n = max(2, int(round(seconds * FPS)))
    amt = 0.035 if graphic else 0.08
    if motion == "in":
        z, x, y = f"1+{amt}*on/{n}", "iw/2-iw/zoom/2", "ih/2-ih/zoom/2"
    elif motion == "out":
        z, x, y = f"{1 + amt}-{amt}*on/{n}", "iw/2-iw/zoom/2", "ih/2-ih/zoom/2"
    elif motion == "right":
        z, x, y = f"{1 + amt}", f"(iw-iw/zoom)*on/{n}", "ih/2-ih/zoom/2"
    elif motion == "left":
        z, x, y = f"{1 + amt}", f"(iw-iw/zoom)*(1-on/{n})", "ih/2-ih/zoom/2"
    else:  # up
        z, x, y = f"{1 + amt}", "iw/2-iw/zoom/2", f"(ih-ih/zoom)*(1-on/{n})"
    vf = f"zoompan=z='{z}':x='{x}':y='{y}':d={n}:s={W}x{H}:fps={FPS},format=yuv420p"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-framerate", str(FPS), "-i", still, "-vf", vf,
                    "-frames:v", str(n), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-threads", "2",
                    out], check=True)


def xfade_chain(clips, lengths, out):
    """Join clips with crossfades. lengths[i] is how long clip i owns the screen (without the overlap)."""
    if len(clips) == 1:
        shutil.copy(clips[0], out)
        return
    inputs, filt, prev, off = [], [], "[0:v]", 0.0
    for c in clips:
        inputs += ["-i", c]
    for i in range(1, len(clips)):
        off += lengths[i - 1]
        lab = f"[v{i}]"
        filt.append(f"{prev}[{i}:v]xfade=transition=fade:duration={XF}:offset={off:.3f}{lab}")
        prev = lab
    subprocess.run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", ";".join(filt), "-map", prev,
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-r", str(FPS), out], check=True)


# ------------------------------------------------------------------ main
def build(ep, only=None):
    shots_all = json.load(open(os.path.join(ep, "shots.json")))
    credits = load_credits(ep)
    out_dir = os.path.join(ep, "output")
    work = os.path.join(out_dir, "work")
    os.makedirs(work, exist_ok=True)
    parts = sorted(k for k in shots_all if not k.startswith("_"))
    if only:
        parts = [p for p in parts if p in only]

    timeline = []       # (part, start, end, sentence) in video time
    chapter_times = []
    part_videos, part_audio = [], []
    used_assets = []
    t_video = 0.0
    for pi, part in enumerate(parts):
        text = open(glob.glob(os.path.join(ep, "voiceover_parts", f"{part} - *.txt"))[0]).read()
        title = os.path.basename(glob.glob(os.path.join(ep, "voiceover_parts", f"{part} - *.txt"))[0])[5:-4]
        sents = sentences(text)
        apath = os.path.join(ep, "audio", f"{part}.mp3")
        pcm = load_pcm(apath)
        pauses, adur = find_pauses(pcm)
        starts = align([Sent(s) for s in sents], pauses, adur)
        lead = LEAD if part != "01" else 0.0
        tail = END_HOLD if part == parts[-1] and part == "06" else TAIL
        plen = lead + adur + tail
        s_times = [lead + st for st in starts]
        ends = s_times[1:] + [lead + adur]
        for st, en, s in zip(s_times, ends, sents):
            timeline.append((part, t_video + st, t_video + en, s))
        chapter_times.append((t_video, title if part != "01" else "Only two left"))

        # shot boundaries
        shots = shots_all[part]
        bounds = []
        for k, (si, asset) in enumerate(shots):
            if si == -1:
                t0 = 0.0
            else:
                i = int(math.floor(si))
                frac = si - i
                t0 = s_times[i] + frac * (ends[i] - s_times[i])
                if k == 0:
                    t0 = 0.0
            bounds.append(t0)
        if shots[0][0] == -1 and len(bounds) > 1:
            bounds[1] = max(bounds[1], lead - 0.2)
        lengths = [b - a for a, b in zip(bounds, bounds[1:] + [plen])]

        # split very long photo shots into two moves
        jobs = []
        for k, ((si, asset), L) in enumerate(zip(shots, lengths)):
            graphic = asset.startswith("gfx:")
            if not graphic and L > 12:
                jobs.append((asset, L / 2, graphic))
                jobs.append((asset, L / 2, graphic))
            else:
                jobs.append((asset, L, graphic))

        def prep(j):
            idx, (asset, L, graphic) = j
            still = os.path.join(work, f"{part}_{idx:03d}.jpg")
            clip = os.path.join(work, f"{part}_{idx:03d}.mp4")
            make_still(asset_path(ep, asset), still, None if graphic or not ON_SCREEN_CREDITS else credits.get(asset, {}).get("line"), graphic)
            motion = MOTIONS[(idx + pi) % len(MOTIONS)]
            extra = XF if idx < len(jobs) - 1 else 0.0
            render_clip(still, clip, L + extra, motion, graphic)
            return clip

        with ThreadPoolExecutor(4) as ex:
            clips = list(ex.map(prep, enumerate(jobs)))
        used_assets += [a for a, _, _ in jobs]
        pv = os.path.join(work, f"part_{part}.mp4")
        xfade_chain(clips, [L for _, L, _ in jobs], pv)
        part_videos.append(pv)

        pa = os.path.join(work, f"part_{part}.wav")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", apath, "-af",
                        f"adelay={int(lead * 1000)}:all=1,apad=whole_dur={plen:.3f}", "-ar", "48000", "-ac", "2", pa],
                       check=True)
        part_audio.append(pa)
        print(f"part {part}: {plen:.1f}s, {len(sents)} sentences, {len(jobs)} shots", flush=True)
        t_video += plen

    # ---- join parts, mix audio
    lst = os.path.join(work, "parts.txt")
    with open(lst, "w") as f:
        for pv in part_videos:
            f.write(f"file '{os.path.abspath(pv)}'\n")
    vid = os.path.join(work, "video_only.mp4")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", vid],
                   check=True)
    aud = os.path.join(work, "audio.m4a")
    ins = []
    for a in part_audio:
        ins += ["-i", a]
    n = len(part_audio)
    subprocess.run(["ffmpeg", "-y", "-v", "error", *ins, "-filter_complex",
                    "".join(f"[{i}:a]" for i in range(n)) + f"concat=n={n}:v=0:a=1,"
                    "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]", "-map", "[a]", "-c:a", "aac", "-b:a", "192k",
                    aud], check=True)
    final = os.path.join(out_dir, "video.mp4" if not only else f"preview_{'_'.join(parts)}.mp4")
    total = t_video
    # two-pass encode at about 2.6 Mbit/s keeps a 15-minute video near 300 MB (under 400 MB to send)
    vf = f"fade=t=in:st=0:d=0.6,fade=t=out:st={total - 1.2:.2f}:d=1.2"
    plog = os.path.join(work, "x264")
    common = ["-vf", vf, "-c:v", "libx264", "-preset", "medium", "-b:v", "2600k", "-tune", "stillimage",
              "-pix_fmt", "yuv420p", "-passlogfile", plog]
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", vid, *common, "-pass", "1", "-an", "-f", "null", "/dev/null"],
                   check=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", vid, "-i", aud, "-map", "0:v", "-map", "1:a", *common,
                    "-pass", "2", "-c:a", "copy", "-t", f"{total:.2f}", "-movflags", "+faststart", final], check=True)

    # ---- subtitles, chapters, credits
    def fmt(t):
        ms = int(round(t * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"

    cues = []
    for part, st, en, s in timeline:
        chunks, cur = [], ""
        for w in s.split():
            if len(cur) + len(w) + 1 > 84 and cur:
                chunks.append(cur)
                cur = w
            else:
                cur = (cur + " " + w).strip()
        chunks.append(cur)
        span = max(0.5, en - st - 0.1)
        tot = sum(len(c) for c in chunks)
        t = st
        for c in chunks:
            d = span * len(c) / tot
            cues.append((t, t + d, c))
            t += d
    with open(os.path.join(out_dir, "subtitles.en.srt"), "w") as f:
        for i, (a, b, c) in enumerate(cues, 1):
            f.write(f"{i}\n{fmt(a)} --> {fmt(b)}\n{c}\n\n")
    with open(os.path.join(out_dir, "chapters.txt"), "w") as f:
        for t, name in chapter_times:
            s = int(t)
            f.write(f"{s // 60}:{s % 60:02d} {name}\n")
    seen, lines = set(), []
    for a in used_assets:
        if a in seen or a.startswith("gfx:"):
            continue
        seen.add(a)
        c = credits.get(a)
        if c:
            lines.append(f"- {c['title']}: {c['artist']}, {c['license']}. {c.get('page') or ''}".strip())
    lines.append("- Maps and graphics: Overlooked Continent (coastlines: GSHHG via basemap).")
    open(os.path.join(out_dir, "credits.txt"), "w").write("\n".join(lines) + "\n")
    print(f"DONE {final}: {total / 60:.1f} min", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("episode")
    ap.add_argument("--part", nargs="*")
    a = ap.parse_args()
    build(a.episode, a.part)
