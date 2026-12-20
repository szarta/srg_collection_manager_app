"""Combine the readings of each copyright line and decide which are sure.

Readings (reads/*.jsonl): color and dark strips by LightOnOCR-3-0.8B for every card, then
tight crops (no logo, no number) by the 0.8B and 4B models for cards still unsure.
"""
import collections, math
from credits import *
from score import match, norm

ORDER = ["color_0.8B", "dark_0.8B", "tight_0.8B", "tight_4B"]
# credited names seen on cards besides the ones Brandon typed (added after a look at the cards)
EXTRA = json.load(open(HERE + "more_artists.json")) if os.path.exists(HERE + "more_artists.json") else []
HOLDERS = ["NJPW", "MLW", "New South Wrestling"]


def interpret(r):
    """dict(year, p, kind, name, holder); kind None when no copyright line was read."""
    t = r["text"]
    out = dict(year=None, p=0, kind=None, name="", holder="")
    if "<figure" in t or "pyright" not in t:
        return out
    m = re.search(r"\b(20[0-3]\d)\b", t[t.index("pyright"):])
    if m:
        lo, p, seen = t.index("pyright") + m.start(1), 1.0, ""
        for tok, alts in r["tokens"]:
            before, seen = seen, seen + tok
            if len(seen) > lo + 2 and len(before) < lo + 4:
                p *= max([math.exp(v) for k, v in alts if k == tok] or [0])
        out.update(year=m[1], p=p)
    out["holder"] = next((h for h in HOLDERS if norm(h) in norm(t)), "")
    c = re.search(r"(llustrated|Photo)\w*\s*By:?\s*(.*?)\s*(?:#\s*\d|\n\s*\n|$)", t, re.S | re.I)
    if c:
        out.update(kind="Photo" if c[1].lower() == "photo" else "Illustrated", name=re.sub(r"\s+", " ", c[2]).strip(' ."'))
    elif m:
        out["kind"] = "none"
    return out


def load():
    R = {}
    for k in ORDER:
        f = f"{HERE}reads/{k}.jsonl"
        if os.path.exists(f):
            for r in map(json.loads, open(f)):
                R.setdefault(r["id"], {})[k] = interpret(r)
    return R


def artists():
    return sorted({a for _, a in truth().values() if a and "(" not in a} | set(EXTRA))


def decide(reads, names, alias=None):
    """(year, year sure, credit, credit sure, holder) from a card's readings.

    alias maps a printed variant to the agreed spelling, so the two are one artist, not rivals."""
    alias = alias or {}
    v = [r for r in reads.values() if r["kind"]]
    W = collections.Counter(); n = collections.Counter()
    for r in v:
        if r["year"] and "2014" <= r["year"] <= "2026":
            W[r["year"]] += r["p"]; n[r["year"]] += r["p"] > .95
    year = W.most_common(1)[0][0] if W else ""
    # every reading that saw a year must agree, at least two of them strongly
    ysure = bool(year) and n[year] >= 2 and all(r["year"] in (year, None) for r in v)
    votes, good = collections.Counter(), collections.Counter()
    for r in v:
        if r["kind"] == "none":
            votes["", "none"] += 1; good["", "none"] += 1; continue
        if alias:      # best score per artist, so a variant is never its own artist's rival
            best_of = {}
            for n in names:
                best_of[alias.get(n, n)] = max(best_of.get(alias.get(n, n), 0), match(r["name"], [n, n])[0][0])
            (s, a), (s2, _) = sorted(((v, n) for n, v in best_of.items()), reverse=True)[:2]
        else:
            (s, a), (s2, _) = match(r["name"], names)
        if s >= .6:
            votes[a, r["kind"]] += s; good[a, r["kind"]] += s >= .9 and s - s2 >= .15
    if not votes:
        return year, ysure, ("", ""), False, ""
    best = votes.most_common(1)[0][0]
    rivals = [k for k in votes if k != best and (good[k] or votes[k] > .5 * votes[best])]
    csure = good[best] >= 2 and not rivals and len(v) >= 2
    if best[0] == "" and not any(r["holder"] for r in v):
        csure = False          # no artist and no partner named: have a look
    h = collections.Counter(r["holder"] for r in v).most_common(1)[0][0]
    return year, ysure, best, csure, h


if __name__ == "__main__":
    R, N, T = load(), artists(), truth()
    res = {u: decide(r, N) for u, r in R.items()}
    print("sure of both", sum(a[1] and a[3] for a in res.values()), "| year unsure", sum(not a[1] for a in res.values()),
          "| credit unsure", sum(not a[3] for a in res.values()), "of", len(res))
    for u, (y, a) in T.items():
        if u in res:
            r = res[u]; a = "" if "(" in a else a
            if (r[1] and r[0] != y) or (r[3] and r[2][0] != a):
                print("SURE BUT DIFFERENT", u, "typed", y, a, "read", r)
    print("typed and sure of both:", sum(u in res and res[u][1] and res[u][3] for u in T), "of", sum(u in res for u in T))
    new = collections.Counter()
    for u, r in R.items():
        if not res[u][3]:
            k = {x["name"] for x in r.values() if x["kind"] in ("Illustrated", "Photo") and match(x["name"], N)[0][0] < .9}
            for x in k: new[x[:40]] += 1
    print([x for x in new.most_common(90) if x[1] > 1])
    json.dump([u for u, r in res.items() if not (r[1] and r[3])], open(HERE + "unsure.json", "w"))
