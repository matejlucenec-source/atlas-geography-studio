#!/usr/bin/env python3
"""Flat 'board game' map look for SIMPLY GEOGRAPHIC (owner 2026-12-29: reference 'Why Switzerland Is So Much Richer Than Austria',
Dewdara; owner: other countries, not SK/CZ, and graphically much closer to the reference).
STILL SAMPLES ONLY until the owner approves the look (no video in this look before his yes).
Countries are thick slabs lifted off a real satellite map (EOX Sentinel-2 cloudless, CC BY 4.0) with the mountains embossed on their
top face (Terrarium elevation, AWS open data), a dark side wall, a soft shadow, a white rim and a glow; heavy caps heading top left,
black name tags, flag pins, big outlined numbers, flat outlined icons. Borders: Natural Earth 1:50m (public domain).
Web Mercator everywhere, so the tiles line up with the borders. Without network (Claude's cloud) it falls back to a computed relief.
    python3 geo3d/flatmap.py            writes geo3d/thumbs/flat_*.jpg (samples; GitHub: flat-samples.yml -> branch preview-flat)"""
import io, json, math, os, random, time, urllib.request
import numpy as np, cv2
try: import cairo
except ImportError: import cairocffi as cairo
from PIL import Image, ImageDraw, ImageFilter, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); FONTS = os.path.join(HERE, 'fonts'); CACHE = os.path.expanduser('~/.cache/geo3d')
NE = 'https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson'
SAT = 'https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless-2020_3857/default/g/{z}/{y}/{x}.jpg'; DEM = 'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png'
CREDIT = 'Satellite: Sentinel-2 cloudless https://s2maps.eu by EOX IT Services GmbH (Contains modified Copernicus Sentinel data 2020), CC BY 4.0. Elevation: Terrain Tiles (AWS open data). Borders: Natural Earth.'
COL = {'red': (.94, .17, .16), 'purple': (.46, .38, .95), 'gold': (.99, .74, .18), 'green': (.22, .74, .44), 'blue': (.18, .52, .93)}


def countries():
    p = os.path.join(CACHE, 'ne50.geojson')
    if not os.path.exists(p): os.makedirs(CACHE, exist_ok=True); urllib.request.urlretrieve(NE, p)
    out = {}
    for f in json.load(open(p))['features']:
        g = f['geometry']; out[f['properties']['ADM0_A3']] = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
    return out


def merc(lo, la): la = max(-85, min(85, la)); return (lo + 180) / 360, (1 - math.log(math.tan(math.radians(la)) + 1 / math.cos(math.radians(la))) / math.pi) / 2


class Map:
    """Web Mercator view: centre (lon, lat), zoom z = 2**z * 256 px for the whole world (like the tiles), W x H pixels"""
    def __init__(s, W, H, lon, lat, z): s.W, s.H, s.z = W, H, z; s.cx, s.cy = merc(lon, lat); s.k = 256 * 2 ** z
    def xy(s, lo, la): mx, my = merc(lo, la); return s.W / 2 + (mx - s.cx) * s.k, s.H / 2 + (my - s.cy) * s.k
    def path(s, c, polys, dx=0, dy=0, holes=True):
        for poly in polys:
            for ring in (poly if holes else poly[:1]):
                for i, (lo, la) in enumerate(ring): x, y = s.xy(lo, la); (c.move_to if i == 0 else c.line_to)(x + dx, y + dy)
                c.close_path()
    def mask(s, polys, dx=0, dy=0, stroke=0):
        m = cairo.ImageSurface(cairo.FORMAT_A8, s.W, s.H); c = cairo.Context(m); c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD); s.path(c, polys, dx, dy)
        (c.set_line_width(stroke), c.set_line_join(cairo.LINE_JOIN_ROUND), c.stroke()) if stroke else c.fill(); m.flush()
        return np.frombuffer(m.get_data(), np.uint8).reshape(s.H, m.get_stride())[:, :s.W].astype(np.float32) / 255


def fetch(url):
    p = os.path.join(CACHE, 'tiles', url.split('//')[1].replace('/', '_'))
    if os.path.exists(p): return open(p, 'rb').read()
    for k in range(4):
        try:
            b = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'simply-geographic'}), timeout=20).read(); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'wb').write(b); return b
        except Exception as e: err = e; time.sleep(1 + k)
    raise err


