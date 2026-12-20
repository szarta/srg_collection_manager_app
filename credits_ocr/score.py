"""score.py READS.jsonl ...: compare readings with the rows Brandon typed."""
import difflib, math, unicodedata
from credits import *

def norm(s):
    return re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower())

def parse(r):
    """year, probability of that year's two digits, artist text as read"""
    t = r["text"]
    m = re.search(r"\b(20[0-3]\d)\b", t)
    a = re.search(r"llustrated\s*By:?\s*(.*?)\s*(?:#\s*\d|\n\s*\n|$)", t, re.S | re.I)
    p, seen = 1.0, ""
    if m:
        for tok, alts in r["tokens"]:
            before, seen = seen, seen + tok
            if len(seen) > m.start(1) + 2 and len(before) < m.end(1):
                top = {}
                for k, v in alts: top[k] = math.exp(v)
                p *= top.get(tok, 0)
    return (m[1] if m else None), p, re.sub(r"\s+", " ", a[1]).strip(" .") if a else None

def match(text, names):
    """best and second-best known artist with similarity 0..1; text after the name is ignored"""
    t = norm(text or "")
    def sim(n):
        n = norm(n)
        return max(difflib.SequenceMatcher(None, t[:k], n, False).ratio() for k in range(max(1, len(n) - 2), len(n) + 3))
    s = sorted(((sim(n), n) for n in names), reverse=True)
    return s[0], s[1]

if __name__ == "__main__":
    T = truth(); names = sorted({a for _, a in T.values() if a and "(" not in a})
    for f in sys.argv[1:]:
        R = [json.loads(l) for l in open(f)]; ok = oka = n = 0
        for r in R:
            y, a = T[r["id"]]; ry, p, ra = parse(r); (s, b), (s2, _) = match(ra, names); n += 1
            ok += ry == y; oka += b == a
            if ry != y or b != a or s < .8: print(r["id"][:8], "typed", y, a, "| read", ry, f"{p:.2f}", repr(ra), f"-> {b} {s:.2f}/{s2:.2f}", "" if ry else repr(r["text"]))
        print(f, n, "year right", ok, "artist right", oka, "lowest p:", sorted(round(parse(r)[1], 2) for r in R)[:12])
