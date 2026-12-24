#!/usr/bin/env python3
"""Cinematic geography engine for SIMPLY GEOGRAPHIC (owner 2026-12-24: "the old map looks cheap, find other maps, look how others do it").
MapLibre GL (open source): real 3D globe with atmosphere, sharp Sentinel-2 satellite pictures (2016 edition, CC BY 4.0), real mountains
(open Terrarium elevation), one continuous camera, glowing lines drawn on the ground, labels pinned to places, photos full screen.
    python3 geo3d/geo.py item.json out [--stills 1,4.5] [--size 1080x1920]
item: scenes [{"say", "cam":{c,z,p,b[,hop]}, ...}]; times "at" = "@word" of its scene. See sample.json."""
import argparse, asyncio, json, os, re, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); FPS = 30


async def voice(text, out, v):
    import edge_tts
    W = []
    with open(out, 'wb') as f:
        async for c in edge_tts.Communicate(text, v, rate='+6%', boundary='WordBoundary').stream():
            if c['type'] == 'audio': f.write(c['data'])
            elif c['type'] == 'WordBoundary': W.append((c['offset'] / 1e7, (c['offset'] + c['duration']) / 1e7, c['text']))
    return W


def say(text, mp3, v=None):
    import time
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
    k = re.sub(r'\W', '', v).lower(); return t0 + next((max(0, a - .08) for a, b, w in words if re.sub(r'\W', '', w).lower().startswith(k)), 0)


def build(it, out):
    t = .15; P = dict(cam=[], labels=[], big=[], photos=[], caps=[], geo=json.loads(json.dumps(it.get('geo', {}))), exag=it.get('exag', 1.5)); clips = []
    for i, s in enumerate(it['scenes']):
        mp3 = f'{out}/v{i}.mp3'; w = say(s['say'], mp3, it.get('voice')); d = w[-1][1] + s.get('hold', .12); clips.append((t, mp3)); toks = s['say'].split()
        for k, c in enumerate(s['cam'] if isinstance(s['cam'], list) else [s['cam']]): P['cam'].append(dict(c, t=at(c.get('at'), w, t, 0 if i == 0 and k == 0 else min(d * .8, c.get('dur', 2.6)))))
        for key in ('labels', 'big', 'photos'):
            for q in s.get(key, []):
                q = dict(q); q['at'] = at(q.get('at'), w, t); q['out'] = at(q['out'], w, t) if 'out' in q else t + d - .1
                if 'src' in q: q['src'] = 'file://' + os.path.abspath(q['src'])
                P[key].append(q)
        for k, v in s.get('geo', {}).items(): P['geo'][k].update({a: (at(b, w, t) if a in ('at', 'out') else b) for a, b in v.items()})
        cur = []; hot = {re.sub(r'\W', '', x).lower() for x in s.get('hot', [])}; punct = {}      # the voice service drops punctuation: take the words from the script
        for j, (a, b, x) in enumerate(w):
            tok = toks[j] if len(toks) == len(w) else x; cur.append((a, b, tok))
            if len(cur) >= 4 or re.search(r'[.,!?:]$', tok) or j == len(w) - 1:
                nx = w[j + 1][0] if j + 1 < len(w) else d; P['caps'].append((t + cur[0][0] - .05, t + nx - .05, ' '.join(f'<b>{y[2]}</b>' if re.sub(r'\W', '', y[2]).lower() in hot else y[2] for y in cur))); cur = []
        t += d
    P['cam'].append(dict(P['cam'][-1], t=t + 3, z=P['cam'][-1]['z'] + .35, b=P['cam'][-1].get('b', 0) + 8)); P['cam'].sort(key=lambda c: c['t'])
    for g in P['geo'].values(): g.setdefault('at', 1e9)
    return P, t + .5, clips


def shoot(P, W, H, ts, tmp, tag):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--allow-file-access-from-files']); g = b.new_page(viewport=dict(width=W, height=H)); g.on('console', lambda m: print('page:', m.text[:200], flush=True) if m.type == 'error' else None)
        g.goto('file://' + os.path.join(HERE, 'page.html')); g.wait_for_function('window.maplibregl'); g.evaluate('it=>init(it)', P)
        for n, t in ts:
            g.evaluate('t=>frame(t)', t); g.screenshot(path=f'{tmp}/{tag}{n:05d}.jpg', type='jpeg', quality=94)
        b.close()


def main():
    A = argparse.ArgumentParser(); A.add_argument('item'); A.add_argument('out'); A.add_argument('--stills'); A.add_argument('--size', default='1080x1920'); a = A.parse_args(); it = json.load(open(a.item)); W, H = map(int, a.size.split('x')); tmp = a.out + '/f'; os.makedirs(tmp, exist_ok=True)
    P, total, clips = build(it, a.out); print('seconds', round(total, 1), 'cam', [(round(c['t'], 1), c['z']) for c in P['cam']], flush=True)
    if a.stills:
        ts = [(int(float(x) * 100), float(x)) for x in a.stills.split(',')] if a.stills != 'auto' else [(int(x * 100), x) for x in [.3 + i * 1.5 for i in range(int(total / 1.5))]]; shoot(P, W, H, ts, a.out, 's'); return
    n = int(total * FPS); k = os.cpu_count() or 2; J = [[(i, i / FPS) for i in range(n * j // k, n * (j + 1) // k)] for j in range(k)]
    with ProcessPoolExecutor(k) as ex: list(ex.map(shoot, [P] * k, [W] * k, [H] * k, J, [tmp] * k, ['f'] * k))
    inp = sum([['-i', c] for _, c in clips], []); f = ''.join(f'[{i + 1}]adelay={int(t * 1000)}:all=1[a{i}];' for i, (t, _) in enumerate(clips)) + ''.join(f'[a{i}]' for i in range(len(clips))) + f'amix={len(clips)}:normalize=0,loudnorm=I=-15:TP=-1.5[a]'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', str(FPS), '-i', tmp + '/f%05d.jpg', *inp, '-filter_complex', f, '-map', '0:v', '-map', '[a]', '-t', f'{total:.2f}', '-c:v', 'libx264', '-crf', '18', '-preset', 'medium', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', a.out + '/video.mp4'], check=True)


if __name__ == '__main__': main()
