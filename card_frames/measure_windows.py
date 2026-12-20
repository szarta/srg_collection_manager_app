#!/usr/bin/env python3
"""Find each framed card's art window by its pale border and store it in layouts.json.

classify_layouts.py guesses one of three window sizes from the whole frame, and gets it
wrong on older frames. This measures the border itself. Entry 5 of a card's layouts.json
record becomes [x0, y0, x1, y1] in printed-area pixels; cards near a common size get
exactly that size. Prints the cards whose border it can't find: look at those by eye.
"""
import collections, json
from multiprocessing import Pool
import numpy as np
from PIL import ImageFilter
import draw_card as d

CARDS, LAY = d.load()


def step(p, lo, hi, inside):
    """Position where a pale strip starts (inside=1) or ends (-1), and how clear the step is."""
    best = (-1e9, 0)
    for t in range(lo, hi):
        a, b = (p[t + 2:t + 9], p[t - 11:t - 4]) if inside > 0 else (p[t - 9:t - 2], p[t + 4:t + 11])
        best = max(best, (float(a.mean() - b.mean()), t))
    return best


def measure(c):
    u = c["db_uuid"]
    a = np.array(d.align(c, LAY[u][2]).filter(ImageFilter.GaussianBlur(1))).astype(float)
    pale = a.min(2) - .6 * (a.max(2) - a.min(2))
    rows, cols = np.median(pale[:, 160:670], 1), np.median(pale[290:600], 0)
    (gt, t), (gb, b) = step(rows, 172, 250, 1), step(rows, 625, 735, -1)
    (gl, l), (gr, r) = step(cols, 45, 85, 1), step(cols, 735, 785, -1)
    m = [l - 40, t - 48, r - 33, b - 40]     # canvas -> printed area, less the detector's offset
    sure = min(gt, gl, gr)
    near = next((k for k, w in d.WIN.items() if all(abs(m[i] - w[i]) <= 8 for i in (0, 1, 2))), None)
    own_bottom = gb > 100 and b < 712        # lower than that it's the rules box's border
    if near and not (own_bottom and abs(m[3] - d.WIN[near][3]) > 12):
        return u, near, list(d.WIN[near]), sure
    if near or (sure > 95 and gb > 70):
        return u, "own", m, sure
    return u, "unsure", list(d.WIN[LAY[u][0]]), sure


if __name__ == "__main__":
    with Pool() as p:
        res = p.map(measure, CARDS, 16)
    name = {c["db_uuid"]: c["name"] for c in CARDS}
    for u, k, w, sure in res:
        LAY[u] = LAY[u][:4] + [[int(v) for v in w]]
        if k == "unsure":
            print(f"unsure {sure:4.0f}  {name[u]}")
    print(collections.Counter(k for _, k, _, _ in res))
    json.dump(LAY, open(d.HERE + "layouts.json", "w"))