def mosaic(M, url, z, decode):
    """tiles at zoom z warped onto the view (both are Web Mercator, so it is one scale + shift)"""
    n = 2 ** z; x0, x1 = (M.cx - M.W / 2 / M.k) * n, (M.cx + M.W / 2 / M.k) * n; y0, y1 = (M.cy - M.H / 2 / M.k) * n, (M.cy + M.H / 2 / M.k) * n
    tx0, tx1, ty0, ty1 = int(math.floor(x0)), int(math.floor(x1)), int(math.floor(y0)), int(math.floor(y1)); big = None
    for ty in range(ty0, ty1 + 1):
        for tx in range(tx0, tx1 + 1):
            t = decode(fetch(url.format(z=z, x=tx % n, y=min(n - 1, max(0, ty)))))
            if big is None: big = np.zeros(((ty1 - ty0 + 1) * 256, (tx1 - tx0 + 1) * 256) + t.shape[2:], t.dtype)
            big[(ty - ty0) * 256:(ty - ty0 + 1) * 256, (tx - tx0) * 256:(tx - tx0 + 1) * 256] = t
    s = M.k / n / 256; A = np.float32([[s, 0, -(x0 - tx0) * 256 * s], [0, s, -(y0 - ty0) * 256 * s]])
    return cv2.warpAffine(big, A, (M.W, M.H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def noise(W, H, seed, scale, oct_=4):
    r = np.random.RandomState(seed); out = np.zeros((H, W), np.float32)
    for o in range(oct_):
        n = r.rand(max(2, H // int(scale / 2 ** o) + 2), max(2, W // int(scale / 2 ** o) + 2)).astype(np.float32); out += cv2.resize(n, (W, H), interpolation=cv2.INTER_CUBIC) / 2 ** o
    return (out - out.min()) / (out.max() - out.min() + 1e-6)


def terrain(M, C, sz):
    """(satellite RGB float, hillshade 0..1). Real tiles when the network allows it, otherwise a computed stand-in."""
    try:
        sat = mosaic(M, SAT, sz, lambda b: np.asarray(Image.open(io.BytesIO(b)).convert('RGB'))).astype(np.float32)
        dem = mosaic(M, DEM, min(sz, 10), lambda b: (lambda a: a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768)(np.asarray(Image.open(io.BytesIO(b)).convert('RGB')).astype(np.float32)))
        real = True
    except Exception as e:
        print('no tiles, computed relief:', str(e)[:60]); real = False
        land = np.zeros((M.H, M.W), np.float32)
        for polys in C.values(): land = np.maximum(land, M.mask(polys))
        dem = noise(M.W, M.H, 7, 90, 6) * 2500 * cv2.GaussianBlur(land, (0, 0), 6); g = noise(M.W, M.H, 11, 160)[..., None]
        sat = (np.array([72, 92, 46], np.float32) * (1 - g) + np.array([140, 128, 84], np.float32) * g) * land[..., None] + np.array([22, 48, 78], np.float32) * (1 - land[..., None])
    mpp = 40075016 * math.cos(math.radians(55)) / M.k; gy, gx = np.gradient(cv2.GaussianBlur(dem, (0, 0), 1.0), mpp)
    sl = np.arctan(np.hypot(gx, gy) * 5.0); asp = np.arctan2(-gx, gy); az, alt = math.radians(315), math.radians(42)
    hs = np.clip(math.sin(alt) * np.cos(sl) + math.cos(alt) * np.sin(sl) * np.cos(az - asp), 0, 1)
    if not real: sat = sat * (.55 + .8 * hs[..., None])
    return sat, hs, real


def grade(img, M):
    """the reference's map is a touch darker and warmer than raw satellite, with a vignette"""
    lum = img.mean(2, keepdims=True); k = np.clip(150 / max(40, float(np.median(lum))), 1, 2.4)       # dark northern forests -> as bright as the Alps in the reference
    img = 255 * (np.clip(img * k, 0, 255) / 255) ** .85; g = img.mean(2, keepdims=True); img = g + (img - g) * 1.25 + np.array([6, 4, 0], np.float32); img = (img - 128) * 1.06 + 128
    sea = np.clip((img[..., 2] - np.maximum(img[..., 0], img[..., 1]) - 15) / 40, 0, 1)[..., None]; img = img * (1 - sea) + (img.mean(2, keepdims=True) * np.array([.42, .62, .82]) + np.array([8, 22, 36])) * sea   # calm, darker sea like the reference
    yy, xx = np.mgrid[0:M.H, 0:M.W]; v = 1 - .42 * np.clip(np.hypot((xx - M.W / 2) / M.W, (yy - M.H / 2) / M.H) * 1.5 - .25, 0, 1) ** 1.4
    return np.clip(img * v[..., None], 0, 255)


def paper(M, C):
    W, H = M.W, M.H; land = np.zeros((H, W), np.float32)
    for polys in C.values(): land = np.maximum(land, M.mask(polys))
    n = noise(W, H, 3, 220)[..., None]; sea = np.array([66, 138, 160], np.float32) + (n - .5) * 18; coast = cv2.GaussianBlur(land, (0, 0), 10)[..., None]
    sea = sea + (np.array([150, 210, 210], np.float32) - sea) * coast * .9; ld = np.array([230, 210, 166], np.float32) + (n - .5) * 26
    img = sea * (1 - land[..., None]) + ld * land[..., None]; b = np.zeros((H, W), np.float32)
    for polys in C.values(): b = np.maximum(b, M.mask(polys, stroke=max(1.2, W / 900)))
    img = img * (1 - b[..., None] * .5) + np.array([125, 98, 62], np.float32) * b[..., None] * .5
    return grade(img, M)


def borders(img, M, C, a=.45):
    b = np.zeros((M.H, M.W), np.float32)
    for polys in C.values(): b = np.maximum(b, M.mask(polys, stroke=max(1.2, M.W / 1000)))
    return img * (1 - b[..., None] * a) + 250 * b[..., None] * a


def slab(img, M, polys, col, hs=None, lift=1.0, flag=None, glow=None, alpha=1.0):
    """one country lifted off the map: shadow, side wall, top face (colour or flag) with the relief embossed, white rim, glow"""
    W = M.W; t = W * .011 * lift; up = int(W * .006 * lift)
    sh = cv2.GaussianBlur(M.mask(polys, t * .5, t * 1.2), (0, 0), W / 180); img = img * (1 - sh[..., None] * .55 * alpha)
    side = np.zeros((M.H, M.W), np.float32)
    for i in range(0, int(t) + 1, 2): side = np.maximum(side, M.mask(polys, 0, i - up))
    dark = np.array(col) * 255 * .34; img = img * (1 - side[..., None] * alpha) + dark * side[..., None] * alpha
    top = M.mask(polys, 0, -up)
    if flag:
        s = cairo.ImageSurface(cairo.FORMAT_RGB24, M.W, M.H); c = cairo.Context(s); ys, xs = np.where(top > .5); flag_(c, flag, xs.min(), ys.min(), xs.max() - xs.min(), ys.max() - ys.min()); s.flush()
        face = np.frombuffer(s.get_data(), np.uint8).reshape(M.H, s.get_stride() // 4, 4)[:, :M.W, [2, 1, 0]].astype(np.float32)
    else:
        yy, xx = np.mgrid[0:M.H, 0:M.W]; g = ((xx + yy) / (M.W + M.H))[..., None]; c0 = np.minimum(1, np.array(col) * 1.14 + .05) * 255; c1 = np.array(col) * .84 * 255; face = c0 * (1 - g) + c1 * g
    if hs is not None: h = np.roll(hs, -up, 0)[..., None]; face = np.clip(face * (.5 + .75 * h), 0, 255)
    img = img * (1 - top[..., None] * alpha) + face * top[..., None] * alpha
    rim = M.mask(polys, 0, -up, stroke=W / 520); img = img * (1 - rim[..., None] * .95 * alpha) + 255 * rim[..., None] * .95 * alpha
    if glow:
        gl = cv2.GaussianBlur(M.mask(polys, 0, -up, stroke=W / 60), (0, 0), W / 110) * (1 - top) * .85; img = img + (np.array(glow) * 255 - img) * gl[..., None] * alpha
    return img


# ---------------------------------------------------------------- flags, pins, tags, text, icons
def nordic(c, x0, y0, w, h, bg, cross, inner=None):
    c.set_source_rgb(*bg); c.rectangle(x0, y0, w, h); c.fill(); u = h / 16
    for col, k in ((cross, 4), (inner, 2)) if inner else ((cross, 4),):
        c.set_source_rgb(*col); c.rectangle(x0, y0 + h / 2 - k * u / 2, w, k * u); c.fill(); c.rectangle(x0 + w * .375 - k * u / 2, y0, k * u, h); c.fill()
def flag_(c, kind, x0, y0, w, h):
    if kind == 'NO': nordic(c, x0, y0, w, h, (.73, .05, .18), (1, 1, 1), (0, .13, .36))
    elif kind == 'SE': nordic(c, x0, y0, w, h, (0, .42, .66), (1, .8, 0))
    elif kind == 'DK': nordic(c, x0, y0, w, h, (.78, .05, .18), (1, 1, 1))


def pin(c, x, y, W, flag):
    s = W / 1920; c.set_source_rgba(0, 0, 0, .35); c.set_line_width(6 * s); c.move_to(x + 6 * s, y + 4 * s); c.line_to(x + 22 * s, y - 112 * s); c.stroke()
    c.set_source_rgb(.12, .12, .14); c.set_line_width(6 * s); c.move_to(x, y); c.line_to(x, y - 128 * s); c.stroke(); c.arc(x, y - 130 * s, 6 * s, 0, 7); c.fill()
    fw, fh = 110 * s, 76 * s; c.set_source_rgba(0, 0, 0, .35); c.rectangle(x + 8 * s, y - 116 * s, fw, fh); c.fill(); c.set_source_rgb(1, 1, 1); c.rectangle(x - 4 * s, y - 128 * s, fw + 8 * s, fh + 8 * s); c.fill()
    flag_(c, flag, x, y - 124 * s, fw, fh)


def font(name, z): return ImageFont.truetype(os.path.join(FONTS, name), int(z))
def shadowed(base, lay, W, k=1.0):
    a = np.asarray(lay).copy(); a[..., :3] = 0; a[..., 3] = (a[..., 3] * .75).astype(np.uint8); sh = Image.fromarray(a).filter(ImageFilter.GaussianBlur(W / 260 * k))
    base.alpha_composite(sh, (int(W / 380 * k), int(W / 260 * k))); base.alpha_composite(lay); return base


def heading(p, t, sub=None, col=(255, 255, 255), italic=False, tall=False):
    W, H = p.size; z = W * (.09 if tall else .058); x, y = W * .05, H * (.13 if tall else .055); lay = Image.new('RGBA', (W, H)); d = ImageDraw.Draw(lay)
    if italic:
        tmp = Image.new('RGBA', (W, int(z * 2.2))); ImageDraw.Draw(tmp).text((z * .4, 0), t, font=font('CrimsonText-Bold.ttf', z * 1.55), fill=col)
        lay.alpha_composite(tmp.transform(tmp.size, Image.AFFINE, (1, .24, 0, 0, 1, 0), Image.BICUBIC), (int(x - z * .4), int(y - z * .35)))
    else: d.text((x, y), t, font=font('ArchivoBlack-Regular.ttf', z), fill=col)
    if sub: d.text((x + 4, y + z * 1.2), sub, font=font('ArchivoBlack-Regular.ttf', z * .5), fill=(255, 255, 255))
    return shadowed(p, lay, W, 1.4)


def tag(p, x, y, t, W, bg=(14, 14, 18), fg=(255, 255, 255), rot=-3, big=1.0):
    z = W * .021 * big; f = font('ArchivoBlack-Regular.ttf', z); w = int(f.getlength(t) + z * 1.3); h = int(z * 1.85)
    lay = Image.new('RGBA', (w + 40, h + 40)); d = ImageDraw.Draw(lay); d.rounded_rectangle((20, 20, 20 + w, 20 + h), radius=int(z * .22), fill=bg); d.text((20 + w / 2, 20 + h / 2), t, font=f, fill=fg, anchor='mm')
    lay = lay.rotate(rot, Image.BICUBIC, expand=True); big_ = Image.new('RGBA', p.size); big_.alpha_composite(lay, (int(x - lay.width / 2), int(y - lay.height / 2))); return shadowed(p, big_, W, .8)


def bignum(p, x, y, t, W, col=(118, 236, 140), z=.075, sub=None):
    lay = Image.new('RGBA', p.size); d = ImageDraw.Draw(lay); zz = W * z; f = font('ArchivoBlack-Regular.ttf', zz)
    d.text((x, y), t, font=f, fill=col, anchor='mm', stroke_width=int(zz * .09), stroke_fill=(12, 22, 16))
    if sub: d.text((x, y + zz * .85), sub, font=font('ArchivoBlack-Regular.ttf', zz * .3), fill=(255, 255, 255), anchor='mm', stroke_width=int(zz * .04), stroke_fill=(0, 0, 0))
    return shadowed(p, lay, W)


def subtitle(p, t, W, H, y=.93):
    lay = Image.new('RGBA', p.size); ImageDraw.Draw(lay).text((W / 2, H * y), t, font=font('Montserrat-Black.ttf', W * .019 if W > H else W * .038), fill=(255, 255, 255), anchor='mm'); return shadowed(p, lay, W, .6)


INK = (.07, .07, .09)
def outline(c, w=7): c.set_source_rgb(*INK); c.set_line_width(w); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()
def oilrig(c, x, y, s):
    """a platform on legs in the sea, a derrick, a small flame: flat colours, thick black outline, light edge on top"""
    c.save(); c.translate(x, y); c.scale(s, s)
    for lx in (-70, -20, 30, 80): c.rectangle(lx - 7, -10, 14, 110); c.set_source_rgb(.85, .55, .2); c.fill_preserve(); outline(c, 6)
    c.rectangle(-110, -40, 220, 34); c.set_source_rgb(.95, .78, .28); c.fill_preserve(); outline(c); c.set_source_rgba(1, 1, 1, .5); c.rectangle(-104, -36, 208, 7); c.fill()
    c.move_to(-30, -40); c.line_to(0, -190); c.line_to(30, -40); c.close_path(); c.set_source_rgb(.88, .26, .2); c.fill_preserve(); outline(c)
    c.set_source_rgb(*INK); c.set_line_width(5); [(c.move_to(-26 + k * 5, -60 - k * 28), c.line_to(26 - k * 5, -60 - k * 28), c.stroke()) for k in range(5)]
    c.rectangle(44, -96, 52, 56); c.set_source_rgb(.92, .92, .95); c.fill_preserve(); outline(c); c.move_to(100, -40); c.line_to(150, -110); c.set_line_width(9); c.set_source_rgb(*INK); c.stroke()
    c.move_to(150, -110); c.curve_to(120, -150, 150, -170, 158, -200); c.curve_to(180, -170, 190, -140, 150, -110); c.set_source_rgb(1, .62, .14); c.fill_preserve(); outline(c, 5)
    c.set_source_rgba(1, 1, 1, .55); c.set_line_width(5); [(c.move_to(-150 + k * 60, 100), c.curve_to(-130 + k * 60, 90, -110 + k * 60, 110, -90 + k * 60, 100), c.stroke()) for k in range(5)]
    c.restore()


def coins(c, x, y, s, n=6, col=(1, .78, .2)):
    c.save(); c.translate(x, y); c.scale(s, s)
    for i in range(n):
        yy = -i * 18; c.save(); c.translate(0, yy); c.scale(1, .36); c.arc(0, 0, 60, 0, 7); c.restore(); c.set_source_rgb(*[v * .75 for v in col]); c.fill_preserve(); outline(c, 6)
        c.rectangle(-60, yy - 18, 120, 18); c.set_source_rgb(*[v * .8 for v in col]); c.fill()
    c.save(); c.translate(0, -n * 18); c.scale(1, .36); c.arc(0, 0, 60, 0, 7); c.restore(); c.set_source_rgb(*col); c.fill_preserve(); outline(c, 6)
    c.set_source_rgb(*INK); c.set_line_width(6); c.move_to(-60, -n * 18); c.line_to(-60, 0); c.move_to(60, -n * 18); c.line_to(60, 0); c.stroke(); c.restore()


def cairo_on(img):
    H, W = img.shape[:2]; a = np.dstack([np.clip(img, 0, 255).astype(np.uint8)[..., ::-1], np.full((H, W), 255, np.uint8)]).copy(); s = cairo.ImageSurface.create_for_data(a, cairo.FORMAT_ARGB32, W, H); return s, cairo.Context(s), a
def from_cairo(s, a): s.flush(); return Image.fromarray(a[..., [2, 1, 0]].copy()).convert('RGBA')
def finish(p, out, size): os.makedirs(os.path.dirname(out), exist_ok=True); p.convert('RGB').resize(size, Image.LANCZOS).save(out, quality=92); print(out)


def samples():
    """topic for the samples (ours, not the reference's): Norway and Sweden were neighbours of the same kind; oil found 1969 (Ekofisk);
    Norway put the money into a state fund instead of spending it"""
    C = countries(); out = os.path.join(HERE, 'thumbs'); W, H = 1920, 1080
    # A: satellite, Norway red and Sweden purple lifted, Norway glowing, the year, Ekofisk rig in the North Sea
    M = Map(W, H, 11.8, 60.6, 6.0); sat, hs, real = terrain(M, C, 6); img = borders(grade(sat * (.75 + .5 * hs[..., None]), M), M, C, .3)
    img = slab(img, M, C['SWE'], COL['purple'], hs, 1.0); img = slab(img, M, C['NOR'], COL['red'], hs, 1.25, glow=(1, .85, .3))
    s, c, a = cairo_on(img); pin(c, *M.xy(8.6, 61.6), W, 'NO'); pin(c, *M.xy(15.6, 62.6), W, 'SE'); oilrig(c, *M.xy(3.2, 56.9), .9); p = from_cairo(s, a)
    p = heading(p, '1969', italic=True); p = tag(p, *M.xy(8.4, 60.2), 'NORWAY', W); p = tag(p, *M.xy(15.6, 60.9), 'SWEDEN', W, rot=2); p = tag(p, *M.xy(3.2, 56.15), 'EKOFISK', W, bg=(200, 36, 30), big=.8)
    p = subtitle(p, 'Then Norway found oil under the sea.', W, H); finish(p, os.path.join(out, 'flat_A_oil.jpg'), (1920, 1080))
    # B: Norway painted with its flag, coin stacks, a heading and one big line (no number before it is checked)
    M = Map(W, H, 10.5, 61.2, 5.85); sat, hs, real = terrain(M, C, 6); img = borders(grade(sat * (.75 + .5 * hs[..., None]), M), M, C, .3)
    img = slab(img, M, C['SWE'], (.5, .48, .46), hs, .5, alpha=.6); img = slab(img, M, C['NOR'], COL['red'], hs, 1.6, glow=(1, .9, .45)); s, c, a = cairo_on(img)
    pin(c, *M.xy(9.4, 61.8), W, 'NO'); coins(c, *M.xy(4.0, 61.6), 1.05, 8); coins(c, *M.xy(1.6, 61.0), .8, 5); p = from_cairo(s, a)
    p = heading(p, 'SAVED, NOT SPENT', col=(255, 212, 58)); p = bignum(p, *M.xy(3.0, 59.4), 'THE OIL FUND', W, z=.05); p = subtitle(p, 'Norway put its oil money into one giant fund.', W, H)
    finish(p, os.path.join(out, 'flat_B_fund.jpg'), (1920, 1080))
    # C: 9:16 Short: paper map zoomed out, the two slabs, a question heading (text between 6 % and 72 % of the height)
    W, H = 1080, 1920; M = Map(W, H, 14.0, 62.2, 5.45); img = paper(M, C)
    img = slab(img, M, C['SWE'], COL['purple'], None, 1.6); img = slab(img, M, C['NOR'], COL['red'], None, 1.9, glow=(1, .85, .3)); s, c, a = cairo_on(img)
    pin(c, *M.xy(8.6, 61.8), W * 1.7, 'NO'); pin(c, *M.xy(15.6, 63.0), W * 1.7, 'SE'); p = from_cairo(s, a)
    p = heading(p, 'TWINS?', 'THEN 1969 HAPPENED', col=(255, 212, 58), tall=True); p = tag(p, *M.xy(8.6, 60.3), 'NORWAY', W, big=1.8); p = tag(p, *M.xy(16.4, 59.0), 'SWEDEN', W, rot=2, big=1.8)
    finish(p, os.path.join(out, 'flat_C_short.jpg'), (1080, 1920))
    print('real satellite' if real else 'computed relief (no tiles here)')


if __name__ == '__main__': samples()
