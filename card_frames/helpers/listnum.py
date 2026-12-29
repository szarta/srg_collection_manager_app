"""listnum.py N — the Facebook cache matches for main deck card #N: one line a card
(full art or framed, our picture's date, each cache copy as file:how:score:width),
and WORK/numNN.json. how: picture (art matches ours), title (matched by name),
title-art-differs (likely an alternate art: check with pair.py), unknown."""
import json
import os
import sys
import time
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

N = int(sys.argv[1])
rows = common.cache_index().values()
whole = json.load(open(common.FRAMES / "whole_image.json"))
cards = {c["db_uuid"]: c for c in common.load_cards()}
g = defaultdict(list)
for r in rows:
    c = cards.get(r.get("uuid") or "")
    if c and c["card_type"] == "MainDeckCard" and c.get("deck_card_number") == N:
        g[r["uuid"]].append(r)
out = []
for u, v in sorted(g.items(), key=lambda kv: cards[kv[0]]["name"]):
    v.sort(key=lambda r: -(r["box"][2] - r["box"][0]))
    day = time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(common.ours(u))))
    copies = " ".join(f"{r['file'][:28]}:{r['how']}:{r['s1']}:{r['box'][2] - r['box'][0]}" for r in v)
    print(f"{cards[u]['name'][:40]:40} {'whole' if u in whole else 'framed':6} ours={day} {copies}")
    out.append(dict(uuid=u, whole=u in whole, copies=[r["file"] for r in v], how=[r["how"] for r in v]))
json.dump(out, open(common.WORK / f"num{N:02d}.json", "w"))
