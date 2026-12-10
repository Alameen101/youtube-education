"""Shared settings and helpers: brand, fonts, script parsing, text drawing."""
import json
import os
import re
from dataclasses import dataclass, field

from PIL import ImageFont

# ---------------------------------------------------------------- brand
CHANNEL_NAME = "Slow English Stories"
CHANNEL_TAGLINE = "Easy stories, read slowly and clearly"
UPLOAD_DAYS = "Mon · Wed · Fri"

INK = (31, 41, 51)          # main text
MUTED = (128, 134, 145)     # previous sentence
ACCENT = (192, 57, 43)      # key words, progress bar (train red)
SPEAKER_B = (36, 99, 168)   # second speaker (AI voice) in conversations
NAVY = (24, 44, 72)
CREAM = (250, 246, 238)
GOLD = (245, 190, 66)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

_FONT_DIRS = ["/usr/share/fonts/opentype/inter", "/usr/share/fonts/truetype/dejavu"]
_FONT_FILES = {
    "regular": ["Inter-Regular.otf", "DejaVuSans.ttf"],
    "medium": ["Inter-Medium.otf", "DejaVuSans.ttf"],
    "semibold": ["Inter-SemiBold.otf", "DejaVuSans-Bold.ttf"],
    "bold": ["Inter-Bold.otf", "DejaVuSans-Bold.ttf"],
    "black": ["Inter-Black.otf", "Inter-ExtraBold.otf", "DejaVuSans-Bold.ttf"],
}


def font(weight, size):
    for name in _FONT_FILES[weight]:
        for d in _FONT_DIRS:
            p = os.path.join(d, name)
            if os.path.exists(p):
                return ImageFont.truetype(p, int(size))
    return ImageFont.load_default(int(size))


# ---------------------------------------------------------------- episodes
def load_episode(ep_dir):
    with open(os.path.join(ep_dir, "episode.json")) as f:
        return json.load(f)


@dataclass
class Caption:
    text: str            # with *stars* kept for highlighting
    section: str
    speaker: str = "A"   # A = host (your voice), B = second speaker (AI voice)

    @property
    def plain(self):
        return self.text.replace("*", "")


@dataclass
class Section:
    title: str
    captions: list = field(default_factory=list)


def parse_script(path):
    """Read a script.txt into sections of captions.

    Lines starting with '#' or '>' are notes, '[...]' lines are directions for
    the reader ('[repeat: Name]' copies another section's lines), 'B: ...'
    marks a line for the second speaker, every other line is one caption.
    """
    sections = []
    with open(path, encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith(">"):
                continue
            if line.startswith("## "):
                sections.append(Section(line[3:].strip()))
                continue
            if line.startswith("#"):
                continue
            if not sections:
                raise ValueError(f"Line before the first '## Section': {line!r}")
            sec = sections[-1]
            m = re.fullmatch(r"\[repeat:\s*(.+?)\]", line)
            if m:
                src = next((s for s in sections if s.title == m.group(1)), None)
                if src is None:
                    raise ValueError(f"Unknown section in {line!r}")
                sec.captions += [Caption(c.text, sec.title, c.speaker) for c in src.captions]
                continue
            if line.startswith("["):
                continue
            speaker = "A"
            m = re.match(r"([AB]):\s*(.*)", line)
            if m:
                speaker, line = m.group(1), m.group(2)
            sec.captions.append(Caption(line, sec.title, speaker))
    return sections


def estimate_minutes(sections, slow_wpm=95, fast_wpm=120, gap=0.9):
    total = 0.0
    for s in sections:
        words = sum(len(c.plain.split()) for c in s.captions)
        wpm = fast_wpm if "Again" in s.title else slow_wpm
        total += words / wpm * 60 + gap * len(s.captions)
    return total / 60


# ---------------------------------------------------------------- text
def tokens(text):
    """Split '*key* words' into [(word, highlighted), ...]."""
    out = []
    for i, part in enumerate(re.split(r"(\*[^*]+\*)", text)):
        hl = part.startswith("*") and part.endswith("*") and len(part) > 1
        part = part.strip("*") if hl else part
        for w in part.split():
            out.append((w, hl))
    # attach punctuation that followed a highlighted word ("*cows*." -> "cows.")
    merged = []
    for w, hl in out:
        if merged and re.fullmatch(r"[.,!?;:'\"]+", w):
            pw, phl = merged[-1]
            merged[-1] = (pw + w, phl)
        else:
            merged.append((w, hl))
    return merged


def wrap(toks, fnt, max_w):
    lines, cur = [], []
    for w, hl in toks:
        trial = " ".join(x for x, _ in cur + [(w, hl)])
        if cur and fnt.getlength(trial) > max_w:
            lines.append(cur)
            cur = [(w, hl)]
        else:
            cur.append((w, hl))
    if cur:
        lines.append(cur)
    return lines


def draw_rich_line(draw, line, fnt, x, y, color, hl_color):
    space = fnt.getlength(" ")
    for w, hl in line:
        draw.text((x, y), w, font=fnt, fill=hl_color if hl else color)
        x += fnt.getlength(w) + space


def line_width(line, fnt):
    return fnt.getlength(" ".join(w for w, _ in line))
