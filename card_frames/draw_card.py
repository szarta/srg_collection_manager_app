#!/usr/bin/env python3
"""Prototype: draw standard-frame cards from get-diced's card data.

Reference for the app's renderer, not app code. Coordinates: a card is 828x1185
with the 761x1111 printed area at (35, 39). See ../CARD_RENDERING.md.

    draw_card.py "Card Name" ...    writes mockup.png (original left, drawn right)
"""
import functools, io, json, os, re, sys
import numpy as np
import yaml
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__)) + "/"
CARDS = os.path.expanduser(os.environ.get("GET_DICED_DIR", "~/data/srg_card_search_website")) + "/cards/"
SAIRA, SMOOCH = HERE + "fonts/SairaExtraCondensed-ExtraBold.ttf", HERE + "fonts/SmoochSans.ttf"
KW = {"STRIKE": (240, 230, 40), "GRAPPLE": (52, 104, 170), "SUBMISSION": (110, 60, 160),
      "POWER": (215, 45, 50), "AGILITY": (105, 190, 70), "TECHNIQUE": (240, 135, 50)}
TOKEN_RE = re.compile(r"\b((?:" + "|".join(KW) + r")S?)\b|([\ue000\ue001])")   # the print colours a plural's S too
BOX = {"Strike": ((137, 138, 43), KW["STRIKE"]), "Grapple": ((225, 232, 245), (50, 85, 165)),
       "Submission": ((235, 225, 245), (100, 50, 150))}
WIN = {"A": (38, 198, 715, 603), "B": (19, 154, 734, 632), "C": (19, 143, 738, 682)}
LAMP_DX = {"Strike": 108, "Grapple": 38, "Submission": 8}  # template lamp -> usual printed place
SKILLS = ("power", "technique", "agility", "strike", "submission", "grapple")
W = (255, 255, 255)
WATERMARK = (.563, np.array([110.9, 108.7, 30.5]))  # srgpc's SRG mark: frame * .563 + this (fitted)
COPY_ROWS = (1086, 1117)   # the copyright line's rows
WM_LEFT = 172             # srgpc's watermark letters start here in the logo corner
COPY_MID = 410             # printed copyright lines are centred here unless a logo is in the way


@functools.lru_cache(None)
def font(cap, path=SAIRA, weight=None, ref="H"):
    best = None
    for s in range(8, 120):
        f = ImageFont.truetype(path, s)
        if weight:
            f.set_variation_by_axes([weight])
        b = f.getbbox(ref)
        if b[3] - b[1] > cap:
            return best or f
        best = f
    return best


@functools.lru_cache(None)
def layer(name):
    return Image.open(HERE + name).convert("RGBA")


def printed_name(name):
    # "(V1)", "(Strike)", "(ALT-1)" tell versions apart in the data; cards don't print them
    while re.search(r" \([^()]*\)$", name):
        name = re.sub(r" \([^()]*\)$", "", name)
    return name


def image_path(c):
    return f"{CARDS}images/fullsize/{c['db_uuid'][:2]}/{c['db_uuid']}.webp"


def align(c, box):
    im = Image.open(image_path(c)).convert("RGB")
    x0, y0, x1, y1 = box
    sx, sy = (x1 - x0) / 761, (y1 - y0) / 1111
    return im.transform((828, 1185), Image.AFFINE, (sx, 0, x0 - 35 * sx, 0, sy, y0 - 39 * sy), Image.BICUBIC)


def badge(c):
    """Shared badge file for a plain 8+ skill card, else None."""
    req = c.get("requirements") or []
    if len(req) != 1:
        return None
    (k, v), = req[0].items()
    if v != 8 or equal_8(c):
        return None
    return f"badges/{k.removeprefix('min_')}_8.png"


def equal_8(c):
    return re.search(r"your (\w+) skill is (greater|less) than your (\w+) skill", c["card_text"] or "", re.I) is not None


@functools.lru_cache(None)
def copy_template():
    f = np.load(HERE + "copyright_word.npy").astype(float)
    return (f - f.mean()) / (f.std() * f.size)


