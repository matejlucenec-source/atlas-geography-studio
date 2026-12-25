"""Composed thumbnail: a giant bath plug is pulled out of Gibraltar and the sea is gone. python3 thumb_med.py base_b.jpg out.jpg"""
import sys, math, numpy as np, cv2, cairocffi as cairo
from PIL import Image, ImageDraw, ImageFont
import os
HERE = os.path.dirname(os.path.abspath(__file__)); W, H = 1920, 1080; PI = math.pi
def ell(c, x, y, a, b): c.save(); c.translate(x, y); c.scale(a, b); c.new_sub_path(); c.arc(0, 0, 1, 0, 2 * PI); c.restore()
def grad(c, x0, x1, st): g = cairo.LinearGradient(x0, 0, x1, 0); [g.add_color_stop_rgb(p, *q) for p, q in st]; c.set_source(g)
f = cv2.imread(sys.argv[1])[..., ::-1]; k = 1.3; ox, oy = float(sys.argv[3]) if len(sys.argv) > 3 else 40, float(sys.argv[4]) if len(sys.argv) > 4 else 120
f = cv2.warpAffine(f, np.float32([[k, 0, -ox], [0, k, -oy]]), (W, H), flags=cv2.INTER_CUBIC)
h = cv2.cvtColor(f, cv2.COLOR_RGB2HSV).astype(np.float32); y_ = np.mgrid[0:H, 0:W][0] / H; m = np.clip((34 - h[..., 0]) / 8, 0, 1) * np.clip((h[..., 2] - 130) / 50, 0, 1) * np.clip((h[..., 1] - 25) / 30, 0, 1); m = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 5)
h[..., 1] = np.clip(h[..., 1] * (1.2 + .35 * m), 0, 255); h[..., 2] *= 1 - .24 * m * np.clip((y_ - .3) / .4, 0, 1); f = cv2.cvtColor(h.clip(0, 255).astype(np.uint8), cv2.COLOR_HSV2RGB)
GX, GY = float(sys.argv[5]) if len(sys.argv) > 5 else 190, float(sys.argv[6]) if len(sys.argv) > 6 else 640
s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s)
# hole with swirling water
for i in range(16): u = i / 15; ell(c, GX, GY + u * 16, 215 * (1 - u * .62), 92 * (1 - u * .62)); c.set_source_rgba(.02 + .1 * (1 - u), .1 + .42 * (1 - u), .28 + .62 * (1 - u), 1); c.fill()
ell(c, GX, GY + 16, 84, 34); c.set_source_rgb(0, .01, .04); c.fill(); c.set_line_cap(cairo.LINE_CAP_ROUND)
for j in range(5):
    c.new_path()
    for i in range(60): a = j * 1.26 + i * .085; r = 1 - i / 75; (c.line_to if i else c.move_to)(GX + 212 * r * math.cos(a), GY + 16 * (1 - r) + 90 * r * math.sin(a))
    c.set_source_rgba(1, 1, 1, .75); c.set_line_width(6); c.stroke()
# plug: a red rubber stopper, tilted, with a chain
c.save(); c.translate(GX + 175, GY - 235); c.rotate(.2); ell(c, 14, 150, 170, 40); c.set_source_rgba(0, 0, 0, .28); c.fill()
c.move_to(-150, -20); c.line_to(-108, 118); c.curve_to(-80, 160, 80, 160, 108, 118); c.line_to(150, -20); c.close_path(); grad(c, -150, 150, [(0, (.62, .04, .05)), (.3, (1, .27, .2)), (.6, (.88, .09, .08)), (1, (.45, .01, .03))]); c.fill()
c.rectangle(-196, -62, 392, 46); grad(c, -196, 196, [(0, (.6, .03, .05)), (.3, (1, .36, .28)), (.6, (.9, .1, .09)), (1, (.42, .01, .03))]); c.fill(); ell(c, 0, -16, 196, 44); c.fill(); ell(c, 0, -62, 196, 48); grad(c, -196, 196, [(0, (.85, .1, .1)), (.4, (1, .45, .36)), (1, (.75, .06, .07))]); c.fill(); ell(c, 0, -64, 150, 33); c.set_source_rgba(.5, 0, .02, .35); c.fill()
for lw, col in ((24, (.25, .27, .3)), (12, (.92, .94, .97))): c.set_line_width(lw); c.set_source_rgb(*col); c.new_path(); c.arc(0, -92, 34, PI * .95, PI * 2.05); c.stroke()
c.restore()
x, y = GX + 175 + 24, GY - 235 - 128
for i in range(12):
    c.save(); c.translate(x + i * 26, y - i * 47); c.rotate(.5); 
    for lw, col in ((19, (.2, .22, .26)), (10, (.93, .95, .98))): c.set_line_width(lw); c.set_source_rgb(*col); ell(c, 0, 0, 16 if i % 2 else 7, 28); c.stroke()
    c.restore()
for i in range(16): a = i * 1.9; ell(c, GX + 130 + 120 * math.cos(a), GY - 40 - 46 * abs(math.sin(a * 1.3)), 9 + i % 4 * 3, 12 + i % 4 * 4); c.set_source_rgba(.35, .75, 1, .95); c.fill_preserve(); c.set_source_rgba(1, 1, 1, .8); c.set_line_width(3); c.stroke()
s.flush(); q = np.frombuffer(s.get_data(), np.uint8).reshape(H, W, 4); al = q[..., 3:].astype(np.uint16); f = (q[..., 2::-1].astype(np.uint16) + f.astype(np.uint16) * (255 - al) // 255).clip(0, 255).astype(np.uint8)
im = Image.fromarray(f); d = ImageDraw.Draw(im)
def word(t, z, x, y, col):
    F = ImageFont.truetype(HERE + '/fonts/Montserrat-Black.ttf', z); L = Image.new('RGBA', (int(F.getlength(t)) + 120, int(z * 1.5))); ImageDraw.Draw(L).text((60, L.height / 2), t, font=F, fill=col, anchor='lm', stroke_width=z // 11, stroke_fill=(12, 12, 16)); L = L.rotate(3, expand=True, resample=Image.BICUBIC); im.paste(L, (int(x), int(y)), L)
word('WHERE IS', 150, 760, 610, (255, 255, 255)); word('THE SEA?', 222, 690, 735, (255, 221, 0)); im.resize((1280, 720), Image.LANCZOS).save(sys.argv[2], quality=94)
