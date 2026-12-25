"""Composed thumbnail: a giant pencil eraser rubs the Salton Sea off the map; behind it only white desert, in front the sea is still there.
python3 thumb_salton.py base_salton.jpg out.jpg [eraser_x eraser_y]   (one idea: someone tries to erase this sea; words: CAN'T / ERASE IT)"""
import sys, math, os, numpy as np, cv2, cairocffi as cairo
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); W, H = 1920, 1080; PI = math.pi
f = cv2.resize(cv2.imread(sys.argv[1]), (W, H))[..., ::-1].copy(); K, CX, CY, TX, TY = 1.75, 930, 455, 1180, 540         # zoom onto the lake
f = cv2.warpAffine(f, np.float32([[K, 0, TX - CX * K], [0, K, TY - CY * K]]), (W, H), flags=cv2.INTER_CUBIC)
EX, EY = (float(sys.argv[3]), float(sys.argv[4])) if len(sys.argv) > 4 else (1180, 560)
# water mask: blue-green, darker pixels
r, g, b = [f[..., i].astype(np.float32) for i in range(3)]; lum = .3 * r + .59 * g + .11 * b
wat = np.clip((b - r - 4) / 18, 0, 1) * np.clip((150 - lum) / 40, 0, 1); wat = cv2.GaussianBlur(cv2.morphologyEx(wat, cv2.MORPH_CLOSE, np.ones((9, 9))), (0, 0), 2.5)
# erased part: everything up-left of a line through the eraser (perpendicular to the rubbing direction)
ys, xs = np.nonzero(wat > .5); mx, my = xs.mean(), ys.mean(); ev = np.linalg.eigh(np.cov(np.stack([xs - mx, ys - my])))[1][:, -1]; ev = ev if ev[0] > 0 else -ev      # the lake's long axis
pr = (xs - mx) * ev[0] + (ys - my) * ev[1]; lo, hi = np.percentile(pr, 2), np.percentile(pr, 98); u_ = lo + (hi - lo) * float(os.environ.get('ER_AT', .5))
if len(sys.argv) <= 4: EX, EY = mx + ev[0] * u_, my + ev[1] * u_
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); ang = math.atan2(ev[1], ev[0]); side = (xx - EX) * math.cos(ang) + (yy - EY) * math.sin(ang)
er = np.clip(-(side + 40) / 26, 0, 1) * wat
rng = np.random.default_rng(5); nz = cv2.GaussianBlur(rng.standard_normal((H, W)).astype(np.float32), (0, 0), 3) * 9 + cv2.GaussianBlur(rng.standard_normal((H, W)).astype(np.float32), (0, 0), 14) * 14
salt = np.dstack([232 + nz, 222 + nz, 200 + nz * .8]).clip(0, 255)
# rubbing streaks along the stroke
st = np.sin((xx * math.sin(ang) - yy * math.cos(ang)) * .09 + nz * .05) * 7
salt = (salt + st[..., None]).clip(0, 255)
f = (f * (1 - er[..., None]) + salt * er[..., None]).astype(np.uint8)
# colour punch on the rest of the sea
h = cv2.cvtColor(f, cv2.COLOR_RGB2HSV).astype(np.float32); keep = wat * (1 - er); h[..., 1] = np.clip(h[..., 1] * (1 + .9 * keep), 0, 255); h[..., 2] = np.clip(h[..., 2] * (1 + .35 * keep), 0, 255); f = cv2.cvtColor(h.astype(np.uint8), cv2.COLOR_HSV2RGB)
s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s)
def grad(x0, x1, st_): q = cairo.LinearGradient(x0, 0, x1, 0); [q.add_color_stop_rgb(p, *col) for p, col in st_]; c.set_source(q)
# eraser crumbs
for i in range(26):
    a = rng.uniform(0, 2 * PI); d = rng.uniform(60, 260); x, y = EX - 230 * math.cos(ang) + d * .5 * math.cos(a), EY - 230 * math.sin(ang) + d * .5 * math.sin(a)
    c.save(); c.translate(x, y); c.rotate(a); c.rectangle(-9 - i % 3 * 3, -5, 18 + i % 3 * 6, 10); c.set_source_rgb(.93, .55, .6); c.fill_preserve(); c.set_source_rgba(.4, .1, .15, .7); c.set_line_width(2.5); c.stroke(); c.restore()
# the eraser: a huge pink rubber block, tilted, pressing on the map, with a soft shadow
c.save(); c.translate(EX - 95 * math.cos(ang), EY - 95 * math.sin(ang)); c.rotate(ang - PI / 2 + .15); c.scale(.62, .62)
c.save(); c.translate(30, 40); c.rectangle(-150, -330, 300, 560); c.set_source_rgba(0, 0, 0, .3); c.fill(); c.restore()
c.rectangle(-150, -330, 300, 560); grad(-150, 150, [(0, (.78, .32, .42)), (.25, (1, .66, .72)), (.6, (.95, .5, .6)), (1, (.66, .22, .33))]); c.fill()
c.rectangle(-150, -330, 300, 250); grad(-150, 150, [(0, (.06, .22, .55)), (.3, (.32, .58, 1)), (.6, (.12, .36, .82)), (1, (.03, .14, .42))]); c.fill()
for k in range(3): c.rectangle(-150, -100 - k * 70, 300, 10); c.set_source_rgba(1, 1, 1, .35); c.fill()
c.set_line_width(9); c.set_source_rgb(.1, .05, .08); c.rectangle(-150, -330, 300, 560); c.stroke(); c.move_to(-150, -80); c.line_to(150, -80); c.stroke()
c.rectangle(-150, 200, 300, 30); c.set_source_rgba(.55, .25, .3, .55); c.fill()
c.restore()
s.flush(); q = np.frombuffer(s.get_data(), np.uint8).reshape(H, W, 4); al = q[..., 3:].astype(np.uint16); f = (q[..., 2::-1].astype(np.uint16) + f.astype(np.uint16) * (255 - al) // 255).clip(0, 255).astype(np.uint8)
yv = yy / H; xv = xx / W; vig = 1 - .45 * np.clip(np.hypot(xv - .5, yv - .5) - .3, 0, 1); f = (f * vig[..., None]).astype(np.uint8)
im = Image.fromarray(f)
def word(t, z, x, y, col):
    F = ImageFont.truetype(HERE + '/fonts/Montserrat-Black.ttf', z); L = Image.new('RGBA', (int(F.getlength(t)) + 120, int(z * 1.5))); ImageDraw.Draw(L).text((60, L.height / 2), t, font=F, fill=col, anchor='lm', stroke_width=z // 10, stroke_fill=(12, 12, 16)); L = L.rotate(3, expand=True, resample=Image.BICUBIC); im.paste(L, (int(x), int(y)), L)
word("CAN'T", 190, 30, 560, (255, 255, 255)); word('ERASE IT', 190, 20, 770, (255, 221, 0)); im.resize((1280, 720), Image.LANCZOS).save(sys.argv[2], quality=94)
