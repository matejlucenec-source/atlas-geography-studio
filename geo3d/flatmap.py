#!/usr/bin/env python3
"""Flat 'board game' map look for SIMPLY GEOGRAPHIC (owner 2026-12-29: reference 'Why Switzerland Is So Much Richer Than Austria',
Dewdara). STILL SAMPLES ONLY until the owner approves the look (no video in this look before his yes).
Countries are thick extruded slabs (one strong colour each, or painted with the flag), lifted off a paper or relief map; heavy caps
label top left, black name tags, flag pins, big numbers, flat icons. Borders: Natural Earth 1:50m (public domain).
    python3 geo3d/flatmap.py            writes geo3d/thumbs/flat_*.jpg (samples)"""
import json, math, os, random, sys, urllib.request
import numpy as np, cv2
try: import cairo
except ImportError: import cairocffi as cairo
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); FONTS = os.path.join(HERE, 'fonts'); CACHE = os.path.expanduser('~/.cache/geo3d')
NE = 'https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson'
COL = {'red': (.93, .16, .15), 'purple': (.47, .38, .93), 'gold': (.98, .72, .16), 'green': (.2, .72, .42), 'blue': (.16, .5, .9)}


def countries():
    p = os.path.join(CACHE, 'ne50.geojson')
    if not os.path.exists(p): os.makedirs(CACHE, exist_ok=True); urllib.request.urlretrieve(NE, p)
    out = {}
    for f in json.load(open(p))['features']:
        g = f['geometry']; polys = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]; out[f['properties']['ADM0_A3']] = polys
    return out


class Map:
    def __init__(s, W, H, lon, lat, k): s.W, s.H, s.lon, s.lat, s.k = W, H, lon, lat, k; s.cl = math.cos(math.radians(lat))
    def xy(s, lo, la): return (s.W / 2 + (lo - s.lon) * s.cl * s.k, s.H / 2 - (la - s.lat) * s.k)
    def path(s, c, polys, dx=0, dy=0):
        for poly in polys:
            for ring in poly[:1]:
                for i, (lo, la) in enumerate(ring): x, y = s.xy(lo, la); (c.move_to if i == 0 else c.line_to)(x + dx, y + dy)
                c.close_path()


