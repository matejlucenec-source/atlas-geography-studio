#!/usr/bin/env python3
"""ONE thumbnail style per channel (owner 2026-12-27, angry: "KAŽDÝ KANÁL MÁ MAŤ INÉ NÁHĽADOVKY, INÝ ŠTÝL, KOMPLETNE INÉ ALE SILNÉ A ÚDERNÉ").
Rules from the research (vidIQ 500 breakout thumbnails, July 2026; 1of10 '6 rules'; MrBeast team on YouTube blog) are in NAHLADOVKY.md.
Every style: ONE focal subject at least half the height, a face/emotion or hard contrast (89 % of breakouts have one of them), 1-4 words that add
to the title, readable at 150 px, nothing under YouTube's length badge / Short title (week/thumbguard.py).

  nori(...)     Naučíme sa  BRIGHT CARTOON: saturated cyan->violet gradient, Nori huge with an exaggerated face, a giant glowing object,
                            black cartoon outline, slanted Montserrat Black white + yellow key word, a fat red hand-drawn arrow.
  night(...)    nowMation   NIGHT CLOSE-UP: the scene in deep blue night, the animal extremely close, warm rim light behind it, soft shadow
                            (no sticker edge), elegant cream serif (Crimson Text) with one warm orange word, heavy vignette.
  shadow(...)   Príbehobox  SHADOW THEATRE: blazing amber paper screen, a giant pure-black silhouette, ONE red accent, cinema bars,
                            tall condensed Anton in cream.
  atlas(...)    Simply Geographic  MAP: the satellite map, black condensed words on a yellow band, a red marker ring.
  Quietly Legendary keeps ql/poster.py (red archive duotone, Abril serif, torn gold paper); 3D Versteht keeps its light studio + orange tags;
  Get New Infos keeps the paper collage of collage.py."""
import math, os, random, sys
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'week')); import thumbguard as G
F = lambda n: os.path.join(HERE, 'fonts', n)
MONT, ANTON, CRIMSON = F('Montserrat-Black.ttf'), F('Anton-Regular.ttf'), F('CrimsonText-Bold.ttf')


def crop_alpha(l):
    bb = l.split()[-1].getbbox(); return l.crop(bb) if bb else l


def fit(l, h=None, w=None):
    l = crop_alpha(l); k = (h / l.height) if h else (w / l.width); return l.resize((max(1, int(l.width * k)), max(1, int(l.height * k))), Image.LANCZOS)


def box(l, w, h):
    """fit inside w x h"""
    l = crop_alpha(l); k = min(w / l.width, h / l.height); return l.resize((max(1, int(l.width * k)), max(1, int(l.height * k))), Image.LANCZOS)


def gradient(W, H, c0, c1, cx=.5, cy=.5, r=.9):
    yy, xx = np.mgrid[0:H, 0:W]; d = np.clip(np.hypot((xx - cx * W) / W, (yy - cy * H) / H) / r, 0, 1)[..., None]
    return Image.fromarray((np.array(c0) * (1 - d) + np.array(c1) * d).astype(np.uint8))


def glow(im, x, y, r, col, a=.8):
    W, H = im.size; yy, xx = np.mgrid[0:H, 0:W]; m = (np.clip(1 - np.hypot(xx - x, yy - y) / r, 0, 1) ** 1.8 * a)[..., None]
    return Image.fromarray((np.asarray(im.convert('RGB')).astype(np.float32) * (1 - m) + np.array(col) * m).clip(0, 255).astype(np.uint8))


def vignette(im, k=.6):
    W, H = im.size; yy, xx = np.mgrid[0:H, 0:W]; r = np.hypot((xx - W / 2) / (W * .7), (yy - H / 2) / (H * .7)); v = (1 - k * np.clip(r - .4, 0, 1) ** 1.1)[..., None]
    return Image.fromarray((np.asarray(im.convert('RGB')) * v).astype(np.uint8))


