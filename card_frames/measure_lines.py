#!/usr/bin/env python3
"""How many lines of rules text each printed card has: text_lines.json.

Lines of text are game data (Wall Of Text, Simple Chuck count them), so the drawn card
must print the same number. Where a count comes from, best first:

  1. get-diced's text_lines_count (typed by Brandon),
  2. read_by_eye.json (read off the card where the measurement looked irregular),
  3. measured here from the card image.

    measure_lines.py            writes text_lines.json and text_layout.json (where each printed
                                line sits and how wide it is), prints the cards still to read

The measurement finds rows of bright or keyword-coloured pixels in the rules box. On the
501 cards with a typed count it agrees on 499. A card is "irregular" when a line is an
odd height, the spacing is uneven or a line touches the box's top edge; those get read.
"""
import json, sys
from multiprocessing import Pool
import numpy as np
import draw_card as d

BOX = (140, 735, 680, 1003)          # inside the rules box, left of the Stop sign
MID = 871 - BOX[1]                   # printed text is centred on y 871


def text_mask(o, box=BOX):
    a = np.array(o.crop(box)).astype(float)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    mx, mn = a.max(2), a.min(2)
    watermark = (np.abs(r - g) < 40) & (b < np.minimum(r, g) - 25)       # the olive SRG mark
    keyword = (mx > 90) & (mx - mn > 40) & ~watermark                    # red, blue, purple words
    return (a @ [.3, .59, .11] > 150) | keyword


def bright_rows(o):
    return text_mask(o).mean(1)


CENTRE = 315                         # printed lines are centred here in widths()'s box (1-99%: 304-329)
HIGH = 150                           # lines starting above this row are clear of srgpc's watermark


def widths(o, v, stop):
    """Printed width of each line. Where a Stop sign, a watermark or the box edge is in the way
    at one end of a line high in the box, twice the other end's distance from the card's
    centre; None otherwise."""
    wide = (95, BOX[1], 731, BOX[3]); m = text_mask(o, wide); ends = []
    for a, b in v:
        cols = np.where(m[a:b].sum(0) > 1)[0]
        if not len(cols):
            ends.append((None, None)); continue
        left = cols[0] if cols[0] >= 3 else None
        right = cols[-1] if cols[-1] <= m.shape[1] - 4 and not (stop and a < 60 and cols[-1] > 580) else None
        if a > HIGH and (left is None or right is None):  # srgpc's watermark spills over both ends down here
            left = right = None
        ends.append((left, right))
    mids = [(l + r) / 2 for l, r in ends if l is not None and r is not None]
    mid = float(np.median(mids)) if mids else CENTRE
    return [int(r - l + 1) if l is not None and r is not None else
            int(2 * (mid - l) + 1) if l is not None else
            int(2 * (r - mid) + 1) if r is not None else None for l, r in ends]


def skip_top_border(frac, on):
    y = 0
    while y < 40 and frac[y] > .4:                       # the border fills its rows
        on[y] = False; y += 1
    while y < 45 and .08 < frac[y] < frac[min(y + 1, 44)] + .5 and not (frac[y:y + 6] > .12).all():
        on[y] = False; y += 1                            # its ragged lower edge


def runs_of(on):
    out, y = [], 0
    while y < len(on):
        if on[y]:
            s = y
            while y < len(on) and on[y]:
                y += 1
            if out and s - out[-1][1] <= 1:
                out[-1][1] = y
            else:
                out.append([s, y])
        y += 1
    return out


def text_lines(o):
    """[top, bottom] of each printed line, in box coordinates."""
    frac = bright_rows(o); on = frac > .03
    skip_top_border(frac, on)
    m = runs_of(on)
    if len(m) > 1 and m[0][0] <= 2 and m[1][0] - m[0][1] > 14:
        m = m[1:]                                        # a loose piece of the top border
    out = []
    for a, b in m:
        if b - a >= 18:
            k = max(1, round((b - a + 6) / 39))          # lines that touch make one run
            out += [[a + i * (b - a) // k, a + (i + 1) * (b - a) // k] for i in range(k)]
    return centred(out)


def centred(v):
    """Drop border-like runs at the ends when that brings the block back to the centre."""
    best, cost = v, None
    for i in range(2):
        for j in range(3):
            w, dropped = v[i:len(v) - j], v[:i] + v[len(v) - j:]
            if not w or not all(a <= 2 or b >= 266 or b - a < 30 for a, b in dropped):
                continue
            c = abs((w[0][0] + w[-1][1]) / 2 - MID) + 12 * (i + j)
            if cost is None or c < cost:
                best, cost = w, c
    return best


def irregular(v):
    if not v:
        return "no lines"
    hs = [b - a for a, b in v]; ps = [v[i + 1][0] - v[i][0] for i in range(len(v) - 1)]
    if v[0][0] <= 2:
        return "touches top"
    if min(hs) < 26 or max(hs) > 44:
        return "line height"
    if ps and max(ps) - min(ps) > 8:
        return "spacing"
    return None


def one(a):
    c, box = a
    o = d.align(c, box); v = text_lines(o)
    return c["db_uuid"], (v, widths(o, v, c.get("is_stop")))


if __name__ == "__main__":
    cards, lay = d.load()
    with Pool(8) as p:
        found = dict(p.imap(one, [(c, lay[c["db_uuid"]][2]) for c in cards], 16))
    eye = json.load(open(d.HERE + "read_by_eye.json"))          # name -> lines
    out, todo, typed_off, layout = {}, [], 0, {}
    for c in cards:
        u, (v, w) = c["db_uuid"], found[c["db_uuid"]]
        if c.get("text_lines_count"):
            out[u] = c["text_lines_count"]; typed_off += len(v) != out[u]
        elif c["name"] in eye:
            out[u] = eye[c["name"]]
        else:
            out[u] = len(v)
            if irregular(v):
                todo.append(f"{c['name']}: {irregular(v)}, measured {len(v)}")
        if len(v) == out[u]:            # the measured lines are the printed ones: keep where they sit
            layout[u] = {"tops": [a + BOX[1] for a, _ in v], "widths": w}
    json.dump(dict(sorted(out.items())), open(d.HERE + "text_lines.json", "w"), indent=0)
    json.dump(dict(sorted(layout.items())), open(d.HERE + "text_layout.json", "w"), separators=(",", ":"))
    print(f"{len(layout)} cards with printed line positions")
    print(f"{len(out)} cards; measurement differs from {typed_off} typed counts; {len(todo)} still to read")
    print("\n".join(todo), file=sys.stderr)
