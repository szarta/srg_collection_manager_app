"""redraw.py BATCHDIR uuid=SRC[:alt][:scan][:std] ...

Redraw cards in our frame with the art from SRC, writing BATCHDIR/out/<uuid>.png
and a side-by-side BATCHDIR/out/<uuid>.jpg (source | redraw).

SRC is a file in the Facebook cache copy (WORK/fb, cropped by its index), or an
absolute path: the non-black area is cropped automatically; with :scan the
whole image is used (Brandon's 1600x2240 scans). :alt measures the art window
afresh instead of reusing the saved one (use it whenever the source isn't the
picture the window was saved from). :std uses the layout's standard window
(when the measured one runs into the frame below the art).

NOPR="uuid ..." skips the stored print line layout for those cards (when the
old print's line widths wrap the new text badly).
Run with the venv that has Pillow and numpy, from any directory.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

sys.path.insert(0, str(common.FRAMES))
os.chdir(common.FRAMES)
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import classify_layouts as cl  # noqa: E402
import draw_card as d  # noqa: E402
import measure_windows as mw  # noqa: E402

B = sys.argv[1].rstrip("/") + "/"
os.makedirs(B + "out", exist_ok=True)
cards = {c["db_uuid"]: c for c in common.load_cards()}
ROOT = str(common.WORK / "srcroot") + "/"
cl.R = ROOT
d.image_path = lambda c: f"{ROOT}images/fullsize/{c['db_uuid'][:2]}/{c['db_uuid']}.webp"
saved = d.load_lay()
_pn0 = d.printed_name


def _curly(n):
    n = _pn0(n)
    n = re.sub(r'(^|[\s(])"', "\\1\u201c", n)
    return n.replace('"', "\u201d")


d.printed_name = _curly
nopr = os.environ.get("NOPR", "")
idx = None
for arg in sys.argv[2:]:
    u, f = arg.split("=", 1)
    fresh, scan, std = ":alt" in f, ":scan" in f, ":std" in f
    f = f.replace(":alt", "").replace(":scan", "").replace(":std", "")
    c = cards[u]
    if f.startswith("/"):
        im = Image.open(f).convert("RGB")
        W, H = im.size
        g = np.asarray(im.convert("L"))
        cols = np.where((g > 40).mean(0) > 0.3)[0]
        rows = np.where((g > 40).mean(1) > 0.3)[0]
        x0, x1, y0, y1 = int(cols.min()), int(cols.max()) + 1, int(rows.min()), int(rows.max()) + 1
    else:
        idx = idx or common.cache_index()
        x0, y0, x1, y1 = idx[f]["box"]
        im = Image.open(common.WORK / "fb" / f).convert("RGB")
        W, H = im.size
    m_ = int((x1 - x0) * 0.04)
    if scan:
        x0, y0, x1, y1, m_ = 0, 0, W, H, 0
    src = im.crop((max(0, x0 - m_), max(0, y0 - m_), min(W, x1 + m_), min(H, y1 + m_)))
    p = d.image_path(c)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    src.save(p, "WEBP", lossless=True)
    L = cl.one(c)[1]
    if L is None:
        print("no layout", c["name"])
        continue
    if std:
        L = L[:4] + [list(d.WIN[L[0]])]
        how = "standard window"
    elif saved.get(u) and len(saved[u]) >= 5 and not fresh:
        L = L[:4] + [saved[u][4]]
        how = "saved window"
    else:
        mw.LAY[u] = L[:4] + [list(d.WIN[L[0]])]
        _, kind, w, sure = mw.measure(c)
        L = L[:4] + [w]
        how = f"measured {kind} {sure:.0f}"
    lines = d.text_lines().get(u) or c.get("text_lines_count")
    pr = None if u in nopr else d.text_layout().get(u)
    o, m, info = d.draw(c, L, d.credit_of(c), lines=lines, printed=pr)
    m.save(B + "out/" + u + ".png")
    s = Image.new("RGB", (1000, 720), (90, 90, 90))
    for j, x in enumerate((o, m)):
        s.paste(x.convert("RGB").resize((492, 704), Image.LANCZOS), (j * 500 + 4, 8))
    s.save(B + "out/" + u + ".jpg", quality=88)
    print(f"{c['name'][:34]:34} {L[0]} {L[1]:.2f} {how} src={src.size} {info}")