def outline(im, layer, x, y, col=(14, 10, 12), e=None, anchor='mb', soft=False, shadow=True):
    """paste a layer with a cartoon outline (col) or, soft=True, only a blurred drop shadow"""
    W = im.width; e = e or max(6, W // 150); P = e * 4; a = cv2.copyMakeBorder(np.asarray(layer.split()[-1]), P, P, P, P, cv2.BORDER_CONSTANT)
    rgb = Image.new('RGBA', (layer.width + 2 * P, layer.height + 2 * P)); rgb.paste(layer, (P, P))
    ox = int(x - rgb.width / 2) if anchor[0] == 'm' else int(x) if anchor[0] == 'l' else int(x - rgb.width); oy = int(y - rgb.height + P) if anchor[1] == 'b' else int(y - rgb.height / 2)
    if shadow: im.paste((0, 0, 0), (ox + e * 2, oy + e * 3), Image.fromarray(a).filter(ImageFilter.GaussianBlur(e * 3)).point(lambda v: v * 6 // 10))
    if not soft: im.paste(col, (ox, oy), Image.fromarray(cv2.dilate(a, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * e + 1, 2 * e + 1)))))
    im.paste(rgb, (ox, oy), rgb); return im


def rim(im, layer, x, y, col=(255, 170, 70), e=None, anchor='mb'):
    """warm light that leaks around a subject (behind it)"""
    W = im.width; e = e or W // 60; P = e * 4; a = cv2.copyMakeBorder(np.asarray(layer.split()[-1]), P, P, P, P, cv2.BORDER_CONSTANT)
    g = Image.fromarray(cv2.GaussianBlur(cv2.dilate(a, np.ones((e, e), np.uint8)), (0, 0), e)); ox = int(x - (layer.width + 2 * P) / 2) if anchor[0] == 'm' else int(x - P); oy = int(y - layer.height - P) if anchor[1] == 'b' else int(y - layer.height / 2 - P)
    im.paste(col, (ox, oy), g.point(lambda v: min(255, v * 13 // 10))); return im


def _check(W, H, boxes):
    for b in boxes: assert G.free(W, H, b), f'words in the zone YouTube covers: {b}'


def text_block(im, lines, font, x, y, maxw, maxh, fill, stroke=None, sw=0, shadow=None, shear=0, align='l', lh=1.02):
    """lines: [(text, color or None)]; fits the biggest size; returns bottom y"""
    d = ImageDraw.Draw(im); size = int(maxh / len(lines) / lh)
    while size > 10 and (max(ImageFont.truetype(font, size).getlength(t) for t, _ in lines) > maxw): size -= 2
    f = ImageFont.truetype(font, size); boxes = []
    for t, col in lines:
        w = f.getlength(t); tx = x if align == 'l' else x - w / 2 if align == 'm' else x - w
        if shear:
            lay = Image.new('RGBA', (int(w + size), int(size * 1.5))); dl = ImageDraw.Draw(lay)
            if shadow: dl.text((size * .08 + size * .5 * 0, size * .12), t, font=f, fill=shadow, stroke_width=sw, stroke_fill=shadow)
            dl.text((0, 0), t, font=f, fill=col or fill, stroke_width=sw, stroke_fill=stroke)
            lay = lay.transform(lay.size, Image.AFFINE, (1, shear, -shear * lay.height * .5, 0, 1, 0), Image.BICUBIC); im.paste(lay, (int(tx), int(y)), lay)
        else:
            if shadow: d.text((tx + size * .05, y + size * .07), t, font=f, fill=shadow, stroke_width=sw, stroke_fill=shadow)
            d.text((tx, y), t, font=f, fill=col or fill, stroke_width=sw, stroke_fill=stroke)
        bb = f.getbbox(t); boxes.append((tx, y + bb[1], tx + w, y + bb[3])); y += size * lh
    _check(*im.size, boxes); return y


def arrow(im, x0, y0, x1, y1, w, col=(235, 30, 30)):
    """fat hand-drawn arrow with a white edge"""
    d = ImageDraw.Draw(im); n = 24; mx, my = (x0 + x1) / 2 - (y1 - y0) * .2, (y0 + y1) / 2 + abs(x1 - x0) * .12
    P = [((1 - t) ** 2 * x0 + 2 * (1 - t) * t * mx + t * t * x1, (1 - t) ** 2 * y0 + 2 * (1 - t) * t * my + t * t * y1) for t in [i / n for i in range(n + 1)]]
    a = math.atan2(P[-1][1] - P[-3][1], P[-1][0] - P[-3][0]); hl = w * 2.6
    head = [(x1 + math.cos(a) * w * .6, y1 + math.sin(a) * w * .6), (x1 - hl * math.cos(a - .55), y1 - hl * math.sin(a - .55)), (x1 - hl * math.cos(a + .55), y1 - hl * math.sin(a + .55))]
    for c, k in (((255, 255, 255), 1.5), (col, 1.0)):
        d.line(P[:-2], fill=c, width=int(w * k), joint='curve'); d.polygon([(px + (math.cos(a) * w * .25 if k > 1 else 0), py) for px, py in head], fill=c)
    return im


def save(im, out, size=None):
    if size: im = im.resize(size, Image.LANCZOS)
    im.convert('RGB').save(out, quality=94); f = G.faults(out); print(os.path.basename(out), 'OK' if not f else 'WRONG: ' + ', '.join(f)); return f


# ---------------------------------------------------------------- the four drawn styles
def nori(subject, host, l1, l2, out, tall=False, arrow_to=None, host_left=False, bg=((90, 220, 255), (58, 12, 163))):
    """Naučíme sa: subject = RGBA object, host = RGBA Nori (head and chest)"""
    W, H = (1080, 1920) if tall else (1920, 1080); im = gradient(W, H, *bg, cx=.6 if not tall else .5, cy=.55, r=.85)
    if not tall:
        sx, hx = (W * .6, W * .17) if host_left else (W * .43, W * .86)
        sub = box(subject, W * .58, H * .64); im = glow(im, sx, H * .7, W * .3, (255, 236, 140), .9); im = outline(im, sub, sx, H * .99, e=9)
        im = outline(im, fit(host, h=H * .8), hx, H * 1.02, e=10)
        tx = W * .035 if not host_left else W * .36
        yb = text_block(im, [(l1, None), (l2, (255, 216, 0))], MONT, tx, H * .04, W * .56, H * .4, (255, 255, 255), (12, 8, 14), 12, (12, 8, 14), shear=-.12)
        if arrow_to: arrow(im, tx + W * .01, yb + H * .05, *arrow_to, W * .016)
    else:
        sub = box(subject, W * .96, H * .44); im = glow(im, W * .5, H * .52, W * .6, (255, 236, 140), .9); im = outline(im, sub, W * .5, H * .74, e=9)
        im = outline(im, fit(host, h=H * .28), W * .5, H * 1.01, e=10)
        text_block(im, [(l1, None), (l2, (255, 216, 0))], MONT, W * .5, H * .065, W * .92, H * .26, (255, 255, 255), (12, 8, 14), 12, (12, 8, 14), shear=-.12, align='m')
    return save(vignette(im, .3), out, None if tall else (1280, 720))


def night(scene, subject, l1, hot, out, tall=False, second=None, rimcol=(255, 160, 60)):
    """nowMation: scene = RGB picture behind (made dark blue), subject = RGBA animal (very close), hot = the one warm word"""
    W, H = (1080, 1920) if tall else (1920, 1080); s = scene.convert('RGB').resize((W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(W / 300))
    a = np.asarray(s).astype(np.float32) / 255; lum = a.mean(axis=2, keepdims=True); im = Image.fromarray(((np.array([8, 22, 48]) * (1 - lum) + np.array([40, 110, 150]) * lum) * .85).astype(np.uint8))
    if not tall:
        sub = box(subject, W * .58, H * 1.1); x, y = W * .7, H * 1.08; im = glow(im, x, H * .45, W * .4, rimcol, .55); im = rim(im, sub, x, y, rimcol); im = outline(im, sub, x, y, soft=True)
        if second is not None: s2 = fit(second, h=H * .36); im = rim(im, s2, W * .93, H * .5, (120, 200, 255)); im = outline(im, s2, W * .93, H * .5, soft=True)
        im = vignette(im, .75); text_block(im, [(l1, (250, 240, 222)), (hot, (255, 150, 40))], CRIMSON, W * .04, H * .22, W * .38, H * .56, (250, 240, 222), (6, 10, 20), 4, (0, 0, 0))
    else:
        sub = box(subject, W * .98, H * .58); x, y = W * .5, H * .99; im = glow(im, x, H * .62, W * .7, rimcol, .55); im = rim(im, sub, x, y, rimcol); im = outline(im, sub, x, y, soft=True)
        if second is not None: s2 = box(second, W * .5, H * .14); im = outline(im, s2, W * .74, H * .44, soft=True)
        im = vignette(im, .75); text_block(im, [(l1, (250, 240, 222)), (hot, (255, 150, 40))], CRIMSON, W * .5, H * .08, W * .9, H * .24, (250, 240, 222), (6, 10, 20), 4, (0, 0, 0), align='m')
    return save(im, out, None if tall else (1280, 720))


def silhouette(layer, keep_red=True):
    """pure black cut-out; strongly red pixels stay red (the one accent)"""
    a = np.asarray(layer.convert('RGBA')).copy(); r, g, b = a[..., 0].astype(int), a[..., 1].astype(int), a[..., 2].astype(int)
    red = (r > 150) & (r > g * 1.8) & (r > b * 1.8) if keep_red else np.zeros(r.shape, bool); a[..., :3][~red] = (8, 4, 4); a[..., :3][red] = (230, 30, 30); return Image.fromarray(a)


def shadow(subject, l1, l2, out, tall=False):
    """Príbehobox: subject = RGBA (turned into a black silhouette, red stays as the accent)"""
    W, H = (1080, 1920) if tall else (1920, 1080); im = gradient(W, H, (255, 196, 80), (60, 12, 0), cx=.62 if not tall else .5, cy=.5, r=.75)
    tex = Image.effect_noise((W, H), 22).convert('RGB'); im = Image.blend(im, Image.composite(tex, im, tex.convert('L')), .08)
    sub = silhouette(subject); sub = fit(sub, h=H * .95) if not tall else fit(sub, w=W * .9); im.paste(sub, (int(W * (.6 if not tall else .5) - sub.width / 2), int(H * (1.0 if not tall else .97) - sub.height)), sub)
    d = ImageDraw.Draw(im); bar = H * (.07 if not tall else .035); d.rectangle([0, 0, W, bar], fill=(0, 0, 0)); d.rectangle([0, H - bar, W, H], fill=(0, 0, 0))
    if not tall: text_block(im, [(l1, (255, 244, 220)), (l2, (255, 60, 40))], ANTON, W * .04, H * .12, W * .4, H * .62, (255, 244, 220), (0, 0, 0), 6, (0, 0, 0))
    else: text_block(im, [(l1, (255, 244, 220)), (l2, (255, 60, 40))], ANTON, W * .5, H * .07, W * .9, H * .24, (255, 244, 220), (0, 0, 0), 6, (0, 0, 0), align='m')
    return save(vignette(im, .5), out, None if tall else (1280, 720))


def atlas(mapimg, l1, l2, out, ring=None, tall=False):
    """Simply Geographic: mapimg = RGB satellite/globe picture, ring = (x, y, r) as fractions"""
    W, H = (1080, 1920) if tall else (1920, 1080); im = mapimg.convert('RGB').resize((W, H), Image.LANCZOS); d = ImageDraw.Draw(im)
    if ring:
        x, y, r = ring[0] * W, ring[1] * H, ring[2] * W
        for k, c in ((1.0, (255, 255, 255)), (.8, (230, 20, 20))): d.arc([x - r, y - r * .8, x + r, y + r * .8], 200, 560, fill=c, width=int(W * .014 * k / .8 if k < 1 else W * .02))
    f = ImageFont.truetype(ANTON, 10); lines = [l1, l2]; maxw = W * (.46 if not tall else .9); size = int(H * (.17 if not tall else .085))
    while size > 10 and max(ImageFont.truetype(ANTON, size).getlength(t) for t in lines) > maxw: size -= 2
    f = ImageFont.truetype(ANTON, size); y = H * (.08 if not tall else .07); boxes = []
    for i, t in enumerate(lines):
        w = f.getlength(t); x = W * .04 if not tall else (W - w) / 2; bb = f.getbbox(t); pad = size * .12
        d.rectangle([x - pad, y + bb[1] - pad, x + w + pad, y + bb[3] + pad], fill=(255, 214, 0) if i else (12, 12, 12)); d.text((x, y), t, font=f, fill=(12, 12, 12) if i else (255, 214, 0)); boxes.append((x, y + bb[1], x + w, y + bb[3])); y += (bb[3] - bb[1]) + pad * 3.2
    _check(W, H, boxes); return save(vignette(im, .25), out, None if tall else (1280, 720))


ARCHIVO = F('ArchivoBlack-Regular.ttf')


def blueprint(render, l1, plate, out, tall=False, dim=None, panel=True):
    """3D Versteht: render = RGB 3D frame (the subject); teal/orange grade, a blueprint grid panel behind the words, white Archivo word +
    the key word on an ORANGE LABEL PLATE with hazard stripes, an orange dimension arrow dim = (x, y0, y1, label) in fractions"""
    W, H = (1080, 1920) if tall else (1920, 1080); im = render.convert('RGB').resize((W, H), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32) / 255; lum = a.mean(axis=2, keepdims=True); teal, orange = np.array([.05, .32, .38]), np.array([1.0, .62, .25])
    g = a * .62 + (teal * (1 - lum) + orange * lum) * .38; g = np.clip((g - .5) * 1.22 + .5, 0, 1); im = Image.fromarray((g * 255).astype(np.uint8))
    d = ImageDraw.Draw(im, 'RGBA')
    if panel:
        px1 = W * .47 if not tall else W; py1 = H if not tall else H * .33; m = Image.new('L', (W, H)); ImageDraw.Draw(m).rectangle([0, 0, px1, py1], fill=225)
        im.paste((6, 44, 58), (0, 0), m.filter(ImageFilter.GaussianBlur(W / 40))); d = ImageDraw.Draw(im, 'RGBA'); st = W / 24
        for k in range(int(max(W, H) / st) + 1):
            c = (120, 220, 235, 70 if k % 4 else 120); d.line([(k * st, 0), (k * st, py1 - W / 60)], fill=c, width=1 if k % 4 else 2) if k * st < px1 - W / 60 else None
            d.line([(0, k * st), (px1 - W / 60, k * st)], fill=c, width=1 if k % 4 else 2) if k * st < py1 - W / 60 else None
    if dim:
        x, y0, y1, lab = dim[0] * W, dim[1] * H, dim[2] * H, dim[3]; wd = int(W * .008); OR = (255, 128, 20)
        for c, ww in (((10, 10, 10), wd + 8), (OR, wd)):
            d.line([(x, y0), (x, y1)], fill=c, width=ww); d.line([(x - W * .03, y0), (x + W * .03, y0)], fill=c, width=ww)
            hl = W * .045; d.polygon([(x, y1 - hl * .2), (x - hl * .55, y1 + hl), (x + hl * .55, y1 + hl)], fill=c) if ww == wd else d.polygon([(x, y1 - hl * .35), (x - hl * .7, y1 + hl * 1.1), (x + hl * .7, y1 + hl * 1.1)], fill=c)
        if lab:
            f = ImageFont.truetype(ARCHIVO, int(W * .045)); tw = f.getlength(lab); tx, ty = x + W * .025, (y0 + y1) / 2
            d.rectangle([tx - 10, ty - W * .03, tx + tw + 10, ty + W * .03], fill=(10, 10, 10)); d.text((tx, ty), lab, font=f, fill=OR, anchor='lm'); _check(W, H, [(tx, ty - W * .03, tx + tw, ty + W * .03)])
    # words: l1 white, then the orange plate
    maxw = W * (.42 if not tall else .9); x0 = W * .04 if not tall else W * .05; size = int(H * (.2 if not tall else .085))
    while size > 10 and ImageFont.truetype(ARCHIVO, size).getlength(l1) > maxw: size -= 2
    f1 = ImageFont.truetype(ARCHIVO, size); y = H * (.12 if not tall else .07); bb = f1.getbbox(l1)
    if tall: x0 = (W - f1.getlength(l1)) / 2
    d.text((x0 + size * .05, y + size * .06), l1, font=f1, fill=(0, 0, 0, 200)); d.text((x0, y), l1, font=f1, fill=(255, 255, 255)); boxes = [(x0, y + bb[1], x0 + f1.getlength(l1), y + bb[3])]
    y += bb[3] + size * .22; s2 = size
    while s2 > 10 and ImageFont.truetype(ARCHIVO, s2).getlength(plate) + s2 * 1.1 > maxw: s2 -= 2
    f2 = ImageFont.truetype(ARCHIVO, s2); b2 = f2.getbbox(plate); pw = f2.getlength(plate) + s2 * 1.0; ph = (b2[3] - b2[1]) + s2 * .4
    px = x0 if not tall else (W - pw) / 2; plate_im = Image.new('RGBA', (int(pw), int(ph)), (255, 128, 20, 255)); dp = ImageDraw.Draw(plate_im); hz = s2 * .45
    for k in range(-2, 6): dp.polygon([(k * hz * .7, ph), (k * hz * .7 + hz * .35, ph), (k * hz * .7 + hz * .35 + ph * .5, 0), (k * hz * .7 + ph * .5, 0)], fill=(14, 14, 14)) if k * hz * .7 < hz * 1.0 else None
    dp.rectangle([0, 0, pw - 1, ph - 1], outline=(14, 14, 14), width=max(4, s2 // 14)); dp.text((s2 * .75, ph / 2), plate, font=f2, fill=(14, 14, 14), anchor='lm')
    plate_im = plate_im.rotate(2.5, expand=True, resample=Image.BICUBIC); sh = Image.new('L', im.size); sh.paste(plate_im.split()[-1].point(lambda v: v * 6 // 10), (int(px + 12), int(y + 16)))
    im.paste((0, 0, 0), (0, 0), sh.filter(ImageFilter.GaussianBlur(10))); im.paste(plate_im, (int(px), int(y)), plate_im); boxes.append((px, y, px + plate_im.width, y + plate_im.height))
    _check(W, H, boxes); return save(vignette(im, .35), out, None if tall else (1280, 720))
