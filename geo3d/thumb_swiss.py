"""Composed thumbnails (atlas style) for "We Raised the Sea Until Switzerland Got a Beach" and its 3 Shorts.
python3 geo3d/thumb_swiss.py <folder with base_*.jpg from bases_swiss.json> geo3d/thumbs
long: a beach umbrella stuck on the new shore at Locarno (sea at the foot of the Alps); 1: the same, close; 2: two arrows, north or south; 3: an ocean ship stranded on dry land at Basel."""
import math, os, sys
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import thumbstyles as T
B, OUT = sys.argv[1], sys.argv[2]; os.makedirs(OUT, exist_ok=True)


def crop(name, cx, cy, w, tall):
    im = Image.open(os.path.join(B, f'base_{name}.jpg')).convert('RGB'); h = w * (16 / 9 if tall else 9 / 16)
    box = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2); k = (1080 if tall else 1920) / w
    return im.crop(tuple(int(v) for v in box)).resize((1080, 1920) if tall else (1920, 1080), Image.LANCZOS), (lambda x, y: ((x - box[0]) * k, (y - box[1]) * k))


def shadow(im, layer, dx, dy, blur):
    s = Image.new('RGBA', im.size, (0, 0, 0, 0)); a = layer.split()[-1].point(lambda v: v * .55); s.putalpha(a.filter(ImageFilter.GaussianBlur(blur)))
    blk = Image.new('RGBA', im.size, (0, 0, 0, 255)); blk.putalpha(s.split()[-1]); im.alpha_composite(blk, (int(dx), int(dy)))


