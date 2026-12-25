#!/usr/bin/env python3
"""THE ONE Telegram hand-over of ALL channels (owner 2026-12-25). The same file lives in week/ of what-if-stickman-studio,
atlas-geography-studio and realistic-cartoon-video-studio: change it in all three (week/README.md).
Exactly 7 messages, always in this order, nothing else, no labels:
  1 CHANNEL - LONG | CHANNEL - SHORT 1|2|3     2 video     3 thumbnail     4 title     5 description     6 tags     7 Instagram + TikTok (one text)
Messages 4-7 are one-tap copy boxes. The video is uploaded first (silently, then removed) so that the seven messages follow each other
within seconds and packages of different repositories cannot mix."""
import html, json, mimetypes, os, re, subprocess, sys, tempfile, time, urllib.error, urllib.request, uuid
NAMES = {'pribehobox': 'PRÍBEHOBOX', 'gni': 'GET NEW INFOS', '3d': '3D VERSTEHT', 'nowmation': 'NOWMATION', 'naucime': 'NAUČÍME SA', 'ql': 'QUIETLY LEGENDARY', 'geo': 'SIMPLY GEOGRAPHIC'}
TOKEN = (os.environ.get('TELEGRAM_BOT_TOKEN') or os.environ.get('TG_TOKEN') or '').strip(); CHAT = (os.environ.get('TELEGRAM_CHAT_ID') or os.environ.get('TG_CHAT') or '').strip()
TEST = os.environ.get('TGPACK_TEST'); LOG = []


def call(method, fields, files=None, must=True):
    if TEST: LOG.append((method, dict(fields), sorted(files or {}))); return {'message_id': len(LOG), 'video': {'file_id': 'FILE'}}
    if not TOKEN or not CHAT: sys.exit('Telegram token or chat missing')
    b = uuid.uuid4().hex; body = b''
    for k, v in {**fields, 'chat_id': CHAT}.items(): body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    for k, p in (files or {}).items(): body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"; filename="{os.path.basename(p)}"\r\nContent-Type: {mimetypes.guess_type(p)[0] or "application/octet-stream"}\r\n\r\n'.encode() + open(p, 'rb').read() + b'\r\n'
    body += f'--{b}--\r\n'.encode(); err = ''
    for n in range(4):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(f'https://api.telegram.org/bot{TOKEN}/{method}', data=body, headers={'Content-Type': 'multipart/form-data; boundary=' + b}), timeout=900))['result']
        except urllib.error.HTTPError as e:
            err = e.read().decode(errors='replace')[:200]
            if e.code == 429: time.sleep(int((re.search(r'"retry_after":(\d+)', err) or [0, 5])[1]) + 1); continue
        except Exception as e: err = str(e).replace(TOKEN, '***')[:200]
        print(method, 'retry', n + 1, err, flush=True); time.sleep(4 * (n + 1))
    if must: sys.exit(f'telegram {method} failed: {err}')


def probe(v):
    r = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height:format=duration', '-of', 'json', v], capture_output=True, text=True, check=True).stdout); return r['streams'][0]['width'], r['streams'][0]['height'], float(r['format']['duration'])


def shrink(v, limit=47.5e6):
    """Telegram takes 50 MB: two-pass copy, a Short stays 1080x1920, a long goes to 1280x720"""
    if os.path.getsize(v) <= limit: return v
    w, h, d = probe(v); out = v[:-4] + '_tg.mp4'; br = int(45e6 * 8 / 1000 / d - 128)
    for _ in range(4):
        for p in ('1', '2'): subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', v, *(['-vf', 'scale=1280:-2'] if w > h else []), '-c:v', 'libx264', '-preset', 'medium', '-pix_fmt', 'yuv420p', '-b:v', f'{br}k', '-pass', p, '-passlogfile', v + '.log', *(['-an', '-f', 'null', '/dev/null'] if p == '1' else ['-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', out])], check=True)
        if os.path.getsize(out) <= limit: return out
        br = int(br * .85)
    sys.exit('video stays over 50 MB')


def picture(t):
    """thumbnail as a jpg Telegram shows directly (under 10 MB) + a small one for the player"""
    d = tempfile.mkdtemp(); big, small = d + '/thumbnail.jpg', d + '/s.jpg'; subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', t, '-frames:v', '1', '-q:v', '2', big], check=True); subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', t, '-frames:v', '1', '-vf', 'scale=320:320:force_original_aspect_ratio=decrease', '-q:v', '5', small], check=True); return big, small


def box(t, n=3900):
    """whole paragraphs from the start + the last one (hashtags) when it is too long for one message"""
    t = t.strip()
    if len(t) > n:
        ps = t.split('\n\n'); last = ps.pop() if ps[-1].lstrip().startswith('#') else ''; out = []
        for p in ps:
            if len('\n\n'.join(out + [p, last])) > n: break
            out.append(p)
        t = '\n\n'.join(x for x in out + [last] if x) or t[:n]
    return f'<code>{html.escape(t)}</code>'


def package(key, slot, video, thumb, title, desc, tags, social):
    """slot: 'LONG' or 1, 2, 3"""
    slot = str(slot).upper(); head = f'{NAMES[key]} – ' + ('LONG' if slot == 'LONG' else f'SHORT {slot}'); empty = [n for n, x in (('title', title), ('description', desc), ('tags', tags), ('caption', social)) if not (x or '').strip()]
    if empty or not os.path.exists(thumb): sys.exit(f'{head}: missing {empty or "thumbnail"}')      # an incomplete package is never sent
    v = shrink(video); w, h, d = (1080, 1920, 1) if TEST else probe(v); big, small = (thumb, thumb) if TEST else picture(thumb); size = {'width': w, 'height': h, 'duration': int(round(d)), 'supports_streaming': 'true'}
    up = call('sendVideo', {**size, 'disable_notification': 'true'}, {'video': v, 'thumbnail': small}); call('deleteMessage', {'message_id': up['message_id']}, must=False)
    call('sendMessage', {'text': f'<b>{head}</b>', 'parse_mode': 'HTML'}); q = {'disable_notification': 'true'}
    call('sendVideo', {**size, **q, 'video': up['video']['file_id']}); call('sendPhoto', q, {'photo': big})
    for t in (title, desc, tags, social): call('sendMessage', {'text': box(t), 'parse_mode': 'HTML', 'disable_web_page_preview': 'true', **q})
    print('telegram: sent', head)


def simple(key, slot, video, thumb, title, desc, hashtags, question='', lang='en', credit='', social='', tags=''):
    """from the raw texts of an engine (copyblocks.py next to the caller makes the description, tags and caption)"""
    from copyblocks import make
    b = make(title, desc, hashtags, question, lang, short=str(slot).upper() != 'LONG', credit=credit, social=social); package(key, slot, video, thumb, b[0], b[1], tags or b[2], b[3])
