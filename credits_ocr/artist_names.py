"""Second opinion on the artist: find "Illustrated By" and classify the printed name among the known artists.

Same method as year_digits.py. artist_names.py ANSWERS.csv...  writes reads/artist_names.json
"""
from year_digits import *
WIDE = 400


def patch(a):
    u, x, y, w, h = a
    im = np.clip(strip(u)[max(0, y - 3):y + h + 3, x + w - 6:x + w + WIDE], 0, 255).astype(np.uint8)
    im = np.pad(im, ((0, h + 6 - im.shape[0]), (0, WIDE + 6 - im.shape[1])), mode="edge")
    out = []
    for b in (0, 2):
        p = Image.fromarray(im).filter(ImageFilter.GaussianBlur(b)) if b else Image.fromarray(im)
        p = np.array(p.resize((im.shape[1] // 3, im.shape[0] // 3), Image.BOX)).astype(np.float32)
        out.append(((p - p.mean()) / (p.std() + 1e-3)).ravel())
    return u, out


def names():
    out = {r["db_uuid"]: r["artist"] for r in csv.DictReader(open(HERE + "results.csv")) if r["credit"] != "Photo"}
    for f in sys.argv[1:]:
        for r in csv.DictReader(open(f)):
            if r["section"] != "new": out.pop(r["db_uuid"], 0)
            if r["section"] != "new" and r["status"] == "ok" and r["credit"] == "Illustrated":
                out[r["db_uuid"]] = re.sub(r" in 20\d\d$", "", r["artist"]).replace("Val Lomax", "Val Tarroza")
    return {u: a for u, a in out.items() if a and "(" not in a and u in card}


if __name__ == "__main__":
    Y = names(); us = list(card)
    t = strip(next(c["db_uuid"] for c in C if c["name"] == "Body Punches"))[84:158, 806:1172]
    with Pool(8) as p:
        F = {u: (x, y, s) for u, x, y, s in p.imap_unordered(find, [(u, t) for u in us], 32)}
        X = dict(p.imap_unordered(patch, [(u, x, y, t.shape[1], t.shape[0]) for u, (x, y, s) in F.items()], 32))
    n = collections.Counter(Y.values()); tr = [u for u in Y if F[u][2] >= .5 and n[Y[u]] >= 3]
    fold = {u: int(u[:6], 16) % 5 for u in tr}; P = {}
    top = lambda m, q: sorted(zip(m[0], q.round(3).tolist()), key=lambda z: -z[1])[:3]
    for k in range(5):
        a = [u for u in tr if fold[u] != k]; b = [u for u in tr if fold[u] == k]
        m = fit(np.array([v for u in a for v in X[u]]), [Y[u] for u in a for _ in X[u]])
        for u, q in zip(b, guess(m, np.array([X[u][0] for u in b]))): P[u] = top(m, q)
    m = fit(np.array([v for u in tr for v in X[u]]), [Y[u] for u in tr for _ in X[u]])
    rest = [u for u in us if u not in P]
    for u, q in zip(rest, guess(m, np.array([X[u][0] for u in rest]))): P[u] = top(m, q)
    json.dump(dict(names=P, found={u: round(F[u][2], 3) for u in us}), open(HERE + "reads/artist_names.json", "w"))
    print("held-out right", sum(P[u][0][0] == Y[u] for u in tr), "of", len(tr))
    print("mistakes", collections.Counter((Y[u], P[u][0][0]) for u in tr if P[u][0][0] != Y[u]).most_common(40))
