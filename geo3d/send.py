#!/usr/bin/env python3
"""Telegram: channel name first, then the video, then every text in its own message (easy to copy). Longs over 48 MB are shrunk."""
import html, json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import geo
it, v = json.load(open(sys.argv[1])), sys.argv[2]; T, CH = os.environ['TG_TOKEN'], os.environ['TG_CHAT']; long_ = it.get('kind') == 'long'; p = it['post']
def api(m, *a):
    r = subprocess.run(['curl', '-sS', '--max-time', '900', f'https://api.telegram.org/bot{T}/{m}', '--form-string', f'chat_id={CH}', *a], capture_output=True, text=True); ok = '"ok":true' in r.stdout; print(m, ok, '' if ok else r.stdout[:200].replace(T, '***')); return ok
def text(x, code=False): return api('sendMessage', '--form-string', 'parse_mode=HTML', '--form-string', 'text=' + (f'<code>{html.escape(x)}</code>' if code else x))
def extras():      # owner 2026-12-25: the YouTube tags were missing; Instagram/TikTok caption with at most 5 hashtags
    tags = p.get('tags') or ', '.join(h.strip('#') for h in p['hashtags'].split()); text('Tagy (YouTube):'); text(tags, True)
    text('Instagram + TikTok:'); text(p.get('caption', p['title']) + '\n' + ' '.join([h for h in p['hashtags'].split() if h.lower() != '#shorts'][:5]), True)
if v == 'extras': text('📺 <b>SIMPLY GEOGRAPHIC</b> 🇬🇧\nDoplnené tagy k videu: ' + html.escape(p['title'])); extras(); sys.exit()
text('━━━━━━━━━━━━━━\n📺 <b>SIMPLY GEOGRAPHIC</b> 🇬🇧\n' + ('DLHÉ VIDEO' if long_ else 'SHORT') + '\nNahraj iba na tento kanál.' + ('' if long_ else '\nV Štúdiu nastav „Súvisiace video“ na dlhé: ' + html.escape(it.get('pair_title', it.get('pair', ''))) if it.get('pair') else '') + (('\n⚠️ ' + html.escape(it['note'])) if it.get('note') else '') + '\n━━━━━━━━━━━━━━')
if os.path.getsize(v) > 48e6:
    d = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', v], capture_output=True, text=True).stdout); kb = int(47e6 * 8 / d / 1000 - 140); w = v + '.s.mp4'
    for q in (1, 2): subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', v, *(['-vf', 'scale=1280:-2'] if long_ else []), '-c:v', 'libx264', '-preset', 'slow', '-b:v', f'{kb}k', '-pass', str(q), *(['-an', '-f', 'null', '/dev/null'] if q == 1 else ['-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', w])], check=True)
    v = w
W, H = (1920, 1080) if long_ else (1080, 1920)
if not api('sendVideo', '-F', f'width={W}', '-F', f'height={H}', '-F', 'supports_streaming=true', '-F', f'video=@{v}'): sys.exit(1)
if os.path.exists('o/thumb.jpg'): api('sendDocument', '-F', 'document=@o/thumb.jpg')
desc = p['description'] + (('\n\n' + p['question']) if p.get('question') else '') + '\n\n' + geo.CREDIT + (('\n' + open('/tmp/music_credit.txt').read().strip()) if os.path.exists('/tmp/music_credit.txt') else '') + '\n\n' + p['hashtags']
text('Názov:'); text(p['title'], True); text('Popis:'); text(desc, True)
extras()