def copyright_x(orig):
    """Left edge of the printed 'Copyright' word, and how sure we are (0..1)."""
    x, y, sure = copyright_at(orig)
    return x, sure


def copyright_at(orig):
    """(x, top, sureness) of the printed 'Copyright' word.

    Looks in the usual rows first. Some prints and photos sit the line lower (CBD Max
    Strength's credit starts at y 1103, past the usual band's last row), so when the usual
    rows find nothing sure, it looks again in a taller band."""
    best = _copyright_in(orig, 1072, 1132)
    if best[2] <= .5:
        wide = _copyright_in(orig, 1060, 1145)
        if wide[2] > best[2]:
            best = wide
    return best


def _copyright_in(orig, y0, y1):
    t = copy_template(); h, w = t.shape
    g = np.array(orig.convert("L").crop((35, y0, 35 + 420, y1))).astype(float)
    v = np.lib.stride_tricks.sliding_window_view(g, (h, w))
    m = v.mean((2, 3), keepdims=True); sd = v.std((2, 3)) + 4
    s = np.einsum("ijkl,kl->ij", v - m, t) / sd
    y, x = np.unravel_index(s.argmax(), s.shape)
    return 35 + int(x), y0 + int(y), float(s[y, x])


def corner_logo(orig, frame, copy_x, copy_top=1090):
    """Cut what's printed bottom left out of the card: keep only what differs from the frame.

    A pixel is background when the frame explains it, alone or under the srgpc watermark.
    Nothing is kept in the copyright line's rows from copy_x on, nor in the black rows of a
    scan's own border."""
    box = (36, 1036, 330, 1149)
    p = np.array(orig.crop(box)).astype(float)
    f = np.array(frame.convert("RGB").crop(box)).astype(float)
    ring = np.ones(p.shape[:2], bool); ring[12:-6, :] = False
    gain = np.clip(np.median(f[ring], 0) / np.maximum(np.median(p[ring], 0), 1), .5, 2)
    s, c = WATERMARK
    plain, under = np.abs(p * gain - f).max(2), np.abs(p * gain - (s * f + c)).max(2)
    d = np.minimum(plain, under)
    # The watermark's letters start at x 172. Right of that a pixel the watermark explains
    # better than the frame goes; left of it, where most logos are, only one it explains well.
    zone = np.zeros(d.shape, bool); zone[:, WM_LEFT - box[0]:] = True
    likely = (under + 15 < plain) & (zone | (under < 28))
    mark = Image.fromarray((likely * 255).astype("uint8")).filter(ImageFilter.MinFilter(3))
    mark = np.array(mark.filter(ImageFilter.MaxFilter(11))) > 0
    d[mark & (d < np.where(zone, 75, 55))] = 0
    d = np.array(Image.fromarray(np.clip(d, 0, 255).astype("uint8")).filter(ImageFilter.GaussianBlur(3))).astype(float)
    a = Image.fromarray((np.clip((d - 26) / 18, 0, 1) * 255).astype("uint8"))
    a = a.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(1.2))
    keep = np.ones(a.size[::-1], bool)
    # Right of the credit's start, nothing from its top down is logo: the printed credit's
    # lower edge (and a photo's taller line) would otherwise show under the redrawn one.
    keep[max(0, copy_top - 6 - box[1]):, max(0, copy_x - 4 - box[0]):] = False
    keep[(p.max(2) < 40).mean(1) > .6] = False          # the scan's black border
    edge = Image.fromarray((keep * 255).astype("uint8"))
    edge.paste(0, (0, 0, a.width, 3)); edge.paste(0, (a.width - 2, 0, a.width, a.height))
    a = np.minimum(np.array(a), np.array(edge.filter(ImageFilter.GaussianBlur(1.5))))
    a = Image.fromarray(drop_slivers(a))
    out = Image.fromarray(p.astype("uint8")).convert("RGBA"); out.putalpha(a)
    return out, box[:2], float((np.array(a) > 128).mean())


