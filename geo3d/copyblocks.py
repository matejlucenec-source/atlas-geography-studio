#!/usr/bin/env python3
"""ONE hand-over format for every Telegram bot of every channel (owner 2026-12-22). The same file lives in what-if-stickman-studio
(nowmation/), atlas-geography-studio (scripts/) and realistic-cartoon-video-studio (ql/, daily/engine/): change it in all of them.

After the photo + video, FIVE messages, each one a single tap-to-copy box with NO label, always in this order:
  1. TITLE
  2. YOUTUBE DESCRIPTION + up to 8 hashtags at the end      (max 5000 characters on YouTube; Telegram shows max 4096, we keep < 4000)
  3. YOUTUBE TAGS                                    (comma-separated, max 500 characters on YouTube)
  4. INSTAGRAM caption + 5 hashtags                  (Instagram allows max 5 hashtags since Dec 2025)
  5. TIKTOK caption + 5 hashtags                     (TikTok allows max 5 hashtags since Aug 2025)

Hashtag rules (checked 2026-12-22, see the sources at the bottom):
  - YouTube: up to 8 hashtags that describe the video (owner 2026-12-22: more than 3-5). Up to 3 appear above the title, the rest
    are clickable search links in the description; more than 60 = YouTube ignores all of them;
    unrelated or misleading hashtags break YouTube's policy. Shorts: #shorts is one of them.
  - Instagram / TikTok: max 5, specific topic tags. Never #fyp #foryou #viral #trending #explore (no proven effect, they only
    take a slot of the 5). No #shorts outside YouTube.
Sources: support.google.com/youtube/answer/6390658 (hashtags), support.google.com/youtube/answer/12948449 (description),
socialmediatoday.com 2025-12-18 (Instagram 5-hashtag limit), cloutfluence.com TikTok hashtag cap (Aug 2025, 4000-character caption).

    python3 copyblocks.py preview --title T --desc FILE --hashtags "#a #b" [--question Q] [--short] [--lang en]
"""
import html, re

BAN = {'#fyp', '#foryou', '#foryoupage', '#fy', '#viral', '#trending', '#explore', '#xyzbca', '#viralvideo', '#reels', '#short'}
YT_DESC_MAX, TG_MAX, YT_TAGS_MAX, IG_MAX, TT_MAX = 5000, 3900, 500, 2200, 4000
FOLLOW = {'en': 'Follow for more 🔔', 'sk': 'Sleduj nás, nech ti nič neujde 🔔', 'de': 'Folge uns, damit du nichts verpasst 🔔'}


def clean_tags(tags, n=5, allow_shorts=False):
    """'#a #b ...' or list -> up to n unique, real hashtags (banned filler removed)"""
    if isinstance(tags, str): tags = re.findall(r'#[\w\u00C0-\u024F]+', tags)
    out, seen = [], set()
    for t in tags:
        t = '#' + t.lstrip('#').strip()
        k = t.lower()
        if len(t) < 3 or k in seen or k in BAN or (k == '#shorts' and not allow_shorts): continue
        seen.add(k); out.append(t)
    return out[:n]


def strip_hashtag_lines(text):
    """remove trailing lines that are only hashtags (they are added again in the right number)"""
    lines = text.rstrip().split('\n')
    while lines and re.fullmatch(r'\s*(#[\w\u00C0-\u024F]+\s*)+', lines[-1]): lines.pop()
    return '\n'.join(lines).rstrip()


def fit(text, n):
    """keep whole paragraphs from the start + the last one (hashtags), drop what does not fit in between"""
    text = text.strip()
    if len(text) <= n: return text
    ps = text.split('\n\n'); last = ps[-1] if ps[-1].lstrip().startswith('#') else ''
    body = ps[:-1] if last else ps; out = []
    for p in body:
        if len('\n\n'.join(out + [p, last])) > n: break
        out.append(p)
    res = '\n\n'.join(out + ([last] if last else []))
    return res if res.strip() else text[:n]


def yt_tags(title, text='', extra=()):
    """YouTube tags (max 500 characters): only phrases a person really types: the title, the title without its tail in brackets,
    the main question part, the topic hashtags as words (camelCase split) and extra phrases. YouTube itself says tags matter
    little (mainly misspellings), so no machine-made word chains."""
    def norm(x): return re.sub(r'\s+', ' ', re.sub(r'[^\w\s\'-]', ' ', x.lower())).strip()
    out = [norm(title), norm(re.sub(r'\(.*?\)', '', title))]
    out += [norm(p) for p in re.split(r'[?:!|.]', title) if len(norm(p).split()) >= 2]
    out += [norm(re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', h[1:])) for h in clean_tags(text, n=10)]
    out += [norm(x) for x in extra]
    seen, res, n_ = set(), [], 0
    for x in out:
        if not x or x in seen: continue
        if n_ + len(x) + 2 > YT_TAGS_MAX - 20 or len(res) >= 15: break
        seen.add(x); res.append(x); n_ += len(x) + 2
    return ', '.join(res)


def make(title, desc, hashtags, question='', lang='en', short=True, extra_tags=(), credit='', social=''):
    """-> [title, youtube description, youtube tags, instagram caption, tiktok caption]"""
    title = title.strip(); question = question.strip(); desc = strip_hashtag_lines(desc or '')
    topic = clean_tags(hashtags + ' ' + ' '.join(re.findall(r'#[\w\u00C0-\u024F]+', desc or '')), n=10)
    yt_h = topic[:7] + ['#shorts'] if short else topic[:8]
    yt = '\n\n'.join(x for x in (desc, question, credit, ' '.join(yt_h)) if x)
    yt = fit(yt, min(YT_DESC_MAX, TG_MAX))
    tags = yt_tags(title, ' '.join(topic), extra_tags)
    social5 = ' '.join(topic[:5])
    hook = (strip_hashtag_lines(social).split('\n\n')[0] if social.strip() else '') or (desc.split('\n\n')[0] if desc else title)
    if len(hook) > 300: hook = hook[:hook.rfind(' ', 0, 300)] + '…'
    ig = '\n\n'.join(x for x in (title, hook if hook != title else '', (question + ' 👇') if question else '', FOLLOW.get(lang, ''), social5) if x)
    tt = '\n\n'.join(x for x in (title, (question + ' 👇') if question else '', social5) if x)
    return [title, yt, tags, fit(ig, IG_MAX), fit(tt, TT_MAX)]


def as_html(block):
    """one tap = copy (Telegram copies a <code> box on tap); no label inside"""
    return f'<code>{html.escape(block)}</code>'


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(); ap.add_argument('cmd'); ap.add_argument('--title'); ap.add_argument('--desc')
    ap.add_argument('--hashtags', default=''); ap.add_argument('--question', default=''); ap.add_argument('--short', action='store_true')
    ap.add_argument('--lang', default='en')
    a = ap.parse_args()
    d = open(a.desc, encoding='utf-8').read() if a.desc else ''
    for i, b in enumerate(make(a.title, d, a.hashtags, a.question, a.lang, a.short)):
        print(f'----- {i + 1} ({len(b)} chars)\n{b}')
