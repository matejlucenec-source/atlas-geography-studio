#!/usr/bin/env python3
"""Ranking map video v2.

NASA Blue Marble relief basemap (public domain, no on-screen credit needed), subtle country borders,
extruded flag-filled countries with glow, glass info cards, karaoke-style captions.

Usage:  python3 atlas_video.py episode.json          (needs GEMINI_API_KEY for the voice)
        DEMO=1 python3 atlas_video.py episode.json   (offline layout test, silent, fake map)
Env:    MAP_SOURCE=nasa|eox   force a basemap source      GEMINI_TTS_VOICE / GEMINI_TTS_MODEL
"""
import base64, concurrent.futures as cf, hashlib, json, math, os, subprocess, sys, time
import urllib.request, urllib.error, wave
from bisect import bisect_right
from functools import lru_cache
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance, ImageChops

W, H, FPS = 1080, 1920, 30
FW, FH, INSET = 1500, 1920, 210          # flat map canvas and tilt amount
DEMO = os.environ.get("DEMO") == "1"
OUT = Path("output"); CACHE = OUT / "cache"; CACHE.mkdir(parents=True, exist_ok=True)

GOLD, WHITE = (255, 205, 60), (255, 255, 255)

# ---- data sources (tried in order, first that answers wins) ----
WORLD_URLS = [
    "https://cdn.jsdelivr.net/gh/nvkelso/natural-earth-vector@master/geojson/ne_50m_admin_0_countries.geojson",
    "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson",
]
FLAG_URLS = [
    "https://cdn.jsdelivr.net/gh/hampusborgos/country-flags@main/png1000px/{c}.png",
    "https://raw.githubusercontent.com/hampusborgos/country-flags/main/png1000px/{c}.png",
    "https://flagcdn.com/w640/{c}.png",
]
# name, url template, max zoom, credit (goes to caption.txt only, never on the video)
TILE_SOURCES = [
    ("nasa", "https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/BlueMarble_ShadedRelief_Bathymetry/default/GoogleMapsCompatible_Level8/{z}/{y}/{x}.jpeg", 8,
     "Imagery: NASA Blue Marble (public domain)"),
    ("eox", "https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/{z}/{y}/{x}.jpg", 12,
     "Imagery: Sentinel-2 cloudless by EOX (modified Copernicus Sentinel data 2016), CC BY 4.0"),
]

def fetch(urls, name, tries=3, timeout=45):
    p = CACHE / name
    if p.exists() and p.stat().st_size > 0: return p
    err = None
    for url in urls:
        for i in range(tries):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (atlas-video/2.0)"})
                data = urllib.request.urlopen(req, timeout=timeout).read()
                tmp = p.with_name(p.name + ".part"); tmp.write_bytes(data); tmp.replace(p); return p
            except urllib.error.HTTPError as e:
                err = e
                if e.code in (400, 403, 404): break
                time.sleep(1.5 * (i + 1))
            except Exception as e:
                err = e; time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"Download failed ({name}): {err}")

def merc(lon, lat):
    s = math.sin(math.radians(lat))
    return (lon + 180) / 360, 0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)