def drop_slivers(alpha, min_h=9):
    """Clear pieces of the mask shorter than min_h rows: watermark edges, not logo."""
    on = alpha > 64; seen = np.zeros_like(on); h, w = on.shape
    for y0, x0 in zip(*np.nonzero(on)):
        if seen[y0, x0]:
            continue
        stack, part = [(y0, x0)], []; seen[y0, x0] = True
        while stack:
            y, x = stack.pop(); part.append((y, x))
            for yy, xx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= yy < h and 0 <= xx < w and on[yy, xx] and not seen[yy, xx]:
                    seen[yy, xx] = True; stack.append((yy, xx))
        ys = [y for y, _ in part]
        if max(ys) - min(ys) + 1 < min_h:
            for y, x in part:
                alpha[y, x] = 0
    return alpha


def copy_left(logo, at):
    """Right edge of what a logo prints in the copyright line's rows (None when nothing)."""
    al = np.array(logo.getchannel("A"))[COPY_ROWS[0] - at[1]:COPY_ROWS[1] - at[1]]
    cols = np.where((al > 128).sum(0) > 1)[0]
    return at[0] + int(cols[-1]) + 8 if len(cols) else None


def put(dr, x, top, t, f, fill, right=False, ref="H"):
    if right:
        x -= f.getlength(t)
    dr.text((x, top - f.getbbox(ref)[1]), t, font=f, fill=fill)


# Rules text prints a small symbol for "a Stop" and "a Spotlight" (not for the verb, "Stop any
# Strike", nor for "played as a Stop"). In the text each symbol is one private-use character.
STOP, SPOT = "\ue000", "\ue001"
ICON = {STOP: ("icon_stop.png", 1.42, 1.42), SPOT: ("icon_spotlight.png", 1.85, 1.5)}  # height, advance (x cap)
STOP_RE = re.compile(r"\b((?:A|\d|TWO|THREE|EACH|EVERY \d|ALL|ALL REVEALED|NO|MORE|FEWER|A FOLLOW UP|A LEAD|A FINISH) )"
                     r"STOP('?S?)\b(?! ?(?:ANY\b|[\"\u201c]))")


def symbols(text):
    text = re.sub(r"\bSPOTLIGHT(S?)\b", SPOT + r"\1", text)
    return STOP_RE.sub(lambda m: m[0] if text[:m.end(1)].endswith(" AS A ") else m[1] + STOP + m[2], text)


def length(f, t):
    cap = f.getbbox("H")[3] - f.getbbox("H")[1]
    n = sum(t.count(i) * a * cap for i, (_, _, a) in ICON.items())
    return n + sum(f.getlength(p) for p in re.split(f"[{STOP}{SPOT}]", t))


def wrap(para, f, mx):
    out = []
    for w in para.split():
        if out and length(f, out[-1] + " " + w) <= mx:
            out[-1] += " " + w
        else:
            out.append(w)
    return out


def balanced(text, f, mx):
    """Wrap, then narrow each paragraph while its line count holds, so no word is stranded."""
    out = []
    for para in filter(str.strip, text.split("\n")):
        best = wrap(para, f, mx); w = mx
        while w > 60:
            w -= 10
            t = wrap(para, f, w)
            if len(t) != len(best) or max(length(f, l) for l in t) > w:
                break
            best = t
        out += best
    return out


def draw_name(dr, name, limit):
    for cap in range(43, 33, -1):
        if font(cap).getlength(name) <= limit:
            put(dr, 48, 128 - cap / 2, name, font(cap), W)
            return cap
    for cap in range(34, 13, -1):
        ls = balanced(name, font(cap), limit)
        if len(ls) <= 2 and max(map(font(cap).getlength, ls)) <= limit:
            break
    for i, l in enumerate(ls):
        put(dr, 48, 128 - (len(ls) * cap * 1.15 - cap * .15) / 2 + i * cap * 1.15, l, font(cap), W)
    return cap


