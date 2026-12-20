"""Second opinion on the year: find "verse 20" on each line, then classify the last two digits.

Trained on every settled year (typed, answered or read confidently) with plain numpy: shrunk
linear discriminant on the darkest channel, with blurred copies because the hard scans are blurry.
    year_digits.py ANSWERS.csv...   writes reads/year_digits.json  {uuid: [[year, share], ...]}
"""
import collections, csv
from multiprocessing import Pool
from PIL import ImageFilter
from credits import *
import draw_card as d
C, L = d.load()
card = {c["db_uuid"]: c for c in C}
S = 3; BOX = (130, 1062, 702, 1152)


def strip(u):
    return np.array(line(card[u], L[u], BOX, S)).min(2).astype(np.float32)


def ncc(im, t):
    """Normalised correlation of t at every place in im."""
    t = t - t.mean(); h, w = t.shape; H, W = im.shape
    f = np.fft.irfft2(np.fft.rfft2(im, (384, 2048)) * np.fft.rfft2(t[::-1, ::-1], (384, 2048)), (384, 2048))[h - 1:H, w - 1:W]
    c = lambda a: np.pad(a.cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    box = lambda a: (c(a)[h:, w:] - c(a)[:-h, w:] - c(a)[h:, :-w] + c(a)[:-h, :-w])
    z = im.astype(np.float64); v = box(z * z) - box(z) ** 2 / (h * w)
    return f / np.sqrt(np.maximum(v, 1) * (t * t).sum())


def find(a):
    u, t = a
    r = ncc(strip(u), t); y, x = np.unravel_index(r.argmax(), r.shape)
    return u, int(x), int(y), float(r[y, x])


def patch(a):
    """Normalised pixels right of the found text: the digits after "20", in three sharpnesses."""
    u, x, y, w, h, gap = a
    im = strip(u)[max(0, y - 3):y + h + 3, x + w - gap:x + w + 66]
    im = np.clip(im, 0, 255).astype(np.uint8)
    im = np.pad(im, ((0, h + 6 - im.shape[0]), (0, 66 + gap - im.shape[1])), mode="edge")
    out = []
    for b in (0, 1.5, 3):
        p = np.array(Image.fromarray(im).filter(ImageFilter.GaussianBlur(b))) if b else im
        p = np.array(Image.fromarray(p).resize((p.shape[1] // 2, p.shape[0] // 2), Image.BOX))
        out.append(((p - p.mean()) / (p.std() + 1e-3)).ravel())
    return u, out


def fit(X, y, lam=.3):
    ks = sorted(set(y)); y = np.array(y); M = np.array([X[y == k].mean(0) for k in ks])
    Z = X - M[[ks.index(v) for v in y]]
    S_ = Z.T @ Z / len(Z); S_ = (1 - lam) * S_ + lam * np.trace(S_) / len(S_) * np.eye(len(S_))
    W = np.linalg.solve(S_, M.T); return ks, W, -.5 * (M.T * W).sum(0)


def guess(m, X):
    s = X @ m[1] + m[2]; s = s - s.max(1, keepdims=True); p = np.exp(s); return p / p.sum(1, keepdims=True)


def settled():
    out = {r["db_uuid"]: r["year"] for r in csv.DictReader(open(HERE + "results.csv"))}
    for f in sys.argv[1:]:
        out.update({r["db_uuid"]: r["year"] for r in csv.DictReader(open(f)) if r["section"] != "new" and r["status"] == "ok"})
    return {u: y for u, y in out.items() if re.fullmatch(r"20\d\d", y) and u in card}


if __name__ == "__main__":
    Y = settled(); us = list(card)
    t = strip(next(c["db_uuid"] for c in C if c["name"] == "Body Punches"))[84:152, 405:718]
    with Pool(8) as p:
        for _ in range(2):             # second pass uses the average of the best matches
            F = {u: (x, y, s) for u, x, y, s in p.imap_unordered(find, [(u, t) for u in us], 32)}
            best = sorted(F, key=lambda u: -F[u][2])[:400]
            t = np.mean([strip(u)[F[u][1]:F[u][1] + t.shape[0], F[u][0]:F[u][0] + t.shape[1]] for u in best if F[u][0] + t.shape[1] <= 1716], 0)
        X = dict(p.imap_unordered(patch, [(u, x, y, t.shape[1], t.shape[0], 4) for u, (x, y, s) in F.items()], 32))
    if os.environ.get("SAVE"): np.savez(os.environ["SAVE"], ids=list(X), X=np.array(list(X.values()), np.float32))
    found = {u for u in us if F[u][2] >= .5}
    print("located", len(found), "of", len(us), "scores", np.percentile([f[2] for f in F.values()], [1, 5, 20, 50]).round(2))
    tr = [u for u in Y if u in found]; fold = {u: int(u[:6], 16) % 5 for u in tr}; P = {}
    for k in range(5):
        a = [u for u in tr if fold[u] != k]; b = [u for u in tr if fold[u] == k]
        m = fit(np.array([v for u in a for v in X[u]]), [Y[u] for u in a for _ in X[u]])
        for u, q in zip(b, guess(m, np.array([X[u][0] for u in b]))): P[u] = sorted(zip(m[0], q.round(3).tolist()), key=lambda z: -z[1])[:3]
    m = fit(np.array([v for u in tr for v in X[u]]), [Y[u] for u in tr for _ in X[u]])
    rest = [u for u in us if u not in P]
    for u, q in zip(rest, guess(m, np.array([X[u][0] for u in rest]))): P[u] = sorted(zip(m[0], q.round(3).tolist()), key=lambda z: -z[1])[:3]
    json.dump(dict(years=P, found={u: round(F[u][2], 3) for u in us}), open(HERE + "reads/year_digits.json", "w"))
    print("years", collections.Counter(Y[u] for u in tr))
    print("held-out right", sum(P[u][0][0] == Y[u] for u in tr), "of", len(tr))
    print("mistakes", collections.Counter((Y[u], P[u][0][0]) for u in tr if P[u][0][0] != Y[u]).most_common(20))
