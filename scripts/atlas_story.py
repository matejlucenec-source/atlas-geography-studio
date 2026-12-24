#!/usr/bin/env python3
"""Ranking map video v2.

NASA Blue Marble relief basemap (public domain, no on-screen credit needed), subtle country borders,
extruded flag-filled countries with glow, glass info cards, karaoke-style captions.

Usage:  python3 atlas_video.py episode.json          (needs GEMINI_API_KEY for the voice)
        DEMO=1 python3 atlas_video.py episode.json   (offline layout test, silent, fake map)
Env:    MAP_SOURCE=nasa|eox   force a basemap source      GEMINI_TTS_VOICE / GEMINI_TTS_MODEL

Long video (16:9 1920x1080, 5-8 min, weekly):
        python3 scripts/atlas_story.py long episodes/long/<file>.json   render one long episode
        python3 scripts/atlas_story.py long-auto        next undone episode in episodes/long/ with date <= today (Bratislava)
        python3 scripts/atlas_story.py long-done <file> record an episode as sent (episodes/long/done.json)
        Env: PREVIEW_S=40 (only the first 40 s), DEBUG_T=2,s5,c1,sub,end (stills only: seconds, scene N, chapter card N,
        subscribe moment, end), LONG_WORKERS (render processes, default = CPUs), LONG_FPS (default 30).
        Output: output/video.mp4, thumb.jpg (1280x720), post_title.txt, post_desc.txt (chapters from the real timing),
        post_social.txt (Instagram/TikTok).
"""
import unicodedata
import base64, concurrent.futures as cf, threading, zlib, difflib, hashlib, json, math, os, re, subprocess, sys, time
from datetime import datetime
from zoneinfo import ZoneInfo
import urllib.request, urllib.error, urllib.parse, wave
from bisect import bisect_right
from functools import lru_cache
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance, ImageChops

LONG = len(sys.argv) > 1 and sys.argv[1] in ("long", "long-auto")   # 16:9 long video mode (weekly)
if LONG:
    W, H, FPS = 1920, 1080, int(os.environ.get("LONG_FPS", "30"))
    FW, FH, INSET = 2400, 1080, 200
else:
    W, H, FPS = 1080, 1920, 30
    FW, FH, INSET = 1500, 1920, 210      # flat map canvas and tilt amount
# screen layout (the Short values are the original hard-coded ones)
LY = dict(cap_y=1300, cap_size=84, cap_min=50, cap_gap=26, cap_box=(0, 1215, W, 1385), title_y=330, title_size=104, title_gap=130,
          title_box=(0, 280, W, 680), stat_xy=(W / 2, 400), stat_scale=1.0, stat_box=(60, 200, W - 60, 610), lab_lo=330, lab_hi=1300,
          vis_lo=330, vis_hi=1560, tag_lo=380, tag_hi=1500, icon_lo=420, icon_hi=1300, pill=52, logo=(44, 92))
if LONG:
    LY.update(cap_y=972, cap_size=56, cap_min=38, cap_gap=18, cap_box=(0, 915, W, 1032), title_y=92, title_size=92, title_gap=112,
              title_box=(0, 40, W, 360), stat_xy=(W / 2, 205), stat_scale=.78, stat_box=(W / 2 - 400, 60, W / 2 + 400, 360), lab_lo=120,
              lab_hi=850, vis_lo=95, vis_hi=900, tag_lo=110, tag_hi=890, icon_lo=150, icon_hi=850, pill=44, logo=(W - 118, 34))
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
TILE_SOURCES = [   # look v2 (owner 2026-12-17): sharp Sentinel-2 satellite first
    ("eox", "https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/{z}/{y}/{x}.jpg", 14,   # 2026-12-22: z14 = native 10 m (was 12: 4x blurry dives)
     "Imagery: Sentinel-2 cloudless by EOX (modified Copernicus Sentinel data 2016), CC BY 4.0"),
    ("nasa", "https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/BlueMarble_ShadedRelief_Bathymetry/default/GoogleMapsCompatible_Level8/{z}/{y}/{x}.jpeg", 8,
     "Imagery: NASA Blue Marble (public domain)"),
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
                tmp = p.with_name(f"{p.name}.{os.getpid()}.part"); tmp.write_bytes(data); tmp.replace(p); return p
            except urllib.error.HTTPError as e:
                err = e
                if e.code in (400, 403, 404): break
                time.sleep(1.5 * (i + 1))
            except Exception as e:
                err = e; time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"Download failed ({name}): {err}")

CENTER_LON = 0.0   # episodes around the antimeridian (Pacific, Kiribati) set "center_lon": 180
def merc(lon, lat):
    lat = max(-85.0, min(85.0, lat))
    if CENTER_LON:
        lo = CENTER_LON - 180; lon = lo + ((lon - lo) % 360)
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

@lru_cache(None)
def anton(size):
    """condensed poster font for titles and big numbers (look v2); falls back to Montserrat"""
    try:
        p = fetch(["https://raw.githubusercontent.com/google/fonts/main/ofl/anton/Anton-Regular.ttf"], "Anton.ttf")
        return ImageFont.truetype(str(p), size)
    except Exception:
        return font(size)

def fit_anton(s, size, max_w):
    while size > 20 and anton(size).getlength(s) > max_w: size -= 4
    return anton(size)

def fit_font(s, size, max_w):
    while size > 14 and font(size).getlength(s) > max_w: size -= 2
    return font(size)

# ---------- data ----------
def find_feature(world, it):
    feats = world["features"]; want = (it.get("admin") or it.get("name") or "").lower()
    for f in feats:
        if f["properties"].get("ADMIN", "").lower() == want: return f
    code = it.get("flag", "").upper()
    for key in ("ISO_A2_EH", "ISO_A2"):
        for f in feats:
            if code and f["properties"].get(key) == code: return f
    names = {}
    for f in feats:
        for k in ("ADMIN", "NAME", "NAME_LONG", "NAME_EN", "SOVEREIGNT"):
            v = f["properties"].get(k)
            if v: names.setdefault(str(v).lower(), f)
    for k in (it.get("admin"), it.get("name")):
        if k and k.lower() in names: return names[k.lower()]
    close = difflib.get_close_matches(want, list(names), 1, 0.75)
    if close: return names[close[0]]
    raise SystemExit(f"Country not found in map data: {it.get('admin') or it.get('name')}")

class Base:
    def __init__(self, x0, y0, x1, y1, minspan, borders, want=None, cap=900):
        self.credit = ""; self.want = want; self.bb = (x0, y0, x1, y1)
        if DEMO:
            self.Z, maxz = 6, 8
        else:
            self.src = self.pick_source(((x0+x1)/2, (y0+y1)/2), want); maxz = self.src[2]; self.credit = self.src[3]
            self.Z = int(min(maxz, max(4, math.ceil(math.log2(FW / (minspan * 256))))))
        while True:
            n = 2 ** self.Z
            tx0, ty0 = math.floor(x0*n), max(0, int(y0*n)); tx1, ty1 = math.floor(x1*n), min(n-1, int(y1*n))
            if not CENTER_LON: tx0, tx1 = max(0, tx0), min(n-1, tx1)
            if (tx1-tx0+1) * (ty1-ty0+1) <= cap or self.Z <= 4: break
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
                tx, ty = xy; wx = tx % (2 ** self.Z)
                try: return xy, Image.open(fetch([tpl.format(z=self.Z, x=wx, y=ty)], f"{name}_{self.Z}_{wx}_{ty}.jpg")).convert("RGB")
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

    def pick_source(self, center, want=None):
        want = want or os.environ.get("MAP_SOURCE")
        for src in TILE_SOURCES:
            if want and src[0] != want: continue
            z = min(5, src[2]); n = 2 ** z
            try:
                fetch([src[1].format(z=z, x=int(center[0]*n) % n, y=min(n-1, max(0, int(center[1]*n))))], f"probe_{src[0]}.jpg", tries=2); return src
            except RuntimeError: print("map source unavailable:", src[0])
        if want and not os.environ.get("MAP_SOURCE"): return self.pick_source(center, None)
        raise SystemExit("No map source reachable. Check internet / MAP_SOURCE.")

    def grade(self):
        eox = getattr(self, "src", ("",))[0] == "eox"   # Sentinel-2 deserts come out too bright: tone them down
        im = ImageEnhance.Contrast(self.img).enhance(1.04 if eox else 1.10)
        im = ImageEnhance.Color(im).enhance(0.95 if eox else 1.12)
        self.img = ImageEnhance.Brightness(im).enhance(0.86 if eox else 0.92)   # 2026-12-22: 0.78 made close-ups murky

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
    size = (int(x1-x0), int(y1-y0)); lift = int(34 * pop)
    fw_, fh_ = pts.max(0) - pts.min(0)
    if fw_ > 1.5 * FW or fh_ > 1.5 * FH:
        # 2026-12-22 (owner: Atlas errors): zoomed in, a country is far bigger than the screen and its flag turned into one
        # giant stripe (France all white, Spain a wall of red/yellow over the island). Then: a light tint + a white border only.
        mask = Image.new("L", size); d = ImageDraw.Draw(mask)
        for r in polys: d.polygon([(x-x0, y-y0) for x, y in r], fill=255)
        col = tuple(int(v) for v in np.asarray(it["img"].convert("RGB").resize((1, 1)))[0, 0])
        canvas.paste(col, (x0, y0), mask.point(lambda v: int(v * .22 * min(1, pop * 1.5))))
        edge = ImageChops.subtract(mask.filter(ImageFilter.MaxFilter(7)), mask).point(lambda v: int(v * min(1, pop * 1.5)))
        canvas.paste((255, 255, 255), (x0, y0), edge)
        return
    ss = 2 if size[0] * size[1] < 700000 else 1
    mask = Image.new("L", (size[0]*ss, size[1]*ss)); d = ImageDraw.Draw(mask)
    for r in polys: d.polygon([((x-x0)*ss, (y-y0)*ss) for x, y in r], fill=255)
    if ss > 1: mask = mask.resize(size, Image.LANCZOS)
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
    src = it["img"]; kf = max(bw / src.width, bh / src.height)          # cover-fit: the flag keeps its proportions
    src = src.resize((max(bw, int(src.width * kf + .5)), max(bh, int(src.height * kf + .5))), Image.LANCZOS)
    ox, oy = (src.width - bw) // 2, (src.height - bh) // 2
    arr = np.asarray(src.crop((ox, oy, ox + bw, oy + bh)), dtype=np.float32)
    yy, xx = np.mgrid[0:bh, 0:bw].astype(np.float32)
    g = 1.14 - 0.30 * (xx / bw * 0.6 + yy / bh * 0.4)          # soft light from top-left
    arr = np.clip(arr * g[..., None], 0, 255).astype("uint8")
    flag = Image.new("RGB", size); flag.paste(Image.fromarray(arr), (bx0, by0))
    flag = Image.blend(flag, canvas.crop((x0, y0, x1, y1)), 0.12)
    canvas.paste(flag, (x0, y0-lift), a)
    edge = ImageChops.subtract(mask.filter(ImageFilter.MaxFilter(7)), mask).point(lambda v: int(v * al))
    canvas.paste((255, 255, 255), (x0, y0-lift), edge)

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

def paste_rgba(frame, im, cxy, a, scale=1.0):
    if a <= 0.01: return
    if scale != 1.0: im = im.resize((max(1, int(im.width*scale)), max(1, int(im.height*scale))), Image.BILINEAR)
    m = im.getchannel("A")
    if a < 1: m = m.point(lambda v: int(v*a))
    frame.paste(im.convert("RGB"), (int(cxy[0]-im.width/2), int(cxy[1]-im.height/2)), m)

# ---------- title, captions, overlays ----------
PARTS = np.random.default_rng(11).random((46, 5))
def draw_particles(d, t):
    for px, py, sp, sz, ph in PARTS:
        x = (px * W + 40 * math.sin(t * .6 + ph * 6)) % W; y = (py * H - t * (30 + 50 * sp)) % H
        a = int(30 + 60 * (.5 + .5 * math.sin(t * 1.3 + ph * 9)))
        r = 1.5 + 3.0 * sz; d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, a))

def build_vignette():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    if LONG:
        r = np.sqrt(((xx-W/2)/(W*.62))**2 + ((yy-H/2)/(H*.75))**2)
        v = np.clip((r - .6) * .8, 0, .55)
        top = np.clip(1 - yy/230, 0, 1)**1.6 * .45
        bot = np.clip((yy-800)/200, 0, 1) * .55
        return Image.fromarray((np.clip(v + top + bot, 0, .85) * 255).astype("uint8"))
    r = np.sqrt(((xx-W/2)/(W*.75))**2 + ((yy-H/2)/(H*.62))**2)
    v = np.clip((r - .55) * .85, 0, .6)
    top = np.clip(1 - yy/520, 0, 1)**1.6 * .55
    bot = np.clip((yy-1130)/380, 0, 1) * np.clip((1700-yy)/200 + .2, 0, 1) * .5
    return Image.fromarray((np.clip(v + top + bot, 0, .85) * 255).astype("uint8"))

def draw_title(frame, title, t, t_end, shine=True):
    a = (.55 + .45 * ease(t / 0.25)) * (1 - ease((t - (t_end - 0.3)) / 0.3))
    if a <= 0.01: return
    G = LY["title_gap"]; lines = title.split("|"); tmp = Image.new("RGBA", (W, G*len(lines)+40), (0, 0, 0, 0)); d = ImageDraw.Draw(tmp)
    for j, l in enumerate(lines):
        f = fit_anton(l, int(LY["title_size"] * 1.12), W-110)
        d.text((W/2, 70+j*G), l, font=f, fill=WHITE, anchor="mm", stroke_width=8, stroke_fill=(0, 0, 0))
    if shine and 0.5 < t < 2.2:
        p = ease((t - .5) / 1.5) * (W + 500) - 250
        yy, xx = np.mgrid[0:tmp.height, 0:tmp.width].astype(np.float32)
        band = np.exp(-(((xx + .45 * yy) - p) / 55.0) ** 2) * 0.75
        al_ = np.asarray(tmp.getchannel("A"), dtype=np.float32) / 255 * band
        sh_ = Image.new("RGBA", tmp.size, (255, 255, 255, 0)); sh_.putalpha(Image.fromarray((al_ * 255).astype("uint8")))
        tmp = Image.alpha_composite(tmp, sh_)
    paste_rgba(frame, tmp, (W/2, LY["title_y"] + tmp.height/2 - 40), a, 1.1 - .1 * ease(t / 0.35))

EMPH = (120, 225, 255)

def make_chunks(word_times):
    if LONG: return make_phrases(word_times)
    chunks, cur = [], []
    for at, w, em in word_times:
        cur.append((at, w.strip(".,!?;:\""), em))
        if len(cur) >= 3 or w[-1:] in ".!?,;:" or sum(len(x[1]) for x in cur) > 16:
            chunks.append(cur); cur = []
    if cur: chunks.append(cur)
    return [c for c in chunks if any(x[1] for x in c)]

def make_phrases(word_times):
    """long video: short phrases (up to 7 words) instead of 1-3 huge words"""
    chunks, cur = [], []
    for at, w, em in word_times:
        cur.append((at, w.strip(".,!?;:\"").upper(), em))
        n = sum(len(x[1]) + 1 for x in cur)
        if len(cur) >= 7 or n > 40 or w[-1:] in ".!?;:" or (w[-1:] == "," and len(cur) >= 3):
            chunks.append(cur); cur = []
    if cur: chunks.append(cur)
    return [c for c in chunks if any(x[1] for x in c)]

def draw_caption(d, chunk, t, y=None):
    y = LY["cap_y"] if y is None else y; size = LY["cap_size"]; gap = max(LY["cap_gap"], int(size * .42))   # 2026-12-22: the popping word ate the space ("a rarearrangement")
    while size > LY["cap_min"] and sum(font(size).getlength(w) for _, w, _e in chunk) + gap*(len(chunk)-1) > W-110 - (300 if LONG else 0): size -= 4
    f = font(size); widths = [f.getlength(w) for _, w, _e in chunk]
    x = W/2 - (sum(widths) + gap*(len(chunk)-1)) / 2
    tw = sum(widths) + gap*(len(chunk)-1)
    d.rounded_rectangle([x - 34, y - size*.8, x + tw + 34, y + size*.8], int(size*.34), fill=(14, 14, 18, 215 if not LONG else 170))
    act = max([i for i, (at, _, _e) in enumerate(chunk) if at <= t] or [0])
    for i, ((at, w, em), wd) in enumerate(zip(chunk, widths)):
        cx = x + wd/2
        if i == act:
            sc = 1 + .06 * (1 - ease((t - at) / .18))
            ff = font(int(size*sc)); col = GOLD
        else: ff = f; col = WHITE
        d.text((cx, y), w, font=ff, fill=col, anchor="mm")
        x += wd + gap

# ---------- Gemini ----------
VOICE = os.environ.get("GEMINI_TTS_VOICE", "Kore")
STYLE = os.environ.get("TTS_STYLE", "Say this as a confident, punchy documentary narrator in a viral short video. Moderate pace, clear, with natural pauses:")
POP = 0.3                                   # card pops this long after a scene starts (= when the voice starts)

def gemini(model, body, tries=6, soft=False):
    key = os.environ["GEMINI_API_KEY"].strip()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", "x-goog-api-key": key})
            return json.load(urllib.request.urlopen(req, timeout=240))
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code} {e.read()[:300]}"
            if e.code not in (429, 500, 503) and not (soft and e.code == 400): raise SystemExit(f"Gemini {model}: {last}")
            time.sleep(35 if e.code in (429, 503) else 5)
        except Exception as e:
            last = str(e); time.sleep(5)
    raise SystemExit(f"Gemini {model} failed: {last}")