STAT_RE = re.compile(r"^\s*[+-]\d+ TO ")
SHRINK = 2000         # draw_rules: cost of one point smaller text, against match_breaks' costs
RUN_ON = 6000          # match_breaks: cost of running one sentence on past a line break in our data
RULES_W, RULES_X, RULES_Y = 590, 410, 871     # widest line, centre x, centre y of the block
PITCH = {7: 38.2, 8: 33.0}                      # printed spacing; 39.5 for 6 lines or fewer


def wrap_to(text, f, n):
    """Wrap to exactly n lines when any width up to RULES_W does that; the widest such width."""
    paras = [p for p in text.split("\n") if p.strip()]
    lines = lambda w: [l for p in paras for l in wrap(p, f, w)]
    best = None
    for w in range(RULES_W, 60, -2):
        ls = lines(w)
        if len(ls) == n and max(length(f, l) for l in ls) <= RULES_W:
            return balanced("\n".join(paras), f, w)
        if best is None or abs(len(ls) - n) < abs(len(best) - n):
            best = ls
        if len(ls) > n:
            break
    return best


def match_breaks(text, f, widths):
    """Break into len(widths) lines whose widths best match the printed ones (None: any).

    Paragraphs start a new line, except that one sentence may run on into the next where the
    print does (our data has line breaks the print doesn't); stat lines ("+2 TO POWER") always
    stand alone. Returns (lines, cost; 1e7 or more when a line runs past the box), or None when
    that many lines can't be made."""
    words, ends, soft = [], set(), set()
    paras = [p for p in text.split("\n") if p.strip()]
    for i, p in enumerate(paras):
        words += p.split(); soft.add(len(words))
        if STAT_RE.match(p) or i + 1 == len(paras) or STAT_RE.match(paras[i + 1]) or p.rstrip()[-1:] not in ".!":
            ends.add(len(words))
    n, m = len(widths), len(words)
    limit = max([630] + [w + 8 for w in widths if w])  # the print's widest line fits the box
    if not 1 <= n <= m:
        return None
    seg, runs = {}, {}
    for i in range(m):
        for j in range(i + 1, m + 1):
            if any(k in ends for k in range(i + 1, j)):
                break                              # a line can't run over a paragraph's end
            seg[i, j] = " ".join(words[i:j]); runs[i, j] = sum(k in soft for k in range(i + 1, j))
    inf = float("inf"); best = [[inf] * (m + 1) for _ in range(n + 1)]; back = {}
    best[0][0] = 0
    for k in range(1, n + 1):
        for j in range(1, m + 1):
            for i in range(j):
                if (i, j) not in seg or best[k - 1][i] == inf:
                    continue
                w = length(f, seg[i, j])           # an unmeasured line: the print ends lines at a sentence
                fit = (0 if seg[i, j][-1] in ".:" or j == m else 2500) if widths[k - 1] is None else (w - widths[k - 1]) ** 2
                cost = best[k - 1][i] + fit + RUN_ON * runs[i, j] + (1e7 if w > limit else 0)
                if cost < best[k][j]:
                    best[k][j], back[k, j] = cost, i
    if best[n][m] == inf:
        return None
    out, j = [], m
    for k in range(n, 0, -1):
        i = back[k, j]; out.append(seg[i, j]); j = i
    return out[::-1], best[n][m]


def icon_top(tops, i, step):
    """Whether measured line i's top is an icon's: it sits higher than its neighbours' spacing puts it."""
    near = [tops[i - 1] + step] if i else []
    near += [tops[i + 1] - step] if i + 1 < len(tops) else []
    return bool(near) and tops[i] < min(near) - 3


