#!/usr/bin/env python3
"""Ranking map video v2.

NASA Blue Marble relief basemap (public domain, no on-screen credit needed), subtle country borders,
extruded flag-filled countries with glow, glass info cards, karaoke-style captions.

Usage:  python3 atlas_video.py episode.json          (needs GEMINI_API_KEY for the voice)
        DEMO=1 python3 atlas_video.py episode.json   (offline layout test, silent, fake map)
Env:    MAP_SOURCE=nasa|eox   force a basemap source      GEMINI_TTS_VOICE / GEMINI_TTS_MODEL
"""
import base64, concurrent.futures as cf, zlib, difflib, hashlib, json, math, os, re, subprocess, sys, time
from datetime import datetime
from zoneinfo import ZoneInfo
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
    lat = max(-85.0, min(85.0, lat))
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
            if (tx1-tx0+1) * (ty1-ty0+1) <= 900 or self.Z <= 4: break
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
    arr = np.asarray(it["img"].resize((bw, bh), Image.LANCZOS), dtype=np.float32)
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
def build_vignette():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx-W/2)/(W*.75))**2 + ((yy-H/2)/(H*.62))**2)
    v = np.clip((r - .55) * .85, 0, .6)
    top = np.clip(1 - yy/520, 0, 1)**1.6 * .55
    bot = np.clip((yy-1130)/380, 0, 1) * np.clip((1700-yy)/200 + .2, 0, 1) * .5
    return Image.fromarray((np.clip(v + top + bot, 0, .85) * 255).astype("uint8"))

def draw_title(frame, title, t, t_end):
    a = (.55 + .45 * ease(t / 0.25)) * (1 - ease((t - (t_end - 0.3)) / 0.3))
    if a <= 0.01: return
    lines = title.split("|"); tmp = Image.new("RGBA", (W, 130*len(lines)+40), (0, 0, 0, 0)); d = ImageDraw.Draw(tmp)
    for j, l in enumerate(lines):
        f = fit_font(l, 104, W-120)
        d.text((W/2, 70+j*130), l, font=f, fill=GOLD if j else WHITE, anchor="mm", stroke_width=7, stroke_fill=(8, 12, 20))
    paste_rgba(frame, tmp, (W/2, 330 + tmp.height/2 - 40), a, 1.1 - .1 * ease(t / 0.35))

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
    last = None
    for voice in EDGE_VOICES:
        for i in range(3):
            mp3 = CACHE / "edge_tmp.mp3"
            try:
                asyncio.run(edge_tts.Communicate(text, voice, rate=os.environ.get("EDGE_RATE", "-3%")).save(str(mp3)))
                pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", str(mp3), "-af", "highpass=f=70,equalizer=f=140:t=q:w=1:g=2,equalizer=f=3500:t=q:w=1:g=1.5,acompressor=threshold=-20dB:ratio=3:attack=5:release=90:makeup=3",
                                      "-f", "s16le", "-ac", "1", "-ar", "24000", "-"],
                                     capture_output=True, check=True).stdout
                if len(pcm) > 4800: return pcm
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
    cp = CACHE / ("v_" + hashlib.sha1(("edge" + ",".join(EDGE_VOICES) + text).encode()).hexdigest()[:16] + ".pcm")
    if not cp.exists():
        pcm, err = None, None
        try: pcm = tts_edge(text)
        except Exception as e:
            err = e; print("edge-tts failed:", e)
            if os.environ.get("GEMINI_API_KEY"):
                try: pcm = tts_gemini(text)
                except Exception as e2: err = e2
        if not pcm: raise SystemExit(f"No voice available: {err}")
        cp.write_bytes(pcm)
    return np.frombuffer(cp.read_bytes(), "<i2").astype(np.float32)

def trim(a):
    if len(a) == 0 or np.abs(a).max() == 0: return a
    idx = np.where(np.abs(a) > max(150, np.abs(a).max() * .02))[0]
    return a[max(0, idx[0] - 1200): idx[-1] + 2400]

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

def mix_audio(path, pcms, vst, starts, total, impacts, dings):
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
    for s in range(1, len(starts)): put(sfx, starts[s] - .08, wh)
    for at in impacts: put(sfx, at, im)
    for at in dings: put(sfx, at, di)
    bed = np.zeros(n, np.float32)
    if os.environ.get("MUSIC", "1") != "0":
        bed[: int(total * sr)] = _music(sr, total)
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

