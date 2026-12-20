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
TOKEN_RE = re.compile(r"\b(" + "|".join(KW) + r")(?=S?\b)|([\ue000\ue001])")
BOX = {"Strike": ((62, 62, 30), KW["STRIKE"]), "Grapple": ((225, 232, 245), (50, 85, 165)),
       "Submission": ((235, 225, 245), (100, 50, 150))}
WIN = {"A": (38, 198, 715, 603), "B": (19, 154, 734, 632), "C": (19, 143, 738, 682)}
LAMP_DX = {"Strike": 108, "Grapple": 38, "Submission": 8}  # template lamp -> usual printed place
SKILLS = ("power", "technique", "agility", "strike", "submission", "grapple")
W = (255, 255, 255)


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
    t = copy_template(); h, w = t.shape
    g = np.array(orig.convert("L").crop((35, 1072, 35 + 420, 1132))).astype(float)
    v = np.lib.stride_tricks.sliding_window_view(g, (h, w))
    m = v.mean((2, 3), keepdims=True); sd = v.std((2, 3)) + 4
    s = np.einsum("ijkl,kl->ij", v - m, t) / sd
    y, x = np.unravel_index(s.argmax(), s.shape)
    return 35 + int(x), float(s[y, x])


def corner_logo(orig, frame, right):
    """Cut what's printed bottom left out of the card: keep only what differs from the frame."""
    box = (36, 1036, right, 1149)
    p = np.array(orig.crop(box)).astype(float)
    f = np.array(frame.convert("RGB").crop(box)).astype(float)
    ring = np.ones(p.shape[:2], bool); ring[12:-6, :] = False
    gain = np.clip(np.median(f[ring], 0) / np.maximum(np.median(p[ring], 0), 1), .5, 2)
    d = np.abs(p * gain - f).max(2)
    d = np.array(Image.fromarray(np.clip(d, 0, 255).astype("uint8")).filter(ImageFilter.GaussianBlur(3))).astype(float)
    a = Image.fromarray((np.clip((d - 26) / 18, 0, 1) * 255).astype("uint8"))
    a = a.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(1.2))
    edge = Image.new("L", a.size, 0); edge.paste(255, (0, 3, a.width - 2, a.height - 3))
    a = Image.fromarray(np.minimum(np.array(a), np.array(edge.filter(ImageFilter.GaussianBlur(1.5)))))
    out = Image.fromarray(p.astype("uint8")).convert("RGBA"); out.putalpha(a)
    return out, box[:2], float((np.array(a) > 128).mean())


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
    for cap in range(46, 33, -1):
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


def draw_rules(im, dr, text):
    text = re.sub(r'(^|[\s(])"', "\\1\u201c", symbols(text.upper())).replace('"', "\u201d").replace("'", "\u2019")
    for cap in range(32, 11, -1):
        f = font(cap); ls = balanced(text, f, 575)
        if len(ls) * cap * 1.19 < 272:
            break
    y = 868 - len(ls) * cap * 1.19 / 2
    for l in ls:
        x = 413 - length(f, l) / 2
        for p in filter(None, TOKEN_RE.split(l)):
            if p in ICON:
                file, h, adv = ICON[p]; ic = layer(file); hh = round(h * cap)
                ic = ic.resize((round(hh * ic.width / ic.height), hh), Image.LANCZOS)
                im.alpha_composite(ic, (round(x + (adv * cap - ic.width) / 2), round(y + cap / 2 - hh / 2)))
                x += adv * cap
            else:
                put(dr, x, y, p, f, KW.get(p, W)); x += f.getlength(p)
        y += cap * 1.19
    return cap, len(ls)


def draw(c, layout, credit=None, quality=45):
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

    cx, sure = copyright_x(o); info["copyright_x"], info["copyright_sure"] = cx, round(sure, 2)
    left = None; shared = badge(c)
    if shared:
        t = layer(shared).resize((74, 74), Image.LANCZOS); m.alpha_composite(t, (48, 1056)); left = 130
    elif c.get("logos") or c.get("requirements"):
        right = cx - 3 if sure > .5 else 150
        lg, at, cover = corner_logo(o, frame, max(80, min(right, 290)))
        info["logo_cover"] = round(cover, 3); m.alpha_composite(lg, at); left = max(80, min(right, 290)) + 3

    dr = ImageDraw.Draw(m); name = printed_name(c["name"]).upper().replace("'", "\u2019")
    f = font(27); typ = k.upper(); tw = f.getlength(typ); play = {"Followup": "FOLLOW UP"}.get(c["play_order"], c["play_order"].upper())
    info["name_cap"] = draw_name(dr, name, 774 - max(tw, f.getlength(play)) - 14 - 48)
    put(dr, 774, 93, play, f, W, True)
    dr.rectangle((774 - tw - 4, 127, 776, 162), fill=BOX[k][0]); put(dr, 774, 131, typ, f, BOX[k][1], True)
    info["text_cap"], info["lines"] = draw_rules(m, dr, c["card_text"] or "")
    num = f"#{c['deck_card_number']:02d}"; put(dr, 767, 1089, num, font(34), W, True)
    if credit:
        t = f"Copyright SRG Universe {credit[0]}. Illustrated By {credit[1]}."; end = 767 - font(34).getlength(num) - 10
        for cap in (17, 16, 15, 14, 13, 12):
            f = font(cap, SMOOCH, 800, "C"); tw = f.getlength(t)
            if tw <= end - (left or 48):
                break
        put(dr, left if left else max(48, 390 - tw / 2), 1093, t, f, W, ref="C")
    return o, m.convert("RGB"), info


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
        o, m, info = draw(c, lay[c["db_uuid"]], ("2024", "Test Artist")); print(c["name"], info)
        for j, im in enumerate((o, m)):
            s.paste(im.resize((492, 704), Image.LANCZOS), (j * 500 + 4, i * 720 + 8))
    s.save("mockup.png")
