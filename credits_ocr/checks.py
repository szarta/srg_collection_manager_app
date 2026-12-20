"""Cross-checks on the confident years: finishes of one logo usually share a year, V1 is never newer than V2."""
import collections
import combine as k
from credits import *
import draw_card as d


def odd_years(res, cards):
    by = collections.defaultdict(list)
    for c in cards:
        u = c["db_uuid"]
        if c.get("play_order") == "Finish" and len(c.get("logos") or []) == 1 and u in res and res[u][1]:
            by[c["logos"][0]].append((res[u][0], u))
    out = {}
    for lg, v in by.items():
        n = collections.Counter(y for y, _ in v)
        top, m = n.most_common(1)[0]
        for y, u in v:
            if len(v) >= 3 and n[y] == 1 and m >= 2 and m >= len(v) - 1:
                out[u] = f"its {m} sister finishes ({lg}) read {top}"
    return out


def versions(res, cards):
    g = collections.defaultdict(list)
    for c in cards:
        m = re.match(r"(.*?)\s*\((.*?)V(\d)\)$", c["name"])
        if m: g[m[1], m[2]].append((int(m[3]), c))
    rev, n = [], collections.Counter()
    for v in g.values():
        v = sorted(v, key=lambda x: x[0])
        if len(v) < 2: continue
        r = [res.get(c["db_uuid"]) for _, c in v]
        if not all(x and x[1] for x in r): n["not readable or not framed"] += 1; continue
        ys = [x[0] for x in r]
        n["in order" if ys == sorted(ys) and len(set(ys)) > 1 else "same year" if len(set(ys)) == 1 else "reversed"] += 1
        if ys != sorted(ys): rev.append([(c["name"], c["db_uuid"], y) for (_, c), y in zip(v, ys)])
    return rev, n


if __name__ == "__main__":
    C, _ = d.load(); R, N, T = k.load(), k.artists(), truth()
    res = {u: k.decide(r, N) for u, r in R.items()}
    for u, (y, a) in T.items(): res[u] = (y, True, (a, ""), True, "")
    o = odd_years(res, C); nm = {c["db_uuid"]: c["name"] for c in C}
    print(len(o)); [print(nm[u], res[u][0], w, [(x["year"], round(x["p"], 2)) for x in R[u].values()]) for u, w in o.items()]
    rev, n = versions(res, C); print(n); [print(r) for r in rev]
    # does the 2014 cracked Strike frame etc. line up? spread of years per artist
    pa = collections.defaultdict(collections.Counter)
    for u, r in res.items():
        if r[1] and r[3]: pa[r[2][0]][r[0]] += 1
    for a, c in sorted(pa.items(), key=lambda x: -sum(x[1].values())):
        rare = {y: m for y, m in c.items() if m <= 1 and sum(c.values()) > 20}
        if rare: print(a, dict(sorted(c.items())), "rare", rare)
