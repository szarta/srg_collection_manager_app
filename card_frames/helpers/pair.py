"""pair.py OUT.jpg "cachefile=Card Name" ... — cache copy beside our picture, a pair each (H=height, default 420)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
from PIL import Image  # noqa: E402

idx = common.cache_index()
cards = {c["name"]: c["db_uuid"] for c in common.load_cards()}
H = int(os.environ.get("H", 420))
out = []
for a in sys.argv[2:]:
    f, n = a.split("=", 1)
    u = cards[n]
    for i in (
        Image.open(common.WORK / "fb" / f).convert("RGB").crop(idx[f]["box"]),
        Image.open(common.ours(u)).convert("RGB"),
    ):
        out.append(i.resize((int(i.width * H / i.height), H)))
s = Image.new("RGB", (sum(i.width for i in out) + 12 * len(out), H), "white")
x = 0
for k, i in enumerate(out):
    s.paste(i, (x, 0))
    x += i.width + (22 if k % 2 else 2)
s.save(sys.argv[1], quality=88)
