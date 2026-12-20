"""Put every source together: write results.csv and a review page with only what is still open.

    settle.py OUTDIR CROPS ANSWERS.csv...     later answer files win

Order: typed by Brandon, answered on a review page, confident OCR, then two sources that agree.
Sources: OCR, year_digits.py, artist_names.py, and the sister finishes (a logo with exactly three
finishes: 96% share artist and year). Brandon's answers are never changed here; AGAIN asks once more.
"""
import collections, csv
from PIL import Image
import combine as k
from credits import *
import draw_card as d

OUT, CROPS, FILES = sys.argv[1].rstrip("/") + "/", sys.argv[2].rstrip("/") + "/", sys.argv[3:]
# one spelling per artist, as Brandon decided (the first from his review, the rest printed so on cards)
RENAME = {"Val Lomax": "Val Tarroza", "Kolesnik": "Alina Kolesnik", "Mike Denoya": "Michael Denoya",
          "Greg Shockley": "Gregory Shockley", "Jyreme McMillen": "Jyreme McMillon",
          "Roval Tarroza": "Roval & Val Tarroza"}       # a collaboration of the two
# answers that the pictures seem to contradict: name -> (year, artist) suggested
AGAIN = json.load(open(HERE + "again.json"))
C, _ = d.load(); card = {c["db_uuid"]: c for c in C}
R, N, T = k.load(), k.artists(), truth()     # match the names as printed; RENAME then gives the agreed spelling
DG = json.load(open(HERE + "reads/year_digits.json"))["years"]
NM = json.load(open(HERE + "reads/artist_names.json")); NM, FOUND = NM["names"], NM["found"]

ANS = {}
# a download also repeats older answers still kept in the browser, so the round decides, then the file:
# first page, second look, recheck, then answers given in chat
RANK = {"artist": 0, "year": 0, "sample": 0, "again": 1, "recheck": 2}
for _, _, _, r in sorted((RANK.get(r["section"], 3), i, j, r) for i, f in enumerate(FILES) for j, r in enumerate(csv.DictReader(open(f)))):
    if r["section"] != "new": ANS[r["db_uuid"]] = r
read = {u: k.decide(r, N, RENAME) for u, r in R.items() if u in card}
fixn = lambda a: RENAME.get(a, a)
done = {}                                               # uuid -> (year, credit, artist, partner, source)
for u, r in read.items():
    if r[1] and r[3]: done[u] = (r[0], r[2][1], fixn(r[2][0]), r[4], "read")
for u, (y, a) in T.items():
    if u in card: done[u] = (y, "", a, "", "typed by Brandon")
for u, r in ANS.items():
    if u in card and r["status"] == "ok" and re.fullmatch(r"20\d\d", r["year"]) and r["year"] >= "2014":
        done[u] = (r["year"], r["credit"], fixn(r["artist"]), read[u][4], "checked by Brandon")

trio = collections.defaultdict(list)
for c in C:
    if c.get("play_order") == "Finish" and len(c.get("logos") or []) == 1: trio[c["logos"][0]].append(c["db_uuid"])


def sisters(u, i):
    v = trio.get((card[u].get("logos") or [""])[0], [])
    o = {done[x][i] for x in v if x != u and x in done}
    return o.pop() if u in v and len(v) == 3 and sum(x in done for x in v) == 3 - (u not in done) and len(o) == 1 else None


def settle(u):
    """(year, year settled, credit, artist, artist settled)"""
    y, ysure, (a, kind), asure, _ = read[u]; a = fixn(a)
    (dy, dp), sy = DG[u][0], sisters(u, 0)
    (na, np_), sa = NM[u][0], sisters(u, 2)
    kinds = [x["kind"] for x in R[u].values() if x["kind"]]
    printed = any(x != "none" for x in kinds)
    if not ysure:
        ocr = collections.Counter(x["year"] for x in R[u].values() if x["year"] and x["year"] >= "2014")
        against = any(v >= 2 and v > ocr[dy] for o, v in ocr.items() if o != dy)
        if not against and dp >= .95 and (dy == y or dy == sy) and sy in (None, dy): y, ysure = dy, True
        else: y = sy or dy
    if not asure:
        named = printed and kind != "Photo" and np_ >= .95 and FOUND[u] >= .6
        if named and (na == a or na == sa) and sa in (None, na): a, kind, asure = na, "Illustrated", True
        elif not printed and len(kinds) >= 3 and sa == "": a, kind, asure = "", "none", True
        elif printed and kind != "Photo": a, kind = na, "Illustrated"
    return y, ysure, kind or "Illustrated", a, asure


