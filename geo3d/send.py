#!/usr/bin/env python3
"""send.py item.json video.mp4 -> the 7 Telegram messages that are the same on every channel (week/tgpack.py, owner 2026-12-25). TG_SLOT = LONG, 1, 2 or 3."""
import json, os, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, os.path.join(H, '..', 'week')]; import geo, tgpack
it, v = json.load(open(sys.argv[1], encoding='utf-8')), sys.argv[2]; p = it['post']; long_ = it.get('kind') == 'long'; music = '/tmp/music_credit.txt'
h = [x for x in p['hashtags'].split() if x.lower() != '#shorts']; tail = ' '.join(h[:7] + ([] if long_ else ['#shorts']))
desc = '\n\n'.join(x for x in (p['description'], p.get('question', ''), geo.CREDIT + (('\n' + open(music).read().strip()) if os.path.exists(music) else ''), tail) if x)
from copyblocks import yt_tags
tgpack.package('geo', os.environ.get('TG_SLOT') or ('LONG' if long_ else '1'), v, 'o/thumb.jpg', p['title'], desc, p.get('tags') or yt_tags(p['title'], p['hashtags']), p.get('caption', p['title']) + '\n\n' + ' '.join(h[:5]))