@lru_cache(None)
def font(size, weight="ExtraBold"):
    cands = ["/usr/share/fonts/truetype/google-fonts/ofl/montserrat/Montserrat[wght].ttf",
             "/usr/share/fonts/truetype/montserrat/Montserrat-ExtraBold.ttf",
             "/usr/share/fonts/opentype/montserrat/Montserrat-ExtraBold.otf",
             "/usr/share/fonts/truetype/google-fonts/Poppins-ExtraBold.ttf",
             "/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf",
             "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf",
             "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
    try:
        out = subprocess.run(["fc-match", "-f", "%{file}", "Montserrat:weight=800"], capture_output=True, text=True, timeout=5).stdout
        if out: cands.insert(1, out)
    except Exception: pass
    for p in cands:
        if Path(p).exists():
            f = ImageFont.truetype(p, size)
            try: f.set_variation_by_name(weight)
            except Exception: pass
            return f
    return ImageFont.load_default(size)

def fit_font(s, size, max_w):
    while size > 14 and font(size).getlength(s) > max_w: size -= 2
    return font(size)

# ---------- data ----------
def load_countries(items, region):
    lon0, lon1, lat0, lat1 = region
    borders = []
    if DEMO:
        for it in items:
            x, y = it["demo"]
            it["rings"] = [[merc(*p) for p in [(x-4,y-3),(x+1,y-4),(x+5,y),(x+2,y+4),(x-3,y+2)]]]
            img = Image.new("RGB", (640, 427)); d = ImageDraw.Draw(img)
            cols = [tuple(int(v) for v in np.random.randint(40, 240, 3)) for _ in range(3)]
            for k, c in enumerate(cols): d.rectangle([0, k*143, 640, (k+1)*143], fill=c)
            it["img"] = img
    else:
        world = json.loads(fetch(WORLD_URLS, "world.geojson").read_text(encoding="utf-8"))
        feats = {f["properties"]["ADMIN"]: f["geometry"] for f in world["features"]}
        for f in world["features"]:
            g = f["geometry"]; polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
            for poly in polys: borders.append(np.array([merc(*p) for p in poly[0]]))
        for it in items:
            g = feats[it["admin"]]
            polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
            rings = []
            for poly in polys:
                r = np.array(poly[0]); lon, lat = r[:, 0].mean(), r[:, 1].mean()
                if lon0 < lon < lon1 and lat0 < lat < lat1:      # drop overseas / Arctic parts
                    rings.append([merc(*p) for p in r])
            it["rings"] = rings
            it["img"] = Image.open(fetch([u.format(c=it["flag"].lower()) for u in FLAG_URLS], f"flag_{it['flag']}.png")).convert("RGB")
    for it in items:
        big = np.array(max(it["rings"], key=len))
        lo, hi = big.min(0), big.max(0)
        it["center"], it["size"] = (lo + hi) / 2, hi - lo
        small = np.asarray(it["img"].resize((16, 10), Image.BILINEAR), dtype=np.float32).reshape(-1, 3).mean(0)
        it["side"] = tuple(int(v) for v in small)
    return borders

class Base:
    def __init__(self, x0, y0, x1, y1, minspan, borders):
        self.credit = ""
        if DEMO:
            self.Z, maxz = 6, 8
        else:
            self.src = self.pick_source(((x0+x1)/2, (y0+y1)/2)); maxz = self.src[2]; self.credit = self.src[3]
            self.Z = int(min(maxz, max(4, math.ceil(math.log2(FW / (minspan * 256))))))
        while True:
            n = 2 ** self.Z
            tx0, ty0 = max(0, int(x0*n)), max(0, int(y0*n)); tx1, ty1 = min(n-1, int(x1*n)), min(n-1, int(y1*n))
            if (tx1-tx0+1) * (ty1-ty0+1) <= 700 or self.Z <= 4: break
            self.Z -= 1
        self.ox, self.oy, self.s = tx0/n, ty0/n, n*256
        w, h = (tx1-tx0+1)*256, (ty1-ty0+1)*256
        if DEMO:
            rng = np.random.default_rng(3)
            nz = Image.fromarray((rng.random((h//48+2, w//48+2))*255).astype("uint8")).resize((w, h), Image.BICUBIC)
            nz = np.asarray(nz, dtype=np.float32) / 255
            land = np.clip((nz - .48) * 12, 0, 1)[..., None]
            sea = np.array((16, 52, 92), np.float32); gr = np.array((84, 120, 70), np.float32)
            self.img = Image.fromarray((sea * (1-land) + gr * land).astype("uint8"))
        else:
            self.img = Image.new("RGB", (w, h), (12, 30, 52))
            name, tpl = self.src[0], self.src[1]
            def job(xy):
                tx, ty = xy
                try: return xy, Image.open(fetch([tpl.format(z=self.Z, x=tx, y=ty)], f"{name}_{self.Z}_{tx}_{ty}.jpg")).convert("RGB")
                except Exception as e: return xy, None
            todo = [(tx, ty) for tx in range(tx0, tx1+1) for ty in range(ty0, ty1+1)]
            miss = 0
            with cf.ThreadPoolExecutor(12) as ex:
                for (tx, ty), t in ex.map(job, todo):
                    if t is None: miss += 1; continue
                    self.img.paste(t, ((tx-tx0)*256, (ty-ty0)*256))
            if miss > len(todo) * 0.05: raise SystemExit(f"Basemap: {miss}/{len(todo)} tiles failed to download")
        self.grade()
        self.draw_borders(borders)

    def pick_source(self, center):
        want = os.environ.get("MAP_SOURCE")
        for src in TILE_SOURCES:
            if want and src[0] != want: continue
            z = min(5, src[2]); n = 2 ** z
            try:
                fetch([src[1].format(z=z, x=int(center[0]*n), y=int(center[1]*n))], f"probe_{src[0]}.jpg", tries=2); return src
            except RuntimeError: print("map source unavailable:", src[0])
        raise SystemExit("No map source reachable. Check internet / MAP_SOURCE.")

    def grade(self):
        im = ImageEnhance.Contrast(self.img).enhance(1.10)
        im = ImageEnhance.Color(im).enhance(1.12)
        self.img = ImageEnhance.Brightness(im).enhance(0.92)

    def draw_borders(self, borders):
        if not borders: return
        ov = Image.new("RGBA", self.img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
        w = max(2, self.Z - 3); iw, ih = self.img.size
        for r in borders:
            px = (r[:, 0] - self.ox) * self.s; py = (r[:, 1] - self.oy) * self.s
            if px.max() < 0 or py.max() < 0 or px.min() > iw or py.min() > ih: continue
            d.line(list(zip(px.tolist(), py.tolist())), fill=(255, 255, 255, 80), width=w, joint="curve")
        self.img = Image.alpha_composite(self.img.convert("RGBA"), ov).convert("RGB")

    def view(self, cx, cy, span):
        h = span * FH / FW
        box = [(v - o) * self.s for v, o in ((cx-span/2, self.ox), (cy-h/2, self.oy), (cx+span/2, self.ox), (cy+h/2, self.oy))]
        return self.img.transform((FW, FH), Image.EXTENT, box, Image.BICUBIC, fillcolor=(12, 30, 52))

# ---------- tilt ----------
def homography(src, dst):
    A, b = [], []
    for (x, y), (u, v) in zip(src, dst):
        A += [[x, y, 1, 0, 0, 0, -u*x, -u*y], [0, 0, 0, x, y, 1, -v*x, -v*y]]; b += [u, v]
    return np.linalg.solve(A, b)
SCREEN = [(0, 0), (W, 0), (W, H), (0, H)]
FLAT = [(0, 0), (FW, 0), (FW-INSET, FH), (INSET, FH)]
TO_FLAT = homography(SCREEN, FLAT); TO_SCREEN = homography(FLAT, SCREEN)
def project(h, x, y):
    d = h[6]*x + h[7]*y + 1
    return (h[0]*x + h[1]*y + h[2]) / d, (h[3]*x + h[4]*y + h[5]) / d

def ease(t): t = min(1, max(0, t)); return t*t*(3-2*t)
def out_back(t):
    t = min(1, max(0, t)) - 1; return 1 + 2.2*t**3 + 1.2*t**2

# ---------- country on the map ----------
def draw_country(canvas, it, cam, pop):
    cx, cy, span = cam; k = FW / span
    polys = [[((x-cx)*k + FW/2, (y-cy)*k + FH/2) for x, y in r] for r in it["rings"]]
    pts = np.array([p for r in polys for p in r])
    x0, y0 = np.floor(pts.min(0)).astype(int) - 50; x1, y1 = np.ceil(pts.max(0)).astype(int) + 50
    x0, y0, x1, y1 = max(x0, -200), max(y0, -200), min(x1, FW+200), min(y1, FH+200)
    if x1 <= x0 or y1 <= y0: return
    size = (int(x1-x0), int(y1-y0)); lift = int(26 * pop)
    mask = Image.new("L", (size[0]*2, size[1]*2)); d = ImageDraw.Draw(mask)
    for r in polys: d.polygon([((x-x0)*2, (y-y0)*2) for x, y in r], fill=255)
    mask = mask.resize(size, Image.LANCZOS)
    al = min(1, pop * 1.5)
    a = mask.point(lambda v: int(v * al))
    canvas.paste((0, 0, 0), (x0+18, y0+26), a.filter(ImageFilter.GaussianBlur(18)).point(lambda v: v*55//100))
    glow = a.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(14)).point(lambda v: int(v*.6))
    canvas.paste((170, 215, 255), (x0, y0-lift), glow)
    sc = it["side"]
    for off in range(lift, 0, -2):                      # extruded side, darker toward the base
        f = 0.28 + 0.42 * (1 - off / max(1, lift))
        canvas.paste(tuple(int(v*f) for v in sc), (x0, y0-off), a)
    bx0, by0, bx1, by1 = mask.getbbox() or (0, 0, *size)
    bw, bh = max(1, bx1-bx0), max(1, by1-by0)
    arr = np.asarray(it["img"].resize((bw, bh), Image.LANCZOS), dtype=np.float32)
    yy, xx = np.mgrid[0:bh, 0:bw].astype(np.float32)
    g = 1.14 - 0.30 * (xx / bw * 0.6 + yy / bh * 0.4)          # soft light from top-left
    arr = np.clip(arr * g[..., None], 0, 255).astype("uint8")
    flag = Image.new("RGB", size); flag.paste(Image.fromarray(arr), (bx0, by0))
    flag = Image.blend(flag, canvas.crop((x0, y0, x1, y1)), 0.12)
    canvas.paste(flag, (x0, y0-lift), a)
    edge = ImageChops.subtract(mask.filter(ImageFilter.MaxFilter(7)), mask).point(lambda v: int(v * al))
    canvas.paste((255, 255, 255), (x0, y0-lift), edge)

# ---------- UI cards (rendered once, then scaled/faded per frame) ----------
def rrect_chip(img, w, h, r):
    ar = w / h; iw, ih = img.size
    if iw / ih > ar: nw = int(ih*ar); img = img.crop(((iw-nw)//2, 0, (iw-nw)//2+nw, ih))
    else: nh = int(iw/ar); img = img.crop((0, (ih-nh)//2, iw, (ih-nh)//2+nh))
    img = img.resize((w, h), Image.LANCZOS)
    m = Image.new("L", (w*3, h*3), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, w*3-1, h*3-1], r*3, fill=255)
    return img, m.resize((w, h), Image.LANCZOS)

def panel(size, box, radius):
    lay = Image.new("RGBA", size, (0, 0, 0, 0))
    sh = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([box[0], box[1]+14, box[2], box[3]+14], radius, fill=(0, 0, 0, 170))
    lay = Image.alpha_composite(lay, sh.filter(ImageFilter.GaussianBlur(18)))
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle(box, radius, fill=(9, 13, 22, 222), outline=(255, 255, 255, 80), width=2)
    return lay

def badge(d, cx, cy, r, label, fs):
    d.ellipse([cx-r-5, cy-r-5, cx+r+5, cy+r+5], fill=(255, 255, 255, 255))
    d.ellipse([cx-r, cy-r, cx+r, cy+r], fill=GOLD + (255,))
    d.text((cx, cy+2), label, font=font(fs), fill=(24, 20, 10), anchor="mm")

def make_cards(it):
    PW, PH, M = 800, 310, 40
    lay = panel((PW+2*M, PH+2*M), (M, M, M+PW, M+PH), 44); d = ImageDraw.Draw(lay)
    chip, cm = rrect_chip(it["img"], 170, 113, 16)
    cx0, cy0 = M+36, M+(PH-113)//2 + 6
    d.rounded_rectangle([cx0-4, cy0-4, cx0+174, cy0+117], 20, fill=(255, 255, 255, 255))
    lay.paste(chip, (cx0, cy0), cm)
    badge(d, M+22, M+22, 52, f"#{it['rank']}", 44)
    tx = cx0 + 170 + 38; avail = M + PW - 34 - tx
    d.text((tx, M+36), it["name"].upper(), font=fit_font(it["name"].upper(), 56, avail), fill=WHITE, anchor="la")
    d.text((tx, M+112), it["value"], font=fit_font(it["value"], 92, avail), fill=GOLD, anchor="la")
    d.text((tx, M+228), it["unit"], font=fit_font(it["unit"], 30, avail), fill=(190, 200, 215), anchor="la")
    it["card"] = lay
    pw, ph = 380, 88
    pl = panel((pw+2*M, ph+2*M), (M, M, M+pw, M+ph), 44); d = ImageDraw.Draw(pl)
    badge(d, M+44, M+ph//2, 28, f"#{it['rank']}", 28)
    d.text((M+90, M+ph//2+2), it["name"].upper(), font=fit_font(it["name"].upper(), 36, pw-110), fill=WHITE, anchor="lm")
    it["pill"] = pl

def paste_rgba(frame, im, cxy, a, scale=1.0):
    if a <= 0.01: return
    if scale != 1.0: im = im.resize((max(1, int(im.width*scale)), max(1, int(im.height*scale))), Image.BILINEAR)
    m = im.getchannel("A")
    if a < 1: m = m.point(lambda v: int(v*a))
    frame.paste(im.convert("RGB"), (int(cxy[0]-im.width/2), int(cxy[1]-im.height/2)), m)

def callout(frame, d, it, cam, pop, m_a, p_a):
    cx, cy, span = cam; k = FW / span
    x, y = project(TO_SCREEN, (it["center"][0]-cx)*k + FW/2, (it["center"][1]-cy)*k + FH/2)
    y -= 24 * pop
    if not (40 < x < W-40 and 100 < y < 1560): return
    def dot(a):
        r = 14 + 10 * (math.sin(time_now * 4) * .5 + .5)
        d.ellipse([x-r, y-r, x+r, y+r], outline=(255, 255, 255, int(120*a)), width=3)
        d.ellipse([x-8, y-8, x+8, y+8], fill=(255, 255, 255, int(255*a)), outline=GOLD + (int(255*a),), width=3)
    if p_a > 0.01:
        py = y - 110; px = min(W-230, max(230, x))
        d.line([(x, y), (px, py+44)], fill=(255, 255, 255, int(190*p_a)), width=3)
        dot(p_a); paste_rgba(frame, it["pill"], (px, py), p_a, 0.9 + 0.1*p_a)
    if m_a > 0.01:
        cardh = it["card"].height / 2
        px = min(W-430, max(430, x)); py = max(cardh + 190, y - 360)
        py = y + (py - y) * ease(m_a)
        d.line([(x, y), (px, py + 150)], fill=(255, 255, 255, int(220*m_a)), width=4)
        dot(m_a); paste_rgba(frame, it["card"], (px, py), m_a, 0.86 + 0.14*out_back(m_a))

# ---------- title, captions, overlays ----------
def build_vignette():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx-W/2)/(W*.75))**2 + ((yy-H/2)/(H*.62))**2)
    v = np.clip((r - .55) * .85, 0, .6)
    top = np.clip(1 - yy/520, 0, 1)**1.6 * .55
    bot = np.clip((yy-1130)/380, 0, 1) * np.clip((1700-yy)/200 + .2, 0, 1) * .5
    return Image.fromarray((np.clip(v + top + bot, 0, .85) * 255).astype("uint8"))

def draw_title(frame, title, t, t_end):
    a = ease(t / 0.5) * (1 - ease((t - (t_end - 0.3)) / 0.3))
    if a <= 0.01: return
    lines = title.split("|"); tmp = Image.new("RGBA", (W, 130*len(lines)+40), (0, 0, 0, 0)); d = ImageDraw.Draw(tmp)
    for j, l in enumerate(lines):
        f = fit_font(l, 104, W-120)
        d.text((W/2, 70+j*130), l, font=f, fill=GOLD if j else WHITE, anchor="mm", stroke_width=7, stroke_fill=(8, 12, 20))
    paste_rgba(frame, tmp, (W/2, 330 + (1-ease(t/0.5))*30 + tmp.height/2 - 40), a)

def draw_dots(d, n, shown):
    gap = 46; x0 = W/2 - gap*(n-1)/2
    for i in range(n):
        x = x0 + i*gap
        if i < shown: d.ellipse([x-12, 84, x+12, 108], fill=GOLD + (255,), outline=(255, 255, 255, 255), width=3)
        else: d.ellipse([x-10, 86, x+10, 106], outline=(255, 255, 255, 110), width=3)

def make_chunks(word_times):
    chunks, cur = [], []
    for at, w in word_times:
        cur.append((at, w.strip(".,!?;:").upper()))
        if len(cur) >= 3 or w[-1:] in ".!?,;:" or sum(len(x[1]) for x in cur) > 16:
            chunks.append(cur); cur = []
    if cur: chunks.append(cur)
    return [c for c in chunks if any(x[1] for x in c)]

def draw_caption(d, chunk, t, y=1420):
    size = 96
    while size > 50 and sum(font(size).getlength(w) for _, w in chunk) + 34*(len(chunk)-1) > W-110: size -= 4
    f = font(size); widths = [f.getlength(w) for _, w in chunk]
    x = W/2 - (sum(widths) + 34*(len(chunk)-1)) / 2
    act = max([i for i, (at, _) in enumerate(chunk) if at <= t] or [0])
    for i, ((at, w), wd) in enumerate(zip(chunk, widths)):
        cx = x + wd/2
        if i == act:
            sc = 1 + .10 * (1 - ease((t - at) / .18))
            ff = font(int(size*sc)); col = GOLD
        else: ff = f; col = WHITE
        d.text((cx, y+7), w, font=ff, fill=(0, 0, 0, 120), anchor="mm", stroke_width=10, stroke_fill=(0, 0, 0, 120))
        d.text((cx, y), w, font=ff, fill=col, anchor="mm", stroke_width=8, stroke_fill=(8, 12, 20))
        x += wd + 34

# ---------- voice ----------
def voice(text_all, path):
    cp = CACHE / f"voice_{hashlib.sha1(text_all.encode()).hexdigest()[:12]}.wav"
    if DEMO:
        rate = 24000; pcm = bytes(int(len(text_all.split())/2.7*rate)*2)
    elif cp.exists():
        with wave.open(str(cp)) as w: pcm = w.readframes(w.getnframes())
    else:
        key = os.environ["GEMINI_API_KEY"].strip()
        body = {"contents": [{"parts": [{"text": "Read as an energetic, fast-paced short-video narrator: " + text_all}]}],
                "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": os.environ.get("GEMINI_TTS_VOICE", "Kore")}}}}}
        model = os.environ.get("GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        for i in range(4):
            try:
                req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", "x-goog-api-key": key})
                r = json.load(urllib.request.urlopen(req, timeout=180))
                pcm = base64.b64decode(r["candidates"][0]["content"]["parts"][0]["inlineData"]["data"]); break
            except urllib.error.HTTPError as e:
                if i == 3 or e.code not in (429, 500, 503): raise SystemExit(f"Gemini TTS HTTP {e.code}: {e.read()[:300]}")
                time.sleep(35)
            except (KeyError, IndexError):
                if i == 3: raise SystemExit("Gemini TTS returned no audio")
        with wave.open(str(cp), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(pcm)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(pcm)
    return len(pcm) / 48000, np.frombuffer(pcm, dtype="<i2").astype(np.float32)

def line_timing(lines, dur, pcm):
    """Split the narration into lines: proportional to text length, snapped to real pauses in the audio."""
    wts = np.array([len(l) for l in lines], float)
    sp0, sp1 = 0.0, dur; env = None
    hop = 240
    n = len(pcm) // hop
    if n > 10 and np.abs(pcm).max() > 0:
        env = np.sqrt((pcm[:n*hop].reshape(n, hop) ** 2).mean(1)); env = np.convolve(env, np.ones(5)/5, "same")
        idx = np.where(env > env.max() * .04)[0]
        sp0, sp1 = idx[0]*hop/24000, (idx[-1]+1)*hop/24000
    cum = np.cumsum(wts) / wts.sum()
    bounds = [sp0 + c * (sp1 - sp0) for c in cum[:-1]]
    if env is not None:
        for i, b in enumerate(bounds):
            lo, hi = int((b-.45)*100), int((b+.45)*100)
            lo = max(lo, 0); hi = min(hi, len(env))
            if hi - lo > 3:
                sc = env[lo:hi] / env.max() + .25 * np.abs(np.arange(lo, hi)/100 - b) / .45
                bounds[i] = (lo + int(np.argmin(sc))) / 100
    for i in range(1, len(bounds)): bounds[i] = max(bounds[i], bounds[i-1] + .6)
    starts = [0.0] + bounds; ends = bounds + [dur]
    return starts, ends, sp0, sp1

def main():
    global time_now
    time_now = 0.0
    ep = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    items = ep["items"]
    borders = load_countries(items, ep.get("region", [-25, 45, 34, 72]))
    for it in items: make_cards(it)
    lines = [ep["hook"]] + [i["say"] for i in items] + [ep["outro"]]
    dur, pcm = voice(" ".join(lines), OUT / "voice.wav")
    starts, ends, sp0, sp1 = line_timing(lines, dur, pcm)
    word_times = []
    for li, (line, a, b) in enumerate(zip(lines, starts, ends)):
        if li == 0: a = max(a, min(sp0, .6))
        ws = line.split(); c = np.cumsum([0] + [len(w)+2 for w in ws]); c = a + c / c[-1] * (b-a)
        word_times += [(float(c[i]), w) for i, w in enumerate(ws)]
    chunks = make_chunks(word_times); cstarts = [c[0][0] for c in chunks]

    cs = np.array([i["center"] for i in items]); lo, hi = cs.min(0), cs.max(0)
    wide = ((lo+hi)[0]/2, (lo+hi)[1]/2, max((hi-lo)[0]*1.9, (hi-lo)[1]*1.5, .1))
    def shot(i):
        it = items[i]
        return (it["center"][0], it["center"][1], max(it["size"][0]*2.3, it["size"][1]*1.6, .07))
    shots = [wide] + [shot(i) for i in range(len(items))] + [wide]
    xs = [c for s in shots for c in (s[0]-s[2]/2, s[0]+s[2]/2)]; ys = [c for s in shots for c in (s[1]-s[2]*.7, s[1]+s[2]*.7)]
    base = Base(min(xs), min(ys), max(xs), max(ys), min(s[2] for s in shots), borders)
    vig = build_vignette()

    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", str(OUT/"voice.wav"), "-af", "loudnorm=I=-14:TP=-1.5", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-maxrate", "10M", "-bufsize", "20M", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
        "-shortest", "-movflags", "+faststart", str(OUT/"video.mp4")], stdin=subprocess.PIPE)
    n_items = len(items)
    for f in range(math.ceil(dur*FPS)):
        t = f / FPS; time_now = t
        s = next((i for i, e in enumerate(ends) if t < e), len(lines)-1)
        local = t - starts[s]
        prev, cur = shots[max(0, s-1)], shots[s]
        m = ease(local / 1.0)
        cam = (prev[0]+(cur[0]-prev[0])*m, prev[1]+(cur[1]-prev[1])*m,
               math.exp(math.log(prev[2])+(math.log(cur[2])-math.log(prev[2]))*m) * (1 - 0.035*local/max(.1, ends[s]-starts[s])))
        flat = base.view(*cam)
        shown = []
        for n, it in enumerate(items):
            if s >= n+1:
                pop = ease((t - starts[n+1] - 0.35) / 0.5)
                if pop > 0:
                    draw_country(flat, it, cam, pop)
                    t1 = starts[n+2]
                    sw = ease((t - t1) / 0.3) if s >= n+2 else 0.0
                    shown.append((it, pop, ease((t - starts[n+1] - 0.35) / 0.45) * (1 - sw), sw))
        frame = flat.transform((W, H), Image.PERSPECTIVE, TO_FLAT, Image.BILINEAR)
        frame.paste((5, 9, 16), mask=vig)
        d = ImageDraw.Draw(frame, "RGBA")
        for it, pop, m_a, p_a in sorted(shown, key=lambda z: (z[2] > 0.01, z[0]["center"][1])):
            callout(frame, d, it, cam, pop, m_a, p_a)
        if s == 0: draw_title(frame, ep["title"], t, ends[0])
        draw_dots(d, n_items, sum(1 for n in range(n_items) if t >= starts[n+1] + .35))
        ci = max(0, bisect_right(cstarts, t) - 1)
        draw_caption(d, chunks[ci], t)
        ff.stdin.write(frame.tobytes())
        if DEMO and f % 45 == 0: frame.save(OUT / f"demo_{f//45:02}.png")
    ff.stdin.close()
    if ff.wait(): raise SystemExit("ffmpeg failed")
    (OUT/"caption.txt").write_text(ep["title"].replace("|", " ") + ("\n" + base.credit if base.credit else ""), encoding="utf-8")

main()
