"""Background music for nowMation. If music/<mood>/*.mp3|wav files exist (tracks you are allowed to use), one is picked.
Otherwise a soft, original piano + pad score is synthesized (no licence issues, never the same twice)."""
import glob, os, random, subprocess
import numpy as np
from scipy.signal import fftconvolve

SR = 48000
NOTE = {n: i for i, n in enumerate(['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'])}
MOODS = {   # chord progressions (root names + minor flag), tempo in seconds per chord
    'tension':  ([('A', 1), ('F', 0), ('D', 1), ('E', 0)], 3.2),
    'sad':      ([('A', 1), ('F', 0), ('C', 0), ('G', 0)], 3.6),
    'wonder':   ([('C', 0), ('G', 0), ('A', 1), ('F', 0)], 3.4),
    'warm':     ([('F', 0), ('C', 0), ('G', 0), ('A', 1)], 3.4),
    'mystery':  ([('D', 1), ('A#', 0), ('G', 1), ('A', 0)], 3.8),
}


def hz(name, octave):
    return 440.0 * 2 ** ((NOTE[name] + 12 * (octave + 1) - 69) / 12)


def piano(f, dur, vel=0.5):
    t = np.arange(int(dur * SR)) / SR
    env = np.exp(-t * 2.2) * (1 - np.exp(-t * 400))
    s = sum(a * np.sin(2 * np.pi * f * k * t) * np.exp(-t * k * 0.8) for k, a in ((1, 1), (2, 0.45), (3, 0.18), (4, 0.08)))
    return (s * env * vel).astype(np.float32)


def pad(f, dur):
    t = np.arange(int(dur * SR)) / SR
    env = np.minimum(1, t / 1.2) * np.minimum(1, (dur - t) / 1.2)
    s = sum(np.sin(2 * np.pi * f * d * t + d) for d in (0.996, 1.0, 1.004)) / 3
    return (s * env * 0.12).astype(np.float32)


def reverb(x, secs=2.8, mix=0.35, seed=0):
    rng = np.random.default_rng(seed); n = int(secs * SR)
    ir = rng.standard_normal(n).astype(np.float32) * np.exp(-np.arange(n) / SR * 3.0).astype(np.float32)
    ir /= np.abs(ir).sum() ** 0.5 * 6
    wet = fftconvolve(x, ir)[:len(x)]
    return (1 - mix) * x + mix * wet.astype(np.float32)


def felt(f, dur, vel=0.5):
    """Soft felt piano: slow-ish attack, few overtones, long gentle decay (like the calm German explainer reels)."""
    t = np.arange(int(dur * SR)) / SR
    env = np.exp(-t * 0.9) * (1 - np.exp(-t * 60))
    s = sum(a * np.sin(2 * np.pi * f * k * t) * np.exp(-t * k * 1.6) for k, a in ((1, 1), (2, 0.22), (3, 0.05)))
    return (s * env * vel).astype(np.float32)


def synth(total, mood='sad', seed=0):
    """Owner 2026-12-17: the old music did not fit. Now: sparse, slow solo felt piano with a faint pad, lots of air.
    One low bass note per chord, then 2-3 quiet melody notes; never busy, never a beat."""
    rnd = random.Random(seed)
    prog, step = MOODS.get(mood, MOODS['sad']); step *= 1.5
    n = int((total + 6) * SR); out = np.zeros(n, np.float32); names = list(NOTE)
    i, t0 = 0, 0.0
    def put(seg, at):
        a = int(at * SR); out[a:a + len(seg)] += seg[:max(0, n - a)]
    while t0 < total + 2:
        root, minor = prog[i % len(prog)]
        r = NOTE[root]; chord = [names[r], names[(r + (3 if minor else 4)) % 12], names[(r + 7) % 12]]
        for k, nm in enumerate(chord[:2]): put(pad(hz(nm, 3), step + 2) * 0.35, t0)
        put(felt(hz(chord[0], 2), step + 3, 0.30), t0)
        put(felt(hz(chord[2], 3), step + 3, 0.16), t0 + 0.04)
        slots = sorted(rnd.sample([0.25, 0.4, 0.55, 0.7, 0.85], 2 + (rnd.random() < 0.4)))
        for u in slots:
            nm = rnd.choice(chord); octv = 4 + (rnd.random() < 0.3)
            put(felt(hz(nm, octv), 4.0, 0.13 + rnd.random() * 0.05), t0 + u * step + rnd.uniform(-0.05, 0.05))
        t0 += step; i += 1
    out = reverb(out, secs=3.5, mix=0.45, seed=seed)
    out /= max(1e-6, np.abs(out).max()); out *= 0.38
    fade = int(3 * SR); out[int(total * SR) - fade:int(total * SR)] *= np.linspace(1, 0, fade); out[int(total * SR):] = 0
    return out[:int(total * SR)]


def load_track(path, total):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32).copy()
    if len(x) < total * SR: x = np.tile(x, int(total * SR / max(1, len(x))) + 1)
    x = x[:int(total * SR)]; fade = int(2.5 * SR); x[-fade:] *= np.linspace(1, 0, fade)
    return x / max(1e-6, np.abs(x).max()) * 0.5