TEXT_MODELS = [m for m in [os.environ.get("GEMINI_TEXT_MODEL"), "gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-flash-latest", "gemini-2.5-flash"] if m]
TTS_MODELS = [m for m in [os.environ.get("GEMINI_TTS_MODEL"), "gemini-2.5-flash-preview-tts", "gemini-3.5-flash-preview-tts", "gemini-2.5-pro-preview-tts"] if m]

def _gone(e): return any(x in str(e.code) for x in ("HTTP 404", "HTTP 400", "HTTP 403"))

def gen_text(prompt, search=False, json_mode=False):
    body = {"contents": [{"parts": [{"text": prompt}]}]}
    if search: body["tools"] = [{"google_search": {}}]
    if json_mode: body["generationConfig"] = {"responseMimeType": "application/json", "temperature": 0.8}
    last = None
    for model in TEXT_MODELS:
        try:
            r = gemini(model, body, tries=4)
            print("text model:", model)
            return "".join(p.get("text", "") for p in r["candidates"][0]["content"]["parts"])
        except SystemExit as e:
            last = e
            if not _gone(e): raise
            print("model unavailable, trying next:", model, str(e.code)[:120])
    raise last

EDGE_VOICES = [v for v in [os.environ.get("EDGE_VOICE"), "en-US-AndrewMultilingualNeural", "en-US-BrianMultilingualNeural", "en-US-AndrewNeural", "en-US-GuyNeural"] if v]

def tts_edge(text):
    import asyncio, edge_tts
    last = None; rate = os.environ.get("EDGE_RATE", "-3%")
    for voice in EDGE_VOICES:
        for i in range(3):
            mp3 = CACHE / f"edge_tmp_{os.getpid()}_{threading.get_ident()}.mp3"; words = []   # own file per thread (long videos voice in parallel)
            async def go():
                try: com = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
                except TypeError: com = edge_tts.Communicate(text, voice, rate=rate)
                with open(mp3, "wb") as fh:
                    async for ch in com.stream():
                        if ch["type"] == "audio": fh.write(ch["data"])
                        elif ch["type"] == "WordBoundary": words.append((ch["offset"] / 1e7, ch["duration"] / 1e7, ch["text"]))
            try:
                asyncio.run(go())
                pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", str(mp3), "-af", "highpass=f=70,equalizer=f=140:t=q:w=1:g=2,equalizer=f=3500:t=q:w=1:g=1.5,acompressor=threshold=-20dB:ratio=3:attack=5:release=90:makeup=3",
                                      "-f", "s16le", "-ac", "1", "-ar", "24000", "-"], capture_output=True, check=True).stdout
                if len(pcm) > 4800: return pcm, words
            except Exception as e:
                last = e; time.sleep(2 + 3 * i)
    raise RuntimeError(f"edge-tts failed: {last}")

