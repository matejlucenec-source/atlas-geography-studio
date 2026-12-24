"""AI thumbnail samples (owner 2026-12-17: "nase nahladovky su velmi slabe").
Background = one dramatic picture from Cloudflare Workers AI (flux-1-schnell, free daily quota), text and arrow drawn by us.
Rules (high-CTR thumbnail guides, e.g. charlie947/social-media-skills youtube-thumbnail, MIT): one focal object, 2-4 huge words,
two dominant colours (white + one accent), heavy contrast, readable at 320 px, nothing in the bottom-right corner (timestamp).
usage: python3 thumbai.py samples.json outdir      samples: [{"name","prompt","l1","l2","fmt":"16x9|9x16","accent":"#ffd400"}]"""
import base64, io, json, os, sys, urllib.request
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT = next((p for p in ('/usr/share/fonts/truetype/montserrat/Montserrat-Black.ttf', '/usr/share/fonts/truetype/montserrat/Montserrat-ExtraBold.ttf',
                         '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf') if os.path.exists(p)))
STYLE = (', cinematic, dramatic lighting, high contrast, vivid saturated colours, sharp focus, one clear main subject, '
         'simple uncluttered background, no text, no letters, no watermark')


def flux(prompt, seed=0, tall=False):
    """lucid-origin (sharper, real 16:9 / 9:16), fallback flux-1-schnell (square, cropped)."""
    import urllib.error
    err = []
    accounts = [(os.environ.get('CLOUDFLARE_ACCOUNT_ID' + k, ''), os.environ.get('CLOUDFLARE_API_TOKEN' + k, '')) for k in ('', '_2', '_3')]
    for acc, tok in [a for a in accounts if a[0] and a[1]]:   # 2nd/3rd account when the first one's free daily limit is used up
      img = _flux1(prompt, acc, tok, err)
      if img is not None: return img
    raise RuntimeError(' | '.join(err))


def _flux1(prompt, acc, tok, err):
    import urllib.error
    # flux-1-schnell costs ~150 of the 10,000 free daily neurons per picture (lucid-origin ~2,500: it emptied the quota on 2026-12-17)
    for m, extra in (('@cf/black-forest-labs/flux-1-schnell', {'steps': 8}),):
        try:
            req = urllib.request.Request(f'https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/{m}',
                                         json.dumps(dict(prompt=prompt + STYLE, **extra)).encode(),
                                         {'Authorization': f'Bearer {tok}', 'Content-Type': 'application/json'})
            r = json.load(urllib.request.urlopen(req, timeout=180))
            return Image.open(io.BytesIO(base64.b64decode(r['result']['image']))).convert('RGB')
        except urllib.error.HTTPError as e: err.append(f'{m} {e.code} {e.read().decode()[:200]}')
    return None


def cover(img, w, h, focus=0.62):
    k = max(w / img.width, h / img.height); img = img.resize((int(img.width * k) + 1, int(img.height * k) + 1), Image.LANCZOS)
    x = int((img.width - w) * focus); y = (img.height - h) // 2
    return img.crop((x, y, x + w, y + h))


def fit(d, text, maxw, size):
    while size > 40:
        f = ImageFont.truetype(FONT, size)
        if d.textlength(text, font=f) <= maxw: return f
        size -= 6
    return ImageFont.truetype(FONT, size)


