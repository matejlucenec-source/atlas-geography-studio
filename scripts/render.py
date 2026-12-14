#!/usr/bin/env python3
"""Ranking map video: satellite basemap, flag-filled countries, callouts, word captions."""
import base64, io, json, math, os, subprocess, sys, time, urllib.request, urllib.error, wave
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

W, H, FPS = 1080, 1920, 30
FW, FH, INSET = 1500, 1920, 210          # flat map canvas and tilt amount
DEMO = os.environ.get("DEMO") == "1"     # offline layout test with fake map/voice
OUT = Path("output"); CACHE = OUT / "cache"; CACHE.mkdir(parents=True, exist_ok=True)
WORLD = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson"
TILE = "https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/{z}/{y}/{x}.jpg"

def get(url, name):
    p = CACHE / name
    if not p.exists():
        for i in range(4):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "atlas-video/1.0"})
                p.write_bytes(urllib.request.urlopen(req, timeout=60).read()); break
            except Exception as e:
                if i == 3: raise SystemExit(f"Download failed: {url}: {e}")
                time.sleep(2 ** i)
    return p

def merc(lon, lat):
    s = math.sin(math.radians(lat))
    return (lon + 180) / 360, 0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)

def font(size):
    for p in ("/usr/share/fonts/truetype/montserrat/Montserrat-ExtraBold.ttf",
              "/usr/share/fonts/opentype/montserrat/Montserrat-ExtraBold.otf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if Path(p).exists(): return ImageFont.truetype(p, size)
    return ImageFont.load_default(size)

# ---------- data ----------
def load_countries(items):
    if DEMO:
        for it in items:
            x, y = it["demo"]
            it["rings"] = [[merc(*p) for p in [(x-4,y-3),(x+1,y-4),(x+5,y),(x+2,y+4),(x-3,y+2)]]]
            it["img"] = Image.new("RGB", (640, 400), tuple(np.random.randint(60, 230, 3)))
    else:
        world = json.loads(get(WORLD, "world.geojson").read_text(encoding="utf-8"))
        feats = {f["properties"]["ADMIN"]: f["geometry"] for f in world["features"]}
        for it in items:
            g = feats[it["admin"]]
            polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
            rings = []
            for poly in polys:
                r = np.array(poly[0]); lon, lat = r[:, 0].mean(), r[:, 1].mean()
                if -25 < lon < 45 and 34 < lat < 72:      # drop overseas / Arctic parts
                    rings.append([merc(*p) for p in r])
            it["rings"] = rings
            it["img"] = Image.open(get(f"https://flagcdn.com/w640/{it['flag']}.png", it["flag"] + ".png")).convert("RGB")
    for it in items:
        big = np.array(max(it["rings"], key=len))
        lo, hi = big.min(0), big.max(0)
        it["center"], it["size"] = (lo + hi) / 2, hi - lo

class Base:
    Z = 6
    def __init__(self, x0, y0, x1, y1):
        n = 2 ** self.Z
        tx0, ty0 = max(0, int(x0*n)), max(0, int(y0*n)); tx1, ty1 = min(n-1, int(x1*n)), min(n-1, int(y1*n))
        self.ox, self.oy, self.s = tx0/n, ty0/n, n*256
        self.img = Image.new("RGB", ((tx1-tx0+1)*256, (ty1-ty0+1)*256), (14, 34, 56))
        if DEMO:
            d = ImageDraw.Draw(self.img)
            for i in range(0, self.img.width, 256): d.rectangle([i, 0, i+128, self.img.height], fill=(46, 82, 52))
            return
        for tx in range(tx0, tx1+1):
            for ty in range(ty0, ty1+1):
                t = Image.open(get(TILE.format(z=self.Z, x=tx, y=ty), f"t_{tx}_{ty}.jpg")).convert("RGB")
                self.img.paste(t, ((tx-tx0)*256, (ty-ty0)*256))
        self.img = ImageEnhance.Color(ImageEnhance.Contrast(self.img).enhance(1.12)).enhance(1.15)
    def view(self, cx, cy, span):
        h = span * FH / FW
        box = [(v - o) * self.s for v, o in ((cx-span/2, self.ox), (cy-h/2, self.oy), (cx+span/2, self.ox), (cy+h/2, self.oy))]
        return self.img.transform((FW, FH), Image.EXTENT, box, Image.BILINEAR, fillcolor=(14, 34, 56))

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

def draw_country(canvas, it, cam, pop):
    cx, cy, span = cam; k = FW / span
    polys = [[((x-cx)*k + FW/2, (y-cy)*k + FH/2) for x, y in r] for r in it["rings"]]
    pts = np.array([p for r in polys for p in r])
    x0, y0 = np.floor(pts.min(0)).astype(int) - 40; x1, y1 = np.ceil(pts.max(0)).astype(int) + 40
    x0, y0, x1, y1 = max(x0, -200), max(y0, -200), min(x1, FW+200), min(y1, FH+200)
    if x1 <= x0 or y1 <= y0: return
    size = (int(x1-x0), int(y1-y0)); lift = int(22 * pop)
    mask = Image.new("L", (size[0]*2, size[1]*2)); d = ImageDraw.Draw(mask)
    for r in polys: d.polygon([((x-x0)*2, (y-y0)*2) for x, y in r], fill=255)
    mask = mask.resize(size, Image.LANCZOS)
    a = mask.point(lambda v: int(v * min(1, pop*1.5)))
    canvas.paste((0, 0, 0), (x0+14, y0+18), a.filter(ImageFilter.GaussianBlur(14)).point(lambda v: v*6//10))
    for off in range(0, lift, 2):                      # extruded side
        canvas.paste((55, 48, 42), (x0, y0-off), a)
    # flag sized to the visible country so the emblem stays centred on it
    bx0, by0, bx1, by1 = mask.getbbox() or (0, 0, *size)
    flag = Image.new("RGB", size); flag.paste(it["img"].resize((bx1-bx0, by1-by0), Image.LANCZOS), (bx0, by0))
    flag = Image.blend(flag, canvas.crop((x0, y0, x1, y1)), 0.18)
    canvas.paste(flag, (x0, y0-lift), a)
    edge = a.filter(ImageFilter.MaxFilter(5)); edge.paste(0, (0, 0), a)
    canvas.paste((255, 255, 255), (x0, y0-lift), edge)

def text(d, xy, s, size, fill=(255, 255, 255), anchor="mm"):
    d.text(xy, s, font=font(size), fill=fill, anchor=anchor, stroke_width=max(2, size//14), stroke_fill=(10, 14, 20))

def callout(d, it, cam, alpha, main):
    cx, cy, span = cam; k = FW / span
    x, y = project(TO_SCREEN, (it["center"][0]-cx)*k + FW/2, (it["center"][1]-cy)*k + FH/2)
    if not (60 < x < W-60 and 100 < y < 1500) or alpha <= 0: return
    s = 1.0 if main else 0.5
    ty = max(250 if main else 120, y - (330 if main else 130)*alpha)
    tx = min(W-290*s, max(290*s, x))
    d.line([(x, y-22*alpha), (tx-230*s, ty), (tx+230*s, ty)], fill=(255, 255, 255), width=max(2, int(5*s)))
    d.ellipse([x-9, y-31*alpha-0, x+9, y-31*alpha+18], outline=(255, 255, 255), width=4)
    text(d, (tx, ty-40*s), it["name"].upper(), int(66*s))
    text(d, (tx, ty+42*s), f"RANK #{it['rank']}", int(40*s), (255, 214, 64))
    if main:
        text(d, (tx, ty+112), it["value"], 72)
        text(d, (tx, ty+174), it["unit"], 30)

# ---------- voice ----------
def voice(text_all, path):
    if DEMO:
        rate = 24000; pcm = bytes(int(len(text_all.split())/2.7*rate)*2)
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
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(pcm)
    return len(pcm) / 48000

def main():
    ep = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    items = ep["items"]; load_countries(items)
    lines = [ep["hook"]] + [i["say"] for i in items] + [ep["outro"]]
    dur = voice(" ".join(lines), OUT / "voice.wav")
    weights = [len(l) for l in lines]; ends = np.cumsum(weights) / sum(weights) * dur
    starts = [0, *ends[:-1]]
    words = []
    for line, a, b in zip(lines, starts, ends):
        ws = line.split(); c = np.cumsum([0] + [len(w)+2 for w in ws]); c = a + c / c[-1] * (b-a)
        words += [(c[i], w) for i, w in enumerate(ws)]

    cs = np.array([i["center"] for i in items]); lo, hi = cs.min(0), cs.max(0)
    wide = ((lo+hi)[0]/2, (lo+hi)[1]/2, max((hi-lo)[0]*1.9, (hi-lo)[1]*1.5, .1))
    def shot(i):
        it = items[i]
        return (it["center"][0], it["center"][1], max(it["size"][0]*2.3, it["size"][1]*1.6, .07))
    shots = [wide] + [shot(i) for i in range(len(items))] + [wide]
    xs = [c for s in shots for c in (s[0]-s[2]/2, s[0]+s[2]/2)]; ys = [c for s in shots for c in (s[1]-s[2]*.7, s[1]+s[2]*.7)]
    base = Base(min(xs), min(ys), max(xs), max(ys))

    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", str(OUT/"voice.wav"), "-af", "loudnorm=I=-14:TP=-1.5", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
        "-maxrate", "8M", "-bufsize", "16M", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
        "-shortest", "-movflags", "+faststart", str(OUT/"video.mp4")], stdin=subprocess.PIPE)
    for f in range(math.ceil(dur*FPS)):
        t = f / FPS
        s = next((i for i, e in enumerate(ends) if t < e), len(lines)-1)
        local = t - starts[s]
        prev, cur = shots[max(0, s-1)], shots[s]
        m = ease(local / 0.9)
        cam = (prev[0]+(cur[0]-prev[0])*m, prev[1]+(cur[1]-prev[1])*m,
               math.exp(math.log(prev[2])+(math.log(cur[2])-math.log(prev[2]))*m) * (1 - 0.03*local/max(.1, ends[s]-starts[s])))
        flat = base.view(*cam)
        shown = []
        for n, it in enumerate(items):
            if s >= n+1:
                pop = ease((t - starts[n+1] - 0.35) / 0.45)
                if pop > 0: draw_country(flat, it, cam, pop); shown.append((n, it, pop))
        frame = flat.transform((W, H), Image.PERSPECTIVE, TO_FLAT, Image.BICUBIC)
        d = ImageDraw.Draw(frame)
        for n, it, pop in shown:
            callout(d, it, cam, pop, n == s-1)
        if s == 0:
            for j, l in enumerate(ep["title"].split("|")): text(d, (W/2, 300+j*105), l, 82, (255, 214, 64) if j else (255, 255, 255))
        word = [w for at, w in words if at <= t][-1].strip(".,!?")
        text(d, (W/2, 1430), word, 84)
        text(d, (W/2, H-28), "Sentinel-2 cloudless by EOX (Copernicus 2016) · Natural Earth", 20)
        ff.stdin.write(frame.tobytes())
        if DEMO and f % 45 == 0: frame.save(OUT / f"demo_{f//45:02}.png")
    ff.stdin.close()
    if ff.wait(): raise SystemExit("ffmpeg failed")
    (OUT/"caption.txt").write_text(ep["title"].replace("|", " ") + "\nImagery: Sentinel-2 cloudless by EOX (modified Copernicus Sentinel data 2016), CC BY 4.0", encoding="utf-8")

main()
