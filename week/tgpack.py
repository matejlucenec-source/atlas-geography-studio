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


def loud(v, target=-14.0):
    """owner 2026-12-27: every channel at the same loudness. Measures the finished file (EBU R128); when it is off by more than 1 LU or the
    true peak is above -1 dBTP, the audio is normalised (two passes, the picture is copied untouched). Never stops a package."""
    try:
        m = subprocess.run(['ffmpeg', '-hide_banner', '-i', v, '-af', f'loudnorm=I={target}:TP=-1.5:LRA=11:print_format=json', '-vn', '-f', 'null', '-'], capture_output=True, text=True, timeout=900).stderr
        j = json.loads(m[m.rindex('{'):m.rindex('}') + 1]); i, tp = float(j['input_i']), float(j['input_tp'])
        if abs(i - target) <= 1 and tp <= -1: print(f'loudness ok {i:.1f} LUFS, peak {tp:.1f}'); return v
        out = v[:-4] + '_ln.mp4'; af = f"loudnorm=I={target}:TP=-1.5:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true"
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', v, '-map', '0:v:0', '-map', '0:a:0', '-c:v', 'copy', '-af', af, '-ar', '48000', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', out], check=True, timeout=900)
        print(f'loudness {i:.1f} LUFS, peak {tp:.1f} -> {target}'); return out
    except Exception as e: print('loudness not checked:', str(e)[:120]); return v


LANG = {'pribehobox': 'sk', 'naucime': 'sk', '3d': 'de'}
PIN = {'sk': 'Celý príbeh je v dlhom videu na kanáli: „{}“', 'en': 'The full story is in the long video on the channel: "{}"', 'de': 'Die ganze Geschichte im langen Video auf dem Kanal: „{}“'}
RELATED = {'sk': 'Súvisiace video (YouTube Studio)', 'en': 'Related video (YouTube Studio)', 'de': 'Ähnliches Video (YouTube Studio)'}


def related(key):
    """title of the long this channel sent last (week/log.txt + 'title' in week/sets.json), for the Short's Related video and pinned comment"""
    try:
        H = os.path.dirname(os.path.abspath(__file__)); L = [l.split() for l in open(os.path.join(H, 'log.txt'), encoding='utf-8') if len(l.split()) == 6]
        last = [l[4] for l in L if l[2] == key and l[3] == 'LONG' and l[5] == 'sent']
        if not last: return ''
        for st in json.load(open(os.path.join(H, 'sets.json'), encoding='utf-8')).get(key, []):
            if st.get('long') == last[-1]: return st.get('title', '')
    except Exception: pass
    return ''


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
    v = shrink(video if TEST else loud(video)); w, h, d = (1080, 1920, 1) if TEST else probe(v); big, small = (thumb, thumb) if TEST else picture(thumb); size = {'width': w, 'height': h, 'duration': int(round(d)), 'supports_streaming': 'true'}
    up = call('sendVideo', {**size, 'disable_notification': 'true'}, {'video': v, 'thumbnail': small}); call('deleteMessage', {'message_id': up['message_id']}, must=False)
    rt = related(key) if slot != 'LONG' else ''; lg = LANG.get(key, 'en')
    extra = f'\n{RELATED[lg]}: {html.escape(rt)}\n📌 <code>{html.escape(PIN[lg].format(rt))}</code>' if rt else ''      # owner: every Short points to its long (CLAUDE.md H d)
    if slot == '1': extra += '\n⏰ Zverejni najskôr 3 hodiny po dlhom videu.'      # owner 2026-12-31: Shorts uploaded minutes after another video of the channel stayed at 0-4 views (yt/stats)
    elif slot != 'LONG': extra += '\n⏰ Nie do 3 hodín po inom videu tohto kanála.'
    call('sendMessage', {'text': f'<b>{head}</b>{extra}', 'parse_mode': 'HTML'}); q = {'disable_notification': 'true'}
    call('sendVideo', {**size, **q, 'video': up['video']['file_id']}); call('sendPhoto', q, {'photo': big})
    for t in (title, desc, tags, social): call('sendMessage', {'text': box(t), 'parse_mode': 'HTML', 'disable_web_page_preview': 'true', **q})
    print('telegram: sent', head)


def simple(key, slot, video, thumb, title, desc, hashtags, question='', lang='en', credit='', social='', tags=''):
    """from the raw texts of an engine (copyblocks.py next to the caller makes the description, tags and caption)"""
    from copyblocks import make
    b = make(title, desc, hashtags, question, lang, short=str(slot).upper() != 'LONG', credit=credit, social=social); package(key, slot, video, thumb, b[0], b[1], tags or b[2], b[3])
