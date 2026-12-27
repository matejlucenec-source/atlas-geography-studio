#!/usr/bin/env python3
"""The thumbnail rules of all channels (owner 2026-12-25: "text je prekrytý údajom o dĺžke videa", "náhľadovka, ktorá nikoho nepriláka").
Same file in all three repos.   python3 week/thumbguard.py a.jpg b.jpg   -> OK / what is wrong (exit 1). A set with a wrong thumbnail does not go into sets.json.
  16:9  bottom right corner (x > 66 %, y > 74 %) belongs to YouTube's length badge: no words, no face, nothing important.
  9:16  below 72 % YouTube draws the title and views, above 6 % the phone cuts: words live between 6 % and 72 %.
  picture: at the size of a phone list it must still show one clear subject: enough contrast, not half empty."""
import os, subprocess, sys, tempfile
BADGE, TOP, LOW = (.66, .74), .06, .72


def free(W, H, box):
    """box (x0, y0, x1, y1) in pixels: True when words may stand there"""
    x0, y0, x1, y1 = box
    if x0 < 0 or y0 < 0 or x1 > W or y1 > H: return False
    return (y0 >= TOP * H and y1 <= LOW * H) if H > W else not (x1 > BADGE[0] * W and y1 > BADGE[1] * H)


def picture_faults(im):
    """im: PIL picture -> list of faults seen at phone size"""
    from PIL import Image, ImageOps, ImageStat, ImageFilter
    W, H = im.size; g = ImageOps.grayscale(im).resize((90, 160) if H > W else (160, 90), Image.LANCZOS); out = []
    if ImageStat.Stat(g).stddev[0] < 34: out.append('low contrast')
    w, h = g.size; n = flat = 0
    for y in range(0, h, 10):
        for x in range(0, w, 10): n += 1; flat += ImageStat.Stat(g.crop((x, y, x + 10, y + 10))).stddev[0] < 4.5
    if flat / n > .55: out.append(f'{round(100 * flat / n)} % empty area')
    return out


def words_seen(im):
    """[(word, box)] read by tesseract (when it is installed)"""
    from PIL import Image, ImageOps
    f = tempfile.mktemp('.png'); W, H = im.size; res = []
    for inv in (0, 1):
        g = ImageOps.grayscale(im); (ImageOps.invert(g) if inv else g).save(f)
        try: t = subprocess.run(['tesseract', f, '-', '--psm', '11', 'tsv'], capture_output=True, text=True).stdout
        except FileNotFoundError: return None          # owner 2026-12-27: a missing tesseract may never let a thumbnail pass unchecked
        for l in t.split('\n')[1:]:
            c = l.split('\t')
            if len(c) == 12 and float(c[10]) > 70 and sum(q.isalnum() for q in c[11]) >= 2 and int(c[9]) > .04 * H * (1 if W > H else .56): x, y, w, h = map(int, c[6:10]); res.append((c[11], (x, y, x + w, y + h)))
    return res


def faults(path):
    from PIL import Image
    im = Image.open(path).convert('RGB'); W, H = im.size; out = picture_faults(im)
    seen = words_seen(im)
    if seen is None: return sorted(set(out + ['words not checked: install tesseract-ocr']))
    for w, b in seen:
        if H > W and b[3] <= LOW * H and b[1] >= .03 * H: continue
        if not free(W, H, b): out.append(f'word "{w}" in the zone YouTube covers')
    return sorted(set(out))


if __name__ == '__main__':
    bad = 0
    for p in sys.argv[1:]: f = faults(p); bad += bool(f); print(os.path.basename(p), 'OK' if not f else 'WRONG: ' + ', '.join(f))
    sys.exit(1 if bad else 0)
