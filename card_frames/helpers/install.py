"""install.py BATCHDIR picture.png=uuid ...

Install pictures into get-diced's cards/images (fullsize, thumbnails, mobile)
with its own converter, keeping the old files in BATCHDIR/old/<size>/ (never
overwriting an earlier backup), and check no photo metadata survived.
Run with get-diced's venv (srg_venv).
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

sys.path.insert(0, str(common.GET_DICED / "tools"))
import convert_images  # noqa: E402
from PIL import Image  # noqa: E402

S = Path(sys.argv[1]).resolve()
IM = common.CARDS / "images"
opts = argparse.Namespace(quality=88, thumb_quality=80, thumb_height=200, mobile_quality=75, dry_run=False)
for a in sys.argv[2:]:
    f, u = a.split("=")
    for k in ("fullsize", "thumbnails", "mobile"):
        p = IM / k / u[:2] / f"{u}.webp"
        if p.exists():
            (S / "old" / k).mkdir(parents=True, exist_ok=True)
            subprocess.run(["cp", "-p", "--update=none", str(p), str(S / "old" / k)], check=True)
    convert_images.convert_one(Path(f).resolve(), IM, u[:2], u, opts)
    for k in ("fullsize", "thumbnails", "mobile"):
        im = Image.open(IM / k / u[:2] / f"{u}.webp")
        assert "exif" not in im.info and "xmp" not in im.info, (u, k)
    print("ok", Path(f).name, u)
