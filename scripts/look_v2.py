"""ATLAS look v2: 3 still samples (owner 2026-12-17: Der Erklärer + Vysvětlovna style).
satellite map (EOX Sentinel-2 cloudless), thick extruded country piece, outline overlays at true size,
stat rings, big condensed title, dark caption box with yellow keyword, year badge, label pin.
    python3 scripts/look_v2.py out_dir      (needs network: tiles, Natural Earth, flag, fonts)"""
import io, json, math, os, sys, urllib.request
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "look"); OUT.mkdir(parents=True, exist_ok=True)
CACHE = Path("output/cache"); CACHE.mkdir(parents=True, exist_ok=True)
W, H, S = 1080, 1920, 2           # draw at 2x, shrink at the end (antialias)
Z = 6


def get(url, name):
    p = CACHE / name
    if not p.exists() or not p.stat().st_size:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (atlas-video/2.0)"})
        p.write_bytes(urllib.request.urlopen(req, timeout=60).read())
    return p


world = json.load(open(get("https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson", "world.geojson")))
ANTON = str(get("https://raw.githubusercontent.com/google/fonts/main/ofl/anton/Anton-Regular.ttf", "Anton.ttf"))
MONT = str(get("https://raw.githubusercontent.com/google/fonts/main/ofl/montserrat/Montserrat%5Bwght%5D.ttf", "Montserrat.ttf"))


def F(path, size, var=None):
    f = ImageFont.truetype(path, size * S)
    if var:
        try: f.set_variation_by_name(var)
        except Exception: pass
    return f


def merc(lon, lat):
    s = math.sin(math.radians(max(-85, min(85, lat))))
    n = 256 * 2 ** Z
    return (lon + 180) / 360 * n, (0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * n


def rings(admin):
    f = next(f for f in world["features"] if f["properties"]["ADMIN"] == admin)
    g = f["geometry"]; polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    return [p[0] for p in polys]


def centroid(rs):
    pts = max(rs, key=len)
    return sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)


def moved(admin, to_admin):
    """outline of `admin` moved onto `to_admin` at TRUE size (mercator scale corrected)"""
    rs = rings(admin); (lo, la), (tlo, tla) = centroid(rs), centroid(rings(to_admin))
    out = []
    for r in rs:
        q = []
        for x, y in r:
            kx = (x - lo) * math.cos(math.radians(y)) / math.cos(math.radians(tla))
            q.append((tlo + kx, tla + (y - la)))
        out.append(q)
    return out


class Cam:
    def __init__(self, lon, lat, span_km):
        self.cx, self.cy = merc(lon, lat)
        world_px_per_km = 256 * 2 ** Z / 40075 / math.cos(math.radians(lat))
        self.k = W * S / (span_km * world_px_per_km)

    def __call__(self, lon, lat):
        x, y = merc(lon, lat)
        return (x - self.cx) * self.k + W * S / 2, (y - self.cy) * self.k + H * S * 0.47


