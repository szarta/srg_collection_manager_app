"""sheets.py BATCHDIR uuid ... — BATCHDIR/sheetN.jpg, four side-by-sides (from redraw.py) a sheet."""
import sys

from PIL import Image

B = sys.argv[1].rstrip("/") + "/"
us = sys.argv[2:]
for n in range(0, len(us), 4):
    ims = [Image.open(B + "out/" + u + ".jpg") for u in us[n : n + 4]]
    s = Image.new("RGB", (2000, 720 * ((len(ims) + 1) // 2)), "white")
    for k, i in enumerate(ims):
        s.paste(i, ((k % 2) * 1000, (k // 2) * 720))
    s.save(B + f"sheet{n // 4}.jpg", quality=85)
print((len(us) + 3) // 4)