def tts_gemini(text):
    body = {"contents": [{"parts": [{"text": f"{STYLE} {text}"}]}],
            "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": VOICE}}}}}
    for model in TTS_MODELS:
        for i in range(3):
            try: r = gemini(model, body, soft=True)
            except SystemExit as e:
                if "HTTP 404" in str(e.code): break
                raise
            try: return base64.b64decode(r["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
            except (KeyError, IndexError): time.sleep(3)
    raise RuntimeError("Gemini TTS returned no audio")

def tts_pcm(text):
    cp = CACHE / ("v_" + hashlib.sha1(("edge" + ",".join(EDGE_VOICES) + text).encode()).hexdigest()[:16] + ".pcm"); wp = cp.with_suffix(".json")
    if not cp.exists():
        pcm, words, err = None, [], None
        try: pcm, words = tts_edge(text)
        except Exception as e:
            err = e; print("edge-tts failed:", e)
            if os.environ.get("GEMINI_API_KEY"):
                try: pcm = tts_gemini(text)
                except Exception as e2: err = e2
        if not pcm: raise SystemExit(f"No voice available: {err}")
        wp.write_text(json.dumps(words)); cp.write_bytes(pcm)
    words = json.loads(wp.read_text()) if wp.exists() else []
    return np.frombuffer(cp.read_bytes(), "<i2").astype(np.float32), words

def trim(a):
    if len(a) == 0 or np.abs(a).max() == 0: return a, 0
    idx = np.where(np.abs(a) > max(150, np.abs(a).max() * .02))[0]; st = max(0, idx[0] - 1200)
    return a[st: idx[-1] + 2400], st

def norm(w): return re.sub(r"[^a-z0-9]", "", str(w).lower())

def scene_words(line, bw, off, d, vstart, emph):
    """(absolute time, token, emphasised) for every spoken word; exact when the voice engine gave word timings."""
    toks = line.split(); n = len(toks); times = [None] * n; j = 0
    for st, du, w in bw:
        nw = norm(w)
        if not nw: continue
        for k in range(j, min(n, j + 4)):
            nt = norm(toks[k])
            if nt and (nt == nw or nt.startswith(nw) or nw.startswith(nt)):
                times[k] = max(0.0, st - off / 24000); j = k + 1; break
    if sum(t is not None for t in times) < max(1, int(n * .6)):
        c = np.cumsum([0] + [len(w) + 2 for w in toks]); times = list(c[:-1] / c[-1] * d)
    else:
        known = [i for i, t in enumerate(times) if t is not None]
        for i in range(n):
            if times[i] is None:
                lo = max([k for k in known if k < i], default=None); hi = min([k for k in known if k > i], default=None)
                t0, i0 = (times[lo], lo) if lo is not None else (0.0, -1); t1, i1 = (times[hi], hi) if hi is not None else (d, n)
                times[i] = t0 + (t1 - t0) * (i - i0) / (i1 - i0)
    return [(vstart + t, tok, norm(tok) in emph) for t, tok in zip(times, toks)]

# ---------- timeline + sound ----------
def _whoosh(sr, dur=.75):
    n = int(sr * dur); x = np.linspace(0, 1, n)
    noise = np.random.default_rng(1).standard_normal(n).astype(np.float32)
    a = 0.02 + 0.45 * np.sin(np.pi * x) ** 2; y = np.empty(n, np.float32); s = 0.0
    for i in range(n): s += a[i] * (noise[i] - s); y[i] = s
    y *= np.sin(np.pi * x) ** 2
    return y / max(1e-6, np.abs(y).max()) * .32

def _impact(sr):
    n = int(sr * .7); t = np.arange(n) / sr
    ph = 2 * np.pi * np.cumsum(42 + 95 * np.exp(-t * 14)) / sr
    click = np.random.default_rng(2).standard_normal(n) * np.exp(-t * 90) * .22
    return (np.sin(ph) * np.exp(-t * 6.5) * .75 + click).astype(np.float32)

def _pop(sr):
    n = int(sr * .25); t = np.arange(n) / sr
    return (np.sin(2 * np.pi * np.cumsum(500 + 1400 * np.exp(-t * 25)) / sr) * np.exp(-t * 18) * .35).astype(np.float32)

def _ding(sr):
    n = int(sr * 1.6); t = np.arange(n) / sr
    return (sum(np.sin(2*np.pi*f*t) * np.exp(-t * 2.6) for f in (880, 1318.5, 1760)) / 3 * .35).astype(np.float32)

def _music(sr, total):
    n = int(total * sr); t = np.arange(n) / sr; beat = 60 / 96; bar = beat * 4
    chords = [(220.0, 261.63, 329.63), (174.61, 220.0, 261.63), (261.63, 329.63, 392.0), (196.0, 246.94, 293.66)]
    idx = (t // bar).astype(int) % 4; k = int(.35 * sr); pad = np.zeros(n, np.float32)
    for c, notes in enumerate(chords):
        m = (idx == c).astype(np.float32); cs = np.cumsum(np.pad(m, (k, 0))); m = (cs[k:] - cs[:-k]) / k
        pad += m * sum(np.sin(2*np.pi*f*t) + .3*np.sin(4*np.pi*f*t) for f in notes) / 3
    ph = t % beat; kick = np.sin(2*np.pi*55*ph) * np.exp(-ph * 16)
    oh = (t + beat / 2) % beat; hat = np.random.default_rng(3).standard_normal(n) * np.exp(-oh * 70)
    bed = pad * .05 + kick * .13 + hat * .025
    fade = np.clip(np.minimum(t, total - t) / 1.2, 0, 1)
    return (bed * fade).astype(np.float32)

def mix_audio(path, pcms, vst, starts, total, impacts, dings, pops=(), whooshes=None, bed_gain=1.0):
    sr = 48000; n = int(total * sr) + sr // 2
    vo = np.zeros(n, np.float32); sfx = np.zeros(n, np.float32)
    def put(buf, at, x):
        i0 = int(at * sr)
        if i0 < 0 or i0 >= n: return
        x = x[: n - i0]; buf[i0:i0+len(x)] += x
    for st, a in zip(vst, pcms):
        if len(a): put(vo, st, np.interp(np.arange(len(a) * 2) / 2, np.arange(len(a)), a).astype(np.float32) / 32768.0)
    wh, im, di = _whoosh(sr), _impact(sr), _ding(sr)
    put(sfx, .0, im)
    if whooshes is None: whooshes = [(starts[s] - .08, 1.0) for s in range(1, len(starts))]
    for at, g in whooshes: put(sfx, at, wh * g)
    for at in impacts: put(sfx, at, im)
    for at in dings: put(sfx, at, di)
    pp = _pop(sr)
    for at in pops: put(sfx, at, pp)
    bed = np.zeros(n, np.float32)
    if os.environ.get("MUSIC", "1") != "0":
        bed[: int(total * sr)] = _music(sr, total) * bed_gain
        k = int(.2 * sr); e = np.cumsum(np.pad(np.abs(vo), (k, 0))); e = (e[k:] - e[:-k]) / k
        bed *= 1 - .6 * np.clip(e / .05, 0, 1)
    mix = vo + sfx + bed
    peak = np.abs(mix).max()
    if peak > .95: mix *= .95 / peak
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((mix * 32767).astype("<i2").tobytes())


# ---------- story elements ----------
PALETTE = [(231, 111, 81), (244, 162, 97), (233, 196, 106), (42, 157, 143), (86, 120, 190), (142, 100, 190),
           (25, 130, 196), (138, 201, 38), (255, 89, 94), (255, 202, 58), (80, 200, 170), (200, 110, 160)]

def load_world():
    if DEMO: return None, []
    world = json.loads(fetch(WORLD_URLS, "world.geojson").read_text(encoding="utf-8")); borders = []
    for f in world["features"]:
        g = f["geometry"]; polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        for poly in polys: borders.append(np.array([merc(*p) for p in poly[0]]))
    return world, borders

def demo_pos(spec):
    h = zlib.crc32((spec.get("admin") or spec.get("name") or "x").encode())
    return spec.get("demo") or (h % 50 - 10, 38 + (h >> 8) % 24)

def point_flag(world, sh):
    """flag of the country a point lies in (design B place tag); None if unknown / at sea"""
    if DEMO or not world: return None
    try:
        lon, lat = float(sh["lon"]), float(sh["lat"])
        for f in world["features"]:
            g = f["geometry"]; polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
            for pg in polys:
                r = np.asarray(pg[0]); x, y = r[:, 0], r[:, 1]
                if not (x.min() <= lon <= x.max() and y.min() <= lat <= y.max()): continue
                inside = False; j = len(r) - 1
                for i in range(len(r)):
                    if (y[i] > lat) != (y[j] > lat) and lon < (x[j] - x[i]) * (lat - y[i]) / (y[j] - y[i] + 1e-12) + x[i]: inside = not inside
                    j = i
                if inside:
                    code = f["properties"].get("ISO_A2_EH") or f["properties"].get("ISO_A2")
                    if code and code != "-99": return get_flag({"flag": code.lower()})
    except Exception as e: print("point flag:", e)
    return None

def country_rings(world, spec, parts="main"):
    """Mercator rings of a country. 'main' drops far overseas bits, 'all' keeps every sizeable part (e.g. Alaska)."""
    if DEMO:
        x, y = demo_pos(spec); r = spec.get("demo_r", 4)
        return [np.array([merc(*p) for p in [(x-r, y-r*.8), (x+r*.3, y-r), (x+r, y), (x+r*.4, y+r*.9), (x-r*.8, y+r*.5)]])]
    g = find_feature(world, spec)["geometry"]
    polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    cands = []
    for poly in polys:
        r = np.array(poly[0]); m = np.array([merc(*p) for p in r])
        cands.append(((m.max(0) - m.min(0)).prod(), r[:, 0].mean(), r[:, 1].mean(), m))
    big = max(cands, key=lambda c: c[0]); keep = []
    for a, lon, lat, m in cands:
        if a < big[0] * (.02 if parts == "all" else .006): continue
        if parts != "all" and (abs(lon - big[1]) > 20 or abs(lat - big[2]) > 20): continue
        keep.append(m)
    return keep

# ---- seas, oceans, lakes, rivers (owner 2026-12-22: "when the voice says Mediterranean Sea or Indian Ocean, why does the map
# not show it? Show things like on a projection board"). Natural Earth (public domain). Every named water body the narrator says
# is highlighted automatically; writers may also add {"type": "water", "name": "Mediterranean Sea"} to a scene's "show".
NE = "nvkelso/natural-earth-vector@master/geojson/"
WATER_URLS = {k: [f"https://cdn.jsdelivr.net/gh/{NE}{f}", f"https://raw.githubusercontent.com/{NE.replace('@master', '/master')}{f}"]
              for k, f in (("marine", "ne_50m_geography_marine_polys.geojson"), ("lakes", "ne_50m_lakes.geojson"),
                           ("rivers", "ne_50m_rivers_lake_centerlines.geojson"))}
RIVER_STOP = {"red", "snake", "white", "black", "green", "orange", "grand", "big", "little", "salt", "blue", "yellow", "north", "south",
              "east", "west", "main", "fox", "bear", "deer", "wind", "rock", "gila", "powder", "platte", "pearl", "milk", "tagus", "ob", "po"}
_WATER = []
def load_water():
    if _WATER or DEMO: return _WATER
    for kind, urls in WATER_URLS.items():
        try: gj = json.loads(fetch(urls, f"water_{kind}.geojson").read_text(encoding="utf-8"))
        except Exception as e: print("water data skipped:", kind, e); continue
        for f in gj.get("features", []):
            pr = f.get("properties") or {}; nm = str(pr.get("name") or pr.get("NAME") or pr.get("name_en") or "").strip()
            if nm and f.get("geometry"): _WATER.append((kind, nm, f["geometry"]))
    _WATER.append(("none", "", None)); return _WATER

def water_keys(kind, nm):
    """spoken forms that should light this water body up"""
    n = nm.lower(); keys = {n}
    m = re.match(r"(north|south)\s+(atlantic|pacific)\s+ocean", n)
    if m: keys |= {f"{m.group(2)} ocean", m.group(2)}
    for suf in (" sea", " ocean"):
        if n.endswith(suf) and len(n) > len(suf) + 4 and kind == "marine": keys.add(n[:-len(suf)])
    if kind == "lakes" and n.startswith("lake "): keys.add(n[5:])
    if kind == "rivers":
        base = n.replace(" river", "").strip(); keys = {f"{base} river", f"river {base}"}
        if len(base) >= 4 and base not in RIVER_STOP: keys.add(base)
    return {k for k in keys if len(k) >= 3}

def water_element(kind, nm, geom, auto=False):
    if geom is None: return None
    gt, co = geom["type"], geom["coordinates"]
    if kind == "rivers":
        lines = co if gt == "MultiLineString" else [co]
        rings = [np.array([merc(*p[:2]) for p in ln]) for ln in lines if len(ln) > 1]
        if not rings: return None
        e = {"kind": "river", "lines": rings}
    else:
        polys = co if gt == "MultiPolygon" else [co]
        rings = [np.array([merc(*p[:2]) for p in pg[0]]) for pg in polys if len(pg[0]) > 3]
        if not rings: return None
        big = max(np.ptp(r[:, 0]) * np.ptp(r[:, 1]) for r in rings)
        rings = [r for r in rings if np.ptp(r[:, 0]) * np.ptp(r[:, 1]) > big * .01]
        e = {"kind": "sea", "rings": rings}
    allp = np.concatenate(e.get("rings") or e["lines"])
    main = max(e.get("rings") or e["lines"], key=lambda r: np.ptp(r[:, 0]) * np.ptp(r[:, 1]) + len(r) * 1e-9)
    e.update({"_pts": allp, "pill": place_tag(nm.upper(), water=True), "names": {nm.lower()}, "auto": auto, "_label_xy": main.mean(0)})
    return e

def auto_water(scene, have):
    said = " " + re.sub(r"[^a-z ]", " ", unicodedata.normalize("NFKD", str(scene.get("say", "")).lower()).encode("ascii", "ignore").decode()) + " "
    said = re.sub(r"\s+", " ", said)
    shown = {n for e in have for n in e.get("names", ())}
    out, used = [], set()
    for kind, nm, geom in load_water():
        if not nm: continue
        ks = water_keys(kind, nm)
        if any(f" {k} " in said for k in ks):
            key = next(k for k in sorted(ks, key=len) if f" {k} " in said)
            if (key, kind) in used and kind != "marine": continue
            e = water_element(kind, nm, geom, auto=True)
            if e: out.append(e); used.add((key, kind))
    merged = {}                                   # "Atlantic Ocean" = North + South Atlantic: one element, one label
    for e in out:
        k_ = re.sub(r"^(north|south) ", "", next(iter(e["names"])))
        if k_ in merged and e["kind"] == "sea":
            m = merged[k_]; m["rings"] += e["rings"]; m["_pts"] = np.concatenate([m["_pts"], e["_pts"]]); continue
        if k_ != next(iter(e["names"])): e["pill"] = place_tag(k_.upper(), water=True); e["names"].add(k_)
        merged[k_] = e
    res = list(merged.values())[:3]
    for e in res:                                  # already labelled by the writer (e.g. a point "Pacific Ocean"): light the water, no second label
        if e["names"] & shown: e.pop("pill", None)
    return res

def get_flag(spec):
    if DEMO:
        img = Image.new("RGB", (640, 427)); d = ImageDraw.Draw(img)
        for k, c in enumerate([PALETTE[(zlib.crc32(spec.get("admin", "x").encode()) + j) % len(PALETTE)] for j in range(3)]): d.rectangle([0, k*143, 640, (k+1)*143], fill=c)
        return img
    code = (spec.get("flag") or "").lower()
    try:
        return Image.open(fetch([u.format(c=code) for u in FLAG_URLS], f"flag_{code}.png")).convert("RGB")
    except Exception:
        return Image.new("RGB", (640, 427), (60, 90, 140))

def label_pill(text, chip=None, dot=False, size=None):
    size = size or LY["pill"]; f = fit_font(text, size, 700); tw = f.getlength(text)
    extra = 88 if chip is not None else (38 if dot else 0)
    pw, ph = int(tw + extra + 64), int(size * 1.9); M = 40
    lay = panel((pw + 2*M, ph + 2*M), (M, M, M + pw, M + ph), ph // 2); d = ImageDraw.Draw(lay); x = M + 30
    if chip is not None:
        c, cm = rrect_chip(chip, 72, 48, 8); lay.paste(c, (x, M + (ph - 48) // 2), cm); x += 88
    elif dot:
        d.ellipse([x, M + ph/2 - 11, x + 22, M + ph/2 + 11], fill=GOLD + (255,)); x += 38
    d.text((x, M + ph // 2 + 2), text, font=f, fill=WHITE, anchor="lm")
    return lay

# ---------- design B (owner 2026-12-23: "Béčko sa mi páči, zakomponuj do každého videa! A aj malé obrázkové ukážky!") ----------
# PLACES (cities, points, seas) = a WHITE tag with the country's flag (or a water chip) and dark text, with a small pointer.
# INFORMATION (zone labels, route labels, facts) = a YELLOW card with dark text; numbers (stat cards) are a big yellow card with
# a small picture example (emoji illustration) on the left. So a place never looks like a piece of information.
INK = (22, 24, 30)

def _shadowed(card, radius_blur=16, dy=12):
    out = Image.new("RGBA", (card.width + 80, card.height + 80), (0, 0, 0, 0))
    sh = Image.new("RGBA", out.size, (0, 0, 0, 0)); sh.paste((0, 0, 0, 150), (40, 40 + dy), card.getchannel("A"))
    out = Image.alpha_composite(out, sh.filter(ImageFilter.GaussianBlur(radius_blur))); out.alpha_composite(card, (40, 40)); return out

def place_tag(text, flag=None, water=False, size=None):
    """white place tag: [flag] NAME, pointer at the bottom centre"""
    size = size or LY["pill"]; f = fit_font(text, size, 900); tw = f.getlength(text)
    chip_w = 64 if (flag is not None or water) else 0
    pw, ph = int(tw + chip_w + (28 if chip_w else 0) + 56), int(size * 1.75); tip = int(size * .42)
    card = Image.new("RGBA", (pw, ph + tip), (0, 0, 0, 0)); d = ImageDraw.Draw(card)
    d.rounded_rectangle([0, 0, pw - 1, ph - 1], int(ph * .28), fill=(255, 255, 255, 250))
    d.polygon([(pw / 2 - tip, ph - 2), (pw / 2 + tip, ph - 2), (pw / 2, ph + tip - 2)], fill=(255, 255, 255, 250))
    x = 28
    if flag is not None:
        c, cm = rrect_chip(flag, chip_w, int(chip_w * .66), 6); card.paste(c, (x, (ph - c.height) // 2), cm); x += chip_w + 18
    elif water:
        cy = ph / 2; d.rounded_rectangle([x, cy - chip_w * .33, x + chip_w, cy + chip_w * .33], 6, fill=(40, 150, 230, 255))
        for k in range(2):
            yy = cy - 6 + k * 12; pts = [(x + 6 + i * 4, yy + 4 * math.sin(i * .9)) for i in range(14)]
            d.line(pts, fill=(255, 255, 255, 255), width=3)
        x += chip_w + 18
    d.text((x, ph / 2 + 2), text, font=f, fill=INK, anchor="lm")
    return _shadowed(card)

def info_tag(text, size=None):
    """yellow information label"""
    size = size or LY["pill"]; f = fit_font(text, size, 900); tw = f.getlength(text)
    pw, ph = int(tw + 64), int(size * 1.75)
    card = Image.new("RGBA", (pw, ph), (0, 0, 0, 0)); d = ImageDraw.Draw(card)
    d.rounded_rectangle([0, 0, pw - 1, ph - 1], int(ph * .3), fill=GOLD + (245,))
    d.text((pw / 2, ph / 2 + 2), text, font=f, fill=INK, anchor="mm")
    return _shadowed(card)

STAT_PICS = [   # small picture examples for the number cards (keyword in the unit -> emoji illustration)
    (("meat", "beef", "pork", "mäs"), "🥩"), (("people", "person", "inhabitant", "resident", "population", "ľud", "obyvat"), "👥"),
    (("ship", "vessel", "boat", "cargo", "container", "loď"), "🚢"), (("plane", "flight", "airport", "lietad"), "✈️"),
    (("car", "vehicle", "auto"), "🚗"), (("train", "rail", "vlak"), "🚆"), (("water", "rain", "litre", "liter", "voda"), "💧"),
    (("°c", "°f", "temperat", "hot", "cold", "teplot"), "🌡️"), (("km²", "square", "area", "rozloh"), "🗺️"),
    (("km", "mile", "metre", "meter", "long", "wide", "tall", "high", "deep", "dĺž", "výš"), "📏"),
    (("year", "rok", "century", "storoč"), "📅"), (("day", "hour", "minute", "deň", "hodin", "minút"), "⏱️"),
    (("chf", "eur", "€", "$", "dollar", "price", "cost", "tax", "vat", "money", "gdp", "cena", "daň"), "💶"),
    (("oil", "gas", "energy", "barrel", "ropa", "plyn"), "🛢️"), (("tree", "forest", "les"), "🌲"), (("ice", "snow", "glacier", "ľad", "sneh"), "🧊"),
    (("earthquake", "quake", "magnitude", "zemetras"), "🌋"), (("bear", "medve"), "🐻"), (("house", "home", "building", "dom"), "🏠"),
    (("vote", "voted", "referendum", "hlas"), "🗳️"), (("shop", "buy", "nákup"), "🛒"), (("island", "ostrov"), "🏝️"), (("mountain", "hor"), "⛰️")]

def stat_pic(value, unit, explicit=None):
    if explicit: return explicit
    u = f"{unit} {value}".lower()
    for keys, em in STAT_PICS:
        if any(k in u for k in keys): return em
    return None

# ---------- real photos (look v2, owner 2026-12-17) ----------
def commons_photo(*queries):
    """first landscape JPEG with a free licence on Wikimedia Commons -> (image, credit) or (None, None)"""
    import html as _html
    for q in queries:                     # FIRST: the main picture of the place's Wikipedia article (free, on Commons; 2026-12-22: most reliable)
        if not q: continue
        try:
            u = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(dict(action="query", format="json", titles=q, redirects=1, prop="pageimages", piprop="name"))
            pgs = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "atlas-video/2.0 (github bot)"}), timeout=30))["query"]["pages"]
            fn = next((p_.get("pageimage") for p_ in pgs.values() if p_.get("pageimage")), None)
            if not fn: continue
            u = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(dict(action="query", format="json", titles="File:" + fn, prop="imageinfo", iiprop="url|extmetadata|size|mime", iiurlwidth=1400))
            pg = next(iter(json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "atlas-video/2.0 (github bot)"}), timeout=30))["query"]["pages"].values()))
            ii = pg["imageinfo"][0]; md = ii.get("extmetadata", {}); lic = md.get("LicenseShortName", {}).get("value", "")
            if "NC" in lic or "ND" in lic or not any(k in lic for k in ("CC", "Public domain", "PD")) or ii.get("width", 0) < 700: continue
            if ii.get("mime") != "image/jpeg" or ii.get("width", 0) < ii.get("height", 1): continue   # no maps/flags (SVG/PNG), landscape only
            who = _html.unescape(re.sub("<[^>]+>", "", md.get("Artist", {}).get("value", ""))).strip()[:60] or "unknown"
            im = Image.open(fetch([ii["thumburl"]], f"photo_wp_{pg.get('pageid', 0)}.jpg")).convert("RGB")
            print("photo from Wikipedia article:", q, fn)
            return im, f"Photo: {who}, {lic}, Wikimedia Commons ({fn})"
        except Exception as e:
            print("wikipedia photo failed:", q, e)
    for q in queries:
        if not q: continue
        api = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(dict(
            action="query", format="json", generator="search", gsrsearch=q, gsrnamespace=6, gsrlimit=20,
            prop="imageinfo", iiprop="url|extmetadata|size|mime", iiurlwidth=1400))
        try:
            req = urllib.request.Request(api, headers={"User-Agent": "atlas-video/2.0 (github bot)"})
            data = json.load(urllib.request.urlopen(req, timeout=45))
        except Exception as e:
            print("photo search failed:", q, e); continue
        for pg in sorted(data.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 99)):
            ii = pg["imageinfo"][0]; md = ii.get("extmetadata", {}); lic = md.get("LicenseShortName", {}).get("value", "")
            if ii.get("mime") != "image/jpeg" or ii["width"] < 1000 or ii["width"] < ii["height"] * 1.1: continue
            # 2026-12-22: the search also matches words in descriptions ("Pheasant Island" gave a German palace): the FILE NAME
            # must contain every main word of the query
            fold = lambda x: unicodedata.normalize("NFKD", x.lower()).encode("ascii", "ignore").decode()
            need = [w for w in re.findall(r"[a-z0-9]+", fold(q)) if len(w) > 2 and w not in ("the", "aerial", "view", "photo", "and")]
            if not all(w in fold(pg["title"]) for w in need): continue
            if not any(k in lic for k in ("CC", "Public domain", "PD")) or "NC" in lic or "ND" in lic: continue
            who = _html.unescape(re.sub("<[^>]+>", "", md.get("Artist", {}).get("value", ""))).strip()[:60] or "unknown"
            try:
                im = Image.open(fetch([ii["thumburl"]], f"photo_{pg['pageid']}.jpg")).convert("RGB")
            except Exception: continue
            return im, f"Photo: {who}, {lic}, Wikimedia Commons ({pg['title'][5:]})"
    return None, None

def openverse_photo(*queries):
    """second photo source (owner 2026-12-23: "Wikimedia is unreliable, why not use something else?"): Openverse, free CC / public
    domain photos mostly from Flickr, no key; Wikimedia-hosted results are skipped (they hit the same 429 limit)"""
    import html as _html
    fold = lambda x: unicodedata.normalize("NFKD", x.lower()).encode("ascii", "ignore").decode()
    for q in queries:
        if not q: continue
        api = "https://api.openverse.org/v1/images/?" + urllib.parse.urlencode(dict(q=q, license_type="commercial,modification",
              aspect_ratio="wide", page_size=20, mature="false"))
        try:
            data = json.load(urllib.request.urlopen(urllib.request.Request(api, headers={"User-Agent": "atlas-video/2.0 (github bot)"}), timeout=40))
        except Exception as e:
            print("openverse search failed:", q, e); continue
        need = [w for w in re.findall(r"[a-z0-9]+", fold(q)) if len(w) > 2 and w not in ("the", "aerial", "view", "photo", "and")]
        res = data.get("results", []); print("openverse:", q, len(res), "results", [(r.get("source"), (r.get("title") or "")[:30]) for r in res[:5]])
        for r in res:
            if "wikimedia" in (r.get("source") or "") or "wikimedia.org" in (r.get("url") or ""): continue
            if (r.get("license") or "") in ("by-nc", "by-nd", "by-nc-sa", "by-nc-nd", "nc-sampling+", "sampling+"): continue
            text = fold((r.get("title") or "") + " " + " ".join(t.get("name", "") for t in (r.get("tags") or [])))
            if sum(w in text for w in need) * 2 < len(need): continue
            if (r.get("width") or 0) and (r.get("width", 0) < 900 or r.get("width", 0) < (r.get("height") or 0)): continue
            try: im = Image.open(fetch([r["url"]], "ov_" + hashlib.sha1(r["url"].encode()).hexdigest()[:16] + ".jpg", tries=2)).convert("RGB")
            except Exception: continue
            if im.width < 700 or im.width < im.height: continue
            lic = ("CC " + r["license"].upper() + " " + (r.get("license_version") or "")).strip() if r["license"] not in ("cc0", "pdm") else ("CC0" if r["license"] == "cc0" else "Public domain")
            who = _html.unescape(r.get("creator") or "unknown")[:60]
            print("photo from Openverse:", q, r.get("source"), r.get("foreign_landing_url"))
            return im, f"Photo: {who}, {lic}, {r.get('source', 'Openverse')} ({r.get('foreign_landing_url', '')})"
    return None, None

def photo_card(photo, label, w=None):
    """white-framed, slightly tilted photo card with a dark label strip"""
    w = w or (560 if LONG else 600); h = int(w * .64); b = 12
    card = Image.new("RGBA", (w + 2 * b, h + 2 * b + (60 if label else 0)), (255, 255, 255, 255))
    ph = photo; k = max(w / ph.width, h / ph.height); ph = ph.resize((int(ph.width * k) + 1, int(ph.height * k) + 1), Image.LANCZOS)
    ox, oy = (ph.width - w) // 2, (ph.height - h) // 2; card.paste(ph.crop((ox, oy, ox + w, oy + h)), (b, b))
    if label:
        d = ImageDraw.Draw(card); f = fit_font(label.upper(), 36, w - 30)
        d.rectangle((0, h + 2 * b, card.width, card.height), fill=(18, 18, 22, 255))
        d.text((card.width / 2, h + 2 * b + 30), label.upper(), font=f, fill=WHITE, anchor="mm")
    card = card.rotate(-3, Image.BICUBIC, expand=True)
    sh = Image.new("RGBA", (card.width + 80, card.height + 80), (0, 0, 0, 0))
    sh.paste((0, 0, 0, 150), (52, 62), card.getchannel("A")); sh = sh.filter(ImageFilter.GaussianBlur(16))
    sh.alpha_composite(card, (40, 40))
    return sh

def stat_card(value, unit, pic=None):
    """design B: big yellow number card (dark text) with a small picture example on the left"""
    PW, PH = 880, 290
    card = Image.new("RGBA", (PW, PH), (0, 0, 0, 0)); d = ImageDraw.Draw(card)
    d.rounded_rectangle([0, 0, PW - 1, PH - 1], 46, fill=GOLD + (248,))
    x0 = 40; tx = PW / 2
    em = emoji_img(pic, 120) if pic else None
    if em is not None:
        r = 88; cx, cy = 40 + r, PH / 2
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 255, 255, 255))
        e2 = em.copy(); e2.thumbnail((int(r * 1.5), int(r * 1.5))); card.alpha_composite(e2, (int(cx - e2.width / 2), int(cy - e2.height / 2)))
        x0 = 40 + 2 * r + 20; tx = (x0 + PW - 30) / 2
    tw = PW - x0 - 30
    d.text((tx, PH / 2 - 26), value, font=fit_anton(value, 140, tw), fill=INK, anchor="mm")
    d.text((tx, PH - 52), unit, font=fit_font(unit, 38, tw), fill=INK, anchor="mm")
    return _shadowed(card, 18, 14)

def count_value(value, prog):
    m = re.match(r"^([^\d-]*)(-?[\d,]*\.?\d+)(.*)$", value)
    if not m or prog >= 1: return value
    pre, num, suf = m.groups(); dec = len(num.split(".")[1]) if "." in num else 0; n = float(num.replace(",", ""))
    if 1000 <= n <= 2100 and "," not in num and dec == 0: return value
    cur = n * ease(prog)
    return pre + (f"{cur:,.{dec}f}" if "," in num else f"{cur:.{dec}f}") + suf

_STAT = {}
def stat_cached(value, unit, pic=None):
    k = (value, unit, pic)
    if k not in _STAT:
        if len(_STAT) > 200: _STAT.clear()
        _STAT[k] = stat_card(value, unit, pic)
    return _STAT[k]

