"""crops.py OUT color|dark|tight [IDS.json]: write a line crop per framed card (or just those ids).

tight runs from the word "Copyright" to the card number, leaving out the logo.

color is the plain enlarged strip. dark keeps each pixel's darkest channel, where white text
stands out from the yellow watermark, on a slightly different crop: a second, independent look.
"""
from credits import *
from multiprocessing import Pool
from PIL import ImageOps
import draw_card as d
C, L = d.load()
out = sys.argv[1]
def one(c):
    u = c["db_uuid"]
    if sys.argv[2] == "dark":
        im = line(c, L[u], (60, 1058, 780, 1156), 2.5)
        im = ImageOps.autocontrast(Image.fromarray(np.array(im).min(2)), 1).convert("RGB")
    elif sys.argv[2] == "tight":
        x, sure = d.copyright_x(d.align(c, L[u][2]))
        im = line(c, L[u], (max(40, x - 10) if sure >= .45 else 150, 1066, 702, 1150), 3)
    else:
        im = line(c, L[u])
    im.save(f"{out}/{u}.png")
if __name__ == "__main__":
    os.makedirs(out, exist_ok=True)
    ids = set(json.load(open(sys.argv[3]))) if sys.argv[3:] else None
    cs = [c for c in C if ids is None or c["db_uuid"] in ids]
    with Pool(8) as p: p.map(one, cs, 16)
    print(len(cs))
