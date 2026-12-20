#!/usr/bin/env python3
"""Export the GIMP card templates to the layers the app stacks (needs ImageMagick, Pillow).

Every output is an 828x1185 lossless WebP with the printed area at (35, 39), so
the app stacks them at 0,0: art, frame, art_border, then spotlight/stop, then text.
Usage: export_frames.py [template_dir]   (default: home folder)
"""
import os, subprocess, sys, tempfile
import numpy as np
from PIL import Image

SIZE = (828, 1185)
BORDER_AT = (73, 237)
BORDER_RGB = (206, 204, 203)  # measured on Snap Punch
# template file, shift that puts its printed area at (35, 39)
TEMPLATES = {
    "strike": ("strike-template.xcf", (0, -1)),
    "grapple": ("grapple-template.xcf", (-17, -12)),
    "submission": ("submission_template.xcf", (-6, -4)),
}

def layers(xcf):
    info = subprocess.check_output(["identify", "-format", "%s|%l|%g\n", xcf], text=True)
    with tempfile.TemporaryDirectory() as tmp:
        for line in filter(None, info.splitlines()):
            i, name, geo = line.split("|")
            geo = geo.split("x", 1)[1].replace("-", "+-").split("+")
            x, y = [int(v) for v in geo[1:] if v]
            png = os.path.join(tmp, i + ".png")
            subprocess.check_call(["magick", f"{xcf}[{i}]", "+repage", "PNG32:" + png])
            yield int(i), name.lower(), (x, y), Image.open(png).convert("RGBA").copy()

def place(im, at):
    out = Image.new("RGBA", SIZE)
    out.paste(im, at)
    return out

def clean_border(im):
    # Color-to-Alpha left a faint haze inside and a see-through border.
    a = np.array(im)
    alpha = a[..., 3].astype(float)
    a[..., :3] = BORDER_RGB
    a[..., 3] = (np.clip((alpha - 24) / (190 - 24), 0, 1) * 255).round()
    return Image.fromarray(a)

def main():
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~")
    here = os.path.dirname(os.path.abspath(__file__))
    save = lambda im, n: im.save(os.path.join(here, n + ".webp"), lossless=True, method=6)
    for kind, (xcf, (dx, dy)) in TEMPLATES.items():
        for i, name, (x, y), im in layers(os.path.join(src, xcf)):
            at = (x + dx, y + dy)
            if i == 0:
                save(place(im, at), f"frame_{kind}")
            elif "stop" in name:
                save(place(im, at), f"stop_{kind}")
            elif "spot" in name:
                save(place(im, at), f"spotlight_{kind}")
            elif "cover" in name and kind == "strike":
                save(place(clean_border(im), BORDER_AT), "art_border")

if __name__ == "__main__":
    main()
