"""Make the pictures for an episode, or for the channel.

  python tools/make_art.py episodes/01-the-wrong-train   -> art/scene.png, thumbnail.png, frame-preview.png
  python tools/make_art.py --channel                     -> channel/banner.png, channel/logo.png
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import common as C  # noqa: E402
import frames  # noqa: E402
import scenes  # noqa: E402


def episode_art(ep_dir):
    ep = C.load_episode(ep_dir)
    sections = C.parse_script(os.path.join(ep_dir, "script.txt"))
    minutes = int(round(C.estimate_minutes(sections)))
    out = os.path.join(ep_dir, "art")
    os.makedirs(out, exist_ok=True)
    scene = scenes.SCENES[ep["scene"]]()
    scene.save(os.path.join(out, "scene.png"))
    frames.thumbnail(scene, ep, minutes).save(os.path.join(out, "thumbnail.png"))
    # a preview frame from the story, with a key word in it
    caps = [c for s in sections for c in s.captions]
    i = next((k for k, c in enumerate(caps) if "*cows*" in c.text), 1)
    fm = frames.FrameMaker(scene, ep)
    fm.frame(caps[i], caps[i - 1], progress=i / len(caps)).save(os.path.join(out, "frame-preview.png"))
    n = sum(len(s.captions) for s in sections)
    print(f"{ep['title']}: {n} lines, about {minutes} minutes when read. Art saved in {out}")


def channel_art():
    out = os.path.join(C.ROOT, "channel")
    scene = scenes.the_wrong_train(2560, 1440, supersample=1)
    frames.banner(scene).save(os.path.join(out, "banner.jpg"), quality=92)
    frames.logo().resize((150, 150)).save(os.path.join(out, "watermark.png"))
    frames.logo().save(os.path.join(out, "logo.png"))
    print(f"Banner and logo saved in {out}")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--channel":
        channel_art()
    elif len(sys.argv) > 1:
        episode_art(sys.argv[1])
    else:
        print(__doc__)
