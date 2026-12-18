"""Local contact sheets for camera lighting studies. Run from studio/ via python -m tools.strip."""

import argparse

from PIL import Image, ImageDraw, ImageFont

from meridian.project import Project
from meridian.render import Profile, Renderer


def make(args):
    targets = [int(v) for v in args.frames.split(",")]
    profile = Profile(args.h, args.s, args.gi, 2048, 144, args.portrait, True)
    p = Project(args.project)
    w, h = profile.size
    nx = args.columns
    ny = (len(targets) + nx - 1) // nx
    image = Image.new("RGB", (nx * (w + 4), ny * (h + 22)), (17, 21, 24))
    dr = ImageDraw.Draw(image)
    with Renderer(p, profile) as engine:
        for i, k in enumerate(targets):
            x = i % nx * (w + 4)
            y = i // nx * (h + 22)
            image.paste(engine.frame(k), (x, y))
            cam = p.rig.camera(k, args.portrait)
            dr.text(
                (x + 3, y + h + 1),
                f"{k:04d}     {cam.shot}   |   {cam.fov:.0f}°",
                (210, 222, 228),
                font=ImageFont.load_default(size=13),
            )
    image.save(args.out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("frames")
    ap.add_argument("-H", dest="h", type=int, default=228)
    ap.add_argument("-s", type=int, default=3)
    ap.add_argument("--gi", type=int, default=64)
    ap.add_argument("--columns", type=int, default=3)
    ap.add_argument("--project", default="projects/orbital")
    ap.add_argument("--portrait", action="store_true")
    ap.add_argument("--out", default=".work/strip.png")
    make(ap.parse_args())