# ---------- icons, lines, arrows ----------
@lru_cache(None)
def emoji_img(ch, size=150):
    base = None; fp = None
    for c in ("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf", "/usr/share/fonts/noto/NotoColorEmoji.ttf"):
        if Path(c).exists(): fp = c; break
    if fp is None:
        try:
            out = subprocess.run(["fc-match", "-f", "%{file}", "Noto Color Emoji"], capture_output=True, text=True, timeout=5).stdout
            if "Emoji" in out: fp = out
        except Exception: pass
    if fp:
        try:
            im = Image.new("RGBA", (160, 150), (0, 0, 0, 0))
            ImageDraw.Draw(im).text((80, 75), ch, font=ImageFont.truetype(fp, 109), embedded_color=True, anchor="mm")
            base = im.crop(im.getbbox())
        except Exception: base = None
    if base is None:
        try:
            cp = "-".join(f"{ord(c):x}" for c in ch if ord(c) != 0xfe0f)
            base = Image.open(fetch([f"https://cdn.jsdelivr.net/gh/jdecked/twemoji@latest/assets/72x72/{cp}.png"], f"tw_{cp}.png")).convert("RGBA")
        except Exception: return None
    k = size / max(base.size); base = base.resize((max(1, int(base.width * k)), max(1, int(base.height * k))), Image.LANCZOS)
    D = int(size * 1.4); S = D + 60; out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    sh = Image.new("RGBA", (S, S), (0, 0, 0, 0)); ImageDraw.Draw(sh).ellipse([30, 42, 30 + D, 42 + D], fill=(0, 0, 0, 150))
    out = Image.alpha_composite(out, sh.filter(ImageFilter.GaussianBlur(10)))
    ImageDraw.Draw(out).ellipse([30, 30, 30 + D, 30 + D], fill=(9, 13, 22, 222), outline=(255, 255, 255, 110), width=3)
    out.alpha_composite(base, ((S - base.width) // 2, (S - base.height) // 2))
    return out

def build_icons(scene, elems):
    out = []
    for ic in scene.get("icons", []):
        img = emoji_img(ic["emoji"])
        if img is None: print("icon skipped:", ic.get("emoji")); continue
        xy, kind = None, "country"
        if "lat" in ic: xy, kind = merc(ic["lon"], ic["lat"]), "point"
        else:
            at = str(ic.get("at") or "").lower()
            for e in elems:
                if at and at in e.get("names", ()): xy, kind = e["xy"], e["kind"]; break
            if xy is None and elems: xy, kind = elems[0]["xy"], elems[0]["kind"]
        if xy is None: continue
        out.append({"img": img, "xy": xy, "dx": ic.get("dx", 0), "dy": ic.get("dy", 150 if kind == "point" else 120), "word": ic.get("word"), "t": ic.get("t", .6)})
    if len(out) < 5:
        for a_ in auto_icons(scene, elems, [i.get("word") or "" for i in scene.get("icons", [])]):
            if len(out) >= 5: break
            out.append(a_)
    return out

AUTO = [("hot", "🔥"), ("heat", "🔥"), ("sun", "☀️"), ("degree", "🌡️"), ("temperat", "🌡️"), ("celsius", "🌡️"), ("cold", "🥶"), ("freez", "🧊"), ("frozen", "🧊"),
        ("ice", "🧊"), ("glacier", "🧊"), ("snow", "❄️"), ("rain", "🌧️"), ("storm", "⛈️"), ("thunder", "⛈️"), ("lightning", "⚡"), ("wind", "💨"), ("cloud", "☁️"),
        ("mountain", "🏔️"), ("alps", "🏔️"), ("andes", "🏔️"), ("peak", "🏔️"), ("volcan", "🌋"), ("lava", "🌋"), ("river", "🏞️"), ("lake", "💧"), ("water", "💧"),
        ("ocean", "🌊"), ("sea", "🌊"), ("coast", "🏖️"), ("island", "🏝️"), ("desert", "🏜️"), ("sahara", "🏜️"), ("dry", "🏜️"), ("forest", "🌳"), ("jungle", "🌴"),
        ("rainforest", "🌴"), ("animal", "🦁"), ("wildlife", "🦁"), ("elephant", "🐘"), ("lemur", "🐒"), ("fish", "🐟"), ("farm", "🌾"), ("money", "💰"), ("rich", "💰"),
        ("wealth", "💰"), ("bank", "🏦"), ("oil", "🛢️"), ("chocolate", "🍫"), ("watch", "⌚"), ("pharma", "💊"), ("cheese", "🧀"), ("people", "👥"), ("populat", "👥"),
        ("million", "👥"), ("city", "🏙️"), ("cities", "🏙️"), ("capital", "🏛️"), ("train", "🚂"), ("railway", "🚂"), ("plane", "✈️"), ("flight", "✈️"), ("ship", "🚢"),
        ("boat", "⛵"), ("border", "🚧"), ("king", "👑"), ("empire", "👑"), ("treaty", "📜"), ("law", "⚖️"), ("legal", "⚖️"), ("time", "⏰"), ("clock", "⏰"), ("year", "⏳"),
        ("ago", "⏳"), ("old", "⏳"), ("map", "🗺️"), ("planet", "🌍"), ("earth", "🌍"), ("world", "🌍"), ("satellite", "🛰️"), ("tall", "📏"), ("height", "📏"), ("kilomet", "📏"),
        ("deep", "⬇️"), ("huge", "🤯"), ("giant", "🤯"), ("largest", "🤯"), ("biggest", "🤯"), ("percent", "📊"), ("salt", "🧂"), ("neutral", "🕊️"), ("peace", "🕊️"),
        ("trade", "📦"), ("flood", "🌊"), ("tropic", "🌴"), ("equator", "🌍"), ("oxygen", "🫁"), ("plate", "🌐"), ("carved", "⛏️"), ("evaporat", "☀️"), ("language", "🗣️")]
AUTO_OFF = [(-260, 190), (260, 150), (-250, -40), (265, -30), (0, 300), (-120, 380), (140, 400)]
def auto_icons(scene, elems, have):
    if not elems or scene.get("auto_icons") is False: return []
    used = {ic["emoji"] for ic in scene.get("icons", [])}; out = []; anchor = elems[0]; n = 0
    for tok in scene["say"].split():
        w = re.sub(r"[^a-z]", "", tok.lower())
        if len(w) < 3 or any(norm(w).startswith(norm(h)) or norm(h).startswith(w) for h in have): continue
        for key, em in AUTO:
            if w.startswith(key) and em not in used:
                img = emoji_img(em)
                if img is None: break
                dx, dy = AUTO_OFF[n % len(AUTO_OFF)]; n += 1; used.add(em)
                out.append({"img": img, "xy": anchor["xy"], "dx": dx, "dy": dy, "word": w, "t": .8 + .5 * n}); break
        if n >= 4: break
    return out

def draw_icon(frame, ic, cam, t, alpha, avoid=None):
    x = t - ic["t_abs"]
    if x < 0 or alpha < .02: return
    cx, cy, span = cam; k = FW / span
    sx, sy = project(TO_SCREEN, (ic["xy"][0] - cx) * k + FW / 2, (ic["xy"][1] - cy) * k + FH / 2)
    sx, sy = min(W - 120, max(120, sx + ic["dx"])), min(LY["icon_hi"], max(LY["icon_lo"], sy + ic["dy"]))
    if avoid is not None: sy = _place(sx, sy, 80, 80, avoid, step=90, hi=LY["icon_hi"], lo=LY["icon_lo"])
    sy -= 5 * math.sin(t * 3)
    paste_rgba(frame, ic["img"], (sx, sy), alpha, max(.01, out_back(x / .45)) * (1 + .04 * math.sin(t * 5)))

FXCOL = {"gold": (255, 205, 60), "cyan": (120, 225, 255), "red": (255, 90, 90), "white": (255, 255, 255), "orange": (255, 150, 50)}

def build_fx(scene):
    out = []
    for f in scene.get("fx", []):
        pts = np.array([merc(p[1], p[0]) for p in f["points"]]) if "points" in f else np.array([merc(f["from"][1], f["from"][0]), merc(f["to"][1], f["to"][0])])
        L = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(pts, axis=0).T))])
        e = {"type": f.get("type", "line"), "pts": pts, "L": L, "col": FXCOL.get(f.get("color", "gold"), FXCOL["gold"]),
             "dur": f.get("draw", 1.4), "delay": f.get("delay", .5), "label": f.get("label"), "mover": f.get("mover")}
        if e["label"]: e["pill"] = info_tag(e["label"].upper(), size=40)
        out.append(e)
    return out

def _dashed(d, path, fill, width, dash=34, gap=22, phase=0.0):
    period = dash + gap; s = (-phase) % period
    for (x0, y0), (x1, y1) in zip(path[:-1], path[1:]):
        seg = math.hypot(x1 - x0, y1 - y0)
        if seg < 1e-6: continue
        ux, uy = (x1 - x0) / seg, (y1 - y0) / seg; pos = 0.0
        while pos < seg:
            ph = (s + pos) % period
            if ph < dash:
                ln = min(dash - ph, seg - pos); d.line([(x0 + ux*pos, y0 + uy*pos), (x0 + ux*(pos+ln), y0 + uy*(pos+ln))], fill=fill, width=width); pos += ln
            else: pos += period - ph
        s = (s + seg) % period

def _fx_path(f, cam, x):
    p = ease((x - f["delay"]) / f["dur"])
    if p <= 0: return None, 0
    cx, cy, span = cam; k = FW / span
    pts = (f["pts"] - (cx, cy)) * k + (FW / 2, FH / 2); L = f["L"]; target = p * L[-1]; path = [tuple(pts[0])]
    for i in range(1, len(pts)):
        if L[i] <= target: path.append(tuple(pts[i]))
        else:
            r = (target - L[i-1]) / max(1e-12, L[i] - L[i-1]); path.append(tuple(pts[i-1] + (pts[i] - pts[i-1]) * r)); break
    return path, p

def draw_water(flat, e, cam, pop):
    """a highlighted sea / ocean / lake (glowing cyan fill + white coast line) or river (glowing line), like on a projection board"""
    cx, cy, span = cam; k = FW / span; d = ImageDraw.Draw(flat, "RGBA"); al = min(1, pop * 1.5); pulse = .5 + .5 * math.sin(time_now * 2.4)
    col = (70, 200, 255)
    for r in e.get("rings", []):
        p = (r - (cx, cy)) * k + (FW / 2, FH / 2)
        if p[:, 0].max() < -50 or p[:, 0].min() > FW + 50 or p[:, 1].max() < -50 or p[:, 1].min() > FH + 50: continue
        pl = [tuple(q) for q in p.tolist()]
        d.polygon(pl, fill=col + (int((70 + 35 * pulse) * al),))
        d.line(pl + [pl[0]], fill=(255, 255, 255, int(60 * al)), width=10, joint="curve")
        d.line(pl + [pl[0]], fill=(200, 240, 255, int(230 * al)), width=3, joint="curve")
    for r in e.get("lines", []):
        p = (r - (cx, cy)) * k + (FW / 2, FH / 2)
        if p[:, 0].max() < -50 or p[:, 0].min() > FW + 50 or p[:, 1].max() < -50 or p[:, 1].min() > FH + 50: continue
        n = max(2, int(len(p) * min(1, pop * 1.2)))        # the river draws itself from its source
        pl = [tuple(q) for q in p[:n].tolist()]
        d.line(pl, fill=col + (int(110 * al),), width=16, joint="curve")
        d.line(pl, fill=(210, 245, 255, int(255 * al)), width=6, joint="curve")

def draw_zone(flat, e, cam, pop):
    cx, cy, span = cam; k = FW / span
    x, y = (e["xy"][0] - cx) * k + FW / 2, (e["xy"][1] - cy) * k + FH / 2; r = e["r"] * k * ease(pop / .8)
    if r < 2: return
    d = ImageDraw.Draw(flat, "RGBA"); col = e["col"]; pulse = .5 + .5 * math.sin(time_now * 3)
    big = max(0.0, min(1.0, (r - FW * .45) / (FW * .5)))    # 2026-12-22: zoomed in, the zone covered the whole picture in yellow
    d.ellipse([x - r, y - r, x + r, y + r], fill=col + (int((55 + 35 * pulse) * min(1, pop) * (1 - big)),), outline=col + (int(230 * min(1, pop)),), width=6)
    u = (time_now * .6) % 1; rr = r * (1 + .35 * u)
    d.ellipse([x - rr, y - rr, x + rr, y + rr], outline=col + (int(160 * (1 - u) * min(1, pop)),), width=4)

def draw_compare(flat, e, cam, pop):
    if "_t0" not in e or time_now < e["_t0"]: e["_t0"] = time_now
    u = ease((time_now - e["_t0"] - .3) / 1.8); st = e["steps"][int(round(u * (len(e["steps"]) - 1)))]
    cx, cy, span = cam; k = FW / span; d = ImageDraw.Draw(flat, "RGBA"); a = min(1, pop * 1.4); col = e["col"]
    for r_ in st:
        pts = [((x - cx) * k + FW / 2, (y - cy) * k + FH / 2) for x, y in r_]
        if len(pts) < 3: continue
        d.polygon([(x + 10, y + 14) for x, y in pts], fill=(0, 0, 0, int(90 * a)))
        d.polygon(pts, fill=col + (int(190 * a),))
        d.line(pts + [pts[0]], fill=(255, 255, 255, int(255 * a)), width=5, joint="curve")

def draw_mover(d, path, kind, col, alpha):
    """a glowing traveller (dot, plane or ship) at the head of a growing line"""
    if len(path) < 2: return
    (x0, y0), (x1, y1) = path[-2], path[-1]; ang = math.atan2(y1 - y0, x1 - x0)
    for r, a in ((34, 50), (22, 90), (12, 255)):
        d.ellipse([x1 - r, y1 - r, x1 + r, y1 + r], fill=col + (int(a * alpha),))
    if kind in ("plane", "ship"):
        s_ = 30; c, sn = math.cos(ang), math.sin(ang)
        if kind == "plane":
            shape = [(26, 0), (-18, -6), (-6, -26), (-12, -26), (-24, -6), (-30, -6), (-34, -16), (-38, -16), (-34, 0)]
            shape = shape + [(x, -y) for x, y in reversed(shape[1:-1])]
        else:
            shape = [(28, 0), (14, -12), (-26, -12), (-26, 12), (14, 12)]
        pts = [(x1 + (px * c - py * sn) * s_ / 26, y1 + (px * sn + py * c) * s_ / 26) for px, py in shape]
        d.polygon(pts, fill=(255, 255, 255, int(255 * alpha)), outline=(20, 20, 30, int(255 * alpha)))

def draw_fx(flat, f, cam, x, alpha):
    path, p = _fx_path(f, cam, x)
    if path is None or alpha < .02 or len(path) < 2: return
    d = ImageDraw.Draw(flat, "RGBA"); col = f["col"]
    d.line(path, fill=col + (int(70 * alpha),), width=18, joint="curve")
    _dashed(d, path, col + (int(255 * alpha),), 7, phase=x * 70)
    if p < 1 or f.get("mover"):
        mp = path
        if p >= 1:   # finished line: the traveller keeps looping along it
            u = (x * .35) % 1; cx_, cy_, span_ = cam; k_ = FW / span_
            pts_ = (f["pts"] - (cx_, cy_)) * k_ + (FW / 2, FH / 2); L_ = f["L"]; tg = u * L_[-1]; mp = [tuple(pts_[0])]
            for i_ in range(1, len(pts_)):
                if L_[i_] <= tg: mp.append(tuple(pts_[i_]))
                else:
                    r_ = (tg - L_[i_-1]) / max(1e-12, L_[i_] - L_[i_-1]); mp.append(tuple(pts_[i_-1] + (pts_[i_] - pts_[i_-1]) * r_)); break
        draw_mover(d, mp, f.get("mover", "dot"), col, alpha)
    if f["type"] == "arrow":
        (x0, y0), (x1, y1) = path[-2], path[-1]; ang = math.atan2(y1 - y0, x1 - x0); s_ = 42
        d.polygon([(x1 + math.cos(ang) * s_, y1 + math.sin(ang) * s_), (x1 + math.cos(ang + 2.5) * s_, y1 + math.sin(ang + 2.5) * s_),
                   (x1 + math.cos(ang - 2.5) * s_, y1 + math.sin(ang - 2.5) * s_)], fill=col + (int(255 * alpha),))

