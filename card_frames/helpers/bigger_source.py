"""bigger_source.py BATCHDIR uuid ... — pick each card's art source for redraw.py:
the SRG store's picture (its product page's og:image) when it is over 15% wider
than ours, else ours. Downloads go to BATCHDIR/src/ (store pages are cached in
WORK/store/). Prints one line a card and writes BATCHDIR/args.txt, ready for
`redraw.py BATCHDIR $(cat BATCHDIR/args.txt)`. Run with get-diced's venv."""
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
from PIL import Image  # noqa: E402

B = Path(sys.argv[1]).resolve()
(B / "src").mkdir(parents=True, exist_ok=True)
pages = common.WORK / "store"
pages.mkdir(parents=True, exist_ok=True)
cards = {c["db_uuid"]: c for c in common.load_cards()}
UA = ["-A", "get-diced-check"]
args = []
for u in sys.argv[2:]:
    c = cards[u]
    w = Image.open(common.ours(u)).width
    best = (w, None, "ours")
    s = c.get("srg_url") or ""
    if "/product/" in s:
        h = pages / (s.rstrip("/").split("/")[-1] + ".html")
        if not h.exists():
            subprocess.run(["curl", "-sL", "-m", "60", *UA, "-o", str(h), s])
        m = re.search(r'og:image" content="([^"]+)', h.read_text(errors="replace")) if h.exists() else None
        if m:
            f = B / "src" / f"{u}.jpg"
            subprocess.run(["curl", "-sL", "-m", "60", *UA, "-o", str(f), m.group(1)])
            try:
                sw = Image.open(f).width
                if sw > w * 1.15:
                    best = (sw, f, "store")
            except Exception as e:  # not a picture
                print("bad store picture", c["name"], e)
    if best[2] == "ours":
        f = B / "src" / f"{u}.png"
        Image.open(common.ours(u)).convert("RGB").save(f)
        best = (w, f, "ours")
    print(f"{c['name'][:40]:40} {best[2]:5} {best[0]}")
    args.append(f"{u}={best[1]}:alt")
(B / "args.txt").write_text(" ".join(args) + "\n")
