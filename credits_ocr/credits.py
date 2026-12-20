"""Shared bits: read Brandon's credits sheets (Gnumeric or CSV) and crop copyright lines."""
import csv, gzip, io, json, os, re, sys
import xml.etree.ElementTree as ET
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)) + "/"
sys.dont_write_bytecode = True
sys.path.insert(0, HERE + "../card_frames")
SHEETS = [os.path.expanduser("~/Downloads/srg_credits_" + n) for n in ("leads_followups.csv", "finishes.csv")]


def sheet(path):
    b = open(path, "rb").read()
    if b[:2] != b"\x1f\x8b":
        g = list(csv.reader(io.StringIO(b.decode("utf-8-sig"))))
    else:
        c = {(int(e.get("Row")), int(e.get("Col"))): e.text or "" for e in ET.fromstring(gzip.decompress(b)).iter() if e.tag.endswith("}Cell")}
        n, m = max(k[0] for k in c) + 1, max(k[1] for k in c) + 1
        g = [[c.get((i, j), "") for j in range(m)] for i in range(n)]
    return [dict(zip(g[0], r)) for r in g[1:] if any(r)]


def truth():
    """uuid -> (year, artist) as typed by Brandon."""
    fix = {"Juan Pablo": "Juan Pablo Massa"}
    out = {}
    for p in SHEETS:
        for r in sheet(p):
            y, a = r["Copyright Year"].strip(), r["Artist"].strip()
            if y or a:
                out[r["db_uuid"]] = (y, fix.get(a, a))
    return out


def line(c, layout, box=(40, 1068, 800, 1148), scale=2):
    """The strip holding the copyright line, enlarged from the source image in one step."""
    import draw_card as d
    im = Image.open(d.image_path(c)).convert("RGB")
    x0, y0, x1, y1 = layout[2]
    sx, sy = (x1 - x0) / 761, (y1 - y0) / 1111
    X0, Y0, X1, Y1 = box
    return im.transform((int((X1 - X0) * scale), int((Y1 - Y0) * scale)), Image.AFFINE,
                        (sx / scale, 0, x0 + (X0 - 35) * sx, 0, sy / scale, y0 + (Y0 - 39) * sy), Image.BICUBIC)
