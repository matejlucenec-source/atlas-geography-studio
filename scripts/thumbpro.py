#!/usr/bin/env python3
"""Thumbnails v3 (owner 2026-12-24: "superácke náhľadovky, ale pre každý kanál iný štýl"). Guide: NAHLADOVKY.md
    compose(img, text, style, **opt) -> PIL image      text: '|' = new line, *word* = the punch word
Styles (each channel is recognisable without its name):
  wow    Get New Infos / Naučíme sa: bright photo, tilted fat white+yellow words, Nori sticker reacting, red arrow
  story  nowMation / Príbehobox: dark cartoon close-up of ONE face, serif words, one red word
  map    ATLAS: satellite map, tall condensed words, red marker circle, thin tag label
  legend Quietly Legendary: black-white archive photo, gold serif on a torn red strip, date stamp
  build  3D 'how it's made': light studio, black/white/orange label boxes, pointer line"""
import math, os, random, sys
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__)); F = lambda n: os.path.join(HERE, 'fonts', n)
MONT, ANTON, SERIF, ABRIL, BLOCK = F('Montserrat-Black.ttf'), F('Anton-Regular.ttf'), F('CrimsonText-Bold.ttf'), F('AbrilFatface-Regular.ttf'), F('ArchivoBlack-Regular.ttf')
RED, YEL, WHITE, INK, ORANGE, GOLD = (235, 28, 36), (255, 222, 0), (255, 255, 255), (12, 12, 16), (255, 122, 0), (246, 205, 120)


def cover(im, W, H, fx=0.5, fy=0.5):
    im = im.convert('RGB'); k = max(W / im.width, H / im.height); im = im.resize((math.ceil(im.width * k), math.ceil(im.height * k)), Image.LANCZOS)
    x, y = int((im.width - W) * fx), int((im.height - H) * fy); return im.crop((x, y, x + W, y + H))


def parse(text): return [[(w.strip('*'), w.startswith('*')) for w in l.split()] for l in text.split('|') if l.strip()]
def width(line, f, sp): return sum(f.getlength(w) for w, _ in line) + sp * (len(line) - 1)


def fit(lines, path, box_w, box_h, top, lead):
    s = top
    while s > 40:
        f = ImageFont.truetype(path, s)
        if all(width(l, f, s * .24) <= box_w for l in lines) and len(lines) * s * lead <= box_h: break
        s -= 4
    return ImageFont.truetype(path, s), s


def side_dark(im, left, tall, amount, reach=.62):
    W, H = im.size; g = Image.new('L', (256, 1)) if not tall else Image.new('L', (1, 256))
    for i in range(256):
        u = i / 255 if left or tall else 1 - i / 255; g.putpixel((i, 0) if not tall else (0, i), int(255 * amount * max(0, 1 - u / reach) ** .8))
    return Image.composite(Image.new('RGB', im.size, (4, 5, 12)), im, g.resize(im.size))