rows = []
for _ in range(3):                                      # newly settled finishes can settle their sisters
    rows = []
    for c in C:
        u = c["db_uuid"]
        if u in done or c["name"] in AGAIN or (u in ANS and ANS[u]["status"] == "unreadable"): continue
        y, ys, kind, a, as_ = settle(u)
        if ys and as_ and u not in ANS: done[u] = (y, kind, a, read[u][4], "two checks agree")
        else: rows.append(dict(id=u, name=c["name"], num=f"#{c['deck_card_number']}", year=y, artist=a, kind=kind, holder=read[u][4], cy=not ys, ca=not as_))
if __name__ == "__main__":
    again = []
    for n, (y, a) in AGAIN.items():
        u = next(c["db_uuid"] for c in C if c["name"] == n); was = ANS.get(u) or {}
        if (was.get("section") or "") == "again" or u in done: continue
        again.append(dict(id=u, name=n, num=f"#{card[u]['deck_card_number']}", year=y, artist=a, kind="Illustrated", holder="",
                          cy=y != was.get("year"), ca=a != was.get("artist") and " in 20" not in was.get("artist", ""), was=f"you had {was.get('year') or 'no year'}, {was.get('artist') or 'no artist'}"))
    # answers of 2010-2013: so far always a blurred 2018/2019, so ask once more with the digit check's year
    recheck = []
    for r in list(rows):
        w = ANS.get(r["id"])
        if w and w["year"] and w["year"] < "2014":
            rows.remove(r); u = r["id"]
            recheck.append(dict(r, year=DG[u][0][0], artist=fixn(re.sub(r" in 20\d\d$", "", w["artist"])), kind=w["credit"] or "Illustrated", cy=True, ca=False, was=f"you had {w['year']}; the digit check reads {DG[u][0][0]}"))
    cnt = collections.Counter(r["artist"] for r in rows if r["ca"])
    art = sorted([r for r in rows if r["ca"]], key=lambda r: (-cnt[r["artist"]], r["artist"], r["cy"], r["name"]))
    yr = sorted([r for r in rows if not r["ca"]], key=lambda r: (r["year"], r["artist"]))
    for r in again + rows:
        for kd in ("color", "dark"):
            dst, src = f"{OUT}img/{r['id']}_{kd}.webp", f"{CROPS}{kd}/{r['id']}.png"
            if not os.path.exists(dst): Image.open(src).convert("RGB").save(dst, quality=80)
    secs = [["recheck", "Before 2014?", "You answered 2010 on these. Every blurry 2010 checked so far has turned out to be 2018 or 2019, so the digit check's year is filled in. Change it if the card really says otherwise.", recheck],
            ["again", "Second look", "The picture seems to say something else than your answer on these. My suggestion is filled in; change it back if you were right.", again],
            ["artist", "Artist to check", "Grouped by my best guess. Fix the wrong ones, then mark the group OK.", art],
            ["year", "Year to check", "The artist is settled on these. Only the year needs you.", yr]]
    json_ = json.dumps(dict(secs=secs, new=[], names=sorted({RENAME.get(n, n) for n in N})))
    open(OUT + "review.html", "w").write(open(HERE + "review.html").read().replace("/*DATA*/null", json_.replace("</", "<\\/")))
    with open(HERE + "results.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["db_uuid", "name", "number", "year", "credit", "artist", "partner", "source"])
        for c in C:
            u = c["db_uuid"]
            if u in done: w.writerow([u, c["name"], f"#{c['deck_card_number']}", *done[u]])
    print("settled", len(done), "of", len(C), collections.Counter(v[4] for v in done.values()))
    print("recheck", len(recheck), "again", len(again), "artist", len(art), "year", len(yr), "both", sum(r["cy"] for r in art), cnt.most_common())