def label_pill(text, chip=None, dot=False, size=52):
    f = fit_font(text, size, 700); tw = f.getlength(text)
    extra = 88 if chip is not None else (38 if dot else 0)
    pw, ph = int(tw + extra + 64), int(size * 1.9); M = 40
    lay = panel((pw + 2*M, ph + 2*M), (M, M, M + pw, M + ph), ph // 2); d = ImageDraw.Draw(lay); x = M + 30
    if chip is not None:
        c, cm = rrect_chip(chip, 72, 48, 8); lay.paste(c, (x, M + (ph - 48) // 2), cm); x += 88
    elif dot:
        d.ellipse([x, M + ph/2 - 11, x + 22, M + ph/2 + 11], fill=GOLD + (255,)); x += 38
    d.text((x, M + ph // 2 + 2), text, font=f, fill=WHITE, anchor="lm")
    return lay

def stat_card(value, unit):
    PW, PH, M = 860, 300, 40
    lay = panel((PW + 2*M, PH + 2*M), (M, M, M + PW, M + PH), 44); d = ImageDraw.Draw(lay)
    d.rounded_rectangle([M + PW/2 - 60, M + 34, M + PW/2 + 60, M + 42], 4, fill=GOLD + (255,))
    d.text((M + PW/2, M + PH/2 - 6), value, font=fit_font(value, 130, PW - 90), fill=GOLD, anchor="mm")
    d.text((M + PW/2, M + PH - 58), unit, font=fit_font(unit, 40, PW - 90), fill=WHITE, anchor="mm")
    return lay

def build_elements(scene, world):
    out = []
    for sh in scene["show"]:
        k = sh["type"]
        if k == "country":
            rings = country_rings(world, sh, sh.get("parts", "main")); img = get_flag(sh)
            small = np.asarray(img.resize((16, 10), Image.BILINEAR), dtype=np.float32).reshape(-1, 3).mean(0)
            e = {"kind": "country", "rings": [r.tolist() for r in rings], "img": img, "side": tuple(int(v) for v in small), "_pts": np.concatenate(rings)}
            e["pill"] = label_pill((sh.get("label") or sh.get("name") or sh["admin"]).upper(), chip=img)
        elif k == "group":
            polys = []
            for name in sh["countries"]:
                try: polys.append(country_rings(world, {"admin": name}, "main"))
                except SystemExit: print("group: skipped", name)
            if not polys: continue
            e = {"kind": "group", "polys": polys, "cols": [PALETTE[i % len(PALETTE)] for i in range(len(polys))],
                 "_pts": np.concatenate([r for p in polys for r in p])}
            if sh.get("label"): e["pill"] = label_pill(sh["label"].upper())
        else:
            e = {"kind": "point", "xy": merc(sh["lon"], sh["lat"]), "pill": label_pill(sh["name"].upper(), dot=True)}
            e["_pts"] = np.array([e["xy"]])
        lo, hi = e["_pts"].min(0), e["_pts"].max(0); e["center"] = (lo + hi) / 2; e["size"] = hi - lo
        if k != "point": e["xy"] = e["center"]
        out.append(e)
    return out

def scene_view(scene, elems, prev):
    v = scene.get("view")
    if v: return (*merc(v["lon"], v["lat"]), max(v["span_deg"] / 360, .02))
    if not elems: return prev
    pts = np.concatenate([e["_pts"] for e in elems]); lo, hi = pts.min(0), pts.max(0); c = (lo + hi) / 2; w, h = hi - lo
    return (c[0], c[1], max(w * 1.8, h * 1.45, .02))

def draw_group(canvas, e, cam, pop):
    cx, cy, span = cam; k = FW / span; d = ImageDraw.Draw(canvas, "RGBA"); al = min(1, pop * 1.5)
    for rings, col in zip(e["polys"], e["cols"]):
        for r in rings:
            p = (r - (cx, cy)) * k + (FW / 2, FH / 2)
            if p[:, 0].max() < -50 or p[:, 0].min() > FW + 50 or p[:, 1].max() < -50 or p[:, 1].min() > FH + 50: continue
            pl = [tuple(q) for q in p.tolist()]
            d.polygon(pl, fill=col + (int(205 * al),))
            d.line(pl + [pl[0]], fill=(255, 255, 255, int(235 * al)), width=3, joint="curve")

def callout_el(frame, d, e, cam, pop, alpha):
    if "pill" not in e or alpha < .02: return
    cx, cy, span = cam; k = FW / span
    x, y = project(TO_SCREEN, (e["xy"][0] - cx) * k + FW / 2, (e["xy"][1] - cy) * k + FH / 2)
    if e["kind"] == "country": y -= 24 * pop
    if not (40 < x < W - 40 and 330 < y < 1560): return
    hw = e["pill"].width / 2 - 40
    px = min(W - hw - 30, max(hw + 30, x)); py = y - (95 if e["kind"] == "point" else 130)
    r = 14 + 10 * (math.sin(time_now * 4) * .5 + .5)
    d.line([(x, y), (px, py + 40)], fill=(255, 255, 255, int(190 * alpha)), width=3)
    d.ellipse([x - r, y - r, x + r, y + r], outline=(255, 255, 255, int(120 * alpha)), width=3)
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
- stat: optional big-number card, at most 3 in the whole video, never in scene 1. value short ("93,000 km", "-418 m", "5,895 m"), unit max 30 characters.
- view: optional camera {lat, lon, span_deg}; span_deg = how many degrees of longitude are visible (e.g. 6 for a city area, 12 for a small country, 40 for a continent). Give it when the automatic fit to the show items would be wrong (points only, huge or long countries).
- title: 2 lines separated by "|", ALL CAPS, max 22 characters per line, a bold question or promise that matches the topic.
- caption: max 220 characters, engaging, then 5 relevant hashtags.
- Never invent facts or numbers, use the research."""

def validate_story(ep):
    sc = ep["scenes"]; assert 6 <= len(sc) <= 10, "scene count"
    stats = 0
    for i, s in enumerate(sc):
        assert str(s["say"]).strip(), "empty say"; assert len(s["say"].split()) <= 30, "say too long"
        s.setdefault("show", []); assert s["show"], f"scene {i+1} has nothing to show"
        for sh in s["show"]:
            assert sh["type"] in ("country", "group", "point"), "show type"
            if sh["type"] == "country": assert sh.get("admin"), "country admin"; sh["flag"] = str(sh.get("flag", "")).strip().lower()
            if sh["type"] == "group": assert len(sh["countries"]) >= 2, "group too small"; sh["countries"] = sh["countries"][:60]
            if sh["type"] == "point":
                sh["lat"], sh["lon"] = float(sh["lat"]), float(sh["lon"]); assert -80 < sh["lat"] < 80 and -180 <= sh["lon"] <= 180, "coords"; assert sh.get("name"), "point name"
        if s.get("stat"):
            assert i > 0 and s["stat"].get("value") and s["stat"].get("unit"), "stat"; stats += 1
        else: s.pop("stat", None)
        if s.get("view"):
            v = s["view"]; v["lat"], v["lon"], v["span_deg"] = float(v["lat"]), float(v["lon"]), float(v["span_deg"]); assert 1 <= v["span_deg"] <= 140, "span"
        else: s.pop("view", None)
    assert stats <= 3, "too many stats"
    for k in ("title", "caption"): assert str(ep[k]).strip(), f"empty {k}"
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
    ep = None
    for cand in queue:
        t = cand.get("topic", "")
        if want and want not in t.lower(): continue
        if not want and t in done: continue
        ep = validate_story(cand); break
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

def main():
    global time_now
    time_now = 0.0
    arg = sys.argv[1]
    if arg == "auto": arg = generate_episode()
    ep = json.loads(Path(arg).read_text(encoding="utf-8")); scenes = ep["scenes"]; ns = len(scenes)
    world, borders = load_world()
    elems = [build_elements(s, world) for s in scenes]
    for s, e in zip(scenes, elems):
        if s.get("stat"): s["_stat"] = stat_card(s["stat"]["value"], s["stat"]["unit"])
    views, v = [], (*merc(10, 30), .3)
    for s, e in zip(scenes, elems): v = scene_view(s, e, v); views.append(v)
    lines = [s["say"] for s in scenes]
    pcms = [np.zeros(int(len(l.split()) / 2.6 * 24000), np.float32) if DEMO else trim(tts_pcm(l)) for l in lines]
    starts, ends, vst, durs = timeline(pcms); total = ends[-1]
    impacts = [starts[i] + POP + .25 * j for i in range(ns) for j in range(len(elems[i]))][:40]
    dings = [starts[i] + POP + .9 for i in range(ns) if scenes[i].get("stat")]
    mix_audio(OUT / "mix.wav", pcms, vst, starts, total, impacts, dings)
    word_times = []
    for line, a, d in zip(lines, vst, durs):
        ws = line.split(); c = np.cumsum([0] + [len(w) + 2 for w in ws]); c = a + c / c[-1] * d
        word_times += [(float(c[i]), w) for i, w in enumerate(ws)]
    chunks = make_chunks(word_times); cstarts = [c[0][0] for c in chunks]
    xs = [c for vv in views for c in (vv[0] - vv[2] / 2, vv[0] + vv[2] / 2)]; ys = [c for vv in views for c in (vv[1] - vv[2] * .7, vv[1] + vv[2] * .7)]
    pad = max(vv[2] for vv in views[:1]) * .5
    base = Base(min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad, min(vv[2] for vv in views), borders)
    vig = build_vignette()

    def render(t, thumb=False):
        global time_now
        time_now = t
        s = next((i for i, e in enumerate(ends) if t < e), ns - 1); local = t - starts[s]
        prev, cur = views[max(0, s - 1)], views[s]; m = ease(local / 1.2)
        zoom = math.exp(math.log(prev[2]) + (math.log(cur[2]) - math.log(prev[2])) * m) * (1 - 0.035 * local / max(.1, ends[s] - starts[s]))
        if s == 0: zoom *= 1 + .45 * (1 - ease(local / max(.1, ends[0] - starts[0])))
        cam = (prev[0] + (cur[0] - prev[0]) * m, prev[1] + (cur[1] - prev[1]) * m, zoom)
        flat = base.view(*cam); draws = []
        for j, e in enumerate(elems[s]):
            x = t - starts[s] - POP - .25 * j; draws.append((e, ease(x / .5), ease(x / .45)))
        if s > 0:
            po = 1 - ease((t - starts[s]) / .4)
            if po > .02: draws += [(e, po, po) for e in elems[s - 1]]
        for e, pop, al in draws:
            if pop <= 0: continue
            if e["kind"] == "country": draw_country(flat, e, cam, pop)
            elif e["kind"] == "group": draw_group(flat, e, cam, pop)
        frame = flat.transform((W, H), Image.PERSPECTIVE, TO_FLAT, Image.BILINEAR)
        frame.paste((5, 9, 16), mask=vig); d = ImageDraw.Draw(frame, "RGBA")
        for e, pop, al in draws: callout_el(frame, d, e, cam, pop, al)
        st = scenes[s].get("_stat")
        if st is not None:
            a = ease((t - starts[s] - POP - .9) / .4)
            if s < ns - 1 or True: paste_rgba(frame, st, (W / 2, 400), a, .85 + .15 * out_back((t - starts[s] - POP - .9) / .5))
        if thumb: draw_title(frame, ep["title"], 1.0, 1e9)
        else:
            if s == 0: draw_title(frame, ep["title"], t, ends[0])
            draw_progress(d, t / total)
            draw_caption(d, chunks[max(0, bisect_right(cstarts, t) - 1)], t)
        return frame

    t_thumb = min(ends[0] - .05, starts[0] + 3.0)
    render(t_thumb, True).save(OUT / "thumb.jpg", quality=93)
    if os.environ.get("DEBUG_T"):
        for i, tt in enumerate(os.environ["DEBUG_T"].split(",")): render(float(tt)).save(OUT / f"dbg_{i:02}.png")
        print("total", total, "scenes", [round(x, 1) for x in starts]); return

    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", str(OUT / "mix.wav"), "-af", "loudnorm=I=-14:TP=-1.5", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-maxrate", "10M", "-bufsize", "20M", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
        "-shortest", "-movflags", "+faststart", str(OUT / "video.mp4")], stdin=subprocess.PIPE)
    for f in range(math.ceil(total * FPS)): ff.stdin.write(render(f / FPS).tobytes())
    ff.stdin.close()
    if ff.wait(): raise SystemExit("ffmpeg failed")
    (OUT / "caption.txt").write_text(ep["caption"] + ("\n\n" + base.credit if base.credit else ""), encoding="utf-8")

main()