def draw_rules(im, dr, text, n=None, printed=None):
    """Draws the rules text; with n, in exactly n lines when it fits at all. With printed
    ({"tops", "widths"} from measure_lines.py) the breaks and heights follow the print."""
    text = re.sub(r'(^|[\s(])"', "\\1\u201c", symbols(text.upper())).replace('"', "\u201d").replace("'", "\u2019")
    tops = None
    if printed and n and len(printed["tops"]) == n:
        top = 32 if n <= 7 else 30
        tries = [(r[1] * (top / cap) ** 2 + SHRINK * (top - cap), cap, r[0]) for cap in range(top, top - 3, -1)
                 if (r := match_breaks(text, font(cap), [w and w * cap / 32 for w in printed["widths"]]))]
        if tries:                                  # the print's breaks a little smaller, not other breaks
            _, cap, ls = min(tries); f = font(cap); tops = printed["tops"]
    if tops:
        pitch = None
    elif n:
        top = 32 if n <= 7 else 30
        for cap in range(top, 11, -1):
            f = font(cap); ls = wrap_to(text, f, n)
            if len(ls) == n:
                break
        pitch = PITCH.get(len(ls), 39.5) * cap / top
    else:
        for cap in range(32, 11, -1):
            f = font(cap); ls = balanced(text, f, 575)
            if len(ls) * cap * 1.23 < 272:
                break
        pitch = cap * 1.23
    y = RULES_Y - ((len(ls) - 1) * pitch + cap) / 2 if pitch else 0
    quoted = False                                   # a card name in quotes keeps its words white
    if tops:
        gaps = sorted(b - a for a, b in zip(tops, tops[1:])); step = gaps[len(gaps) // 2] if gaps else 0
    for li, l in enumerate(ls):
        if tops:                                     # a measured top is an icon's when the line has one
            y = tops[li] + (round(1.42 * cap) - cap) / 2 * ((STOP in l or SPOT in l) and icon_top(tops, li, step))
        x = RULES_X - length(f, l) / 2
        for p in filter(None, TOKEN_RE.split(l)):
            if p in ICON:
                file, h, adv = ICON[p]; ic = layer(file); hh = round(h * cap)
                ic = ic.resize((round(hh * ic.width / ic.height), hh), Image.LANCZOS)
                im.alpha_composite(ic, (round(x + (adv * cap - ic.width) / 2), round(y + cap / 2 - hh / 2)))
                x += adv * cap
            else:
                put(dr, x, y, p, f, W if quoted else KW.get(p, KW.get(p[:-1], W))); x += f.getlength(p)
                for ch in re.findall("[\u201c\u201d]", p):
                    quoted = ch == "\u201c"
        y += pitch or 0
    return cap, len(ls)


def draw(c, layout, credit=None, quality=45, lines=None, printed=None):
    """Returns (aligned original, drawn card, facts for checking)."""
    lay, score, box, _, window = layout
    k = c["atk_type"]; info = {"layout": lay}
    o = align(c, box)
    x0, y0, x1, y1 = window; win = (x0 + 35, y0 + 39, x1 + 35, y1 + 39)
    b = io.BytesIO(); o.crop(win).save(b, "WEBP", quality=quality, method=4); info["art_bytes"] = b.tell()
    frame = layer(f"frame_{k.lower()}.webp").copy()
    if tuple(window) != WIN["A"]:
        frame.paste((0, 0, 0, 0), (win[0] + 2, win[1] + 2, win[2] - 2, win[3] - 2))
    m = Image.new("RGBA", (828, 1185), (0, 0, 0, 255))
    m.paste(Image.open(b), win[:2]); m.alpha_composite(frame)
    m.alpha_composite(layer("art_border.webp").crop((73, 237, 750, 642)).resize((x1 - x0, y1 - y0), Image.LANCZOS), win[:2])
    if c.get("spotlight"):
        s = layer(f"spotlight_{k.lower()}.webp"); bb = s.getchannel("A").getbbox()
        bb = (max(bb[0], 430), bb[1], min(bb[2], 640), bb[3])
        m.alpha_composite(s.crop(bb), (bb[0] + LAMP_DX[k], bb[1]))
    if c.get("is_stop"):
        m.alpha_composite(layer(f"stop_{k.lower()}.webp"))

    cx, cy, sure = copyright_at(o); info["copyright_x"], info["copyright_sure"] = cx, round(sure, 2)
    left = 48; shared = badge(c)
    if shared:
        t = layer(shared).resize((74, 74), Image.LANCZOS); m.alpha_composite(t, (48, 1056)); left = 130
    elif c.get("logos") or c.get("requirements"):
        lg, at, cover = corner_logo(o, frame, cx if sure > .5 else 150, cy if sure > .5 else 1090)
        info["logo_cover"] = round(cover, 3); m.alpha_composite(lg, at); left = copy_left(lg, at) or 48

    dr = ImageDraw.Draw(m); name = printed_name(c["name"]).upper().replace("'", "\u2019")
    f = font(27); typ = k.upper(); tw = f.getlength(typ); play = {"Followup": "FOLLOW UP"}.get(c["play_order"], c["play_order"].upper())
    info["name_cap"] = draw_name(dr, name, 774 - max(tw, f.getlength(play)) - 14 - 48)
    put(dr, 774, 93, play, f, W, True)
    dr.rectangle((774 - tw - 4, 127, 776, 162), fill=BOX[k][0]); put(dr, 774, 131, typ, f, BOX[k][1], True)
    info["text_cap"], info["lines"] = draw_rules(m, dr, c["card_text"] or "", lines, printed)
    num = f"#{c['deck_card_number']:02d}"; put(dr, 767, 1089, num, font(34), W, True)
    if credit:
        t = credit_line(*credit); end = 767 - font(34).getlength(num) - 10
        for cap in (17, 16, 15, 14, 13, 12):
            f = font(cap, SMOOCH, 800, "C"); tw = f.getlength(t)
            if tw <= end - left:
                break
        put(dr, min(max(left, COPY_MID - tw / 2), end - tw), 1093, t, f, W, ref="C")
    return o, m.convert("RGB"), info


def credit_line(year, artist=None, photo=False):
    """The printed copyright line, from get-diced's art_year, artist and art_photo."""
    t = f"Copyright SRG Universe {year}."
    return f"{t} {'Photo' if photo else 'Illustrated'} By {artist}." if artist else t


def credit_of(c):
    """draw()'s credit argument for a card, or None when get-diced has no year for it."""
    return (c["art_year"], c.get("artist"), c.get("art_photo", False)) if c.get("art_year") else None


@functools.lru_cache(None)
def text_lines():
    """db_uuid -> printed lines of rules text (measure_lines.py)."""
    return json.load(open(HERE + "text_lines.json"))


@functools.lru_cache(None)
def text_layout():
    """db_uuid -> {"tops", "widths"} of the printed lines, where measured (measure_lines.py)."""
    return json.load(open(HERE + "text_layout.json"))


@functools.lru_cache(None)
def load_lay():
    return json.load(open(HERE + "layouts.json"))


def load():
    cards = [c for c in yaml.load(open(CARDS + "cards.yaml"), yaml.CSafeLoader) if c["card_type"] == "MainDeckCard"]
    lay = json.load(open(HERE + "layouts.json"))
    whole = json.load(open(HERE + "whole_image.json"))   # uuid -> [name, why]: never drawn, keep the full image
    return [c for c in cards if lay.get(c["db_uuid"]) and lay[c["db_uuid"]][1] >= .5 and c["db_uuid"] not in whole], lay


if __name__ == "__main__":
    cards, lay = load(); by = {c["name"]: c for c in cards}
    pick = [by[n] for n in sys.argv[1:]]
    s = Image.new("RGB", (1000, 720 * len(pick)), (90, 90, 90))
    for i, c in enumerate(pick):
        o, m, info = draw(c, lay[c["db_uuid"]], credit_of(c), lines=text_lines().get(c["db_uuid"]),
                       printed=text_layout().get(c["db_uuid"])); print(c["name"], info)
        for j, im in enumerate((o, m)):
            s.paste(im.resize((492, 704), Image.LANCZOS), (j * 500 + 4, i * 720 + 8))
    s.save("mockup.png")
