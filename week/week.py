#!/usr/bin/env python3
"""THE ONE calendar of all channels (owner 2026-12-25; the same file in all three repositories).
Get New Infos also gets one extra Short every day without another GNI package, from sets.json "gni_daily" (owner 2026-12-31).
Every channel has its day: LONG + SHORT 1; SHORT 2 two days later; SHORT 3 four days later (owner 2026-12-31: no channel silent for 4 days).
  Mon Príbehobox | Tue Get New Infos | Wed 3D Versteht | Thu nowMation | Fri Naučíme sa | Sat Quietly Legendary | Sun Simply Geographic
week/sets.json  {"key": [{"id": "...", "long": "file", "shorts": ["file1", "file2", "file3"]}, ...]}   in the order they are to be sent
week/log.txt    "date time key slot file start|sent|fail"
  week.py next            -> "key slot file" of the next package due now in this repository (nothing: all done, or one is being made)
  week.py mark KEY SLOT FILE start|sent|fail    -> writes the log and pushes it
  week.py stock           -> which channels have a complete set for their next day (exit 1 when one of the next 3 days is missing)
One package at a time, in the order long, 1, 2, 3; after a failure up to 3 tries a day. A long that was not ready on its day may still go out in the 2 days after."""
import datetime as D, json, os, subprocess, sys, time
from zoneinfo import ZoneInfo
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(H); sys.path.insert(0, H); Z = ZoneInfo('Europe/Zurich')
OFF = (0, 2, 4)                                         # days after the long: SHORT 1, 2, 3
DAY = {'pribehobox': 0, 'gni': 1, '3d': 2, 'nowmation': 3, 'naucime': 4, 'ql': 5, 'geo': 6}; START = '2026-12-26'
sets = lambda: json.load(open(os.path.join(H, 'sets.json'), encoding='utf-8'))
def log(): p = os.path.join(H, 'log.txt'); return [l.split() for l in open(p, encoding='utf-8') if len(l.split()) == 6] if os.path.exists(p) else []
date = D.date.fromisoformat
def there(key, f): return os.path.exists(os.path.join(ROOT, 'nori/videos', f + '_sk') if key == 'naucime' else os.path.join(ROOT, f))
def full(key, s): return len(s.get('shorts', [])) == 3 and all(there(key, f) for f in [s['long'], *s['shorts']])


def pick(now, L, S):
    """-> (key, slot, file) or None"""
    today = now.date()
    if str(today) < START: return None
    last = {}                                           # a package that is being made right now blocks the next one
    for l in L: last[(l[2], l[3], l[4])] = l
    for l in last.values():
        if l[5] == 'start' and now - D.datetime.fromisoformat(l[0] + 'T' + l[1]).replace(tzinfo=Z) < D.timedelta(hours=6): return None
    sent = {(l[2], l[4]): date(l[0]) for l in L if l[5] == 'sent'}; tries = lambda k, f: sum(1 for l in L if l[0] == str(today) and l[2] == k and l[4] == f and l[5] == 'start'); due = []
    for key, ss in S.items():
        if key not in DAY: continue                     # gni_daily: see below
        late = (today.weekday() - DAY[key]) % 7; done = [s for s in ss if (key, s['long']) in sent]; cur = max(done, key=lambda s: sent[(key, s['long'])]) if done else None
        fresh = cur and (today - sent[(key, cur['long'])]).days < 5
        if late <= 2 and not fresh:
            s = next((s for s in ss if (key, s['long']) not in sent and full(key, s)), None)
            if s: due.append((0, late, key, 'LONG', s['long']))
        if fresh:
            for n, f in enumerate(cur['shorts'], 1):
                if (key, f) not in sent and (today - sent[(key, cur['long'])]).days >= OFF[n - 1]: due.append((n, late, key, str(n), f)); break
    if S.get('gni_daily') and not any(l[0] == str(today) and l[2] == 'gni' and l[5] in ('start', 'sent') for l in L):   # owner 2026-12-31: Get New Infos every day
        f = next((f for f in S['gni_daily'] if ('gni', f) not in sent and there('gni', f)), None)
        if f: due.append((9, 0, 'gni', 'EXTRA', f))
    for _, _, key, slot, f in sorted(due):
        if tries(key, f) < 3: return key, slot, f


def mark(key, slot, f, st):
    now = D.datetime.now(Z); line = f'{now:%Y-%m-%d} {now:%H:%M} {key} {slot} {f} {st}\n'; g = lambda *a: subprocess.run(['git', '-C', ROOT, *a], capture_output=True, text=True)
    g('config', 'user.name', 'week-bot'); g('config', 'user.email', 'bot@users.noreply.github.com')
    for i in range(6):
        g('fetch', '-q', 'origin', 'main'); g('reset', '-q', '--hard', 'origin/main'); open(os.path.join(H, 'log.txt'), 'a', encoding='utf-8').write(line); g('add', 'week/log.txt'); g('commit', '-qm', f'week: {key} {slot} {st}')
        if g('push', '-q', 'origin', 'HEAD:main').returncode == 0: print(line.strip()); return
        time.sleep(3 + 3 * i)
    sys.exit('log not pushed')


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[0] == 'next': r = pick(D.datetime.now(Z), log(), sets()); print(*(r or []))
    elif a[0] == 'mark': mark(*a[1:5])
    elif a[0] == 'stock':
        t = D.datetime.now(Z).date(); sent = {(l[2], l[4]) for l in log() if l[5] == 'sent'}; bad = 0
        for key, ss in sorted([x for x in sets().items() if x[0] in DAY], key=lambda x: (DAY[x[0]] - t.weekday()) % 7):
            n = (DAY[key] - t.weekday()) % 7; ok = [s['id'] for s in ss if (key, s['long']) not in sent and full(key, s)]; part = [s['id'] for s in ss if (key, s['long']) not in sent and not full(key, s)]
            gone = n == 0 and any(l[0] == str(t) and l[2] == key and l[3] == 'LONG' and l[5] == 'sent' for l in log()); print(f'{t + D.timedelta(days=n)} {key}: ' + (f'READY {ok}' if ok else 'sent today' if gone else 'MISSING') + (f' unfinished {part}' if part else '')); bad |= n <= 3 and not ok and not gone
            try:                                     # owner 2026-12-27: too long Shorts are shown here (week/gate.py), never in Telegram
                import gate
                for s_ in ss:
                    if (key, s_['long']) in sent: continue
                    for f in s_.get('shorts', []):
                        for x in gate.faults(f): print(f'   ! {s_["id"]}: {f}: {x}')
            except Exception as e: print('   (gate not run:', str(e)[:80], ')')
        dq = [f for f in sets().get('gni_daily', []) if ('gni', f) not in sent]; print(f'gni_daily: {sum(there("gni", f) for f in dq)} ready of {len(dq)} waiting (one a day on days without another GNI package)')
        sys.exit(bad)