def fx_label(frame, f, cam, x, alpha, avoid=None):
    path, p = _fx_path(f, cam, x)
    if path is None or "pill" not in f or p < .55 or alpha < .02: return
    cx, cy, span = cam; k = FW / span; mid = f["pts"][len(f["pts"]) // 2] if len(f["pts"]) > 2 else (f["pts"][0] + f["pts"][-1]) / 2
    sx, sy = project(TO_SCREEN, (mid[0] - cx) * k + FW / 2, (mid[1] - cy) * k + FH / 2)
    if not (60 < sx < W - 60 and LY["vis_lo"] < sy < LY["vis_hi"]): return
    hw = f["pill"].width / 2 - 40
    px_, py_ = min(W - hw - 30, max(hw + 30, sx)), sy - 55
    if avoid is not None:
        py_ = _place(px_, py_, hw, f["pill"].height / 2 - 40, avoid, step=70 if LONG else -70)
        if py_ is None: return
    paste_rgba(frame, f["pill"], (px_, py_), alpha * ease((p - .55) / .3), .95)

@lru_cache(None)
def end_card(brand):
    PW, PH, M = 760, 250, 40
    lay = panel((PW + 2*M, PH + 2*M), (M, M, M + PW, M + PH), 60); d = ImageDraw.Draw(lay)
    d.rounded_rectangle([M + 150, M + 38, M + PW - 150, M + 130], 46, fill=GOLD + (255,))
    d.text((M + PW/2, M + 86), "+  FOLLOW", font=font(54), fill=(24, 20, 10), anchor="mm")
    d.text((M + PW/2, M + 178), "A NEW GEOGRAPHY MYSTERY EVERY DAY", font=fit_font("A NEW GEOGRAPHY MYSTERY EVERY DAY", 30, PW - 80), fill=WHITE, anchor="mm")
    if brand: d.text((M + PW/2, M + 218), " ".join(brand), font=font(26), fill=(255, 205, 60), anchor="mm")
    return lay

@lru_cache(None)
def ask_card(text): return label_pill(text.upper(), dot=True, size=54)

@lru_cache(None)
def teaser_pill(text): return label_pill(text.upper(), size=40)

def build_elements(scene, world):
    out = []
    for sh in scene["show"]:
        k = sh["type"]
        if k == "country":
            rings = country_rings(world, sh, sh.get("parts", "main")); img = get_flag(sh)
            # look v2 (owner 2026-12-17, approved samples): the piece wears its flag (Der Erklarer); "color" still forces one colour
            if sh.get("color") or img is None:
                acc = FXCOL.get(sh.get("color", "gold"), GOLD); fill = Image.new("RGB", (64, 40), acc); side = tuple(int(v * .55) for v in acc)
            else:
                fill = img.convert("RGB"); avg = np.asarray(fill.resize((8, 8)), dtype=np.float32).reshape(-1, 3).mean(0)
                side = tuple(int(v * .5) for v in avg)
            e = {"kind": "country", "rings": [r.tolist() for r in rings], "img": fill, "side": side, "_pts": np.concatenate(rings)}
            e["pill"] = place_tag((sh.get("label") or sh.get("name") or sh["admin"]).upper(), flag=img)
            e["names"] = {str(x).lower() for x in (sh.get("label"), sh.get("name"), sh["admin"]) if x}
        elif k == "group":
            polys = []
            for name in sh["countries"]:
                try: polys.append(country_rings(world, {"admin": name}, "main"))
                except SystemExit: print("group: skipped", name)
            if not polys: continue
            e = {"kind": "group", "polys": polys, "cols": [FXCOL.get(sh.get("color") or ("orange" if sh.get("style") == "heat" else "gold"), GOLD)] * len(polys),
                 "_pts": np.concatenate([r for p in polys for r in p])}
            if sh.get("label"): e["pill"] = info_tag(sh["label"].upper())
            if len(sh["countries"]) <= 8 and sh.get("labels", True) and sh.get("style") != "heat":
                e["tags"] = []
                for nm, pg in zip(sh["countries"], polys):
                    big = max(pg, key=lambda r: np.ptp(r[:, 0]) * np.ptp(r[:, 1])); e["tags"].append((nm.upper(), big.mean(0)))
            e["names"] = {sh["label"].lower()} if sh.get("label") else set()
            if sh.get("style") == "heat":
                e["cols"] = []
                for p_ in polys:
                    yy = np.concatenate(p_)[:, 1].mean(); lat = math.degrees(math.atan(math.sinh((0.5 - yy) * 2 * math.pi)))
                    h = min(1, max(0, 1 - abs(lat - 18) / 42)); e["cols"].append(tuple(int(a_ + (b_ - a_) * h) for a_, b_ in zip((255, 214, 80), (255, 70, 40))))
                e["heat"] = True
        elif k == "zone":
            cx_, cy_ = merc(sh["lon"], sh["lat"]); r = float(sh.get("radius_km", 300)) / (40075 * max(.2, math.cos(math.radians(sh["lat"]))))
            e = {"kind": "zone", "xy": (cx_, cy_), "r": r, "col": FXCOL.get(sh.get("color", "red"), FXCOL["red"]), "names": set()}
            if sh.get("label"): e["pill"] = info_tag(sh["label"].upper()); e["names"] = {sh["label"].lower()}
            e["_pts"] = np.array([(cx_ - r, cy_ - r), (cx_ + r, cy_ + r)])
        elif k == "compare":
            rings = country_rings(world, sh, "main")
            allp = np.concatenate(rings); lo_, hi_ = allp.min(0), allp.max(0); cxm, cym = (lo_ + hi_) / 2
            lon_c = cxm * 360 - 180; lat_c = math.degrees(math.atan(math.sinh((0.5 - cym) * 2 * math.pi)))
            geo = []
            for r_ in rings:
                lon = r_[:, 0] * 360 - 180; lat = np.degrees(np.arctan(np.sinh((0.5 - r_[:, 1]) * 2 * np.pi)))
                geo.append(((lat - lat_c) * 111.2, (lon - lon_c) * 111.2 * np.cos(np.radians(lat))))
            steps = []
            for u in np.linspace(0, 1, 16):   # the true-size outline slides from home to the target, shrinking/growing on the way
                tl = lat_c + (sh["to_lat"] - lat_c) * u; tn = lon_c + (sh["to_lon"] - lon_c) * u; st = []
                for dy, dx in geo:
                    nlat = np.clip(tl + dy / 111.2, -84, 84); nlon = tn + dx / (111.2 * np.maximum(.05, np.cos(np.radians(nlat))))
                    st.append(np.stack([(nlon + 180) / 360, 0.5 - np.log(np.tan(np.pi / 4 + np.radians(nlat) / 2)) / (2 * np.pi)], 1))
                steps.append(st)
            e = {"kind": "compare", "steps": steps, "names": {str(sh["admin"]).lower()}, "_pts": np.concatenate(steps[-1]),
                 "col": FXCOL.get(sh.get("color") or ["red", "cyan", "gold", "orange"][sum(map(ord, sh["admin"])) % 4])}
            e["pill"] = place_tag((sh.get("label") or sh["admin"]).upper())
        elif k == "water":
            hit = [w for w in load_water() if w[1] and w[1].lower() == str(sh["name"]).lower()] or \
                  [w for w in load_water() if w[1] and str(sh["name"]).lower() in water_keys(w[0], w[1])]
            e = water_element(*hit[0]) if hit else None
            if e is None: print("water not found:", sh.get("name")); continue
        else:
            e = {"kind": "point", "xy": merc(sh["lon"], sh["lat"]), "pill": place_tag(sh["name"].upper(), flag=point_flag(world, sh)), "names": {sh["name"].lower()}}
            e["_pts"] = np.array([e["xy"]])
        lo, hi = np.asarray(e["_pts"]).min(0), np.asarray(e["_pts"]).max(0); e["center"] = (lo + hi) / 2; e["size"] = hi - lo
        if k not in ("point", "zone"): e["xy"] = e.get("_label_xy", e["center"])
        out.append(e)
    for e in auto_water(scene, out):
        lo, hi = e["_pts"].min(0), e["_pts"].max(0); e["center"] = (lo + hi) / 2; e["size"] = hi - lo; e["xy"] = e["_label_xy"]; out.append(e)
    return out

def scene_view(scene, elems, prev):
    v = scene.get("view")
    if v: return (*merc(v["lon"], v["lat"]), max(v["span_deg"] / 360, .02))
    if not elems: return prev
    own = [e for e in elems if not e.get("auto")] or elems     # auto-lit water never moves the writer's camera
    pts = np.concatenate([e["_pts"] for e in own]); lo, hi = pts.min(0), pts.max(0); c = (lo + hi) / 2; w, h = hi - lo
    return (c[0], c[1], max(w * 1.8, h * 1.45 * 1.28 * FW / FH if LONG else h * 1.45, .02))

def draw_group(canvas, e, cam, pop):
    cx, cy, span = cam; k = FW / span; d = ImageDraw.Draw(canvas, "RGBA"); al = min(1, pop * 1.5)
    for rings, col in zip(e["polys"], e["cols"]):
        for r in rings:
            p = (r - (cx, cy)) * k + (FW / 2, FH / 2)
            if p[:, 0].max() < -50 or p[:, 0].min() > FW + 50 or p[:, 1].max() < -50 or p[:, 1].min() > FH + 50: continue
            pl = [tuple(q) for q in p.tolist()]
            d.polygon(pl, fill=col + (int((142 + (30 * math.sin(time_now * 3) if e.get('heat') else 0) + (40 if e.get('heat') else 0)) * al),))
            d.line(pl + [pl[0]], fill=(255, 255, 255, int(70 * al)), width=9, joint="curve")
            d.line(pl + [pl[0]], fill=(255, 255, 255, int(240 * al)), width=3, joint="curve")

def group_tags(frame, d, e, cam, pop, alpha):
    if "tags" not in e or alpha < .02: return
    cx, cy, span = cam; k = FW / span; f = font(40)
    for nm, c in e["tags"]:
        x, y = project(TO_SCREEN, (c[0] - cx) * k + FW / 2, (c[1] - cy) * k + FH / 2)
        if not (60 < x < W - 60 and LY["tag_lo"] < y < LY["tag_hi"]): continue
        d.text((x, y), nm, font=fit_font(nm, 40, 300), fill=(255, 255, 255, int(255 * min(1, pop * 1.6))), anchor="mm", stroke_width=6, stroke_fill=(8, 12, 20, int(230 * min(1, pop * 1.6))))

def _hit(r, avoid):
    return any(r[0] < b[2] and r[2] > b[0] and r[1] < b[3] and r[3] > b[1] for b in avoid)

def _place(cx, cy, hw, hh, avoid, step=70, tries=8, lo=None, hi=None):
    """Move a box down until it clears everything already drawn; returns the final centre."""
    lo = LY["lab_lo"] if lo is None else lo; hi = LY["lab_hi"] if hi is None else hi
    for _ in range(tries):
        r = (cx - hw, cy - hh, cx + hw, cy + hh)
        if not _hit(r, avoid): break
        cy += step
    cy = min(hi, max(lo, cy)); r = (cx - hw - 12, cy - hh - 12, cx + hw + 12, cy + hh + 12)
    if _hit(r, avoid): return None
    avoid.append(r + ('lab',)); return cy

def callout_el(frame, d, e, cam, pop, alpha, avoid=None):
    if "pill" not in e or alpha < .02: return
    cx, cy, span = cam; k = FW / span
    x, y = project(TO_SCREEN, (e["xy"][0] - cx) * k + FW / 2, (e["xy"][1] - cy) * k + FH / 2)
    if e["kind"] == "country": y -= 24 * pop
    if not (40 < x < W - 40 and LY["vis_lo"] < y < LY["vis_hi"]): return
    hw = e["pill"].width / 2 - 40
    px = min(W - hw - 30, max(hw + 30, x)); py = y - ((80 if e["kind"] == "point" else 105) if LONG else (95 if e["kind"] == "point" else 130))
    if avoid is not None:
        if sum(1 for b in avoid if len(b) == 5) >= 2: return   # max 2 labels on screen
        py = _place(px, py, hw, e["pill"].height / 2 - 40, avoid)
        if py is None: return
    d.line([(x, y), (px, py + 40)], fill=(255, 255, 255, int(190 * alpha)), width=3)
    for ph in (0.0, .5):
        u = (time_now * .9 + ph) % 1; r = 12 + 62 * u
        d.ellipse([x - r, y - r, x + r, y + r], outline=GOLD + (int(200 * (1 - u) * alpha),), width=4)
    d.ellipse([x - 8, y - 8, x + 8, y + 8], fill=(255, 255, 255, int(255 * alpha)), outline=GOLD + (int(255 * alpha),), width=3)
    paste_rgba(frame, e["pill"], (px, py), alpha, 0.9 + 0.1 * alpha)

def draw_progress(d, frac):
    d.rounded_rectangle([80, 62, W - 80, 70], 4, fill=(255, 255, 255, 60))
    if frac > 0: d.rounded_rectangle([80, 62, 80 + (W - 160) * min(1, frac), 70], 4, fill=GOLD + (255,))

def timeline(pcms):
    """Every scene = short silence, voice, then a hold so the viewer can take it in."""
    starts, ends, vst, durs, t = [], [], [], [], 0.0; last = len(pcms) - 1
    for i, a in enumerate(pcms):
        d = len(a) / 24000
        lead = .15 if i == 0 else (.45 if i == last else .4)
        mn = 3.0 if i == 0 else (3.3 if i == last else 3.8)
        seg = max(lead + d + .35, mn)
        starts.append(t); vst.append(t + lead); durs.append(d); t += seg; ends.append(t)
    return starts, ends, vst, durs

# ---------- automatic topic ----------
FIRST_FIVE = ["Why Is Switzerland So Small but So Important?", "Why Is Russia So Huge?", "Why Does Chile Have Such a Strange Shape?",
              "Why Is Africa So Hot?", "Why Are There So Many Countries in Europe?"]
POOL = ["Why Is Switzerland So Rich?", "Why Is Norway So Long?", "Why Is Japan Made of So Many Islands?", "Why Is Iceland So Volcanic?",
        "Why Is Egypt Mostly Desert?", "Why Is Nepal So Mountainous?", "The World's Strangest Border", "A Country Inside Another Country",
        "Why Does Alaska Belong to the USA?", "The Most Complicated Border in the World", "Countries That Are Completely Surrounded by Another Country",
        "Why Is Africa Divided Like This?", "The World's Largest Desert", "The Deepest Place on Earth", "The World's Highest Mountains",
        "The Amazon Rainforest From Above", "The Most Isolated Places on Earth", "The World's Biggest Islands",
        "The Place Where Four Countries Almost Meet", "The Island That Looks Like Another Planet", "The Hottest Place on Earth",
        "The Lowest Point on Land", "Places Where Almost Nobody Lives", "The Most Remote Island in the World", "Why Is Switzerland So Mountainous?",
        "Why Does Switzerland Have So Many Lakes?", "Why Is Switzerland Surrounded by Mountains?", "How Did Switzerland Become a Country?",
        "Why Is Samnaun Still Duty-Free?"]

RESEARCH = """Today is {date}. You research facts for a viral 30-40 second geography explainer video (TikTok / Reels / Shorts) that is shown on an animated satellite map.
{topic_line}
Use Google Search to collect accurate facts from reliable sources (geology and geography references, UN, World Bank, CIA World Factbook, encyclopedias).
Give me, in plain text:
1. The single most surprising, hook-worthy fact or paradox about the topic.
2. The story in logical order as 6-8 short key points. Every point needs a concrete, TRUE fact, with exact numbers, units and the year where relevant.
3. For every point the places it happens on the map: country names in English, and for specific places (cities, mountains, borders, trenches, deserts, islands) their latitude and longitude in decimal degrees.
4. If the topic is about a whole region (a continent, Europe, Africa...), the list of countries involved.
Facts must be verifiable. If something is disputed or uncertain, say so."""

WRITE = """Using ONLY the research below, write the script for a viral 30-40 second vertical geography video in English. Return JSON only.
RESEARCH:
{research}

TOPIC: {topic}

JSON shape:
{"topic": "...", "title": "LINE ONE|LINE TWO", "caption": "...", "scenes": [
  {"say": "...",
   "show": [ {"type": "country", "admin": "Switzerland", "flag": "ch", "label": "optional text", "parts": "main"},
             {"type": "group", "label": "AFRICA", "countries": ["Egypt", "Libya"]},
             {"type": "point", "name": "Zurich", "lat": 47.37, "lon": 8.54} ],
   "stat": {"value": "$93,000", "unit": "GDP per capita, 2023"},
   "view": {"lat": 46.8, "lon": 8.2, "span_deg": 12}}
]}

Rules:
- 7 to 9 scenes. Scene 1 is the hook, the last scene is the outro, the others each explain ONE clear idea in a logical order (cause and effect, a mini story).
- say: spoken narration. Scene 1 (hook): max 16 words, a paradox or curiosity gap that makes people stay (e.g. "Switzerland has no coast, no oil... so why is it one of the richest countries on Earth?"). No greeting, no "welcome". Middle scenes: max 18 words, simple and vivid, one fact each, numbers spoken as words ("square kilometers", never symbols). Last scene: max 16 words, ask a question that triggers comments and say to follow for tomorrow's geography mystery.
- show: what the map highlights while that sentence is spoken, it must illustrate the sentence. Every scene has at least one show item. Use "country" (flag-filled 3D country, add its ISO 3166-1 alpha-2 code in "flag"), "group" for a region or many countries (list English country names, max 60) and "point" for a specific place with real coordinates taken from the research. Use "parts": "all" ONLY when far-away parts of the country are the point (e.g. Alaska for the USA), otherwise omit it.
- MOTION ON THE MAP (most important): the viewer must SEE the sentence happen. Use in at least 5 of the scenes one of:
  "fx": [{"type": "arrow"|"line", "points": [[lat, lon], ...] or "from"/"to", "color": "gold|cyan|red|orange|white", "label": "...", "mover": "plane"|"ship"|"dot"}]
  for movement, routes, rivers, winds, currents, migrations, distances (the mover travels along the line);
  {"type": "zone", "lat": .., "lon": .., "radius_km": .., "color": "red|orange|cyan|gold", "label": "..."} for an area, a heat or cold zone, a crater, a city's size;
  {"type": "compare", "admin": "Greenland", "to_lat": 2, "to_lon": 20, "label": "GREENLAND"} to lay a country's TRUE size over another place (size comparisons);
  {"type": "group", ..., "style": "heat"} to colour hot/cold regions.
  Never leave the map with only a dot and a label.
- photo: optional REAL photo card, in 1 or 2 middle scenes where the sentence names a specific real place or landmark (a mountain, a city, a canal, a building): "photo": {"query": "English name of the place for a Wikimedia Commons search", "label": "SHORT LABEL max 22 chars", "lat": .., "lon": ..}. Never in scene 1, never in the same scene as a stat.
- stat: optional big-number card, at most 3 in the whole video, never in scene 1. value short ("93,000 km", "-418 m", "5,895 m"), unit max 30 characters.
- view: optional camera {lat, lon, span_deg}; span_deg = how many degrees of longitude are visible (e.g. 6 for a city area, 12 for a small country, 40 for a continent). Give it when the automatic fit to the show items would be wrong (points only, huge or long countries).
- title: 2 lines separated by "|", ALL CAPS, max 22 characters per line, a bold question or promise that matches the topic.
- caption: max 220 characters, engaging, then 5 relevant hashtags.
- Never invent facts or numbers, use the research."""

def check_scene(s, i, need_show=True):
    """checks and normalises one scene (shared by Shorts and long videos); returns 1 if it has a stat card"""
    assert str(s["say"]).strip(), "empty say"; assert len(s["say"].split()) <= 30, f"say too long (scene {i+1})"
    s.setdefault("show", [])
    if need_show: assert s["show"], f"scene {i+1} has nothing to show"
    for sh in s["show"]:
        assert sh["type"] in ("country", "group", "point", "zone", "compare", "water"), "show type"
        if sh["type"] == "water": assert sh.get("name"), "water name"
        if sh["type"] == "zone": sh["lat"], sh["lon"] = float(sh["lat"]), float(sh["lon"])
        if sh["type"] == "compare": assert sh.get("admin"), "compare admin"; sh["to_lat"], sh["to_lon"] = float(sh["to_lat"]), float(sh["to_lon"])
        if sh["type"] == "country": assert sh.get("admin"), "country admin"; sh["flag"] = str(sh.get("flag", "")).strip().lower()
        if sh["type"] == "group": assert len(sh["countries"]) >= 2, "group too small"; sh["countries"] = sh["countries"][:60]
        if sh["type"] == "point":
            sh["lat"], sh["lon"] = float(sh["lat"]), float(sh["lon"]); assert -80 < sh["lat"] < 80 and -180 <= sh["lon"] <= 180, "coords"; assert sh.get("name"), "point name"
    st = 0
    if s.get("stat"):
        assert i > 0 and s["stat"].get("value") and s["stat"].get("unit"), "stat"; st = 1
    else: s.pop("stat", None)
    for ic in s.get("icons", []): assert str(ic.get("emoji", "")).strip(), "icon emoji"
    for fx in s.get("fx", []): assert "points" in fx or ("from" in fx and "to" in fx), "fx points"
    if s.get("view"):
        v = s["view"]; v["lat"], v["lon"], v["span_deg"] = float(v["lat"]), float(v["lon"]), float(v["span_deg"]); assert 0.15 <= v["span_deg"] <= (345 if LONG else 140), "span"   # 2026-12-23: close views down to 0.15 deg are sharp now (Sentinel-2 z14)
    else: s.pop("view", None)
    return st

def validate_story(ep):
    sc = ep["scenes"]; assert 6 <= len(sc) <= 10, "scene count"
    stats = sum(check_scene(s, i) for i, s in enumerate(sc))
    assert stats <= 4, "too many stats"   # 2026-12-23: hypothetical episodes carry 4 sourced numbers
    for k in ("title", "caption"): assert str(ep[k]).strip(), f"empty {k}"
    if ep.get("ask"): ep["ask"] = str(ep["ask"]).strip()[:34]
    else: ep.pop("ask", None)
    if ep.get("center_lon") is not None: ep["center_lon"] = float(ep["center_lon"])
    assert len(ep["title"].split("|")) <= 2, "title lines"
    return ep

def pick_topic(hist, today):
    if os.environ.get("TOPIC"): return os.environ["TOPIC"].strip()
    done = {h.get("topic", "") for h in hist}
    for t in FIRST_FIVE:
        if t not in done: return t
    pool = [t for t in POOL if t not in done]
    return pool[today.toordinal() % len(pool)] if pool else None

def generate_episode():
    today = datetime.now(ZoneInfo("Europe/Zurich")).date()
    ed = Path("episodes"); ed.mkdir(exist_ok=True)
    hp = ed / "history.json"; hist = json.loads(hp.read_text(encoding="utf-8")) if hp.exists() else []
    if any(h.get("date") == str(today) for h in hist) and not os.environ.get("FORCE"):
        print("Today's episode already exists, nothing to do."); sys.exit(0)
    qp = ed / "queue.json"; queue = json.loads(qp.read_text(encoding="utf-8")) if qp.exists() else []
    done = {h.get("topic", "") for h in hist}; want = (os.environ.get("TOPIC") or "").strip().lower()
    lp = ed / "long" / "done.json"; sent_long = {d["file"] for d in json.loads(lp.read_text(encoding="utf-8"))[-3:]} if lp.exists() else set()
    ep = None
    for cand in queue:
        t = cand.get("topic", "")
        if want and want not in t.lower(): continue
        if not want and t in done: continue
        if not want and cand.get("pair") not in sent_long: continue      # owner 2026-12-24: a Short only after the long video it belongs to was sent
        try: ep = validate_story(cand); break
        except AssertionError as e:          # 2026-12-23: one bad queue item must not kill the day: skip it, tell the owner, take the next
            print(f"queue item skipped ({t}): {e}")
            if os.environ.get("TG_TOKEN") and os.environ.get("TG_CHAT"):
                try: urllib.request.urlopen(f"https://api.telegram.org/bot{os.environ['TG_TOKEN']}/sendMessage", urllib.parse.urlencode({"chat_id": os.environ["TG_CHAT"], "text": f"⚠️ Atlas: epizóda „{t}“ má chybu ({e}), dnes som ju preskočil a dal ďalšiu. Napíš Claudovi, nech ju opraví."}).encode(), timeout=30)
                except Exception: pass
    if ep is None and not want: print("No Short that belongs to a finished long video today."); sys.exit(0)
    if ep is None:
        if not os.environ.get("GEMINI_API_KEY"):
            raise SystemExit("The episode queue is empty. Add new episodes to episodes/queue.json.")
        ep = generate_with_gemini(hist, today)
    out = Path("output"); out.mkdir(exist_ok=True)
    (out / "episode.json").write_text(json.dumps(ep, ensure_ascii=False, indent=2), encoding="utf-8")
    hist.append({"date": str(today), "topic": ep["topic"], "title": ep["title"].replace("|", " ")})
    hp.write_text(json.dumps(hist, ensure_ascii=False, indent=1), encoding="utf-8")
    return str(out / "episode.json")

def generate_with_gemini(hist, today):
    topic = pick_topic(hist, today)
    topic_line = f'Topic: "{topic}"' if topic else ("Invent ONE new geography topic in the same style as: " + "; ".join(FIRST_FIVE) +
                 ". Different from: " + "; ".join(h.get("topic", "") for h in hist[-60:]))
    research = gen_text(RESEARCH.replace("{date}", str(today)).replace("{topic_line}", topic_line), search=True)
    ep, err = None, None
    for _ in range(3):
        raw = gen_text(WRITE.replace("{research}", research).replace("{topic}", topic or "(the topic you invented)"), json_mode=True)
        try:
            raw = raw[raw.index("{"): raw.rindex("}") + 1]; ep = validate_story(json.loads(raw)); break
        except Exception as e: err = e
    if ep is None: raise SystemExit(f"Could not generate a valid episode: {err}")
    ep["topic"] = topic or ep.get("topic", ""); return ep

# ---------- long video (16:9, weekly) ----------
LONG_DIR = Path("episodes/long")
BAD_TAGS = {"#fyp", "#foryou", "#foryoupage", "#viral", "#trending", "#explore", "#xyzbca", "#fy"}

def validate_long(ep):
    for k in ("topic", "title", "yt_title", "hook_line", "hook", "chapters", "subscribe", "question", "sources", "yt_hashtags", "social", "social_tags", "thumb"):
        assert ep.get(k), f"long episode: missing '{k}'"
    assert len(ep["yt_title"]) <= 100, "yt_title over 100 characters"
    assert 3 <= len(ep["yt_hashtags"]) <= 8, "YouTube: 3-8 hashtags"
    assert 1 <= len(ep["social_tags"]) <= 5, "Instagram/TikTok: max 5 hashtags"
    for t in ep["yt_hashtags"] + ep["social_tags"]: assert t.startswith("#") and t.lower() not in BAD_TAGS, f"bad hashtag {t}"
    assert len(ep["sources"]) >= 2, "at least 2 sources"
    assert len(ep["chapters"]) >= 3, "at least 3 chapters"
    assert ep["question"].get("card"), "question.card (short on-screen question)"
    n = 0
    for s in ep["hook"]: check_scene(s, n, need_show=not s.get("fx")); n += 1
    for ch in ep["chapters"]:
        assert ch.get("title") and ch.get("scenes"), "chapter needs title + scenes"
        for s in ch["scenes"]: check_scene(s, n, need_show=not s.get("fx")); n += 1
    check_scene(ep["question"], n, need_show=False)
    if ep.get("center_lon") is not None: ep["center_lon"] = float(ep["center_lon"])
    return ep

def flatten_long(ep):
    """hook scenes, then per chapter a title card + its scenes; the subscribe line goes before the chapter
    card nearest to the middle (by narration words); the comment question is the last scene"""
    words = lambda s: len(s["say"].split())
    total = sum(words(s) for s in ep["hook"]) + sum(words(s) for c in ep["chapters"] for s in c["scenes"]) + len(ep["subscribe"].split()) + words(ep["question"])
    acc = sum(words(s) for s in ep["hook"]); best, bd = 1, 9
    for k, ch in enumerate(ep["chapters"]):
        if k > 0 and abs(acc / total - .5) < bd: best, bd = k, abs(acc / total - .5)
        acc += sum(words(s) for s in ch["scenes"])
    scenes, chapters = [dict(s, _kind="content", _ch=0) for s in ep["hook"]], []
    for k, ch in enumerate(ep["chapters"]):
        if k == best:
            frac = sum(words(s) for s in scenes) / total
            print(f"subscribe line at {frac:.0%} of the narration")
            if not .38 <= frac <= .62: print("WARNING: subscribe line outside 40-60 %")
            scenes.append({"say": ep["subscribe"], "show": [], "_kind": "subscribe", "_ch": k})
        chapters.append((ch["title"], len(scenes)))
        scenes.append({"say": "", "show": [], "_kind": "card", "_ch": k + 1, "_title": ch["title"]})
        scenes += [dict(s, _kind="content", _ch=k + 1) for s in ch["scenes"]]
    scenes.append(dict(ep["question"], _kind="question", _ch=len(ep["chapters"])))
    print(f"long episode: {len(scenes)} scenes, {total} words, {len(chapters)} chapters")
    return scenes, chapters

def long_done():
    p = LONG_DIR / "done.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []

def pick_long():
    today = datetime.now(ZoneInfo("Europe/Bratislava")).date()
    done = {d["file"] for d in long_done()}; items = []
    for f in sorted(LONG_DIR.glob("*.json")):
        if f.name == "done.json": continue
        try: d = json.loads(f.read_text(encoding="utf-8")).get("date", "9999-12-31")
        except Exception as e: print("skipping broken file", f, e); continue
        if f.name not in done and d <= str(today): items.append((d, str(f)))
    if not items: return None
    items.sort(); print("long episode picked:", items[0][1]); return items[0][1]

def mark_long_done(path):
    d = long_done(); name = Path(path).name
    if name not in {x["file"] for x in d}:
        d.append({"file": name, "rendered": str(datetime.now(ZoneInfo("Europe/Bratislava")).date())})
        (LONG_DIR / "done.json").write_text(json.dumps(d, indent=1), encoding="utf-8")

def timeline_long(pcms, kinds):
    starts, ends, vst, durs, t = [], [], [], [], 0.0
    for i, (a, k) in enumerate(zip(pcms, kinds)):
        d = len(a) / 24000
        if k == "card": seg, lead = 2.6, 0.0
        else:
            lead = .15 if i == 0 else .35
            mn = {"question": 8.0, "subscribe": 5.0}.get(k, 3.4)
            seg = max(lead + d + (1.2 if k == "question" else .4), mn)
        starts.append(t); vst.append(t + lead); durs.append(d); t += seg; ends.append(t)
    return starts, ends, vst, durs

@lru_cache(None)
def chapter_card(n, title):
    title = title.upper(); f = fit_font(title, 96, 1500); PW = int(min(1640, max(860, f.getlength(title) + 200))); PH, M = 300, 40
    lay = panel((PW + 2*M, PH + 2*M), (M, M, M + PW, M + PH), 40); d = ImageDraw.Draw(lay)
    d.text((M + PW/2, M + 70), f"CHAPTER {n}", font=font(40), fill=GOLD, anchor="mm")
    d.rounded_rectangle([M + PW/2 - 70, M + 108, M + PW/2 + 70, M + 115], 4, fill=GOLD + (255,))
    d.text((M + PW/2, M + 196), title, font=f, fill=WHITE, anchor="mm")
    return lay

@lru_cache(None)
def chapter_pill(n, title): return label_pill(f"{n}  ·  {title.upper()}", size=28)

@lru_cache(None)
def subscribe_card(pressed):
    PW, PH, M = 900, 250, 40
    lay = panel((PW + 2*M, PH + 2*M), (M, M, M + PW, M + PH), 50); d = ImageDraw.Draw(lay)
    bx0, by0, bx1, by1 = M + 190, M + 34, M + PW - 190, M + 134
    d.rounded_rectangle([bx0, by0, bx1, by1], 50, fill=(120, 120, 128, 255) if pressed else (230, 33, 33, 255))
    txt = "SUBSCRIBED" if pressed else "SUBSCRIBE"; tx = (bx0 + bx1) / 2 + 22
    d.polygon([(bx0 + 52, by0 + 30), (bx0 + 52, by1 - 30), (bx0 + 88, (by0 + by1) / 2)], fill=WHITE)
    d.text((tx, (by0 + by1) / 2 + 2), txt, font=fit_font(txt, 52, bx1 - bx0 - 150), fill=WHITE, anchor="mm")
    s = "A NEW MAP STORY EVERY WEEK"
    d.text((M + PW/2, M + 196), s, font=fit_font(s, 40, PW - 80), fill=GOLD, anchor="mm")
    return lay

@lru_cache(None)
def question_card(text):
    text = text.upper(); PW, M = 1300, 40; f = font(66); words, lines, cur = text.split(), [], ""
    for w in words:
        if f.getlength((cur + " " + w).strip()) > PW - 120 and cur: lines.append(cur); cur = w
        else: cur = (cur + " " + w).strip()
    lines.append(cur); PH = 150 + 84 * len(lines) + 80
    lay = panel((PW + 2*M, PH + 2*M), (M, M, M + PW, M + PH), 44); d = ImageDraw.Draw(lay)
    d.text((M + PW/2, M + 62), "YOUR TURN", font=font(40), fill=GOLD, anchor="mm")
    for j, l in enumerate(lines): d.text((M + PW/2, M + 150 + 84 * j), l, font=fit_font(l, 66, PW - 100), fill=WHITE, anchor="mm")
    d.text((M + PW/2, M + PH - 52), "TELL ME IN THE COMMENTS", font=font(32), fill=(170, 215, 255), anchor="mm")
    return lay

def fmt_ts(t): t = int(t); return f"{t // 3600}:{t % 3600 // 60:02}:{t % 60:02}" if t >= 3600 else f"{t // 60}:{t % 60:02}"

def long_chapters(ep, chapters, starts, total):
    ch = [(0.0, ep.get("hook_chapter", "The big question"))] + [(starts[i], t) for t, i in chapters]
    out = []
    for k, (t, name) in enumerate(ch):
        nxt = ch[k + 1][0] if k + 1 < len(ch) else total
        if nxt - t < 10 and out: print("chapter shorter than 10 s merged:", name); continue
        out.append((t, name))
    assert len(out) >= 3 and out[0][0] == 0, "YouTube needs >= 3 chapters starting at 0:00"
    return out

def write_post_long(ep, chaps, credit):
    chap_txt = "\n".join(f"{fmt_ts(t)} {name}" for t, name in chaps)
    src = "\n".join(f"- {s['title']}: {s['url']}" for s in ep["sources"])
    desc = f"{ep['hook_line']}\n\n{ep.get('description', '')}".strip() + f"\n\nChapters\n{chap_txt}\n\nSources\n{src}"
    desc += f"\n\nMap data: Natural Earth (public domain). {credit}".rstrip() + "\n\n" + " ".join(ep["yt_hashtags"])
    if len(desc) > 3500:   # owner 2026-12-20: one copy box, never split
        keep = desc.rsplit("\n\n", 1); desc = keep[0][:3500 - len(keep[-1]) - 4].rsplit("\n", 1)[0] + "\n\n" + keep[-1]
    (OUT / "post_title.txt").write_text(ep["yt_title"].strip(), encoding="utf-8")
    (OUT / "post_desc.txt").write_text(desc, encoding="utf-8")
    th = ep.get("thumb") or {}   # owner 2026-12-24 ("how is this thumbnail related to the video?"): the episode's own words + picture win
    for k, fn in (("words", "thumb_words.txt"), ("ai_prompt", "thumb_prompt.txt")):
        if th.get(k): (OUT / fn).write_text(th[k].strip(), encoding="utf-8")
    (OUT / "post_social.txt").write_text(ep["social"].strip() + "\n\n" + " ".join(ep["social_tags"]), encoding="utf-8")
    (OUT / "caption.txt").write_text(ep["yt_title"] + "\n\n" + desc, encoding="utf-8")
    print("chapters:\n" + chap_txt)

def make_long_thumb(frame, focal, words, path):
    """1280x720 thumbnail: the map picture, a glow on the focal place, 2-4 huge words, a red arrow"""
    try:                                                   # owner 2026-12-24: ATLAS look v3 (tall words, yellow bar, red marker circle), see thumbpro.py
        sys.path.insert(0, str(Path(__file__).resolve().parent)); import thumbpro
        fx, fy = focal[0] / W, focal[1] / H
        if not (.05 < fx < .95 and .08 < fy < .92): fx, fy = .72, .45
        ls = [l.strip() for l in words.split("|") if l.strip()]
        if len(ls) == 1 and len(ls[0].split()) > 1: ls = ls[0].split()
        ls[-1] = " ".join("*" + w.strip("*") + "*" for w in ls[-1].split())
        thumbpro.compose(frame, "|".join(ls), "map", target=(fx, fy), left=fx > .5, r=.13).save(path, quality=93); return
    except Exception as e: print("thumbpro failed, old look:", e)
    TW, TH = 1280, 720; k = TW / W
    im = frame.resize((TW, TH), Image.LANCZOS)
    im = ImageEnhance.Contrast(ImageEnhance.Color(im).enhance(1.3)).enhance(1.12)
    fx, fy = focal[0] * k, focal[1] * k
    if not (60 < fx < TW - 60 and 60 < fy < TH - 60): fx, fy = TW * .72, TH * .5     # focal place off-screen: aim at the map centre-right
    fx, fy = min(TW - 110, max(110, fx)), min(TH - 110, max(110, fy))
    yy, xx = np.mgrid[0:TH, 0:TW].astype(np.float32)
    glow = np.exp(-((xx - fx) ** 2 + (yy - fy) ** 2) / (2 * 150 ** 2))[..., None] * np.array([255, 210, 90], np.float32) * .45
    left = fx > TW / 2                       # text goes on the side away from the focal place
    side = np.clip(((TW * .62 - xx) if left else (xx - TW * .38)) / (TW * .45), 0, 1)[..., None] * .62
    arr = np.asarray(im, np.float32); arr = np.clip(arr * (1 - side) + glow, 0, 255)
    im = Image.fromarray(arr.astype("uint8")).convert("RGBA"); d = ImageDraw.Draw(im)
    lines = words.upper().split("|"); x0 = 50 if left else TW - 50; anchor = "lm" if left else "rm"
    size = 170
    while size > 70 and max(font(size).getlength(l) for l in lines) > TW * .52: size -= 6
    gap = size * 1.02; y0 = TH / 2 - gap * (len(lines) - 1) / 2; boxes = []
    for j, l in enumerate(lines):
        y = y0 + j * gap
        d.text((x0 + 6, y + 8), l, font=font(size), fill=(0, 0, 0, 160), anchor=anchor, stroke_width=14, stroke_fill=(0, 0, 0, 160))
        d.text((x0, y), l, font=font(size), fill=GOLD if j % 2 else WHITE, anchor=anchor, stroke_width=12, stroke_fill=(8, 12, 20))
        boxes.append(d.textbbox((x0, y), l, font=font(size), anchor=anchor))
    tx = max(b[2] for b in boxes) + 30 if left else min(b[0] for b in boxes) - 30
    sx, sy = tx, TH / 2 + gap * .2
    ang = math.atan2(fy - sy, fx - sx); c_, s_ = math.cos(ang), math.sin(ang)
    dist = math.hypot(fx - sx, fy - sy); L = max(190, dist - 75)
    sx, sy = fx - 75 * c_ - L * c_, fy - 75 * s_ - L * s_          # arrow ends just outside the ring around the focal place
    if True:
        def P(u, v): return (sx + c_ * u - s_ * v, sy + s_ * u + c_ * v)
        shaft = [P(0, -20), P(L - 72, -20), P(L - 72, -50), P(L, 0), P(L - 72, 50), P(L - 72, 20), P(0, 20)]
        d.polygon(shaft, fill=(235, 30, 40, 255), outline=WHITE + (255,), width=5)
    d.ellipse([fx - 60, fy - 60, fx + 60, fy + 60], outline=GOLD + (255,), width=8)
    im.convert("RGB").save(path, quality=92)

BRAND = os.environ.get("BRAND", "")   # no channel name on screen (owner 2026-12-16): small logo instead

def fit_size(path, limit=44 * 1024 * 1024):
    """Telegram bots accept uploads up to 50 MB, so squeeze the video below that if it is bigger."""
    path = Path(path)
    if path.stat().st_size <= limit: return
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], capture_output=True, text=True).stdout)
    vb = max(300_000, int(limit * 8 / dur - 180_000)); tmp = path.with_name("video_small.mp4")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(path), "-c:v", "libx264", "-preset", "veryfast", "-b:v", str(vb), "-maxrate", str(int(vb * 1.25)),
                    "-bufsize", str(vb * 2), "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", str(tmp)], check=True)
    tmp.replace(path)

