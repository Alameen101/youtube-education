"""Build the finished video from your voice recordings.

Put one recording per ## section of script.txt in the episode's audio/ folder,
named so they sort in order (01-welcome.m4a, 02-key-words.m4a, ...). Any format
your phone makes works (m4a, mp3, wav). Then run:

  python tools/build_video.py episodes/01-the-wrong-train

You get, in the episode's output/ folder:
  video.mp4      the finished 1080p video
  subtitles.srt  exact English subtitles to upload to YouTube
  chapters.txt   chapter times to paste into the description

How the timing works: in every section, each line of the script must be
followed by a short pause (about one second). The tool finds the pauses in
your recording and shows each line while you say it. Extra pauses in the
middle of a line are fine.

Options:
  --preview 20   only make the first 20 lines (quick check, no audio needed)
  --audio FILE   one recording for the whole episode instead of a folder
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import common as C  # noqa: E402
import frames  # noqa: E402
import scenes  # noqa: E402

AUDIO_EXT = (".m4a", ".mp3", ".wav", ".aac", ".ogg", ".opus", ".flac", ".webm", ".mp4", ".3gp", ".amr")
RATE = 16000      # analysis sample rate
HOP = 0.02        # 20 ms analysis frames


# ------------------------------------------------------------------ audio analysis
def load_pcm(path):
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(out, np.int16).astype(np.float32) / 32768.0


def find_pauses(pcm, min_pause=0.30):
    """Return (pauses, duration). A pause is (start, end) in seconds."""
    n = int(RATE * HOP)
    frames_ = len(pcm) // n
    if frames_ == 0:
        return [], len(pcm) / RATE
    rms = np.sqrt(np.mean(pcm[: frames_ * n].reshape(frames_, n) ** 2, axis=1) + 1e-12)
    db = 20 * np.log10(rms)
    db = np.convolve(db, np.ones(3) / 3, mode="same")
    floor, loud = np.percentile(db, 8), np.percentile(db, 92)
    thresh = floor + 0.30 * (loud - floor)
    quiet = db < thresh
    pauses, start = [], None
    for i, q in enumerate(np.append(quiet, False)):
        if q and start is None:
            start = i
        elif not q and start is not None:
            if (i - start) * HOP >= min_pause:
                pauses.append((start * HOP, i * HOP))
            start = None
    return pauses, len(pcm) / RATE


def align(captions, pauses, duration):
    """Choose one pause between each pair of lines. Returns start times.

    Lines get speaking time in proportion to their length; then a dynamic
    programme picks, in order, the pause closest to each expected boundary.
    Pauses in the middle of a line are skipped at no cost.
    """
    n = len(captions)
    if n == 0:
        return []
    lead = pauses[0][1] if pauses and pauses[0][0] <= 0.05 else 0.0
    tail = pauses[-1][0] if pauses and pauses[-1][1] >= duration - 0.05 else duration
    inner = [p for p in pauses if p[0] > lead + 0.05 and p[1] < tail - 0.05]
    speech_total = (tail - lead) - sum(b - a for a, b in inner)
    weights = np.array([len(c.plain) + 12 for c in captions], float)   # +12: each line has a fixed cost
    cum = np.cumsum(weights)[:-1] / weights.sum() * speech_total

    def speech_to_time(s):
        t, left = lead, s
        for a, b in inner:
            if a - t >= left:
                return t + left
            left -= a - t
            t = b
        return t + left

    expected = [speech_to_time(s) for s in cum]       # n - 1 boundaries
    mids = [(a + b) / 2 for a, b in inner]
    lengths = [b - a for a, b in inner]
    m, k = len(mids), len(expected)
    MISS = 4.0
    INF = float("inf")
    # dp[i][j]: cost after placing i boundaries using the first j pauses
    dp = np.full((k + 1, m + 1), INF)
    choice = np.zeros((k + 1, m + 1), np.int8)       # 0 skip pause, 1 use pause, 2 no pause for boundary
    dp[0, :] = 0
    for i in range(1, k + 1):
        dp[i, 0] = dp[i - 1, 0] + MISS
        choice[i, 0] = 2
        e = expected[i - 1]
        for j in range(1, m + 1):
            # longer pauses are more likely to be real sentence ends
            use = dp[i - 1, j - 1] + abs(mids[j - 1] - e) - min(0.6, lengths[j - 1] * 0.4)
            skip = dp[i, j - 1]
            miss = dp[i - 1, j] + MISS
            best = min(use, skip, miss)
            dp[i, j] = best
            choice[i, j] = 1 if best == use else (0 if best == skip else 2)
    bounds = [None] * k
    i, j = k, m
    while i > 0:
        c = choice[i, j]
        if c == 1:
            bounds[i - 1] = mids[j - 1]
            i, j = i - 1, j - 1
        elif c == 0:
            j -= 1
        else:
            bounds[i - 1] = expected[i - 1]
            i -= 1
    starts = [0.0] + bounds
    for x in range(1, len(starts)):                    # keep strictly increasing
        starts[x] = max(starts[x], starts[x - 1] + 0.3)
    return starts


# ------------------------------------------------------------------ outputs
def fmt_srt(t):
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def fmt_ch(t):
    t = int(t)
    return f"{t // 3600}:{t // 60 % 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60}:{t % 60:02d}"


def audio_files(ep_dir, single):
    if single:
        return [single]
    folder = os.path.join(ep_dir, "audio")
    if not os.path.isdir(folder):
        sys.exit(f"No audio folder: {folder}\nPut your recordings there, one per ## section.")
    files = sorted(os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith(AUDIO_EXT))
    if not files:
        sys.exit(f"No recordings found in {folder}")
    return files


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("episode")
    ap.add_argument("--audio", help="one recording for the whole episode")
    ap.add_argument("--preview", type=int, default=0, help="only render the first N lines as pictures")
    ap.add_argument("--out", help="output folder (default: <episode>/output)")
    args = ap.parse_args()

    ep_dir = args.episode
    ep = C.load_episode(ep_dir)
    sections = C.parse_script(os.path.join(ep_dir, "script.txt"))
    out_dir = args.out or os.path.join(ep_dir, "output")
    os.makedirs(out_dir, exist_ok=True)
    scene_path = os.path.join(ep_dir, "art", "scene.png")
    if os.path.exists(scene_path):
        from PIL import Image
        scene = Image.open(scene_path)
    else:
        scene = scenes.SCENES[ep["scene"]]()
    fm = frames.FrameMaker(scene, ep)
    all_caps = [c for s in sections for c in s.captions]

    if args.preview:
        for i, c in enumerate(all_caps[: args.preview]):
            fm.frame(c, all_caps[i - 1] if i else None, i / len(all_caps)).save(
                os.path.join(out_dir, f"preview-{i + 1:03d}.jpg"), quality=90)
        print(f"Saved {min(args.preview, len(all_caps))} preview pictures in {out_dir}")
        return

    files = audio_files(ep_dir, args.audio)
    groups = [sections] if args.audio else [[s] for s in sections]
    if not args.audio and len(files) != len(sections):
        names = "\n".join(f"  {i + 1:02d}. {s.title}" for i, s in enumerate(sections))
        sys.exit(f"Found {len(files)} recordings but the script has {len(sections)} sections:\n{names}\n"
                 "Record one file per section, or use --audio for a single file.")

    # ---- timing
    timeline = []      # (start, end, caption)
    chapters = []
    offset = 0.0
    for path, group in zip(files, groups):
        pcm = load_pcm(path)
        pauses, dur = find_pauses(pcm)
        caps = [c for s in group for c in s.captions]
        starts = align(caps, pauses, dur)
        ends = starts[1:] + [dur]
        for s in group:
            first = caps.index(s.captions[0]) if s.captions else 0
            chapters.append((offset + starts[first], s.title))
        for st, en, c in zip(starts, ends, caps):
            timeline.append((offset + st, offset + en, c))
        print(f"  {os.path.basename(path)}: {dur / 60:.1f} min, {len(caps)} lines, {len(pauses)} pauses found")
        offset += dur
    total = offset

    # ---- subtitles and chapters
    with open(os.path.join(out_dir, "subtitles.srt"), "w", encoding="utf-8") as f:
        for i, (st, en, c) in enumerate(timeline, 1):
            f.write(f"{i}\n{fmt_srt(st)} --> {fmt_srt(max(st + 0.5, en - 0.15))}\n{c.plain}\n\n")
    with open(os.path.join(out_dir, "chapters.txt"), "w", encoding="utf-8") as f:
        for t, title in chapters:
            f.write(f"{fmt_ch(0 if t < 1 else t)} {title}\n")

    # ---- frames + video
    tmp = tempfile.mkdtemp(prefix="sesv-")
    try:
        listing = []
        for i, (st, en, c) in enumerate(timeline):
            p = os.path.join(tmp, f"f{i:05d}.jpg")
            fm.frame(c, timeline[i - 1][2] if i else None, st / total).save(p, quality=93)
            listing.append(f"file '{p}'\nduration {en - st:.3f}\n")
        listing.append(f"file '{os.path.join(tmp, f'f{len(timeline) - 1:05d}.jpg')}'\n")
        lst = os.path.join(tmp, "frames.txt")
        with open(lst, "w") as f:
            f.writelines(listing)
        audio = os.path.join(tmp, "audio.m4a")
        cmd = ["ffmpeg", "-y", "-v", "error"]
        for p in files:
            cmd += ["-i", p]
        cmd += ["-filter_complex", "".join(f"[{i}:a]" for i in range(len(files))) +
                f"concat=n={len(files)}:v=0:a=1,aresample=48000[a]", "-map", "[a]", "-c:a", "aac", "-b:a", "192k", audio]
        subprocess.run(cmd, check=True)
        video = os.path.join(out_dir, "video.mp4")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-i", audio,
                        "-vf", "fps=25,format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-tune", "stillimage",
                        "-crf", "20", "-c:a", "copy", "-shortest", "-movflags", "+faststart", video], check=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"Done: {total / 60:.1f} minutes. Files in {out_dir}: video.mp4, subtitles.srt, chapters.txt")


if __name__ == "__main__":
    main()
