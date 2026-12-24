#!/usr/bin/env python3
"""Next item of the globe engine: geo3d/queue/*.json with date <= today that was not sent (geo3d/done.txt); one Short and one long a day at most. A Short waits for its long ("pair")."""
import datetime, glob, json, os, sys
from zoneinfo import ZoneInfo
H = os.path.dirname(os.path.abspath(__file__)); day = str(datetime.datetime.now(ZoneInfo('Europe/Zurich')).date()); log = [l.split() for l in open(H + '/done.txt')] if os.path.exists(H + '/done.txt') else []; done = {l[1] for l in log}; old = {x['file'] for x in json.load(open(H + '/../episodes/long/done.json'))}
if not any(l[0] == day for l in log):
    for f in sorted(glob.glob(H + '/queue/*.json')):
        d = json.load(open(f)); n = os.path.basename(f)
        if n in done or d.get('date', n[:10]) > day or (d.get('pair') and d['pair'] not in done | old): continue
        print('geo3d/queue/' + n); break