def emph_set(scene, elems):
    out = set()
    for e in elems:
        for nm in e.get("names", ()):
            out |= {w for w in re.findall(r"[a-z]+", nm) if len(w) >= 4 and w not in ("tropic", "north", "south")}
    return out | {norm(w) for w in scene.get("emph", [])}

CORE_TAGS = ["#geography", "#geographyfacts", "#maps", "#didyouknow", "#funfacts", "#learnontiktok", "#shorts"]
GENERIC = {"geography", "maps", "didyouknow", "facts", "funfacts", "shorts", "learnontiktok", "geographyfacts"}
def write_post(ep, credit=""):
    cap = str(ep.get("caption", "")); desc = re.sub(r"\s*#\w+", "", cap).strip()
    topic = [t for t in re.findall(r"#(\w+)", cap) if t.lower() not in GENERIC]
    topic += [t.strip("# ").replace(" ", "") for t in ep.get("tags", [])]
    topic = list(dict.fromkeys("#" + t.lower() for t in topic))[:3]
    tags = " ".join(topic + CORE_TAGS)
    title = str(ep.get("topic") or ep["title"].replace("|", " ")).strip()
    body = desc + (f"\n\n{credit}" if credit else "") + f"\n\n{tags}"
    (OUT / "post_title.txt").write_text(title, encoding="utf-8"); (OUT / "post_desc.txt").write_text(body, encoding="utf-8")
    (OUT / "caption.txt").write_text(title + "\n\n" + body, encoding="utf-8")

