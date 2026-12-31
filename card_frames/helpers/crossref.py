"""crossref.py N — compare get-diced's main deck #N cards with srgpc.net and
the SRG store (supershowthegame.com).

Reads both sites' sitemaps (cached a day in WORK/xref/), srgpc card pages
(WORK/xref/pc/) and store product pages (WORK/store/, shared with
bigger_source.py). Writes WORK/xref/NN.json and prints a summary:

  pc_bad / srg_bad      our link isn't in the site's sitemap
  pc_unused / srg_unused  site pages for #N no card links to
  pc_name / srg_name    the page's card name differs from ours
  pc_text / srg_text    the site's text differs from ours (case, quotes, spaces ignored)
  srg_artist            the store's "Illustrated By" differs from our artist
  nolink_pc / nolink_srg  main cards without a link
  nocredit              cards without artist or art_year (year-only TNA/NJPW
                        cards are listed too: check them by eye)

Alt arts count as using a link but are not compared. Run with get-diced's venv.
LOGOLESS=1 checks only cards without logos (#28–#30 are mostly competitor finishes).
"""
import html
import json
import os
import re
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

N = int(sys.argv[1])
X = common.WORK / "xref"
(X / "pc").mkdir(parents=True, exist_ok=True)
STORE = common.WORK / "store"
STORE.mkdir(parents=True, exist_ok=True)
UA = ["-A", "get-diced-check"]


def get(url, path, max_age=None):
    if path.exists() and path.stat().st_size and (max_age is None or time.time() - path.stat().st_mtime < max_age):
        return path.read_text(errors="replace")
    subprocess.run(["curl", "-sL", "-m", "60", *UA, "-o", str(path), url])
    time.sleep(0.5)
    return path.read_text(errors="replace") if path.exists() else ""


def locs(t):
    return re.findall(r"<loc>([^<]+)", t)


DAY = 86400
pc_all, srg_all = [], []
for i in range(1, 6):
    t = get(f"https://www.srgpc.net/wp-sitemap-posts-post-{i}.xml", X / f"pc_post{i}.xml", DAY)
    if "<loc>" not in t:
        break
    pc_all += locs(t)
for s in ["", "2", "3", "4", "5"]:
    t = get(f"https://supershowthegame.com/product-sitemap{s}.xml", X / f"srg_ps{s or 1}.xml", DAY)
    if "<loc>" not in t:
        break
    srg_all += locs(t)


def nu(u):
    return u.strip().replace("http://", "https://").rstrip("/") + "/"


pc_set = {nu(u) for u in pc_all if re.search(rf"srgpc\.net/(cards?/{N}/[^/]+|{N}-[^/]+)/?$", u)}
srg_set = {nu(u) for u in srg_all if re.search(rf"/product/{N:02d}-", u)}


def nt(s):
    s = (s or "").translate(str.maketrans("\u2019\u2018\u201c\u201d\u2013\u2014", "''\"\"--"))
    return re.sub(r"\s+", " ", s).strip().lower()


def nn(s):
    return re.sub(r"[^a-z0-9]", "", nt(re.sub(r"\s*\((V\d|ALT-\d+)\)", "", s or "")))


def pc_page(u):
    t = get(u, X / "pc" / (re.sub("/", "_", u.replace("https://www.srgpc.net/", "").rstrip("/")) + ".html"))
    m = re.search(r'<h1 class="entry-title"[^>]*>([^<]*)', t)
    name = re.sub(r"^#\s*\d+\s*[\u2013-]\s*", "", html.unescape(m.group(1))).strip() if m else ""
    i = t.find("entry-content", t.find("<article"))
    s = t[i:]
    s = s[: s.find("Compendium")] if "Compendium" in s else s[:3000]
    s = re.sub(r"<br\s*/?>", "\n", s)
    s = re.sub(r"</(p|h\d|li|div)>", "\n", s)
    s = html.unescape(re.sub(r"<[^>]+>", "", s)).replace('entry-content" itemprop="text">', "")
    return name, s.strip()


def srg_page(u):
    t = get(u, STORE / (u.rstrip("/").split("/")[-1] + ".html"))
    m = re.search(r'og:title" content="([^"]*)', t)
    name = re.sub(r"^#?\s*\d+\s*[\u2013-]\s*", "", html.unescape(m.group(1))).strip() if m else ""
    d = re.search(r'og:description" content="([^"]*)', t)
    d = html.unescape(d.group(1)) if d else ""
    text = re.search(r"Card Text:\s*(.*?)\s*(Illustrated By:|$)", d)
    art = re.search(r"Illustrated By:\s*([^\n]*?)\s*(\xa0|$)", d)
    img = re.search(r'og:image" content="([^"]+)', t)
    return name, text.group(1) if text else "", art.group(1).strip() if art else "", img.group(1) if img else ""


cards = [c for c in common.load_cards() if c.get("deck_card_number") == N and c.get("card_type") == "MainDeckCard"]
if os.environ.get("LOGOLESS"): cards = [c for c in cards if not c.get("logos")]
ours = [c for c in cards if not c.get("alt_art_of")]
alts = [c for c in cards if c.get("alt_art_of")]
out = {k: [] for k in ("pc_bad", "srg_bad", "pc_name", "srg_name", "pc_text", "nolink_pc", "nolink_srg", "nocredit", "srg_text", "srg_artist")}
used_pc, used_srg = set(), set()
for c in ours:
    pu, su = c.get("srgpc_url"), c.get("srg_url")
    if pu:
        if nu(pu) not in pc_set:
            out["pc_bad"].append([c["name"], pu])
        used_pc.add(nu(pu))
        n, t = pc_page(nu(pu))
        if nn(n) != nn(c["name"]):
            out["pc_name"].append([c["name"], n, pu])
        if nt(t) != nt(c.get("card_text")):
            out["pc_text"].append([c["name"], c.get("card_text"), t, pu])
    else:
        out["nolink_pc"].append(c["name"])
    if su:
        if nu(su) not in srg_set:
            out["srg_bad"].append([c["name"], su])
        used_srg.add(nu(su))
        n, t, a, _ = srg_page(nu(su))
        if nn(n) != nn(c["name"]):
            out["srg_name"].append([c["name"], n, su])
        if t and nt(t) != nt(c.get("card_text")):
            out["srg_text"].append([c["name"], c.get("card_text"), t, su])
        if a and c.get("artist") and nn(a) != nn(c["artist"]):
            out["srg_artist"].append([c["name"], c["artist"], a, su])
    else:
        out["nolink_srg"].append(c["name"])
for c in cards:
    if not (c.get("artist") and c.get("art_year")):
        out["nocredit"].append([c["name"], c["db_uuid"], c.get("artist"), c.get("art_year")])
for a in alts:
    for k, s in (("srgpc_url", used_pc), ("srg_url", used_srg)):
        if a.get(k):
            s.add(nu(a[k]))
out["pc_unused"] = [[u, pc_page(u)[0]] for u in sorted(pc_set - used_pc)]
out["srg_unused"] = [[u, *srg_page(u)] for u in sorted(srg_set - used_srg)]
dest = X / f"{N:02d}.json"
json.dump(out, open(dest, "w"), indent=1, ensure_ascii=False)
print(f"#{N}: {len(ours)} main cards, {len(alts)} alts; srgpc {len(pc_set)} pages, store {len(srg_set)} pages")
print({k: len(v) for k, v in out.items()}, "->", dest)