def arrow(im, p0, p1, w, col=RED, bend=.25):
    """fat curved arrow with a white edge, drawn at 2x"""
    S = 2; L = Image.new('RGBA', (im.width * S, im.height * S)); d = ImageDraw.Draw(L)
    (x0, y0), (x1, y1) = [(a * S, b * S) for a, b in (p0, p1)]; w *= S
    mx, my = (x0 + x1) / 2 - (y1 - y0) * bend, (y0 + y1) / 2 + (x1 - x0) * bend
    pts = [((1 - t) ** 2 * x0 + 2 * t * (1 - t) * mx + t * t * x1, (1 - t) ** 2 * y0 + 2 * t * (1 - t) * my + t * t * y1) for t in [i / 40 for i in range(41)]]
    ang = math.atan2(y1 - pts[33][1], x1 - pts[33][0]); hl = w * 2.6; bx, by = x1 - math.cos(ang) * hl, y1 - math.sin(ang) * hl
    body = [p for p in pts if (p[0] - x1) ** 2 + (p[1] - y1) ** 2 > (hl * .8) ** 2] + [(bx, by)]
    for extra, c in ((w * .55, WHITE), (0, col)):
        for i, a in enumerate(body[:-1]):
            b = body[i + 1]; ww = (w * (.55 + .45 * i / len(body)) + extra); d.line([a, b], fill=c, width=int(ww)); d.ellipse([b[0] - ww / 2, b[1] - ww / 2, b[0] + ww / 2, b[1] + ww / 2], fill=c)
        e = extra * .9; tip = (x1 + math.cos(ang) * e, y1 + math.sin(ang) * e); hw = w * 1.5 + e * .9; b2 = (bx - math.cos(ang) * e * .5, by - math.sin(ang) * e * .5)
        d.polygon([tip, (b2[0] - math.sin(ang) * hw, b2[1] + math.cos(ang) * hw), (b2[0] + math.sin(ang) * hw, b2[1] - math.cos(ang) * hw)], fill=c)
    L = L.resize(im.size, Image.LANCZOS); im.paste((0, 0, 0), (6, 9), L.split()[3].filter(ImageFilter.GaussianBlur(7)).point(lambda v: v * 6 // 10)); im.paste(L, (0, 0), L)


def wow(im, text, nori='wow', target=None, flip=False, **k):
    W, H = im.size; tall = H > W
    im = ImageEnhance.Color(im).enhance(1.22); im = ImageEnhance.Contrast(im).enhance(1.1)
    im = side_dark(im, True, tall, .42 if not tall else .55, .55)
    lines = parse(text.upper()); f, s = fit(lines, MONT, W * (.86 if tall else .53), H * (.3 if tall else .4), int(W * (.2 if tall else .15)), 1.0)
    L = Image.new('RGBA', (W, H)); d = ImageDraw.Draw(L); y = H * (.09 if tall else .06)
    for l in lines:
        x = (W - width(l, f, s * .24)) / 2 if tall else W * .04
        for w, hl in l:
            d.text((x + s * .05, y + s * .07), w, font=f, fill=INK, stroke_width=int(s * .1), stroke_fill=INK)
            d.text((x, y), w, font=f, fill=YEL if hl else WHITE, stroke_width=int(s * .085), stroke_fill=INK); x += f.getlength(w) + s * .24
        y += s * 1.02
    L = L.rotate(3 if not tall else 2.5, Image.BICUBIC, center=(W * .3, H * .3)); im.paste(L, (0, 0), L)
    n = Image.open(os.path.join(HERE, 'thumbassets', f'nori_{nori}.png')); nh = int(H * (.27 if tall else .56)); n = n.resize((int(n.width * nh / n.height), nh), Image.LANCZOS)
    nx, ny = int(-n.width * .06), H - nh + int(nh * .16); 
    if tall: ny -= int(H * .1)
    sh = Image.new('L', (W, H)); sh.paste(n.split()[3], (nx + 10, ny + 8)); im.paste((0, 0, 0), (0, 0), sh.filter(ImageFilter.GaussianBlur(12)).point(lambda v: v // 2))
    im.paste(n, (nx, ny), n)
    if target: arrow(im, (nx + n.width * 1.02, ny + nh * .42), (W * target[0], H * target[1]), W * (.028 if tall else .02), bend=-.22)
    return im


def story(im, text, **k):
    W, H = im.size; tall = H > W; im = ImageEnhance.Contrast(ImageEnhance.Color(im).enhance(1.08)).enhance(1.08)
    im = side_dark(im, True, tall, .8, .5); lines = parse(text)
    f, s = fit(lines, SERIF, W * (.88 if tall else .5), H * (.32 if tall else .8), int(W * (.24 if tall else .165)), .92); d = ImageDraw.Draw(im)
    y = H * .08 if tall else H * .47 - len(lines) * s * .46
    for l in lines:
        x = (W - width(l, f, s * .22)) / 2 if tall else W * .045
        for w, hl in l:
            d.text((x + 4, y + 6), w, font=f, fill=(0, 0, 0), stroke_width=int(s * .03), stroke_fill=(0, 0, 0)); d.text((x, y), w, font=f, fill=(255, 52, 44) if hl else (250, 243, 228)); x += f.getlength(w) + s * .22
        y += s * .92
    return im


def map_(im, text, target=None, tag='', left=True, r=.13, **k):
    W, H = im.size; tall = H > W; im = ImageEnhance.Contrast(ImageEnhance.Color(im).enhance(1.25)).enhance(1.12); im = side_dark(im, left, tall, .72, .6)
    lines = parse(text.upper()); f, s = fit(lines, ANTON, W * (.88 if tall else .46), H * (.32 if tall else .78), int(W * (.26 if tall else .2)), 1.12); d = ImageDraw.Draw(im)
    if target:                                                       # red marker circle, drawn by hand (two uneven rounds)
        S = 2; L = Image.new('RGBA', (W * S, H * S)); q = ImageDraw.Draw(L); cx, cy = target[0] * W * S, target[1] * H * S; R = r * W * S
        rd = random.Random(4); pts = []
        for i in range(0, 1600):
            a = i / 720 * math.pi - .6; rr = R * (1 + .03 * math.sin(a * 1.7) + .00005 * i); pts.append((cx + rr * math.cos(a) * 1.12, cy + rr * math.sin(a) * .92))
        for wd, c in ((W * .02 * S, WHITE), (W * .012 * S, RED)):
            for px, py in pts: q.ellipse([px - wd / 2, py - wd / 2, px + wd / 2, py + wd / 2], fill=c)
        L = L.resize((W, H), Image.LANCZOS); im.paste((0, 0, 0), (4, 6), L.split()[3].filter(ImageFilter.GaussianBlur(6)).point(lambda v: v // 2)); im.paste(L, (0, 0), L)
    y = H * .07 if tall else H * .5 - len(lines) * s * .6
    for l in lines:
        lw = width(l, f, s * .22); x = (W - lw) / 2 if tall else (W * .045 if left else W * .955 - lw)
        if any(h for _, h in l): d.rectangle([x - s * .1, y + s * .12, x + lw + s * .1, y + s * 1.22], fill=(255, 226, 0))
        for w, hl in l: d.text((x, y), w, font=f, fill=INK if hl else WHITE, stroke_width=0 if hl else int(s * .045), stroke_fill=(6, 10, 24)); x += f.getlength(w) + s * .22
        y += s * 1.14
    if tag and target:
        ft = ImageFont.truetype(ANTON, int(W * .036)); tw = ft.getlength(tag); tx, ty = target[0] * W - tw / 2, (target[1] + r * 1.75 + .03) * H
        d.rectangle([tx - 14, ty - 4, tx + tw + 14, ty + W * .036 * 1.45], fill=WHITE); d.text((tx, ty), tag, font=ft, fill=INK)
    return im


def legend(im, text, stamp='', **k):
    W, H = im.size; tall = H > W; g = ImageOps.autocontrast(ImageOps.grayscale(im), cutoff=1); im = ImageOps.colorize(g, (6, 6, 9), (255, 250, 238), mid=(118, 114, 108))
    im = ImageEnhance.Contrast(im).enhance(1.15); v = Image.new('L', (W, H)); vd = ImageDraw.Draw(v)
    for i in range(H): vd.line([(0, i), (W, i)], fill=int(225 * max(0, (i / H - .42) / .58) ** 1.1))
    im = Image.composite(Image.new('RGB', im.size, (5, 5, 8)), im, v); lines = parse(text.upper())
    plain, punch = [[w for w in l if not w[1]] for l in lines], [w for l in lines for w in l if w[1]]
    l1 = [w for l in plain for w in l]; d = ImageDraw.Draw(im)
    f2, s2 = fit([punch], ABRIL, W * .82, H * .26, int(W * (.2 if tall else .15)), 1.0); f1, s1 = fit([l1], ABRIL, W * .88, H * .16, int(W * (.12 if tall else .075)), 1.0)
    yb = H * (.86 if tall else .93); w2 = width(punch, f2, s2 * .24); x2 = (W - w2) / 2 if tall else W * .055; y2 = yb - s2 * 1.2
    rd = random.Random(7); top = [(x2 - s2 * .25 + i * (w2 + s2 * .5) / 24, y2 + rd.uniform(0, s2 * .07)) for i in range(25)]; bot = [(px, yb + rd.uniform(-s2 * .07, 0) + s2 * .1) for px, _ in reversed(top)]
    d.polygon([(a + 6, b + 9) for a, b in top + bot], fill=(0, 0, 0)); d.polygon(top + bot, fill=(196, 22, 28)); x = x2
    for w, _ in punch: d.text((x, y2 - s2 * .1), w, font=f2, fill=(255, 246, 226)); x += f2.getlength(w) + s2 * .24
    x = (W - width(l1, f1, s1 * .24)) / 2 if tall else W * .045
    for w, _ in l1: d.text((x, y2 - s1 * 1.35), w, font=f1, fill=GOLD, stroke_width=int(s1 * .04), stroke_fill=(5, 5, 8)); x += f1.getlength(w) + s1 * .24
    if stamp:
        fs = ImageFont.truetype(BLOCK, int(W * (.045 if tall else .03))); tw = fs.getlength(stamp); S = Image.new('RGBA', (int(tw + 50), int(W * .07))); q = ImageDraw.Draw(S)
        q.rectangle([3, 3, S.width - 4, S.height - 4], outline=GOLD, width=5, fill=(8, 8, 10, 215)); q.text((25, S.height / 2), stamp, font=fs, fill=GOLD, anchor='lm'); S = S.rotate(3, Image.BICUBIC, expand=True); im.paste(S, (int(W * .035), int(H * .045)), S)
    return im


def build(im, text, target=None, **k):
    W, H = im.size; tall = H > W; im = ImageEnhance.Contrast(ImageEnhance.Color(im).enhance(1.3)).enhance(1.1); lines = parse(text.upper())
    f, s = fit(lines, BLOCK, W * (.8 if tall else .44), H * (.3 if tall else .6), int(W * (.14 if tall else .1)), 1.4); d = ImageDraw.Draw(im); y = H * .09 if tall else H * .5 - len(lines) * s * .7; last = None
    for l in lines:
        x = W * .055; x1 = x + width(l, f, s * .28); hl = any(h for _, h in l); d.rectangle([x - s * .2 + 7, y + 7, x1 + s * .2 + 7, y + s * 1.24 + 7], fill=(150, 150, 155))
        d.rectangle([x - s * .2, y, x1 + s * .2, y + s * 1.24], fill=ORANGE if hl else INK)
        for w, h in l: d.text((x, y + s * .02), w, font=f, fill=WHITE); x += f.getlength(w) + s * .28
        last = (x1 + s * .2, y + s * .62) if hl or last is None else last; y += s * 1.4
    if target:
        px, py = target[0] * W, target[1] * H; mx = (last[0] + px) / 2; w_ = max(6, int(s * .07)); d.line([last, (mx, last[1]), (px, py)], fill=ORANGE, width=w_, joint='curve'); r = s * .2; d.ellipse([px - r, py - r, px + r, py + r], fill=ORANGE, outline=WHITE, width=w_)
    return im


STYLES = {'wow': wow, 'story': story, 'map': map_, 'legend': legend, 'build': build}
def compose(img, text, style, size=(1280, 720), fx=.5, fy=.5, **o): return STYLES[style](cover(img, *size, fx, fy), text, **o)


# ----------------------------------------------------------------------------- automatic: picture + words + check
LOOK = {'wow': ('Photorealistic, vivid saturated colours, crisp daylight, absurdly large scale, one gigantic main subject filling the RIGHT half, the left third calm and simple',
                'shock through a real thing seen at an impossible size or in an impossible place'),
        'story': ('Bold 2D cartoon illustration with thick dark outlines, dark warm background, one warm light cone from above, extreme close-up of ONE character whose face fills the right half, huge expressive eyes, strong emotion, empty dark area on the left',
                  'the emotion of the main character at the worst or strangest moment of the story'),
        'build': ('Clean bright 3D render, cutaway sliced open to show the inside, orange, blue and red colour-coded parts, plain light grey studio background, object on the right, empty space on the left',
                  'the hidden inside of an everyday thing')}


def gemini(parts, tries=('gemini-flash-latest', 'gemini-flash-lite-latest', 'gemini-pro-latest', 'gemini-flash-latest')):
    import json, time, urllib.request
    key = os.environ.get('GEMINI_API_KEY', '')
    for m in tries if key else ():
        try:
            r = urllib.request.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent',
                json.dumps({'contents': [{'parts': parts}], 'generationConfig': {'responseMimeType': 'application/json'}}).encode(), {'Content-Type': 'application/json', 'x-goog-api-key': key})
            j = json.loads(json.load(urllib.request.urlopen(r, timeout=90))['candidates'][0]['content']['parts'][0]['text']); return j[0] if isinstance(j, list) else j
        except Exception as e: print('gemini', m, str(e)[:100]); time.sleep(5)
    return {}


def plan(titles, ctx, style):
    look, idea = LOOK[style]
    return gemini([{'text': f"""You design YouTube thumbnails that strangers click. Video titles: {titles}. What the video says: {ctx[:1800]}
PICTURE: one single idea a stranger understands in half a second; {idea}. It must show exactly the subject of the video and must not promise anything the video does not deliver.
WORDS: 2-4 short words that a friend would shout when seeing the picture. They ask or react to the picture ("WHO LIFTS *THIS?*", "Who are *you?*", "THEY SHOULD BE *SHOOTING*", "NOBODY LIVES *HERE?*"). Never repeat the title, never a topic label, never 'explained', 'secret', 'shocking', 'you won't believe'. True for this video. Put '|' between lines (max 3 lines, max 11 characters per line) and *stars* around the ONE punch word (the last one).
Slovak words are written fresh the way a Slovak would say them, simple, correct grammar, with diacritics, not translated word for word.
Think of 6 ideas, choose the one with the strongest curiosity. Return JSON: {{"prompt": "English description of the picture, 40-70 words, no text in the picture", "en": "WORDS", "sk": "WORDS", "nori": "wow|sad|smug|happy"}}"""}])


def judge(ims, what):
    import base64, io
    parts = [{'text': f'These are {len(ims)} candidate pictures (numbered from 0) for a YouTube thumbnail about: {what}. They are shown at phone size. Reject pictures with deformed people or objects, readable fake text, a wrong subject, or a subject you cannot recognise at once. '
              'Return JSON {"best": index or -1 when all are bad, "second": index or -1, "x": 0-1, "y": 0-1} where x,y is the exact point in the best picture an arrow should point at (the most surprising detail of the main subject).'}]
    for im in ims:
        b = io.BytesIO(); t = im.copy(); t.thumbnail((480, 480)); t.save(b, 'JPEG'); parts += [{'inline_data': {'mime_type': 'image/jpeg', 'data': base64.b64encode(b.getvalue()).decode()}}]
    return gemini(parts)


def good_words(t):
    ls = [l for l in t.split('|') if l.strip()]; n = len(t.replace('|', ' ').split())
    return bool(ls) and len(ls) <= 3 and n <= 5 and max(len(l.replace('*', '')) for l in ls) <= 16


def star(t): return t if '*' in t else ' '.join(t.split(' ')[:-1] + ['*' + t.split(' ')[-1] + '*']) if '|' not in t.split(' ')[-1] else '|'.join(t.split('|')[:-1] + ['*' + t.split('|')[-1] + '*'])


def run_dir(d, style):
    """every <slug>_<lang>_thumb.jpg in the folder gets the channel's own look; hand-written item key 'thumb3' wins over Gemini"""
    import glob, re, thumbgen, topics
    raw = topics._raw(); groups = {}
    for f in sorted(glob.glob(os.path.join(d, '*_thumb.jpg'))):
        m = re.match(r'(.+)_(en|sk|de)_thumb', os.path.basename(f))
        if m: groups.setdefault(m.group(1), {})[m.group(2)] = f
    rd = lambda s, l, k: open(p, encoding='utf-8').read().strip() if os.path.exists(p := os.path.join(d, f'{s}_{l}_{k}.txt')) else ''
    for slug, files in groups.items():
        hand = next((v['thumb3'] for (b, s), v in raw.items() if s == slug and v.get('thumb3')), {})
        titles = ' / '.join(rd(slug, l, 'title') for l in files); size = Image.open(next(iter(files.values()))).size; tall = size[1] > size[0]
        p = dict(hand) if hand.get('prompt') and all(hand.get(l) for l in files) else {**plan(titles, rd(slug, 'en', 'description') or titles, style), **hand}
        if not p.get('prompt'): print('no plan, old thumbnail stays:', slug); continue
        pr = p['prompt'].rstrip('. ') + '. ' + LOOK[style][0] + '. No text, no letters, no watermark.'
        if tall: pr = pr.replace('RIGHT half', 'LOWER two thirds').replace('right half', 'lower half').replace('the left third', 'the upper third').replace('on the left', 'at the top').replace('on the right', 'in the lower half')
        ims, v = [], {}; ready = os.path.join(HERE, 'thumbassets', 'ready', slug + '.jpg')
        if not all(good_words(p.get(l) or '') for l in files): print('no good words, old thumbnail stays:', slug); continue
        if os.path.exists(ready) and not tall: ims, v = [Image.open(ready).convert('RGB')], {'best': 0}     # picture already chosen by hand
        for rnd in (0, 1) if not ims else ():
            new = [thumbgen.generate(pr, tall, 11 + 97 * k + 1000 * rnd)[0] for k in range(2 if tall else 3)]; ims = [i for i in new if i]
            if not ims: break
            v = judge(ims, titles) or {'best': 0}
            if int(v.get('best', 0)) >= 0: break
        if not ims or int(v.get('best', 0)) < 0: print('no good picture, old thumbnail stays:', slug); continue
        b = min(int(v.get('best', 0)), len(ims) - 1); tg = p.get('target') or ([float(v['x']), float(v['y'])] if v.get('x') and v.get('y') else None)
        if tg and not tall and tg[0] < .5: tg = None                # subject on the text side: no arrow
        for l, f in files.items():
            w = p[l]
            for k, im in enumerate([ims[b]] + [x for i, x in enumerate(ims) if i != b][:0 if tall else 2]):
                compose(im, star(w), style, size, nori=p.get('nori') if p.get('nori') in ('wow', 'sad', 'smug', 'happy') else 'wow', target=tg if k == 0 else None).save(f if k == 0 else f.replace('_thumb.jpg', f'_thumb{k + 1}.jpg'), quality=93)
            print('thumb', slug, l, w)


if __name__ == '__main__':
    sys.path.insert(0, HERE)
    if sys.argv[1] == 'dir': run_dir(sys.argv[2], sys.argv[3])