def main():
    global time_now
    time_now = 0.0
    arg = sys.argv[1]
    if arg == "auto": arg = generate_episode()
    if arg == "long-done": mark_long_done(sys.argv[2]); return
    if arg == "long-auto":
        arg = pick_long()
        if arg is None: print("No long episode is due (all done or dated in the future)."); return
    elif arg == "long": arg = sys.argv[2]
    ep = json.loads(Path(arg).read_text(encoding="utf-8"))
    if LONG:
        ep = validate_long(ep); scenes, chapters = flatten_long(ep); (OUT / "long_file.txt").write_text(arg)
    else: scenes = ep["scenes"]
    ns = len(scenes); kinds = [s.get("_kind", "content") for s in scenes]
    globals()["CENTER_LON"] = float(ep.get("center_lon") or 0)
    world, borders = load_world()
    elems = [build_elements(s, world) for s in scenes]
    # emoji icons looked cheap (owner 2026-12-16): off unless ICONS=1
    icons = [build_icons(s, e) for s, e in zip(scenes, elems)] if os.environ.get("ICONS") == "1" else [[] for _ in scenes]
    fxs = [build_fx(s) for s in scenes]
    # automatic motion (owner 2026-12-16: "nothing really happens on the map"): when a scene jumps to a new place,
    # a glowing traveller flies there from the previous place
    for i in range(1, len(scenes)):
        if fxs[i] or not elems[i] or not elems[i - 1]: continue
        a_, b_ = np.asarray(elems[i - 1][0]["xy"], float), np.asarray(elems[i][0]["xy"], float)
        dist = float(np.hypot(*(b_ - a_)))
        if dist < .004: continue
        mid = (a_ + b_) / 2 + np.array([0, -dist * .25]); pts = np.array([a_ + (mid - a_) * u * 2 if u <= .5 else mid + (b_ - mid) * (u - .5) * 2 for u in np.linspace(0, 1, 2)])
        pts = np.array([(1 - u) ** 2 * a_ + 2 * (1 - u) * u * mid + u ** 2 * b_ for u in np.linspace(0, 1, 24)])
        L = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(pts, axis=0).T))])
        fxs[i].append({"type": "arrow", "pts": pts, "L": L, "col": FXCOL["gold"], "dur": 1.1, "delay": .15, "label": None, "mover": None})
    print("icons per scene:", [len(i) for i in icons])
    for s in scenes:
        if s.get("stat"): s["_statdef"] = (s["stat"]["value"], s["stat"]["unit"], stat_pic(s["stat"]["value"], s["stat"]["unit"], s["stat"].get("pic")))
    views, v = [], (*merc(10, 30), .3)
    for s, e in zip(scenes, elems): v = scene_view(s, e, v); views.append(v)
    # auto camera (owner 2026-12-22: "the picture is completely static"): when a scene keeps the same view as the one
    # before and shows a point, the camera dives in on that point (close satellite view), then the next repeat pulls out a bit
    dive = 0
    for i in range(1, ns):
        same = abs(views[i][2] - views[i - 1][2]) < 1e-6 and abs(views[i][0] - views[i - 1][0]) < 1e-6
        pts_ = [sh for sh in scenes[i].get("show", []) if sh.get("type") == "point" and "lat" in sh]
        if not same or not pts_ or kinds[i] != "content": continue
        p0 = pts_[0]; zr = next((sh.get("radius_km", 5) for sh in scenes[i].get("show", []) if sh.get("type") == "zone"), 5)
        sd = max(0.15, min(1.2, zr * 0.6 / 111)) * (1 if dive % 2 == 0 else 3)   # 2026-12-22: 0.08 deg was below what 10 m imagery shows sharply
        views[i] = (*merc(p0["lon"], p0["lat"]), max(sd / 360, .0001)); dive += 1
        print("auto zoom scene", i, p0.get("name"), round(sd, 3), "deg")
    # owner 2026-12-23 ("Prečo sa to začína takto?"): a camera wider than the world (e.g. "country Antarctica" with no view)
    # showed a small map card floating on the dark background. The map must always fill the whole frame: cap the span and keep
    # the camera inside the map's edges.
    def fill_view(v):
        cx, cy, sp = v; sp = min(sp, .98, FW / FH * .98); hh = sp * FH / FW / 2 * 1.02; hw = sp / 2 * 1.02
        cy = min(max(cy, hh), 1 - hh)
        if not CENTER_LON: cx = min(max(cx, hw), 1 - hw)
        return (cx, cy, sp)
    for i, v in enumerate(views):
        if fill_view(v) != v: print("camera kept inside the map, scene", i, [round(x, 3) for x in v], "->", [round(x, 3) for x in fill_view(v)])
    views = [fill_view(v) for v in views]
    # auto photo (owner 2026-12-22: "show a photo of the island"): if the writer added none, the main named place gets one
    if not any(sc_.get("photo") for sc_ in scenes):
        cand = [i for i in range(1, ns) if kinds[i] == "content" and not scenes[i].get("stat")
                and any(sh.get("type") == "point" and sh.get("name") for sh in scenes[i].get("show", []))]
        for i in cand[:1]:
            nm = next(sh["name"] for sh in scenes[i]["show"] if sh.get("type") == "point" and sh.get("name"))
            scenes[i]["photo"] = {"query": nm, "query_2": nm + " aerial", "label": nm.upper()[:22]}
            print("auto photo scene", i, nm)
    if LONG:
        for i in range(ns):
            if kinds[i] == "subscribe" and not scenes[i].get("view"): views[i] = (views[i][0], views[i][1], min(1.0, views[i][2] * 1.3))
        for i in range(ns - 2, -1, -1):
            if kinds[i] == "card": views[i] = views[i + 1]     # the camera flies to the next chapter behind the card
    lines = [s["say"] for s in scenes]
    def voice(l):
        if not l.strip(): return np.zeros(0, np.float32), []
        return (np.zeros(int(len(l.split()) / 2.6 * 24000), np.float32), []) if DEMO else tts_pcm(l)
    if LONG:
        with cf.ThreadPoolExecutor(4) as ex: res = list(ex.map(voice, lines))
        for i, l in enumerate(lines):          # a silent / broken voice clip: drop it from the cache and voice it again
            if l.strip() and not DEMO and (len(res[i][0]) < 2400 or np.abs(res[i][0]).max() < 300):
                print("voice clip looks broken, re-voicing:", l[:60])
                h = hashlib.sha1(("edge" + ",".join(EDGE_VOICES) + l).encode()).hexdigest()[:16]
                for ext in (".pcm", ".json"): (CACHE / f"v_{h}{ext}").unlink(missing_ok=True)
                res[i] = voice(l)
                if len(res[i][0]) < 2400 or np.abs(res[i][0]).max() < 300: raise SystemExit(f"No usable voice for: {l}")
    else: res = [voice(l) for l in lines]
    tr = [trim(r[0]) for r in res]; pcms = [x[0] for x in tr]; offs = [x[1] for x in tr]; bws = [r[1] for r in res]
    starts, ends, vst, durs = timeline_long(pcms, kinds) if LONG else timeline(pcms); total = ends[-1]
    swt = [scene_words(lines[i], bws[i], offs[i], durs[i], vst[i], emph_set(scenes[i], elems[i])) if lines[i].strip() else [] for i in range(ns)]
    word_times = [w for sw in swt for w in sw]
    for i in range(ns):
        for ic in icons[i]:
            ic["t_abs"] = vst[i] + ic["t"]
            if ic["word"]:
                for tt, tok, _ in swt[i]:
                    if norm(tok).startswith(norm(ic["word"])): ic["t_abs"] = tt; break
    pops = [ic["t_abs"] for i in range(ns) for ic in icons[i]]
    dings = [starts[i] + POP + .9 for i in range(ns) if scenes[i].get("stat")]
    if LONG:
        impacts = [starts[i] + POP for i in range(ns) if elems[i]]
        whs = [(starts[i] - .08, 1.0 if kinds[i] == "card" else .45) for i in range(1, ns)]
        mix_audio(OUT / "mix.wav", pcms, vst, starts, total, impacts, dings, pops, whooshes=whs, bed_gain=.8)
    else:
        impacts = [starts[i] + POP + .25 * j for i in range(ns) for j in range(len(elems[i]))][:40]
        mix_audio(OUT / "mix.wav", pcms, vst, starts, total, impacts, dings, pops)
    chunks = make_chunks(word_times); cstarts = [c[0][0] for c in chunks]
    cends = [min(c[-1][0] + .9, cstarts[k + 1] if k + 1 < len(chunks) else 1e9) for k, c in enumerate(chunks)]
    BASES = {}; CREDITS = []
    for sc_ in scenes:                    # real photo cards (look v2): {"photo": {"query": "...", "label": "...", "lat": .., "lon": ..}}
        ph_ = sc_.get("photo")
        if not ph_: continue
        im_, cr_ = commons_photo(ph_.get("query"), ph_.get("query_2"), ph_.get("label"))
        if im_ is None: im_, cr_ = openverse_photo(ph_.get("query"), ph_.get("query_2"))
        if im_ is None: print("no free photo for", ph_.get("query")); continue
        sc_["_photo"] = photo_card(im_, ph_.get("label", ""))
        if cr_ not in CREDITS: CREDITS.append(cr_)
    def get_base(i):
        if i in BASES: return BASES[i]
        vs = [views[max(0, i - 1)], views[i]]
        if i + 1 < ns: vs.append(tuple(views[i][j] + (views[i + 1][j] - views[i][j]) * .3 for j in range(3)))
        hf = FH / FW * .62 if LONG else .7
        xs = [c for vv in vs for c in (vv[0] - vv[2] / 2, vv[0] + vv[2] / 2)]; ys = [c for vv in vs for c in (vv[1] - vv[2] * hf, vv[1] + vv[2] * hf)]
        pad = max(vv[2] for vv in vs) * .35; ms = min(vv[2] for vv in vs)
        want = "eox" if (ms * 360 < 9 and os.environ.get("DETAIL_SOURCE") == "eox") else "nasa"
        for k in [k for k in BASES if k not in (0, i, i - 1)]: del BASES[k]
        b = Base(min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad, ms, borders, want=want, cap=700)
        if b.credit and b.credit not in CREDITS: CREDITS.append(b.credit)
        BASES[i] = b; return b
    LAYERS = {}
    def get_layers(i):
        """owner 2026-12-22 ("when the map zooms in it is blurry"): a ladder of sharp maps along the camera's path into scene i,
        each 2.5x closer than the one before, each centred where the camera is when it reaches that zoom. render() always shows
        the coarsest layer that is sharp enough, so no frame upscales the imagery by more than ~1.4x."""
        if DEMO: return []
        if i in LAYERS: return LAYERS[i]
        for k in [k for k in LAYERS if k not in (i, i - 1)]: del LAYERS[k]
        cx, cy, sp = views[i]; px, py, psp = views[max(0, i - 1)]
        bs = get_base(i); out = []; k = 0
        hf = FH / FW * 1.0 if LONG else 1.25
        lo, hi = min(sp, psp), max(sp, psp)       # zooming in AND pulling out (both directions need sharp steps)
        while True:
            sk = lo * 2.5 ** k
            if sk * 360 > 40 or (k > 0 and sk >= hi) or (k > 0 and FW / sk <= bs.s * 1.05): break
            mk = 1.0 if abs(math.log(psp / sp)) < 1e-6 else max(0.0, min(1.0, math.log(sk / psp) / math.log(sp / psp)))
            lx, ly = px + (cx - px) * mk, py + (cy - py) * mk
            try:
                L = Base(lx - sk * .9, ly - sk * hf, lx + sk * .9, ly + sk * hf, sk, borders, want="eox" if sk * 360 < 25 else "nasa", cap=900)
                if L.credit and L.credit not in CREDITS: CREDITS.append(L.credit)
                out.append(L)
            except SystemExit as e:
                print("detail map skipped:", e)
            k += 1
            if k > 6: break
        out.sort(key=lambda L: -(L.bb[2] - L.bb[0]))            # coarse -> fine
        LAYERS[i] = out; return out
    def sharp_view(s, cam, flat, bs):
        """pick the coarsest map whose resolution covers what the frame needs; cross-fade from the one before it"""
        need = FW / cam[2]; hh = cam[2] * FH / FW / 2
        chain = [(bs, flat)] + [(L, None) for L in get_layers(s)
                                if L.bb[0] <= cam[0] - cam[2] / 2 and L.bb[2] >= cam[0] + cam[2] / 2 and L.bb[1] <= cam[1] - hh and L.bb[3] >= cam[1] + hh]
        for j in range(1, len(chain)):
            lo = chain[j - 1][0]
            if need <= lo.s * 0.95: break                         # the coarser map is already sharp enough
            w = ease(min(1.0, (need / lo.s - 0.95) / 0.45))
            if j + 1 < len(chain) and need > chain[j][0].s * 0.95: continue   # an even finer map is needed: skip ahead
            a = chain[j - 1][1] if chain[j - 1][1] is not None else lo.view(*cam)
            return Image.blend(a, chain[j][0].view(*cam), w) if w < 1 else chain[j][0].view(*cam)
        return flat
    LOGO = None
    try: LOGO = Image.open(Path(__file__).resolve().parent.parent / "assets" / "logo.png").convert("RGBA").resize((84, 84) if LONG else (104, 104), Image.LANCZOS)
    except Exception: pass
    vig = build_vignette()

    def cam_at(t, full=False):
        s = next((i for i, e in enumerate(ends) if t < e), ns - 1); local = t - starts[s]
        prev, cur = views[max(0, s - 1)], views[s]; u_ = min(1, max(0, local / (2.0 if LONG else 1.6))); m = u_ ** 3 * (u_ * (6 * u_ - 15) + 10)   # smootherstep, slower: no jerky cuts
        zoom = math.exp(math.log(prev[2]) + (math.log(cur[2]) - math.log(prev[2])) * m) * (1 - 0.035 * local / max(.1, ends[s] - starts[s]))
        if s == 0: zoom *= 1 + .45 * (1 - ease(local / max(.1, ends[0] - starts[0])))
        cam = (prev[0] + (cur[0] - prev[0]) * m + zoom * .006 * math.sin(t * .55), prev[1] + (cur[1] - prev[1]) * m + zoom * .004 * math.cos(t * .45), zoom)
        cam = fill_view(cam)              # the opening zoom-out and the drift never show the empty space around the map
        return (s, local, m, cam) if full else cam

    def render(t, thumb=False):
        global time_now
        time_now = t
        clean = thumb == "clean"           # long-video thumbnail: map + highlight only
        s, local, m, cam = cam_at(t, True)
        bs = get_base(s); flat = bs.view(*cam); draws = []
        if s > 0 and local < .6 and (s - 1) in BASES and BASES[s - 1] is not bs:
            flat = Image.blend(BASES[s - 1].view(*cam), flat, ease(local / .6))
        flat = sharp_view(s, cam, flat, bs)
        for j, e in enumerate(elems[s]):
            x = t - starts[s] - POP - .25 * j; draws.append((e, ease(x / .5), ease(x / .45)))
        out_a = 1 - ease((t - starts[s]) / .4) if s > 0 else 0
        if s > 0 and out_a > .02: draws += [(e, out_a, out_a) for e in elems[s - 1]]
        for e, pop, al in draws:
            if pop <= 0: continue
            if e["kind"] == "country": draw_country(flat, e, cam, pop)
            elif e["kind"] == "group": draw_group(flat, e, cam, pop)
            elif e["kind"] == "zone": draw_zone(flat, e, cam, pop)
            elif e["kind"] in ("sea", "river"): draw_water(flat, e, cam, pop)
        for e, pop, al in draws:
            if pop > 0 and e["kind"] == "compare": draw_compare(flat, e, cam, pop)
        fx_now = [(f, t - starts[s], 1.0) for f in fxs[s]] + ([(f, t - starts[s - 1], out_a) for f in fxs[s - 1]] if s > 0 and out_a > .02 else [])
        if not clean:
            for f, x, al in fx_now: draw_fx(flat, f, cam, x, al)
        frame = flat.transform((W, H), Image.PERSPECTIVE, TO_FLAT, Image.BILINEAR)
        frame.paste((5, 9, 16), mask=vig); d = ImageDraw.Draw(frame, "RGBA")
        draw_particles(d, t)
        avoid = [LY["cap_box"]]
        if s == 0: avoid.append(LY["title_box"])
        if scenes[s].get("_statdef") is not None and (LONG or t > starts[s] + POP + .9): avoid.append(LY["stat_box"])
        if LONG and s > 0: avoid.append((0, 0, W, 110))
        if LONG and kinds[s] == "subscribe": avoid.append((W / 2 - 700, 40, W / 2 + 700, 560))
        if scenes[s].get("_photo") is not None and t > starts[s] + POP + .3:
            pc_ = scenes[s]["_photo"]; cy_ = 900 if (scenes[s].get("_statdef") is not None and not LONG) else (360 if LONG else 640); cx_ = W * .74 if LONG else W / 2
            avoid.append((cx_ - pc_.width / 2, cy_ - pc_.height / 2, cx_ + pc_.width / 2, cy_ + pc_.height / 2))
        lab = 0.0 if clean else 1.0
        if s == ns - 1 and not thumb and not LONG: lab = 1 - ease((t - starts[s] - POP - .35) / .4)
        if LONG and kinds[s] == "question" and not thumb: lab = 1 - ease((t - starts[s] - POP - .2) / .4)
        cur_draws = draws[:len(elems[s])]          # labels only for the current scene (no stacking during cuts)
        if sum(1 for e in elems[s] if "pill" in e) <= 1:
            for e, pop, al in cur_draws: group_tags(frame, d, e, cam, pop, al * lab)
        for e, pop, al in cur_draws: callout_el(frame, d, e, cam, pop, al * lab, avoid)
        for f, x, al in fx_now[:len(fxs[s])]: fx_label(frame, f, cam, x, al * lab * (s > 0), avoid)   # hook frame: title only
        for ic in icons[s]: draw_icon(frame, ic, cam, t, lab, avoid)
        if s > 0 and out_a > .02:
            for ic in icons[s - 1]: draw_icon(frame, ic, cam, t, out_a, avoid)
        sd = scenes[s].get("_statdef")
        if sd is not None:
            x0 = starts[s] + POP + .9; a = ease((t - x0) / .4)
            if a > 0 and not clean: paste_rgba(frame, stat_cached(count_value(sd[0], (t - x0 - .1) / 1.0), sd[1], sd[2]), LY["stat_xy"], a, (.85 + .15 * out_back((t - x0) / .5)) * LY["stat_scale"])
        pc = scenes[s].get("_photo")
        if pc is not None and not clean and not thumb:
            x0 = starts[s] + POP + .5; a = ease((t - x0) / .35) * (1 - ease((t - (ends[s] - .3)) / .3))
            if a > 0:
                has_stat = scenes[s].get("_statdef") is not None
                cxy = (W * .74, 360) if LONG else (W / 2, 900 if has_stat else 640)
                ph_ = scenes[s]["photo"]
                if "lat" in ph_ and "lon" in ph_:
                    fx_, fy_ = merc(ph_["lon"], ph_["lat"]); cx_, cy_, sp_ = cam; k_ = FW / sp_
                    px_, py_ = project(TO_SCREEN, (fx_ - cx_) * k_ + FW / 2, (fy_ - cy_) * k_ + FH / 2)
                    if 0 < px_ < W and 0 < py_ < H:
                        d.line([(cxy[0], cxy[1] + pc.height / 2 - 60), (px_, py_)], fill=(255, 255, 255, int(230 * a)), width=5)
                        d.ellipse([px_ - 14, py_ - 14, px_ + 14, py_ + 14], fill=GOLD + (int(255 * a),), outline=(0, 0, 0, int(255 * a)), width=4)
                paste_rgba(frame, pc, cxy, a, .82 + .18 * out_back((t - x0) / .45))
        if clean: return frame
        if LONG and not thumb:
            if s == 0: draw_title(frame, ep["title"], t, ends[0])
            k_ = kinds[s]; dur = ends[s] - starts[s]
            if k_ == "card":
                a = ease(local / .3) * (1 - ease((local - (dur - .35)) / .35))
                frame = Image.blend(frame, Image.new("RGB", (W, H), (4, 7, 14)), .5 * a)
                paste_rgba(frame, chapter_card(scenes[s]["_ch"], scenes[s]["_title"]), (W / 2, H / 2 - 40), a, .9 + .1 * out_back(local / .5))
            elif k_ == "subscribe":
                x = local - .3; a = ease(x / .35) * (1 - ease((local - (dur - .35)) / .35))
                paste_rgba(frame, subscribe_card(local > min(dur - 1.2, 3.2)), (W / 2, 250), a, (.85 + .15 * out_back(x / .5)) * (1 + .02 * math.sin(t * 6)))
            elif k_ == "question":
                x = local - POP - .5; a = ease(x / .4)
                if a > 0: frame = Image.blend(frame, Image.new("RGB", (W, H), (4, 7, 14)), .35 * a)
                paste_rgba(frame, question_card(ep["question"]["card"]), (W / 2, 400), a, .88 + .12 * out_back(x / .5))
            elif s > 0 and scenes[s]["_ch"] > 0:
                pl = chapter_pill(scenes[s]["_ch"], ep["chapters"][scenes[s]["_ch"] - 1]["title"]); frame.paste(pl.convert("RGB"), (4, 0), pl.getchannel("A"))
            if LOGO is not None and s > 0: frame.paste(LOGO, LY["logo"], LOGO)
            ci = bisect_right(cstarts, t) - 1
            if ci >= 0 and t < cends[ci] and k_ != "card": draw_caption(d, chunks[ci], t)
            if t < .3: frame = Image.blend(frame, Image.new("RGB", (W, H), (255, 255, 255)), .5 * (1 - t / .3))
            if t < .6:
                k = 1 + .10 * (1 - ease(t / .6)); w_, h_ = int(W / k), int(H / k); x_, y_ = (W - w_) // 2, (H - h_) // 2
                frame = frame.crop((x_, y_, x_ + w_, y_ + h_)).resize((W, H), Image.BILINEAR)
            if t > total - .9: frame = Image.blend(frame, Image.new("RGB", (W, H), (0, 0, 0)), ease((t - (total - .9)) / .9))
            return frame
        if thumb: draw_title(frame, ep["title"], 1.0, 1e9, shine=False)
        else:
            if s == 0:
                draw_title(frame, ep["title"], t, ends[0])
                if ep.get("teaser"):
                    a = ease((t - .9) / .4) * (1 - ease((t - (ends[0] - .3)) / .3)); paste_rgba(frame, teaser_pill(ep["teaser"]), (W / 2, 232), a, 1 + .03 * math.sin(t * 6))
            if s == ns - 1:
                x = t - starts[s] - POP - .6; paste_rgba(frame, end_card(BRAND), (W / 2, 470), ease(x / .4), .85 + .15 * out_back(x / .5))
                if ep.get("ask"):
                    xa = t - starts[s] - POP - 1.2; paste_rgba(frame, ask_card(ep["ask"]), (W / 2, 800), ease(xa / .35), (.85 + .15 * out_back(xa / .5)) * (1 + .025 * math.sin(t * 5)))
            draw_progress(d, t / total)
            if LOGO is not None and s > 0: frame.paste(LOGO, (44, 92), LOGO)
            draw_caption(d, chunks[max(0, bisect_right(cstarts, t) - 1)], t)
        if not thumb:
            if t < .3: frame = Image.blend(frame, Image.new("RGB", (W, H), (255, 255, 255)), .5 * (1 - t / .3))
            if t < .6:
                k = 1 + .10 * (1 - ease(t / .6)); w_, h_ = int(W / k), int(H / k); x_, y_ = (W - w_) // 2, (H - h_) // 2
                frame = frame.crop((x_, y_, x_ + w_, y_ + h_)).resize((W, H), Image.BILINEAR)
        return frame

    if LONG:
        ts = next((i for i in range(ns) if scenes[i].get("thumb")), 0); tt = starts[ts] + min(2.6, ends[ts] - starts[ts] - .1)
        fr = render(tt, "clean"); cam = cam_at(tt)
        xy = elems[ts][0]["xy"] if elems[ts] else (cam[0], cam[1]); k_ = FW / cam[2]
        if scenes[ts].get("thumb_at"): xy = merc(scenes[ts]["thumb_at"][1], scenes[ts]["thumb_at"][0])   # [lat, lon] the arrow points at
        focal = project(TO_SCREEN, (xy[0] - cam[0]) * k_ + FW / 2, (xy[1] - cam[1]) * k_ + FH / 2)
        make_long_thumb(fr, focal, ep["thumb"]["words"], OUT / "thumb.jpg")
        write_post_long(ep, long_chapters(ep, chapters, starts, total), " · ".join(CREDITS))
    else:
        t_thumb = min(ends[0] - .05, starts[0] + 3.0)
        render(t_thumb, True).save(OUT / "thumb.jpg", quality=93)
    if os.environ.get("DEBUG_T"):
        def when(tok):
            tok = tok.strip()
            if tok.startswith("c") and tok[1:].isdigit():      # middle of chapter card N
                i = [j for j in range(ns) if kinds[j] == "card"][int(tok[1:]) - 1]; return starts[i] + 1.3
            if tok == "sub": i = kinds.index("subscribe"); return starts[i] + 2.0
            if tok == "end": return total - 1.5
            if tok.startswith("s") and tok[1:].isdigit(): i = int(tok[1:]); return starts[i] + min(2.4, ends[i] - starts[i] - .1)
            return float(tok)
        for i, tt in enumerate(os.environ["DEBUG_T"].split(",")): render(when(tt)).save(OUT / f"dbg_{i:02}.png")
        print("total", total, "scenes", [round(x, 1) for x in starts]); return
    if LONG:
        render_long(render, total); return

    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", str(OUT / "mix.wav"), "-af", "loudnorm=I=-14:TP=-1.5", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
        "-maxrate", "6M", "-bufsize", "12M", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
        "-shortest", "-movflags", "+faststart", str(OUT / "video.mp4")], stdin=subprocess.PIPE)
    LOOP = 0.6      # the last moments dissolve into the first frames, so the video loops seamlessly
    for f in range(math.ceil(total * FPS)):
        t = f / FPS; fr = render(t)
        if t > total - LOOP: fr = Image.blend(fr, render(t - (total - LOOP)), ease((t - (total - LOOP)) / LOOP))
        ff.stdin.write(fr.tobytes())
    ff.stdin.close()
    if ff.wait(): raise SystemExit("ffmpeg failed")
    fit_size(OUT / "video.mp4")
    write_post(ep, " · ".join(CREDITS))

