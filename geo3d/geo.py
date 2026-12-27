#!/usr/bin/env python3
"""Cinematic geography engine for SIMPLY GEOGRAPHIC (owner 2026-12-24: "the old map looks cheap, find other maps").
Own ray caster (globe.c): a real globe with atmosphere, sharp Sentinel-2 satellite pictures (2016 edition, CC BY 4.0), real mountains (open
Terrarium elevation), all zoom levels blended so nothing jumps, one continuous camera; lines glow on the ground, labels are pinned to places, photos fill the screen.
    python3 geo3d/geo.py item.json out [--stills auto|1,4.5] [--size 1080x1920]
Times "at" = "@word" of the scene. Camera: c [lon, lat], z zoom, p pitch (0 = from above), b bearing. See sample.json. Credit line for the description: CREDIT."""
import argparse, asyncio, concurrent.futures as cf, ctypes, io, json, math, os, re, subprocess, sys, time, urllib.request
import numpy as np, cv2
try: import cairo
except ImportError: import cairocffi as cairo
from PIL import Image, ImageDraw, ImageFont
cv2.setNumThreads(1)          # before the fork, otherwise the workers hang
HERE = os.path.dirname(os.path.abspath(__file__)); FPS = 60; SS = 1.25; CACHE = os.path.expanduser('~/.cache/geo3d')
CREDIT = 'Satellite: EOxCloudless https://cloudless.eox.at by EOX IT Services GmbH (Contains modified Copernicus Sentinel data 2016 & 2017), CC BY 4.0. Elevation: Terrain Tiles (AWS open data).'
SAT = 'https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/{z}/{y}/{x}.jpg'; DEM = 'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png'
E5 = lambda x: (lambda x: x * x * x * (x * (6 * x - 15) + 10))(min(1, max(0, x))); C = lambda x: min(1, max(0, x)); L = lambda a, b, u: a + (b - a) * u


RATE = '+6%'
async def voice(text, out, v):
    import edge_tts
    W = []
    with open(out, 'wb') as f:
        async for c in edge_tts.Communicate(text, v, rate=RATE, boundary='WordBoundary').stream():
            if c['type'] == 'audio': f.write(c['data'])
            elif c['type'] == 'WordBoundary': W.append((c['offset'] / 1e7, (c['offset'] + c['duration']) / 1e7, c['text']))
    return W


