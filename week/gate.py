#!/usr/bin/env python3
"""Short length gate for ALL channels (owner 2026-12-27; same file in all three repositories).
Our own numbers: Shorts over ~46 s (most were 50-65 s) got 9-550 views, 30-40 s ones about 1,000-1,300. The words decide the length.
  python3 week/gate.py file.json ...      -> words per Short, 'LONG' for long items; exit 1 when a Short has too many words
Limits: en 100, sk 95, de 95 words (about 40-44 s with our voices). Formats: nowmation .json (scenes/say), build3d episodes, ql/queue,
geo3d/queue, nori video names (nori/videos/<name>_sk/script.json)."""
import json, os, re, sys
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(H)
LIMIT = {'en': 100, 'sk': 95, 'de': 95}
W = lambda s: len(re.findall(r"[\w'’]+", s))


def texts(j):
    """spoken sentences of any of our item formats"""
    if isinstance(j, list): return [x if isinstance(x, str) else x.get('text', '') for x in j if isinstance(x, (str, dict))]
    for k in ('scenes', 'beats', 'shots', 'script', 'lines'):
        v = j.get(k)
        if isinstance(v, list) and v:
            out = []
            for x in v:
                if isinstance(x, str): out.append(x)
                elif isinstance(x, dict):
                    for kk in ('say', 'text', 'vo', 'line', 'narration', 'en', 'de', 'sk'):
                        if isinstance(x.get(kk), str): out.append(x[kk]); break
                        if isinstance(x.get(kk), dict): out.append(next(iter(x[kk].values()), '')); break
            if out: return out
        if isinstance(v, str) and v.strip(): return [v]
        if isinstance(v, dict) and v: return [s for s in v.values() if isinstance(s, str)]
    return []


def info(f):
    """-> (kind, lang, words) or None"""
    p = os.path.join(ROOT, f)
    if not p.endswith('.json'):
        q = os.path.join(ROOT, 'nori', 'videos', f + '_sk')
        if not os.path.isdir(q): return None
        meta = json.load(open(os.path.join(q, 'meta.json'), encoding='utf-8')) if os.path.exists(os.path.join(q, 'meta.json')) else {}
        return ('long' if meta.get('long') else 'short', 'sk', sum(W(t) for t in texts(json.load(open(os.path.join(q, 'script.json'), encoding='utf-8')))))
    if not os.path.exists(p): return None
    j = json.load(open(p, encoding='utf-8'))
    kind = j.get('kind') or ('long' if j.get('format') in ('16x9', 'long') or '_long' in f or '/long' in f else 'short')
    lang = j.get('only') or j.get('lang') or ('de' if 'build3d' in f else 'en')
    return (kind, lang, sum(W(t) for t in texts(j)))


def faults(f):
    r = info(f)
    if not r or r[0] == 'long' or r[2] == 0: return []
    kind, lang, n = r; lim = LIMIT.get(lang, 100)
    return [f'Short má {n} slov, najviac {lim} ({lang}): bude dlhší ako ~45 s'] if n > lim else []


if __name__ == '__main__':
    bad = 0
    for f in sys.argv[1:]:
        r = info(f); fl = faults(f); bad += bool(fl); print(f, r, 'OK' if not fl else 'TOO LONG: ' + fl[0])
    sys.exit(1 if bad else 0)