def noise(W, H, seed, scale, oct_=4):
    r = np.random.RandomState(seed); out = np.zeros((H, W), np.float32)
    for o in range(oct_):
        n = r.rand(max(2, H // int(scale / 2 ** o) + 2), max(2, W // int(scale / 2 ** o) + 2)).astype(np.float32); out += cv2.resize(n, (W, H), interpolation=cv2.INTER_CUBIC) / 2 ** o
    return (out - out.min()) / (out.max() - out.min() + 1e-6)


def base(M, C, style):
    """paper: beige land, teal sea, thin brown borders (the reference's zoomed-out look). relief: green-olive land with hill shading
    (in production the real satellite + elevation of geo.py goes here; the cloud this sample was made in cannot reach the tiles)."""
    W, H = M.W, M.H; s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s)
    land = cairo.ImageSurface(cairo.FORMAT_A8, W, H); cl = cairo.Context(land)
    for polys in C.values(): M.path(cl, polys)
    cl.fill(); m = np.frombuffer(land.get_data(), np.uint8).reshape(H, land.get_stride())[:, :W].astype(np.float32) / 255
    n = noise(W, H, 3, 220)
    if style == 'paper':
        sea = np.dstack([np.full((H, W), v, np.float32) for v in (70, 140, 160)]) + (n[..., None] - .5) * 18
        coast = cv2.GaussianBlur(m, (0, 0), 9); sea = sea * (1 - .0) + (np.array([150, 205, 205], np.float32) - sea) * (coast[..., None] * (1 - m[..., None])) * .9
        ld = np.dstack([np.full((H, W), v, np.float32) for v in (228, 206, 160)]) + (n[..., None] - .5) * 26
    else:
        h = noise(W, H, 7, 90, 6); gy, gx = np.gradient(cv2.GaussianBlur(h, (0, 0), 1.2)); sh = np.clip(.5 + (gx - gy) * 40, 0, 1)[..., None]
        sea = np.dstack([np.full((H, W), v, np.float32) for v in (24, 52, 84)]) + (n[..., None] - .5) * 10
        g = noise(W, H, 11, 160)[..., None]; ld = np.array([82, 98, 50], np.float32) * (1 - g) + np.array([128, 118, 70], np.float32) * g; ld = ld * (.55 + .8 * sh)
    img = sea * (1 - m[..., None]) + ld * m[..., None]
    c2 = cairo.ImageSurface(cairo.FORMAT_A8, W, H); cc = cairo.Context(c2); cc.set_line_width(max(1, W / 900))
    for polys in C.values(): M.path(cc, polys)
    cc.stroke(); b = np.frombuffer(c2.get_data(), np.uint8).reshape(H, c2.get_stride())[:, :W].astype(np.float32)[..., None] / 255
    img = img * (1 - b * .55) + np.array([120, 95, 60] if style == 'paper' else [30, 30, 20], np.float32) * b * .55
    yy, xx = np.mgrid[0:H, 0:W]; v = 1 - .45 * np.clip(np.hypot((xx - W / 2) / W, (yy - H / 2) / H) * 1.5 - .25, 0, 1) ** 1.5
    return np.clip(img * v[..., None], 0, 255).astype(np.uint8)


def to_surf(img):
    H, W = img.shape[:2]; a = np.dstack([img[..., ::-1], np.full((H, W), 255, np.uint8)]).copy(); return cairo.ImageSurface.create_for_data(a, cairo.FORMAT_ARGB32, W, H), a


def slab(c, M, polys, col, lift=1.0, flag=None, glow=None):
    """one country lifted off the map: soft shadow, a dark side wall, the top face (colour or flag), white rim"""
    W = M.W; t = W * .009 * lift; up = W * .004 * lift
    for i in range(6): c.set_source_rgba(0, 0, .05, .07); M.path(c, polys, t * .6 + i * 2, t * 1.4 + i * 2.5); c.fill()
    dark = tuple(v * .32 for v in col)
    for i in range(int(t), 0, -1): c.set_source_rgb(*dark); M.path(c, polys, 0, i - up); c.fill()
    if glow:
        for i in range(10, 0, -1): c.set_source_rgba(*glow, .06); c.set_line_width(i * W / 260); M.path(c, polys, 0, -up); c.stroke()
    c.save(); M.path(c, polys, 0, -up); c.clip()
    if flag:
        x0, y0, x1, y1 = c.clip_extents(); flag_(c, flag, x0, y0, x1 - x0, y1 - y0)
    else:
        x0, y0, x1, y1 = c.clip_extents(); g = cairo.LinearGradient(x0, y0, x1, y1); g.add_color_stop_rgb(0, *[min(1, v * 1.12 + .05) for v in col]); g.add_color_stop_rgb(1, *[v * .86 for v in col]); c.set_source(g); c.paint()
    c.restore(); c.set_source_rgba(1, 1, 1, .9); c.set_line_width(W / 640); M.path(c, polys, 0, -up); c.stroke()


def flag_(c, kind, x, y, w, h): flag(c, kind, x, y, w, h)


def font(name, z): return ImageFont.truetype(os.path.join(FONTS, name), int(z))
def text(d, xy, t, z, fill=(255, 255, 255), name='ArchivoBlack-Regular.ttf', anchor='la', stroke=None):
    d.text(xy, t, font=font(name, z), fill=fill, anchor=anchor, stroke_width=int(z * .06) if stroke else 0, stroke_fill=stroke or (0, 0, 0))
def heading(img, t, sub=None, col=(255, 255, 255), italic=False, tall=False):
    """top-left heavy caps (or a big italic year), with a soft dark shadow, like the reference"""
    H, W = img.shape[:2]; z = W * (.085 if tall else .052); x, y = W * .05, H * (.12 if tall else .06)
    lay = Image.new('RGBA', (W, H)); d = ImageDraw.Draw(lay)
    if italic:
        tmp = Image.new('RGBA', (W, int(z * 2))); ImageDraw.Draw(tmp).text((0, 0), t, font=font('CrimsonText-Bold.ttf', z * 1.5), fill=col)
        tmp = tmp.transform(tmp.size, Image.AFFINE, (1, .22, -z * .3, 0, 1, 0), Image.BICUBIC); lay.alpha_composite(tmp, (int(x), int(y - z * .3)))
    else: text(d, (x, y), t, z, col)
    if sub: text(d, (x, y + z * 1.15), sub, z * .55, (255, 255, 255))
    sh = lay.copy(); a = np.asarray(sh).copy(); a[..., :3] = 0; a[..., 3] = (a[..., 3] * .65).astype(np.uint8); sh = Image.fromarray(a).filter(__import__('PIL.ImageFilter', fromlist=['x']).GaussianBlur(W / 300))
    base_ = Image.fromarray(img).convert('RGBA'); base_.alpha_composite(sh, (int(W / 400), int(W / 300))); base_.alpha_composite(lay); return np.asarray(base_.convert('RGB')).copy()


def tag(d, x, y, t, W, bg=(16, 16, 22), fg=(255, 255, 255), rot=0):
    z = W * .019; f = font('ArchivoBlack-Regular.ttf', z); w = f.getlength(t) + z * 1.2; h = z * 1.7
    d.rounded_rectangle((x - w / 2, y - h / 2, x + w / 2, y + h / 2), radius=z * .2, fill=bg); d.text((x, y), t, font=f, fill=fg, anchor='mm')


def pin(c, x, y, W, flag):
    s = W / 1920; c.set_source_rgb(.1, .1, .12); c.set_line_width(5 * s); c.move_to(x, y); c.line_to(x, y - 120 * s); c.stroke()
    fw, fh = 92 * s, 62 * s; c.set_source_rgb(.06, .06, .08); c.rectangle(x - 3 * s, y - 123 * s, fw + 6 * s, fh + 6 * s); c.fill()
    flag_(c, flag, x, y - 120 * s, fw, fh)


def bignum(d, x, y, t, W, col=(110, 230, 140), z=.075):
    text(d, (x, y), t, W * z, col, anchor='mm', stroke=(14, 20, 16))


def car(c, x, y, s, col=(.95, .3, .2)):
    c.save(); c.translate(x, y); c.scale(s, s); c.set_line_width(6); c.set_line_join(cairo.LINE_JOIN_ROUND)
    def body():
        c.move_to(-110, 20); c.line_to(-110, -18); c.line_to(-70, -26); c.line_to(-40, -62); c.line_to(42, -62); c.line_to(74, -26); c.line_to(112, -18); c.line_to(112, 20); c.close_path()
    body(); c.set_source_rgb(*col); c.fill_preserve(); c.set_source_rgb(.08, .08, .1); c.stroke()
    c.set_source_rgb(.75, .9, 1); c.move_to(-32, -54); c.line_to(-4, -54); c.line_to(-4, -28); c.line_to(-58, -28); c.close_path(); c.fill_preserve(); c.set_source_rgb(.08, .08, .1); c.stroke()
    c.set_source_rgb(.75, .9, 1); c.move_to(6, -54); c.line_to(36, -54); c.line_to(60, -28); c.line_to(6, -28); c.close_path(); c.fill_preserve(); c.set_source_rgb(.08, .08, .1); c.stroke()
    for wx in (-64, 66): c.arc(wx, 22, 22, 0, 7); c.set_source_rgb(.12, .12, .14); c.fill_preserve(); c.stroke(); c.arc(wx, 22, 9, 0, 7); c.set_source_rgb(.8, .8, .82); c.fill()
    c.restore()


def shield(c, x, y, h):                                   # Slovak coat of arms: white double cross on blue hills, red shield, white rim
    w = h * .82; c.save(); c.translate(x, y)
    def sh(k): c.move_to(-w / 2 * k, -h / 2 * k); c.line_to(w / 2 * k, -h / 2 * k); c.line_to(w / 2 * k, h * .1 * k); c.curve_to(w / 2 * k, h * .38 * k, w * .2 * k, h * .45 * k, 0, h / 2 * k); c.curve_to(-w * .2 * k, h * .45 * k, -w / 2 * k, h * .38 * k, -w / 2 * k, h * .1 * k); c.close_path()
    sh(1.0); c.set_source_rgb(1, 1, 1); c.fill(); sh(.9); c.set_source_rgb(.93, .16, .15); c.fill_preserve(); c.clip()
    c.set_source_rgb(.04, .27, .62); [(c.arc(cx, h * .5, r, 0, 7), c.fill()) for cx, r in ((-w * .28, h * .2), (w * .28, h * .2), (0, h * .26))]
    c.set_source_rgb(1, 1, 1); t = h * .07; c.rectangle(-t / 2, -h * .34, t, h * .58); c.fill(); c.rectangle(-h * .2, -h * .2, h * .4, t); c.fill(); c.rectangle(-h * .27, -h * .04, h * .54, t); c.fill(); c.restore()
def flag(c, kind, x0, y0, w, h):
    if kind == 'SK':
        for i, col in enumerate([(1, 1, 1), (.04, .27, .62), (.93, .16, .15)]): c.set_source_rgb(*col); c.rectangle(x0, y0 + h * i / 3, w, h / 3 + .5); c.fill()
        shield(c, x0 + w * .34, y0 + h * .5, h * .62)
    elif kind == 'CZ':
        c.set_source_rgb(1, 1, 1); c.rectangle(x0, y0, w, h / 2); c.fill(); c.set_source_rgb(.85, .1, .12); c.rectangle(x0, y0 + h / 2, w, h / 2); c.fill()
        c.set_source_rgb(.07, .27, .6); c.move_to(x0, y0); c.line_to(x0 + h * .75, y0 + h / 2); c.line_to(x0, y0 + h); c.close_path(); c.fill()
SK, CZ = 'SK', 'CZ'


def finish(img, out, size):
    os.makedirs(os.path.dirname(out), exist_ok=True); Image.fromarray(img).resize(size, Image.LANCZOS).save(out, quality=92); print(out)


def samples():
    C = countries(); out = os.path.join(HERE, 'thumbs')
    # A: 16:9, paper map of Central Europe, Czechoslovakia splits: two slabs pulled apart, a year, the hook question as heading
    W, H = 1920, 1080; M = Map(W, H, 17.2, 49.4, 118); img = base(M, C, 'paper'); s, keep = to_surf(img); c = cairo.Context(s)
    M2 = Map(W, H, 17.2 + .9, 49.4 + .35, 118); slab(c, M, C['CZE'], COL['red'], 1.2); slab(c, M2, C['SVK'], COL['purple'], 1.2, glow=(1, .85, .3))
    x, y = M.xy(15.2, 49.9); pin(c, x, y, W, CZ); x2, y2 = M2.xy(19.6, 48.75); pin(c, x2, y2, W, SK); s.flush()
    img = np.asarray(keep)[..., [2, 1, 0]].copy(); img = heading(img, '1993', italic=True); p = Image.fromarray(img); d = ImageDraw.Draw(p)
    tag(d, *M.xy(15.4, 49.25), 'CZECHIA', W); tag(d, *M2.xy(19.5, 48.45), 'SLOVAKIA', W); text(d, (W / 2, H * .9), 'One country went to bed. Two woke up.', W * .02, (255, 255, 255), 'Montserrat-Black.ttf', 'mm', (0, 0, 0))
    finish(np.asarray(p), os.path.join(out, 'flat_A_split.jpg'), (1920, 1080))
    # B: 16:9, relief map, Slovakia painted with its flag, a car, a huge number and a short caps heading
    M = Map(W, H, 19.6, 48.55, 300); img = base(M, C, 'relief'); s, keep = to_surf(img); c = cairo.Context(s)
    slab(c, M, C['SVK'], COL['purple'], 1.6, flag=SK, glow=(1, .9, .5)); car(c, *M.xy(21.2, 48.95), 1.5); s.flush()
    img = np.asarray(keep)[..., [2, 1, 0]].copy(); img = heading(img, 'MOST CARS PER PERSON', col=(255, 214, 60)); p = Image.fromarray(img); d = ImageDraw.Draw(p)
    bignum(d, W * .5, H * .8, '~1,000,000', W, z=.06); tag(d, W * .5, H * .87, 'CARS A YEAR', W, bg=(16, 16, 22)); text(d, (W / 2, H * .95), 'More cars per person than any country on Earth.', W * .02, (255, 255, 255), 'Montserrat-Black.ttf', 'mm', (0, 0, 0))
    finish(np.asarray(p), os.path.join(out, 'flat_B_cars.jpg'), (1920, 1080))
    # C: 9:16 Short frame of A (text only between 13 % and 70 % of the height, safe from the app buttons)
    W, H = 1080, 1920; M = Map(W, H, 17.4, 49.2, 150); img = base(M, C, 'paper'); s, keep = to_surf(img); c = cairo.Context(s)
    M2 = Map(W, H, 17.4 + 1.1, 49.2 - .55, 150); slab(c, M, C['CZE'], COL['red'], 1.5); slab(c, M2, C['SVK'], COL['purple'], 1.5, glow=(1, .85, .3)); s.flush()
    img = np.asarray(keep)[..., [2, 1, 0]].copy(); img = heading(img, 'SPLIT', 'IN ONE NIGHT', col=(255, 214, 60), tall=True); p = Image.fromarray(img); d = ImageDraw.Draw(p)
    tag(d, *M.xy(15.4, 49.75), 'CZECHIA', W * 1.6); tag(d, *M2.xy(19.5, 48.4), 'SLOVAKIA', W * 1.6); bignum(d, W / 2, H * .62, '1 JAN 1993', W, (255, 255, 255), .1)
    finish(np.asarray(p), os.path.join(out, 'flat_C_short.jpg'), (1080, 1920))


if __name__ == '__main__': samples()