CREDIT = '/tmp/music_credit.txt'
IC = 'https://incompetech.com/music/royalty-free/'
MOOD_FEEL = {'tension': ('Suspenseful', 'Intense', 'Driving', 'Action', 'Dark'), 'mystery': ('Mysterious', 'Dark', 'Suspenseful'),
             'sad': ('Somber', 'Calming'), 'warm': ('Calming', 'Relaxed'), 'wonder': ('Mystical', 'Calming', 'Mysterious'),
             'reflect': ('Somber', 'Sentimental', 'Calming', 'Mysterious')}   # Kennwerte-like parables (owner 2026-12-20)
BAD_CALM = ('Grooving', 'Humorous', 'Bouncy', 'Silly', 'Action', 'Driving', 'Epic', 'Intense', 'Aggressive')
BAD_TENSE = ('Grooving', 'Humorous', 'Bouncy', 'Silly', 'Calming', 'Relaxed', 'Bright', 'Uplifting', 'Peaceful', 'Romantic')
CLASSICAL = ('waltz', 'canon', 'gymnop', 'sonata', 'nocturne', 'beethoven', 'bach', 'mozart', 'chopin', 'satie', 'grieg', 'tchaik',
             'vivaldi', 'handel', 'brahms', 'liszt', 'schubert', 'debussy', 'adeste', 'minuet', 'prelude', 'fugue', 'symphony', 'christmas', 'jingle')


def incompetech(total, mood, seed):
    """Owner 2026-12-17: real library music instead of our synth. Kevin MacLeod / incompetech.com, CC BY 4.0
    (free for monetized videos with the credit line in the description: telegram_send.py appends /tmp/music_credit.txt).
    Downloaded fresh on the GitHub runner every run, nothing stored. Calm, slow, piano/ambient first (Kernwerte-like)."""
    import json, urllib.request, urllib.parse
    cache = '/tmp/ic_pieces.json'
    P = None
    if os.path.exists(cache):
        try: P = json.load(open(cache))
        except Exception: os.remove(cache)
    for k in range(3):                                   # the site is sometimes slow: retry, never cache a broken file
        if P is not None: break
        try:
            raw = urllib.request.urlopen(urllib.request.Request(IC + 'pieces.json', headers={'User-Agent': 'Mozilla/5.0'}), timeout=60).read()
            P = json.loads(raw); open(cache, 'wb').write(raw)
        except Exception as e:
            print('music list retry', k, str(e)[:80], flush=True); import time; time.sleep(5)
    if P is None: raise RuntimeError('no track list')
    want = MOOD_FEEL.get(mood, MOOD_FEEL['sad']); tense = mood in ('tension', 'mystery')
    bad = BAD_TENSE if tense else BAD_CALM
    def ok(p):
        f = str(p.get('feel', '')); ttl = (str(p.get('title', '')) + ' ' + str(p.get('filename', ''))).lower()
        try: bpm = float(p.get('bpm') or 0)
        except ValueError: bpm = 0
        if any(c in ttl for c in CLASSICAL): return False      # owner 2026-12-17: "nie Beethoven"
        if tense: return any(w in f for w in want) and not any(b in f for b in bad)
        return any(w in f for w in want) and not any(b in f for b in bad) and (bpm == 0 or bpm <= 110)
    pool = [p for p in P if ok(p)]
    ins = lambda p: str(p.get('instruments', ''))
    if tense:   # modern tension: synths, pulses, percussion, low strings (thriller / documentary suspense), not a solo piano or orchestra piece
        modern = [p for p in pool if any(k in ins(p) for k in ('Synth', 'Percussion', 'Drum', 'Bass', 'Electronic', 'Pad'))]
        pool = modern if len(modern) >= 5 else pool
    else:
        piano = [p for p in pool if 'Piano' in ins(p) or 'Strings' in ins(p)]
        pool = piano if len(piano) >= 5 else pool
    if not pool: raise RuntimeError('no track')
    rnd = random.Random(seed)
    for _ in range(4):
        p = rnd.choice(pool)
        try:
            path = f'/tmp/ic_{seed}.mp3'
            if not os.path.exists(path):
                url = IC + 'mp3-royaltyfree/' + urllib.parse.quote(urllib.parse.unquote(p['filename']))
                open(path, 'wb').write(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=90).read())
            x = load_track(path, total)
            open(CREDIT, 'w').write(f'Music: "{p["title"]}" Kevin MacLeod (incompetech.com), licensed under Creative Commons: By Attribution 4.0 License, http://creativecommons.org/licenses/by/4.0/')
            print('music: incompetech', p['title'], flush=True)
            return x * 0.8
        except Exception as e:
            print('music track failed', p.get('title'), str(e)[:120], flush=True)
            if os.path.exists(f'/tmp/ic_{seed}.mp3'): os.remove(f'/tmp/ic_{seed}.mp3')
    raise RuntimeError('downloads failed')


def music(total, mood, seed, root='music'):
    files = sorted(glob.glob(os.path.join(root, mood, '*.mp3')) + glob.glob(os.path.join(root, mood, '*.wav')))
    if files: return load_track(random.Random(seed).choice(files), total)
    if os.environ.get('MUSIC', 'library') == 'library':
        try: return incompetech(total, mood, seed)
        except Exception as e: print('music: library failed, own piano instead:', str(e)[:150], flush=True)
    return synth(total, mood, seed)