def say(text, mp3, v=None):
    if os.environ.get('GEO_FAKE'): return [(i * .36, i * .36 + .33, x) for i, x in enumerate(text.split())]
    for k in range(12):
        try:
            w = asyncio.run(voice(text, mp3, [v or 'en-US-AndrewMultilingualNeural', 'en-US-AndrewNeural', 'en-US-BrianNeural'][min(2, k // 4)]))
            if w: return w
        except Exception as e: print('voice again', k, str(e)[:80], flush=True)
        time.sleep(4 + 4 * k)
    raise SystemExit('no voice')


def at(v, words, t0, d=0.0):
    if v is None: return t0 + d
    if isinstance(v, (int, float)): return t0 + v
    k = re.sub(r'\W', '', v).lower(); m = [a for a, b, w in words if re.sub(r'\W', '', w).lower().startswith(k)]
    if not m: print('word not found', v)
    return t0 + (max(0, m[0] - .08) if m else 0)


WT = []
def build(it, out):
    t = .15; P = dict(cam=[], labels=[], big=[], photos=[], caps=[], geo=json.loads(json.dumps(it.get('geo', {}))), exag=it.get('exag', 1.6), basin=it.get('basin'), rise=it.get('rise'), lakepoly=it.get('lakepoly'), carve=it.get('carve'), spin=it.get('spin', .55)); clips = []
    for i, s in enumerate(it['scenes']):
        mp3 = f'{out}/v{i}.mp3'; w = say(s['say'], mp3, it.get('voice')); WT.append((w, t)); d = w[-1][1] + s.get('hold', .12); clips.append((t, mp3)); toks = s['say'].split(); n_ = lambda x: re.sub(r'\W', '', x).lower(); k_ = 0; w2 = []
        for a_, b_, x_ in w:                                       # captions use the words of the script (the voice service drops commas)
            m_ = next((j for j in range(k_, min(len(toks), k_ + 4)) if n_(toks[j]) == n_(x_)), None)
            if m_ is not None: x_ = toks[m_]; k_ = m_ + 1
            w2.append((a_, b_, x_))
        w = w2; toks = [x[2] for x in w]
        cs = s['cam'] if isinstance(s['cam'], list) else [s['cam']]
        if i: P['cam'].append(dict(P['cam'][-1], t=t, hold=1))                      # stay (with a slow drift) until this sentence starts
        for k, c in enumerate(cs): P['cam'].append(dict(c, t=at(c['at'], w, t) if 'at' in c else t if i == 0 and k == 0 else t + min(d * .92, c.get('dur', 2.4))))
        P.setdefault('sea', []).extend(dict(q, at=at(q.get('at'), w, t)) for q in s.get('sea', []))
        P.setdefault('lake', []).extend(dict(q, at=at(q.get('at'), w, t)) for q in s.get('lake', []))
        for key in ('labels', 'big', 'photos'):
            new = []
            for q in s.get(key, []): q = dict(q); q['at'] = at(q.get('at'), w, t); q['out'] = at(q['out'], w, t) if 'out' in q else t + d - .1; new.append(q)
            if key == 'big': [q.update(out=min(q['out'], z['at'] - .05)) for q, z in zip(new, new[1:])]
            P[key] += new
        for k, v in s.get('geo', {}).items(): P['geo'][k].update({a: (at(b, w, t) if a in ('at', 'out') else b) for a, b in v.items()}, **({'out': t + d + .2} if it.get('geo_scene_out') and 'out' not in v else {}))      # geo_scene_out: a line ends with its sentence
        cur = []; hot = {re.sub(r'\W', '', x).lower() for x in s.get('hot', [])}
        for j, (a, b, x) in enumerate(w):
            tok = toks[j] if len(toks) == len(w) else x; cur.append((a, b, tok))
            if len(cur) >= 4 or re.search(r'[.,!?:]$', tok) or j == len(w) - 1: nx = w[j + 1][0] if j + 1 < len(w) else d; P['caps'].append((t + cur[0][0] - .05, t + nx - .05, [(y[2], re.sub(r'\W', '', y[2]).lower() in hot) for y in cur])); cur = []
        t += d
    P['cam'].sort(key=lambda c: c['t']); [g.setdefault('at', 1e9) for g in P['geo'].values()]; return P, t + .5, clips


vec = lambda lon, lat: np.array([math.cos(math.radians(lat)) * math.cos(math.radians(lon)), math.cos(math.radians(lat)) * math.sin(math.radians(lon)), math.sin(math.radians(lat))])
def slerp(a, b, u):
    w = math.acos(max(-1, min(1, float(a @ b)))); return a if w < 1e-9 else (math.sin((1 - u) * w) * a + math.sin(u * w) * b) / math.sin(w)


def cam(P, t):
    K = P['cam']; i = 0
    while i < len(K) - 2 and t >= K[i + 1]['t']: i += 1
    a, b = K[i], K[min(i + 1, len(K) - 1)]; u = C((t - a['t']) / max(.01, b['t'] - a['t'])); e = E5(u); A, B = vec(*a['c']), vec(*b['c']); far = math.degrees(math.acos(max(-1, min(1, float(A @ B))))); dz = b['z'] - a['z']
    hop = b.get('hop', max(0, min(a['z'], b['z']) - (7.8 - math.log2(max(far, .1)))) if far > .5 and min(a['z'], b['z']) > 3.5 else 0); z = a['z'] + dz * e - hop * math.sin(PI * e) ** 1.5
    m = 1 - (1 - e) ** 2.4 if dz > 1.5 else e ** 2.4 if dz < -1.5 else e                # travel while the camera is high
    drift = 1 - math.exp(-max(0, t - K[-1]['t']) / 4) if i >= len(K) - 2 else 0; db = ((b.get('b', 0) - a.get('b', 0) + 180) % 360) - 180
    return dict(p=slerp(A, B, m), z=z + drift * .5 + .05 * math.sin(t * .4), pitch=a.get('p', 0) + (b.get('p', 0) - a.get('p', 0)) * e, bear=a.get('b', 0) + db * e + t * P.get('spin', .55), x=a.get('x', P['exag']) + (b.get('x', P['exag']) - a.get('x', P['exag'])) * e)


def sea(P, t):
    v = P['sea'][0]['to'] if P.get('basin') and P.get('sea') else 0             # a closed basin starts at its first level (no flash at frame 0)
    for q in P.get('sea', []): v += (q['to'] - v) * (lambda x: x * x * (3 - 2 * x))(C((t - q['at']) / q.get('dur', 3)))
    return v
PI = math.pi
def lake(P, t):
    v = 0
    for q in P.get('lake', []): v += (q['to'] - v) * (lambda x: x * x * (3 - 2 * x))(C((t - q['at']) / q.get('dur', 3)))
    return v


def view(c, W, H):
    """camera position and axes; a zoom step doubles the size like on web maps"""
    N = c['p'] / np.linalg.norm(c['p']); e = np.array([-N[1], N[0], 0]); e /= np.linalg.norm(e); n = np.cross(N, e); b = math.radians(c['bear']); hd = n * math.cos(b) + e * math.sin(b); pt = math.radians(c['pitch']); foc = 1.5 * H; dist = foc * 2 * PI / (512 * 2 ** c['z']) * (min(W, H) / 1080 if min(W, H) != 1080 else 1) ** 0
    F = -N * math.cos(pt) + hd * math.sin(pt); return N - F * dist, F, np.cross(F, hd * math.cos(pt) + N * math.sin(pt)), hd * math.cos(pt) + N * math.sin(pt), foc, dist


def project(P3, v, W, H):
    pos, F, R, U, foc, _ = v; d = P3 - pos; z = d @ F; ok = (z > 1e-9) & ((P3 * (pos - P3)).sum(-1) > -1e-4); z = np.where(z > 1e-9, z, 1); return np.stack([W / 2 + (d @ R) / z * foc, H * .46 - (d @ U) / z * foc], -1), ok


# ---------------- tiles ----------------
def tile(u):
    f = os.path.join(CACHE, re.sub(r'\W+', '_', u[8:])); 
    if os.path.exists(f): return open(f, 'rb').read()
    for k in range(6):
        try: b = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'simply-geographic/1.0'}), timeout=30).read(); os.makedirs(CACHE, exist_ok=True); open(f + str(os.getpid()), 'wb').write(b); os.replace(f + str(os.getpid()), f); return b
        except Exception as e: err = e; time.sleep(1 + 2 * k)
    print('tile failed', u, str(err)[:80], flush=True); return None


class Tex(ctypes.Structure): _fields_ = [('z', ctypes.c_int), ('x0', ctypes.c_int), ('y0', ctypes.c_int), ('w', ctypes.c_int), ('h', ctypes.c_int), ('rgb', ctypes.c_void_p), ('dem', ctypes.c_void_p)]


def textures(P, total):
    """a pyramid of sharp maps around every place where the camera goes down"""
    need = {}; last = None
    for k in range(int(total * 4)):
        c = cam(P, k / 4); p = c['p']; lon, lat = math.degrees(math.atan2(p[1], p[0])), math.degrees(math.asin(p[2])); u, v = .5 + lon / 360, .5 - math.log(math.tan(PI / 4 + math.radians(lat) / 2)) / 2 / PI
        o = last; last = (u, v)
        for z in range(6, min(14, int(c['z'] + 2)) + 1):
            q = (u * 2 ** z, v * 2 ** z)
            if o and max(abs(u - o[0]), abs(v - o[1])) * 2 ** z > 1.6: break           # flying past: the coarser map is enough
            G = need.setdefault(z, [])
            for g in G:
                if max(abs(q[0] - g[0]), abs(q[1] - g[1])) < 2.6: break
            else: G.append(q)
    jobs = [('s', z, 0, 0, 2 ** z, 2 ** z) for z in (3, 5)] + [('d', 4, 0, 0, 16, 16)]
    for z, G in need.items():
        r = 5 if z < 13 else 4
        for a, b in G: x, y = int(a) - r, max(0, min(2 ** z - 2 * r - 1, int(b) - r)); jobs.append(('s', z, x, y, 2 * r + 1, 2 * r + 1)); (6 <= z <= 11) and jobs.append(('d', z, x, y, 2 * r + 1, 2 * r + 1))
    T, keep = [], []; print('maps', len(jobs), 'tiles', sum(j[4] * j[5] for j in jobs), flush=True)
    U = sorted({(SAT if j[0] == 's' else DEM).format(z=j[1], x=(j[2] + a) % 2 ** j[1], y=j[3] + b) for j in jobs for a in range(j[4]) for b in range(j[5])}); open(CACHE + '/list.txt', 'w').write('\n'.join(U))
    if not os.environ.get('GEO_FAKE'): subprocess.run([sys.executable, os.path.abspath(__file__), '--fetch', CACHE + '/list.txt'], check=True)      # threads only in another process: a fork after threads can hang
    if True:
        for kind, z, x0, y0, nx, ny in sorted(jobs, key=lambda j: j[1]):
            im = np.zeros((ny * 256, nx * 256, 3), np.uint8); f = [(i, j, (SAT if kind == 's' else DEM).format(z=z, x=(x0 + i) % 2 ** z, y=y0 + j)) for i in range(nx) for j in range(ny)]
            for i, j, q in f:
                b = tile(q)
                if b: im[j * 256:j * 256 + 256, i * 256:i * 256 + 256] = np.asarray(Image.open(io.BytesIO(b)).convert('RGB').resize((256, 256)) if True else 0)
                elif kind == 'd': im[j * 256:j * 256 + 256, i * 256:i * 256 + 256] = (128, 0, 0)
            if kind == 'd': im = (im[..., 0].astype(np.float32) * 256 + im[..., 1] + im[..., 2] / 256 - 32768).astype(np.float32); im = cv2.GaussianBlur(im, (0, 0), .8)
            im = np.ascontiguousarray(im); keep.append(im); T.append((z, x0 % 2 ** z * 256, y0 * 256, nx * 256, ny * 256, im.ctypes.data if kind == 's' else None, im.ctypes.data if kind == 'd' else None))
    print('maps ready', round(time.time() % 10000, 1), flush=True); A = (Tex * len(T))(*[Tex(*t) for t in T]); hm = 1.25 * max([float(k.max()) for k, q in zip(keep, T) if k.ndim == 2 and q[0] >= 8] or [0]); print('highest', hm, flush=True); return A, keep, hm


# ---------------- pictures ----------------
_f = {}
def font(s, w=800):
    if (s, w) not in _f:
        p = next(q for q in (f'{HERE}/fonts/Montserrat-Black.ttf', f'{HERE}/../scripts/fonts/Montserrat-ExtraBold.ttf', '/home/claude/what-if-stickman-studio/nowmation/fonts/Montserrat-Black.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf') if os.path.exists(q)); f = ImageFont.truetype(p, int(s))
        try: f.set_variation_by_axes([w, 100])
        except Exception: pass
        _f[s, w] = f
    return _f[s, w]


def put(f, im, x, y, a=1.0):
    """paste an RGBA picture with its centre at x, y"""
    if a <= .01: return
    h, w = im.shape[:2]; x0, y0 = int(x - w / 2), int(y - h / 2); X0, Y0, X1, Y1 = max(0, x0), max(0, y0), min(f.shape[1], x0 + w), min(f.shape[0], y0 + h)
    if X1 <= X0 or Y1 <= Y0: return
    q = im[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0]; al = (q[..., 3:].astype(np.uint16) * int(a * 256)) >> 8; r = f[Y0:Y1, X0:X1]; r[:] = ((q[..., :3].astype(np.uint16) * al + r.astype(np.uint16) * (255 - al)) // 255).astype(np.uint8)


_t = {}
def text(parts, size, w=800, sh=1.0):
    k = (tuple(parts), int(size), w)
    if k not in _t:
        f = font(int(size), w); tot = sum(f.getlength(p) for p, _ in parts); pad = int(size * .7); im = Image.new('RGBA', (int(tot) + 2 * pad, int(size * 1.3) + 2 * pad)); S = Image.new('L', im.size); x = pad; d, e = ImageDraw.Draw(im), ImageDraw.Draw(S)
        for p, h in parts: d.text((x, im.height / 2), p, font=f, fill=(255, 210, 60) if h else (255, 255, 255), anchor='lm'); e.text((x, im.height / 2 + size * .03), p, font=f, fill=255, anchor='lm', stroke_width=int(size * .05)); x += f.getlength(p)
        s = np.asarray(S).astype(np.float32); s = np.clip(cv2.GaussianBlur(s, (0, 0), size * .22) * 1.0 + cv2.GaussianBlur(s, (0, 0), size * .05) * .75, 0, 235) * sh; a = np.asarray(im).astype(np.float32); al = a[..., 3:] / 255; A = al * 255 + s[..., None] * (1 - al); rgb = np.where(A > 0, a[..., :3] * al * 255 / np.maximum(A, 1), 0); _t[k] = np.dstack([rgb, A]).clip(0, 255).astype(np.uint8)
    return _t[k]


def lines(f, P, v, W, H, t):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s); any_ = False; c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND); U = min(W, H) / 1080
    for g in P['geo'].values():
        if t < g['at']: continue
        a = (1 if g.get('grow') else E5((t - g['at']) / g.get('draw', 1))) * (1 - E5((t - g['out']) / .5) if 'out' in g else 1)
        if a <= .01: continue
        P3 = np.array([vec(*q) for q in g['line']]) * (1 + 40 / 6371000); xy, ok = project(P3, v, W, H); n = len(xy)
        if g.get('grow'): n = max(2, int(n * E5((t - g['at']) / g.get('draw', 1))))
        any_ = True; col = tuple(int(g['color'][i:i + 2], 16) / 255 for i in (1, 3, 5)); c.new_path(); pen = False
        for (x, y), o in zip(xy[:n], ok[:n]):
            if not o or abs(x) > 4e4 or abs(y) > 4e4: pen = False; continue
            c.line_to(x, y) if pen else c.move_to(x, y); pen = True
        w = g.get('w', 1) * U; pl = 1 + .2 * math.sin(t * 4)
        for wd, al, cc in ((34, .10 * pl, col), (20, .18 * pl, col), (11, .55, col), (4.2, 1, (1, 1, 1))): c.set_line_width(wd * w); c.set_source_rgba(*cc, al * a); c.stroke_preserve()
        c.new_path()
    if not any_: return
    s.flush(); q = np.frombuffer(s.get_data(), np.uint8).reshape(H, W, 4); al = q[..., 3:].astype(np.uint16); f[:] = (q[..., 2::-1].astype(np.uint16) + f.astype(np.uint16) * (255 - al) // 255).clip(0, 255).astype(np.uint8)


G = {}
def setup(P, W, H, total):
    so = os.path.join(CACHE, 'globe.so'); os.makedirs(CACHE, exist_ok=True); subprocess.run(['gcc', '-O3', '-march=native', '-ffast-math', '-shared', '-fPIC', HERE + '/globe.c', '-o', so, '-lm'], check=True); G.update(lib=ctypes.CDLL(so), tex=textures(P, total)); G['ph'] = {}
    if P.get('basin'): b = P['basin']; G['lib'].set_basin(*[ctypes.c_double(x) for x in b['box']], ctypes.c_double(b['floor']))      # Salton-type closed basin (globe.c)
    if P.get('rise'): G['lib'].set_rise(1)                      # the whole ocean can rise (Switzerland gets a coast, globe.c set_rise)
    if P.get('carve'): q = [c for xy in P['carve']['line'] for c in xy]; G['lib'].set_carve((ctypes.c_double * len(q))(*q), len(P['carve']['line']), ctypes.c_double(P['carve'].get('w', .008)), ctypes.c_double(P['carve']['floor']))      # a narrow valley the coarse elevation data misses (globe.c set_carve)
    if P.get('lakepoly'): q = [c for xy in P['lakepoly'] for c in xy]; G['lib'].set_lakepoly((ctypes.c_double * len(q))(*q), len(P['lakepoly']))      # an old inland sea (globe.c set_lakepoly)
    yy, xx = np.mgrid[0:H, 0:W]; r = np.hypot((xx - W / 2) / (W * .75), (yy - H * .47) / (H * .66)); m = 1 - .5 * np.clip(r - .45, 0, 1) ** 1.3 - .38 * np.clip((yy / H - .6) / .4, 0, 1) ** 1.2; G['vig'] = (256 * m).astype(np.uint16)[..., None]


def photo(q, W, H, t):
    if q['src'] not in G['ph']: G['ph'][q['src']] = np.asarray(Image.open(q['src']).convert('RGB'))
    im = G['ph'][q['src']]; u = (t - q['at']) / (q['out'] - q['at'] + .6); k = max(W / im.shape[1], H / im.shape[0]) * (1.04 + .12 * u + .2 * (1 - E5((t - q['at']) / .8))); fx, fy = q.get('focus', [.5, .5]); cx, cy = min(max(fx * im.shape[1], W / 2 / k), im.shape[1] - W / 2 / k), min(max(fy * im.shape[0], H / 2 / k), im.shape[0] - H / 2 / k); return cv2.warpAffine(im, np.float32([[k, 0, W / 2 - cx * k], [0, k, H / 2 - cy * k]]), (W, H), flags=cv2.INTER_CUBIC)


def frame(P, t, W, H):
    c = cam(P, t); w, h = int(W * SS), int(H * SS); v = view(c, w, h); T, _, hm = G['tex']; lon_, lat_ = math.atan2(c['p'][1], c['p'][0]), math.asin(c['p'][2]); mu, mv = .5 + lon_ / 2 / PI, .5 - math.log(math.tan(PI / 4 + lat_ / 2)) / 2 / PI
    def use(q): n = 256 * 2 ** q.z; dx = abs(mu * n - q.x0 - q.w / 2); dx = min(dx, n - dx); return q.z < 6 or (q.z <= c['z'] + 3 and dx < q.w * 1.1 and abs(mv * n - q.y0 - q.h / 2) < q.h * 1.1)
    T = [q for q in T if use(q)]; T = (Tex * len(T))(*T); b = np.empty((h, w, 3), np.uint8); D = lambda a: (ctypes.c_double * 3)(*a); N = c['p'] / np.linalg.norm(c['p']); e = np.array([-N[1], N[0], 0]); e /= np.linalg.norm(e); sun = N * .62 - e * .62 + np.cross(N, e) * .48
    G['lib'].set_sea(ctypes.c_double(sea(P, t))); G['lib'].set_lake(ctypes.c_double(lake(P, t))); G['lib'].render(b.ctypes.data_as(ctypes.c_void_p), w, h, D(v[0]), D(v[1]), D(v[2]), D(v[3]), ctypes.c_double(v[4]), T, len(T), ctypes.c_double(c['x'] / 6371000), ctypes.c_double(hm if v[5] < .5 else 0), D(sun / np.linalg.norm(sun)), 0, w)
    f = cv2.resize(b, (W, H), interpolation=cv2.INTER_AREA); f = cv2.addWeighted(f, 1.35, cv2.GaussianBlur(f, (0, 0), 1.1), -.35, 0); v = view(c, W, H); lines(f, P, v, W, H, t); U = min(W, H) / 100
    pa = 0
    for q in P['photos']:
        a = E5((t - q['at']) / .55) * (1 - E5((t - q['out']) / .55))
        if a > .01: pa = max(pa, a); f = cv2.addWeighted(photo(q, W, H, t), a, f, 1 - a, 0)
    f = (f.astype(np.uint16) * G['vig'] >> 8).astype(np.uint8)
    for q in P['labels']:
        a = E5((t - q['at']) / .45) * (1 - E5((t - q['out']) / .35)) * (1 - pa)
        if a <= .01: continue
        xy, ok = project(np.array([vec(*q['p'])]), v, W, H)
        if not ok[0]: continue
        x, y = xy[0]; r = U * (1.1 + .25 * math.sin(t * 5)); hgt = U * 9 * a; o = f.copy(); cv2.line(o, (int(x), int(y)), (int(x), int(y - hgt)), (255, 255, 255), max(2, int(U * .22)), cv2.LINE_AA); cv2.circle(o, (int(x), int(y)), int(r * 1.9), (255, 210, 60), max(2, int(U * .25)), cv2.LINE_AA); cv2.circle(o, (int(x), int(y)), int(U * .8), (255, 210, 60), -1, cv2.LINE_AA); f = cv2.addWeighted(o, a, f, 1 - a, 0); put(f, text([(q['text'], 0)], U * q.get('size', 5)), x, y - hgt - U * 3.4, a)
    for q in P['big']:
        a = E5((t - q['at']) / .22) * (1 - E5((t - q['out']) / .25))
        if a <= .01: continue
        tx = q['text'].replace('{}', f"{q['from'] + (q['to'] - q['from']) * E5((t - q['at']) / q.get('dur', 1)):.{q.get('dec', 0)}f}") if 'to' in q else q['text']; y = H * (.17 if H > W else .2); k = .85 + .15 * E5((t - q['at']) / .3); z = min(U * 17, U * 17 * W * .9 / font(int(U * 17)).getlength(tx if 'to' not in q else q['text'].replace('{}', str(q['to'])))); put(f, text([(tx, 0)], int(z * k), 900), W / 2, y, a)
        if q.get('sub'): put(f, text([(q['sub'], 0)], U * 5, 600), W / 2, y + U * 11.5, a)
    q = next((q for q in P['caps'] if q[0] <= t < q[1]), None)
    if q:
        z = U * 7; ws = [(x + ' ', h_) for x, h_ in q[2]]
        while font(int(z)).getlength(''.join(x for x, _ in ws)) > W * .9: z *= .94
        put(f, text(ws, z), W / 2 + z * .12, H * (.735 if H > W else .87), C((t - q[0]) / .08 + .4))
    return f


def work(a):
    P, W, H, ts, d, tag = a
    cv2.setNumThreads(1)
    for n, t in ts:
        if n % 60 == 0 or tag == 's': print('pic', n, round(time.time() % 10000, 1), flush=True)
        cv2.imwrite(f'{d}/{tag}{n:05d}.jpg', frame(P, t, W, H)[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 95])


def main():
    A = argparse.ArgumentParser(); A.add_argument('item'); A.add_argument('out'); A.add_argument('--stills'); A.add_argument('--size', default=''); a = A.parse_args(); it = json.load(open(a.item)); a.size = a.size or ('1920x1080' if it.get('kind') == 'long' else '1080x1920')
    global FPS, RATE; RATE = it.get('rate', '-3%' if it.get('kind') == 'long' else '+4%'); FPS = 30 if it.get('kind') == 'long' else 60
    W, H = map(int, a.size.split('x')); tmp = a.out + '/f'; os.makedirs(tmp, exist_ok=True)
    P, total, clips = build(it, a.out); print('seconds', round(total, 1), flush=True); setup(P, W, H, total); k = os.cpu_count() or 2; import multiprocessing as mp; ctx = mp.get_context('fork'); t0 = time.time()
    if a.stills: ts = [(int(float(x) * 100), float(x)) for x in a.stills.split(',')] if a.stills != 'auto' else [(int(x * 100), x) for x in [.3 + i * 1.2 for i in range(int(total / 1.2))]]
    else: ts = [(i, i / FPS) for i in range(int(total * FPS))]
    with ctx.Pool(k) as p: p.map(work, [(P, W, H, ts[j::k * 4], a.out if a.stills else tmp, 's' if a.stills else 'f') for j in range(k * 4)], chunksize=1)
    print('pictures', len(ts), round((time.time() - t0) / len(ts), 2), 's each', flush=True)
    if it.get('thumb_file') and a.stills and not os.path.exists(os.path.join(HERE, it['thumb_file'])): import shutil; shutil.copy(sorted(x for x in os.listdir(a.out) if x.startswith('s') and x.endswith('.jpg'))[0] and os.path.join(a.out, sorted(x for x in os.listdir(a.out) if x.startswith('s') and x.endswith('.jpg'))[0]), a.out + '/thumb.jpg')      # the composed thumbnail is not made yet
    elif it.get('thumb_file'): import shutil; shutil.copy(os.path.join(HERE, it['thumb_file']), a.out + '/thumb.jpg')      # composed picture (see thumb_med.py): one idea, never just a frame
    elif it.get('thumb'):                                      # the thumbnail = one moment of the film without captions + 2-3 huge words
        q = it['thumb']; t = P['cam'][0]['t'] + q['t'] if isinstance(q['t'], (int, float)) else at(q['t'], *next((w_, t_) for w_, t_ in WT if any(re.sub(r'\W', '', x[2]).lower() == re.sub(r'\W', '', q['t']).lower() for x in w_))) + q.get('plus', 0); P2 = dict(P, caps=[], big=[], labels=[]); f = frame(P2, t, W, H); y = H * q.get('y', .16)
        for x in q['words'][:3]: hot = x.startswith('*'); z = H * ((.2 if len(q['words']) < 3 else .15) if W > H else .1); x = x.strip('*'); z = min(z, z * W * .9 / font(int(z)).getlength(x)); im = text([(x, hot)], z, 900, 1.0); put(f, im, W * (.5 if H > W or q.get('mid') else 0) + (0 if H > W or q.get('mid') else im.shape[1] / 2), y, 1); y += z * 1.08
        cv2.imwrite(a.out + '/thumb.jpg', cv2.resize(f, (1280, 720) if W > H else (1080, 1920), interpolation=cv2.INTER_AREA)[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 93])
    if a.stills: return
    from music import music, SR
    N = int(total * SR); vt = np.zeros(N + SR * 30, np.float32)
    for t, c in clips: q = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', c, '-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'], capture_output=True).stdout, np.float32); vt[int(t * SR):int(t * SR) + len(q)] += q
    vt = vt[:N]; env = np.convolve(np.abs(vt[::48]), np.ones(300) / 300, 'same'); env = np.repeat(np.clip(env / max(1e-6, env.max()) * 4, 0, 1), 48)[:N]; mu = music(total, it.get('mood', 'mystery'), sum(map(ord, it.get('slug', 'x'))))[:N]; vt[:len(mu)] += mu * (.32 - .2 * env[:len(mu)])
    for a_, b_ in zip(P['cam'], P['cam'][1:]):
        if abs(a_['z'] - b_['z']) > 2.5 and b_['t'] > a_['t']: m = int((b_['t'] - a_['t']) * SR); x = np.convolve(np.random.default_rng(3).standard_normal(m), np.ones(160) / 160, 'same') * np.sin(np.linspace(0, PI, m)) ** 2 * .035; k0 = int(a_['t'] * SR); m = max(0, min(m, N - k0)); vt[k0:k0 + m] += x[:m].astype(np.float32)      # barely audible air while the camera flies (owner 2026-12-25: the old one was too loud)
    vt.astype(np.float32).tofile(a.out + '/mix.f32')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', str(FPS), '-i', tmp + '/f%05d.jpg', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', a.out + '/mix.f32', '-af', 'loudnorm=I=-15:TP=-1.5', '-t', f'{total:.2f}', '-c:v', 'libx264', '-crf', '19', '-preset', 'medium', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', a.out + '/video.mp4'], check=True)


if __name__ == '__main__':
    if sys.argv[1] == '--fetch':
        with cf.ThreadPoolExecutor(24) as ex: print('tiles', sum(bool(b) for b in ex.map(tile, open(sys.argv[2]).read().split())), flush=True)
    elif sys.argv[1] == '--bases':          # clean pictures for thumbnails: --bases bases.json out ; [{"name","c","z","p","b","x","sea"}]
        B = json.load(open(sys.argv[2])); out = sys.argv[3]; os.makedirs(out, exist_ok=True); W, H = 1920, 1080; K = [dict(q, t=i * 10 + d) for i, q in enumerate(B) for d in (0, 9)]
        P = dict(cam=K, labels=[], big=[], photos=[], caps=[], geo={}, exag=1.6, sea=[], rise=any(q.get('rise') for q in B), carve=next((q['carve'] for q in B if q.get('carve')), None), lakepoly=next((q['lakepoly'] for q in B if q.get('lakepoly')), None)); setup(P, W, H, len(B) * 10); G['vig'][:] = 256
        for i, q in enumerate(B): P['sea'] = [dict(to=q.get('sea', 0), at=-9, dur=1)]; P['lake'] = [dict(to=q.get('lake', 0), at=-9, dur=1)]; cv2.imwrite(f"{out}/base_{q['name']}.jpg", frame(P, i * 10 + 2, W, H)[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 95])
    else: main()