def render_long(render, total):
    """long video: frames rendered by several processes in parallel (fork), each to its own segment, then joined"""
    import multiprocessing as mp
    lim = float(os.environ.get("PREVIEW_S") or 0); dur = min(total, lim) if lim > 0 else total
    nf = math.ceil(dur * FPS); nw = max(1, int(os.environ.get("LONG_WORKERS") or os.cpu_count() or 2))
    cuts = [round(nf * k / nw) for k in range(nw + 1)]; segs = [OUT / f"seg_{k:02}.mp4" for k in range(nw)]
    def work(k):
        ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-maxrate", "8M", "-bufsize", "16M", "-pix_fmt", "yuv420p",
            "-threads", "1", str(segs[k])], stdin=subprocess.PIPE)
        t0 = time.time()
        for f in range(cuts[k], cuts[k + 1]):
            ff.stdin.write(render(f / FPS).tobytes())
            if (f - cuts[k]) % 300 == 299: print(f"worker {k}: {f - cuts[k] + 1}/{cuts[k + 1] - cuts[k]} frames, {time.time() - t0:.0f} s", flush=True)
        ff.stdin.close(); os._exit(1 if ff.wait() else 0)
    ctx = mp.get_context("fork"); ps = [ctx.Process(target=work, args=(k,)) for k in range(nw)]
    for p_ in ps: p_.start()
    for p_ in ps: p_.join()
    if any(p_.exitcode for p_ in ps): raise SystemExit("a render worker failed")
    (OUT / "segs.txt").write_text("".join(f"file '{p_.name}'\n" for p_ in segs))
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(OUT / "segs.txt"), "-i", str(OUT / "mix.wav"),
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5", "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
                    "-t", f"{dur:.3f}", "-movflags", "+faststart", str(OUT / "video.mp4")], check=True)
    for p_ in segs: p_.unlink(missing_ok=True)
    print(f"long video: {dur:.1f} s, {nf} frames, {nw} workers")

main()
