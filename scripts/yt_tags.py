import re


def yt_tags(title, text='', extra=()):
    """YouTube tags (owner 2026-12-17: own message with only the tags): title phrase + title keywords + hashtags, comma-separated, < 480 chars."""
    stop = set('have has had be will can a an the of in on to is are was why how what who when if and or for with your you it its this that do does did so de na sa je to a v vo z zo ze že ako čo prečo keď by si sa sme ste'.split())
    t = re.sub(r'[^\w\s\'-]', ' ', title.lower()).split()
    out = [' '.join(t)] if t else []
    out += [' '.join(t[i:i + 2]) for i in range(len(t) - 1) if t[i] not in stop and t[i + 1] not in stop]
    out += [w for w in t if w not in stop and len(w) > 2]
    out += [h[1:] for h in re.findall(r'#\w+', text) if h.lower() not in ('#shorts', '#fyp', '#short')]
    out += list(extra)
    seen, res, n = set(), [], 0
    for x in out:
        x = x.strip()
        if not x or x in seen: continue
        if n + len(x) + 2 > 480: break
        seen.add(x); res.append(x); n += len(x) + 2
    return ', '.join(res)
