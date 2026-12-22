#!/usr/bin/env python3
"""Send the five tap-to-copy hand-over boxes (copyblocks.py: title / YouTube description+hashtags / YouTube tags / Instagram /
TikTok) for output/post_title.txt + post_desc.txt (+ post_social.txt). Owner 2026-12-22: the same format in every bot.
    python3 scripts/tg_blocks.py output short|long        env TG_TOKEN, TG_CHAT"""
import json, os, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from copyblocks import make, as_html

od, kind = sys.argv[1], sys.argv[2]
rd = lambda f: open(os.path.join(od, f), encoding='utf-8').read().strip() if os.path.exists(os.path.join(od, f)) else ''
desc = rd('post_desc.txt'); social = rd('post_social.txt')
blocks = make(rd('post_title.txt'), desc, desc + ' ' + social, '', 'en', short=(kind == 'short'), social=social)
tok, chat = os.environ['TG_TOKEN'], os.environ['TG_CHAT']
for b in blocks:
    data = urllib.parse.urlencode({'chat_id': chat, 'text': as_html(b), 'parse_mode': 'HTML', 'disable_web_page_preview': 'true'}).encode()
    for k in range(4):
        try:
            r = json.load(urllib.request.urlopen(f'https://api.telegram.org/bot{tok}/sendMessage', data, timeout=60))
            if r.get('ok'): break
        except Exception as e:
            print('retry', k, str(e).replace(tok, '***')[:150]); time.sleep(5 * (k + 1))
    else: sys.exit('telegram sendMessage failed')
print('telegram blocks: sent', len(blocks))