def satellite(cam):
    if os.environ.get("LOCAL"): return Image.new("RGB", (W * S, H * S), (40, 70, 60))
    n = 2 ** Z
    x0 = (0 - W * S / 2) / cam.k + cam.cx; x1 = (W * S / 2) / cam.k + cam.cx
    y0 = (0 - H * S * .47) / cam.k + cam.cy; y1 = (H * S * .53) / cam.k + cam.cy
    tx0, tx1, ty0, ty1 = int(x0 // 256), int(x1 // 256), int(y0 // 256), int(y1 // 256)
    mos = Image.new("RGB", ((tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256))
    for tx in range(tx0, tx1 + 1):
        for ty in range(max(0, ty0), min(n - 1, ty1) + 1):
            p = get(f"https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/{Z}/{ty}/{tx % n}.jpg", f"eox_{Z}_{ty}_{tx % n}.jpg")
            mos.paste(Image.open(p).convert("RGB"), ((tx - tx0) * 256, (ty - ty0) * 256))
    crop = mos.crop((int(x0 - tx0 * 256), int(y0 - ty0 * 256), int(x1 - tx0 * 256), int(y1 - ty0 * 256)))
    img = crop.resize((W * S, H * S), Image.LANCZOS)
    # slightly darker + bluer so the coloured shapes pop (Vysvetlovna grade)
    return Image.blend(img, Image.new("RGB", img.size, (10, 25, 45)), .28)


def borders(img, cam):
    d = ImageDraw.Draw(img, "RGBA")
    for f in world["features"]:
        g = f["geometry"]; polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        for p in polys:
            d.line([cam(*q) for q in p[0]], fill=(255, 255, 255, 70), width=2 * S, joint="curve")


def outline(img, cam, rs, col, fill_a=70, width=7):
    lay = Image.new("RGBA", img.size); d = ImageDraw.Draw(lay)
    for r in rs:
        pts = [cam(*q) for q in r]
        d.polygon(pts, fill=col + (fill_a,))
        d.line(pts + [pts[0]], fill=col + (255,), width=width * S, joint="curve")
    glow = lay.filter(ImageFilter.GaussianBlur(8 * S))
    img.paste(Image.alpha_composite(Image.new("RGBA", img.size, (0, 0, 0, 0)), glow), (0, 0), glow)
    img.paste(lay, (0, 0), lay)


def piece(img, cam, rs, flag, lift=34):
    """thick extruded country piece with the flag on top (Der Erklarer puzzle piece)"""
    from PIL import ImageChops
    L = lift * S
    mask = Image.new("L", img.size); d = ImageDraw.Draw(mask)
    for r in rs: d.polygon([cam(*q) for q in r], fill=255)
    up = lambda m, dy: m.transform(m.size, Image.AFFINE, (1, 0, 0, 0, 1, dy))   # shift image up by dy
    img.paste((0, 0, 0), (0, 0), up(mask, -26 * S).filter(ImageFilter.GaussianBlur(20 * S)).point(lambda v: v * 6 // 10))
    for off in range(0, L, S):                                    # side walls, darker at the bottom
        f = .30 + .40 * off / L
        img.paste((int(190 * f), int(25 * f), int(35 * f)), (0, 0), up(mask, off))
    top = up(mask, L); bb = top.getbbox()
    lay = Image.new("RGB", img.size); lay.paste(flag.resize((bb[2] - bb[0], bb[3] - bb[1]), Image.LANCZOS), bb[:2])
    img.paste(lay, (0, 0), top)
    rim = ImageChops.subtract(top, top.filter(ImageFilter.MinFilter(5 * S | 1)))
    img.paste((255, 255, 255), (0, 0), rim)


def stroke_text(d, xy, s, f, fill=(255, 255, 255), sw=8, anchor="mm"):
    d.text(xy, s, font=f, fill=fill, stroke_width=sw * S, stroke_fill=(0, 0, 0), anchor=anchor)


def title(img, s, y=300, size=118):
    d = ImageDraw.Draw(img); f = F(ANTON, size)
    while d.textlength(s, font=f) > (W - 90) * S: size -= 4; f = F(ANTON, size)
    stroke_text(d, (W * S / 2, y * S), s, f, sw=7)


def caption(img, words, key, y=1400):
    """dark box, words white, the key word yellow (Der Erklarer captions)"""
    d = ImageDraw.Draw(img, "RGBA"); f = F(MONT, 68, "ExtraBold")
    sp = d.textlength(" ", font=f); ws = [d.textlength(w, font=f) for w in words]
    tw = sum(ws) + sp * (len(words) - 1); pad = 34 * S
    x0 = W * S / 2 - tw / 2
    d.rounded_rectangle((x0 - pad, (y - 62) * S, x0 + tw + pad, (y + 62) * S), 22 * S, fill=(18, 18, 22, 225))
    x = x0
    for w, wl in zip(words, ws):
        d.text((x, y * S), w, font=f, anchor="lm", fill=(255, 205, 40) if w == key else (255, 255, 255))
        x += wl + sp


def ring(d, cx, cy, pct, col, num, name):
    r = 78 * S; w = 13 * S
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(255, 255, 255, 60), width=w)
    d.arc((cx - r, cy - r, cx + r, cy + r), -90, -90 + 360 * pct / 100, fill=col + (255,), width=w)
    d.ellipse((cx - r + w, cy - r + w, cx + r - w, cy + r - w), fill=(15, 20, 30, 170))
    d.text((cx, cy), f"{pct} %", font=F(MONT, 40, "ExtraBold"), fill=(255, 255, 255), anchor="mm")
    stroke_text(d, (cx, cy + r + 46 * S), num, F(ANTON, 54), sw=4)
    stroke_text(d, (cx, cy + r + 96 * S), name.upper(), F(MONT, 26, "ExtraBold"), sw=3)


def badge(img, s, x, y):
    d = ImageDraw.Draw(img); f = F(ANTON, 64)
    tw = d.textlength(s, font=f)
    d.rectangle((x * S - tw - 40 * S, y * S - 50 * S, x * S, y * S + 50 * S), fill=(20, 20, 24))
    d.text((x * S - tw / 2 - 20 * S, y * S), s, font=f, fill=(255, 255, 255), anchor="mm")


def pin(img, s, x, y, tx, ty):
    d = ImageDraw.Draw(img); f = F(MONT, 40, "ExtraBold")
    d.line((x * S, y * S, tx * S, ty * S), fill=(255, 255, 255), width=5 * S)
    d.ellipse((tx * S - 14 * S, ty * S - 14 * S, tx * S + 14 * S, ty * S + 14 * S), fill=(255, 205, 40), outline=(0, 0, 0), width=4 * S)
    tw = d.textlength(s, font=f)
    d.rectangle((x * S - tw / 2 - 26 * S, y * S - 42 * S, x * S + tw / 2 + 26 * S, y * S + 42 * S), fill=(255, 255, 255), outline=(0, 0, 0), width=5 * S)
    d.text((x * S, y * S), s, font=f, fill=(0, 0, 0), anchor="mm")


def save(img, name):
    img.resize((W, H), Image.LANCZOS).save(OUT / name, quality=90)


if os.environ.get("LOCAL"):
    flag = Image.new("RGB", (900, 600), (255, 255, 255)); ImageDraw.Draw(flag).rectangle((0, 200, 900, 400), fill=(11, 78, 162)); ImageDraw.Draw(flag).rectangle((0, 400, 900, 600), fill=(238, 28, 37))
else:
    flag = Image.open(get("https://flagcdn.com/w1280/sk.png", "sk.png")).convert("RGB")
SK = rings("Slovakia")

# A: hook frame (Der Erklarer): thick Slovakia piece on satellite Europe + question title + caption
cam = Cam(14.0, 47.9, 1350)
img = satellite(cam); borders(img, cam)
outline(img, cam, rings("Switzerland"), (230, 40, 40), 110, 6)
piece(img, cam, SK, flag)
title(img, "JE SLOVENSKO VÄČŠIE", 250); title(img, "AKO ŠVAJČIARSKO?", 380)
caption(img, ["väčšie", "ako", "Švajčiarsko?"], "Švajčiarsko?")
save(img, "A_hook.jpg")

# B: true-size comparison (Vysvetlovna): outlines moved onto Slovakia + stat rings
cam = Cam(19.4, 48.6, 820)
img = satellite(cam)
outline(img, cam, SK, (40, 140, 255), 90, 8)
for adm, col in (("Switzerland", (235, 45, 45)), ("Netherlands", (255, 140, 20)), ("Denmark", (255, 215, 40))):
    outline(img, cam, moved(adm, "Slovakia"), col, 40, 6)
d = ImageDraw.Draw(img, "RGBA")
title(img, "ROZLOHA V KM²", 240, 80)
d.text((W * S / 2, 300 * S), "v porovnaní so Slovenskom", font=F(MONT, 30, "Bold"), fill=(255, 255, 255), anchor="mm")
# ring = size compared with Slovakia (SK 49 035, DK 42 947, NL 41 543, CH 41 285 km2)
for i, (pct, col, num, nm) in enumerate(((100, (40, 140, 255), "49 035", "Slovensko"), (88, (255, 215, 40), "42 947", "Dánsko"),
                                        (85, (255, 140, 20), "41 543", "Holandsko"), (84, (235, 45, 45), "41 285", "Švajčiarsko"))):
    ring(d, (150 + i * 260) * S, 430 * S, pct, col, num, nm)
caption(img, ["Slovensko", "je", "z", "nich", "najväčšie"], "najväčšie")
save(img, "B_compare.jpg")

# C: number + year badge + label pin
cam = Cam(19.6, 48.9, 700)
img = satellite(cam)
piece(img, cam, SK, flag, 26)
d = ImageDraw.Draw(img)
stroke_text(d, (W * S / 2, 300 * S), "49 035 KM²", F(ANTON, 150), sw=9)
badge(img, "1993", W - 40, 520)
gx, gy = cam(20.08, 49.17)            # Gerlachovsky stit
pin(img, "GERLACH 2 655 m", 330, 640, gx / S, gy / S - 26)
caption(img, ["najvyšší", "vrch", "celých", "Karpát"], "Karpát")
save(img, "C_number.jpg")
print("ok", sorted(os.listdir(OUT)))