def make(s, seed=0):
    tall = s.get('fmt') == '9x16'; W, H = (1080, 1920) if tall else (1280, 720)
    bg = cover(flux(s['prompt'], seed, tall), W, H, 0.5 if tall else 0.7)
    bg = Image.eval(bg, lambda v: min(255, int(v * 1.08)))
    # darken the text side so the words pop
    sh = Image.new('L', (W, H)); d = ImageDraw.Draw(sh)
    if tall: [d.line([(0, y), (W, y)], fill=int(200 * max(0, 1 - y / (H * 0.42)))) for y in range(H)]
    else: [d.line([(x, 0), (x, H)], fill=int(215 * max(0, 1 - x / (W * 0.62)))) for x in range(W)]
    bg.paste((0, 0, 0), (0, 0), sh)
    d = ImageDraw.Draw(bg); acc = s.get('accent', '#ffd400')
    lines = [(s['l1'].upper(), '#ffffff'), (s.get('l2', '').upper(), acc)]
    maxw = W * (0.86 if tall else 0.56); x0, y = (W * 0.07, H * 0.07) if tall else (W * 0.05, H * 0.12)
    for txt, col in lines:
        if not txt: continue
        f = fit(d, txt, maxw, 230 if tall else 170)
        if tall: x = (W - d.textlength(txt, font=f)) / 2
        else: x = x0
        if col != '#ffffff':          # accent line on a solid block = maximum contrast
            bb = d.textbbox((x, y), txt, font=f); d.rounded_rectangle([bb[0] - 18, bb[1] - 14, bb[2] + 18, bb[3] + 16], 14, fill=acc)
            d.text((x, y), txt, font=f, fill='#111111')
        else:
            d.text((x, y), txt, font=f, fill=col, stroke_width=max(6, f.size // 14), stroke_fill='#000000')
        y += f.size * 1.18
    if s.get('arrow', False):          # red arrow from the text toward the subject
        ar = Image.new('RGBA', (W, H)); a = ImageDraw.Draw(ar)
        (x1, y1), (x2, y2) = ((W * .78, H * .30), (W * .62, H * .50)) if tall else ((W * .50, H * .70), (W * .66, H * .58))
        a.line([(x1, y1), (x2, y2)], fill='#ff2a2a', width=22 if not tall else 28)
        import math
        ang = math.atan2(y2 - y1, x2 - x1); L = 60 if not tall else 80
        a.polygon([(x2 + math.cos(ang) * L * .6, y2 + math.sin(ang) * L * .6),
                   (x2 + math.cos(ang + 2.4) * L, y2 + math.sin(ang + 2.4) * L), (x2 + math.cos(ang - 2.4) * L, y2 + math.sin(ang - 2.4) * L)], fill='#ff2a2a')
        glow = ar.filter(ImageFilter.GaussianBlur(10)); bg.paste((0, 0, 0), (6, 8), glow.split()[3].point(lambda v: v // 2)); bg.paste(ar, (0, 0), ar)
    return bg


def plan(title, lang, context=''):
    """Gemini (free text quota) writes the picture prompt + the 2 thumbnail lines; fallback = the title."""
    key = os.environ.get('GEMINI_API_KEY', '')
    # owner 2026-12-22: "the thumbnails look fine but the text is not punchy enough": strict rules + 6 candidates, the model scores
    # them and returns the strongest (still true to the video: no false promise)
    ask = (f"YouTube thumbnail for a video titled: {title}\n{context[:1500]}\n"
           "Write the thumbnail TEXT the way top YouTube channels do. RULES: 2-4 words in total, split into two lines; it must make "
           "the viewer feel something at once (shock, danger, disbelief, 'that could be me', curiosity) and must NOT repeat or "
           "answer the title. A viewer who sees ONLY the thumbnail must still know what the video is about: name or show its subject (owner 2026-12-24: 'IT MOVES' over a random village was rejected). Use ONE of: a shocking concrete number with its unit ('3 MILLION KM CLOSER', '40 SECONDS'), a "
           "warning or command to the viewer ('DON'T RUN', 'NEVER DO THIS'), a contradiction ('COLDER, BUT CLOSER'), a stake for "
           "the viewer ('YOUR PHONE KNOWS'), or a hidden-truth angle ('NOBODY TOLD YOU'). Short punchy words, present tense, no "
           "question words, no channel name, no topic label like 'EARTH FACTS' or a bare place name. It must be TRUE for this video. "
           "Write 6 candidates, score each 1-10 for punch + truth, and put the best one into l1/l2. "
           f"Return JSON only: {{\"prompt\": \"English description of ONE dramatic picture whose main subject is exactly the subject of the title (the named place, animal, person or object, recognisable at once), showing the video's key moment, no text in it\", "
           f"\"candidates\": [[\"text\", score], ...], \"l1\": \"line 1 (1-2 words)\", \"l2\": \"line 2 (1-2 words, the strongest word or the number)\"}}. "
           f"All text in {'Slovak (simple everyday words a normal person says, with diacritics; never a word-for-word English calque)' if lang == 'sk' else 'English'}, no emoji.")
    import time
    for m in ('gemini-flash-latest', 'gemini-flash-lite-latest', 'gemini-flash-latest', 'gemini-pro-latest'):
        if not key: break
        try:
            req = urllib.request.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent',
                json.dumps({'contents': [{'parts': [{'text': ask}]}], 'generationConfig': {'responseMimeType': 'application/json'}}).encode(),
                {'Content-Type': 'application/json', 'x-goog-api-key': key})
            r = json.load(urllib.request.urlopen(req, timeout=60))
            j = json.loads(r['candidates'][0]['content']['parts'][0]['text'])
            if j.get('prompt') and j.get('l1'): return j
        except Exception as e: print('plan', m, str(e)[:120]); time.sleep(4)
    skip = set('why what how is are does do did the a an if you your when who čo prečo ako keď je sa si by ak'.split())
    w = [x.strip('?!.,') for x in title.split() if x.lower().strip('?!.,') not in skip]
    return {'prompt': title, 'l1': ' '.join(w[:2]), 'l2': ' '.join(w[2:4])}


def auto(thumb, title, lang='en', context='', accent='#ffd400', cache=None, style='', words='', prompt=''):
    """Replace an existing thumbnail/cover with an AI one of the same size. Keeps the old one on any failure."""
    try:
        old = Image.open(thumb); tall = old.height > old.width
        p = plan(title, lang, context)
        if words.strip():                     # hand-written thumbnail words win over the AI ones ('|' = line break)
            if '|' in words: p['l1'], p['l2'] = [x.strip() for x in words.split('|', 1)]
            else: w = words.split(); p['l1'], p['l2'] = (' '.join(w[:-1]), w[-1]) if len(w) > 1 else (w[0], '')
        if prompt.strip(): p['prompt'] = prompt.strip()   # hand-written picture: the video's own subject (owner 2026-12-24)
        if cache and os.path.exists(cache): bgp = json.load(open(cache))
        else: bgp = {'prompt': p['prompt'] + style}
        if cache: json.dump(bgp, open(cache, 'w'))
        img = make({'prompt': bgp['prompt'], 'l1': p['l1'], 'l2': p.get('l2', ''), 'fmt': '9x16' if tall else '16x9', 'accent': accent}, seed=11)
        img.resize(old.size, Image.LANCZOS).save(thumb, quality=92); print('ai thumb', thumb, p['l1'], '/', p.get('l2')); return True
    except Exception as e:
        print('ai thumb failed, keeping the old one:', thumb, str(e)[:200]); return False


if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == 'dir':
    # python3 thumbai.py dir <folder>: every <slug>_<lang>_thumb.jpg / *_cover*.jpg|png with a <slug>_<lang>_title.txt next to it
    import glob, re
    d = sys.argv[2]
    for f in sorted(glob.glob(os.path.join(d, '*_thumb.jpg')) + glob.glob(os.path.join(d, '*cover*.jpg')) + glob.glob(os.path.join(d, '*cover*.png'))):
        m = re.match(r'(.+)_(en|sk)_', os.path.basename(f)); slug, lang = (m.group(1), m.group(2)) if m else ('x', 'en')
        tf = next((x for x in (os.path.join(d, f'{slug}_{lang}_title.txt'), os.path.join(d, 'title.txt')) if os.path.exists(x)), None)
        if not tf: continue
        ctx = os.path.join(d, f'{slug}_{lang}_description.txt')
        wf = os.path.join(d, f'{slug}_{lang}_thumbtext.txt')
        auto(f, open(tf, encoding='utf-8').read().strip(), lang, open(ctx, encoding='utf-8').read() if os.path.exists(ctx) else '',
             words=open(wf, encoding='utf-8').read() if os.path.exists(wf) else '',
             cache=f'/tmp/thumbai_{slug}_{"v" if Image.open(f).height > Image.open(f).width else "h"}.json')
    sys.exit(0)

if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == 'ql':
    # Quietly Legendary package folder: painted look, so it is never mistaken for a real archive photo
    import glob, re
    d = sys.argv[2]; md = open(os.path.join(d, 'popisy.md'), encoding='utf-8').read() if os.path.exists(os.path.join(d, 'popisy.md')) else ''
    t = re.search(r'^### *(?:N[áa]zov|Title)\s*\n+(.+)', md, re.M | re.I)
    if t:
        for f in glob.glob(os.path.join(d, 'thumbnail.png')) + glob.glob(os.path.join(d, 'cover_vertical.png')):
            auto(f, t.group(1).strip(), 'en', md[:1500], accent='#f2c14e', style=', painted historical illustration, oil painting style, not a photograph')
    sys.exit(0)

if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == 'one':
    # python3 thumbai.py one <thumb> <title file> <lang> [context file]
    ctx = open(sys.argv[5], encoding='utf-8').read() if len(sys.argv) > 5 and os.path.exists(sys.argv[5]) else ''
    d = os.path.dirname(os.path.abspath(sys.argv[2])); rd = lambda n: open(os.path.join(d, n), encoding='utf-8').read() if os.path.exists(os.path.join(d, n)) else ''
    auto(sys.argv[2], open(sys.argv[3], encoding='utf-8').read().strip(), sys.argv[4], ctx, words=rd('thumb_words.txt'), prompt=rd('thumb_prompt.txt')); sys.exit(0)

if __name__ == '__main__':
    samples, out = json.load(open(sys.argv[1], encoding='utf-8')), sys.argv[2]; os.makedirs(out, exist_ok=True)
    for s in samples:
        for k in range(s.get('n', 2)):
            try: make(s, seed=11 + k * 97).save(os.path.join(out, f"{s['name']}_{k}.jpg"), quality=90); print('ok', s['name'], k)
            except Exception as e: print('fail', s['name'], k, str(e)[:300])