def umbrella(im, x, y, size):
    """a big striped beach umbrella planted at x, y (foot of the pole), slightly tilted, with a towel"""
    r = size; S = int(r * 3); L = Image.new('RGBA', (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(L); cx, foot = S / 2, S * .92; K = (10, 10, 14, 255); top = foot - r * 1.55
    d.line([(cx, foot), (cx, top)], fill=K, width=int(r * .09)); d.line([(cx, foot), (cx, top)], fill=(240, 240, 240, 255), width=int(r * .05))
    n = 8; cols = [(255, 120, 0, 255), (255, 255, 255, 255)]; dome = lambda a: (cx + math.cos(a) * r, top + math.sin(a) * r * .62 + r * .05)
    for i in range(n):
        a0, a1 = math.pi + i * math.pi / n, math.pi + (i + 1) * math.pi / n
        pts = [(cx, top - r * .58)] + [dome(a0 + (a1 - a0) * t / 12) for t in range(13)]
        pts = [(cx, top - r * .6)] + [(cx + math.cos(a0 + (a1 - a0) * t / 12) * r, top + r * .05 - math.sin(a0 + (a1 - a0) * t / 12 - math.pi) * 0) for t in range(13)]
        q = [(cx + (px_ - cx), py_) for px_, py_ in pts]; d.polygon(q, fill=cols[i % 2])
    edge = [(cx + math.cos(math.pi + math.pi * t / 64) * r, top + r * .05) for t in range(65)]
    # dome outline: from the tip to both ends, and a scalloped rim
    d.line([(cx - r, top + r * .05), (cx, top - r * .6), (cx + r, top + r * .05)], fill=K, width=int(r * .05), joint='curve')
    for i in range(n):
        x0 = cx - r + i * 2 * r / n; d.arc([x0, top - r * .05, x0 + 2 * r / n, top + r * .15], 0, 180, fill=K, width=int(r * .045))
    for i in range(1, n): d.line([(cx, top - r * .6), (cx - r + i * 2 * r / n, top + r * .05)], fill=(10, 10, 14, 120), width=int(r * .015))
    d.ellipse([cx - r * .06, top - r * .72, cx + r * .06, top - r * .58], fill=K)
    L = L.rotate(-12, center=(cx, foot), resample=Image.BICUBIC)
    T_ = Image.new('RGBA', im.size, (0, 0, 0, 0)); dt = ImageDraw.Draw(T_)
    dt.polygon([(x - r * .75, y + r * .02), (x + r * .15, y - r * .06), (x + r * .55, y + r * .2), (x - r * .35, y + r * .3)], fill=(30, 170, 230, 255), outline=(10, 10, 14, 255), width=int(r * .035))
    for k in range(4): dt.line([(x - r * .6 + k * r * .22, y + r * .03), (x - r * .22 + k * r * .22, y + r * .27)], fill=(255, 255, 255, 255), width=int(r * .05))
    T_.alpha_composite(L, (int(x - cx), int(y - foot)))
    shadow(im, T_, r * .14, r * .1, r * .07); im.alpha_composite(T_)


def ship(im, x, y, size):
    """a big ocean cargo ship with a Swiss flag, sitting on dry land (seen from the side, bow to the left)"""
    L = Image.new('RGBA', im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(L); r = size; K = (10, 10, 14, 255); lw = int(r * .025)
    hull = [(x - r, y - r * .22), (x + r * .95, y - r * .22), (x + r * .9, y + r * .1), (x - r * .78, y + r * .1)]
    d.polygon(hull, fill=(28, 36, 52, 255), outline=K, width=lw); d.polygon([(x - r * .97, y - r * .1), (x + r * .93, y - r * .1), (x + r * .9, y + r * .1), (x - r * .78, y + r * .1)], fill=(200, 40, 40, 255), outline=K, width=lw)
    cc = [(240, 120, 30), (40, 120, 200), (230, 200, 40), (60, 160, 90), (200, 60, 60), (240, 240, 240)]
    for i in range(9):
        for j in range(2 + (i % 3 == 0)):
            cx0 = x - r * .8 + i * r * .15; d.rectangle([cx0, y - r * .22 - (j + 1) * r * .1, cx0 + r * .14, y - r * .22 - j * r * .1], fill=cc[(i * 2 + j) % 6] + (255,), outline=K, width=max(2, lw // 2))
    d.rectangle([x + r * .58, y - r * .62, x + r * .82, y - r * .22], fill=(245, 245, 245, 255), outline=K, width=lw)
    for k in range(3): d.rectangle([x + r * .62, y - r * .55 + k * r * .1, x + r * .78, y - r * .5 + k * r * .1], fill=(40, 60, 90, 255))
    fx, fy = x + r * .9, y - r * .55; d.line([(fx, y - r * .22), (fx, fy - r * .05)], fill=K, width=lw)
    d.rectangle([fx, fy - r * .05, fx + r * .22, fy + r * .17], fill=(218, 30, 40, 255), outline=K, width=max(2, lw // 2)); cx, cy, a = fx + r * .11, fy + r * .06, r * .035
    d.rectangle([cx - a, cy - a * 3, cx + a, cy + a * 3], fill=(255, 255, 255, 255)); d.rectangle([cx - a * 3, cy - a, cx + a * 3, cy + a], fill=(255, 255, 255, 255))
    shadow(im, L, r * .06, r * .12, r * .05); im.alpha_composite(L)


def go(mapimg, draw, l1, l2, name, ring=None, tall=False):
    im = mapimg.convert('RGBA'); draw(im); f = T.atlas(im.convert('RGB'), l1, l2, os.path.join(OUT, name), ring=ring, tall=tall); return f


# LONG: Switzerland and the Alps with the sea at their foot, an umbrella at Locarno
m, P = crop('swiss194', 1010, 520, 960, False); ux, uy = P(1058, 600)
bad = go(m, lambda im: umbrella(im, ux + 40, uy, 290), 'SWISS', 'BEACH?', 'swiss_beach.jpg')
# SHORT 1: close on Lake Maggiore, the sea at the bottom
m, P = crop('maggiore194', 960, 540, 600, True); ux, uy = P(975, 600)
bad += go(m, lambda im: umbrella(im, ux + 30, uy + 330, 300), 'FIRST', 'SWISS BEACH', 'swiss_1.jpg', tall=True)
# SHORT 2: north or south, two arrows toward Switzerland
m, P = crop('swiss245', 990, 540, 600, True); bx, by = P(907, 429); mx_, my_ = P(1044, 735)
def two(im):
    T.arrow(im, bx - 40, by - 380, bx, by - 30, 38); T.arrow(im, mx_ + 60, my_ + 420, mx_, my_ + 40, 38)
bad += go(m, two, 'NORTH', 'OR SOUTH?', 'swiss_2.jpg', tall=True)
# SHORT 3: an ocean ship stranded on dry land at Basel
m, P = crop('europe0', 1040, 540, 600, True)
bad += go(m, lambda im: ship(im, 530, 1020, 400), 'NO SEA.', 'OCEAN SHIPS?', 'swiss_3.jpg', tall=True)
print('faults', bad)
