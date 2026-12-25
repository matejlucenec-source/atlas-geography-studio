"""Writes the long "drain the Mediterranean" and its 3 Shorts (scenes + camera). python3 geo3d/med.py"""
import json, os
Q = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'queue'); GIB = [-5.55, 35.98]; MUN = [11.57, 48.14]
SRC = ['theneweuropean.co.uk (Sörgel killed on Christmas Day 1952 cycling to a lecture)', 'deutsche-biographie.de/117452629.html (35 km dam, -100 m / -200 m)', 'nature.com/articles/nature08555 (90 % of the water in a few months to two years)', 'nature.com/articles/s43247-024-01972-w (300 ridges in Sicily, 2024)', 'southampton.ac.uk 2025 (2 to 16 years)', 'nationalgeographic.com 2020 (salt up to two miles thick)', 'en.wikipedia.org/wiki/Messinian_salinity_crisis']
GEO = dict(dam=dict(line=[[-5.62 + .02 * k / 20, 36.03 - .2 * k / 20] for k in range(21)], color='#ff4a2e', w=4, grow=True, draw=1.0))
S = []
def s(say, cam=None, sea=None, lab=(), big=None, hot=(), hold=.12, geo=None, ch=None, dur=None):
    d = dict(say=say, hold=hold, hot=list(hot))
    if cam:
        cam = [cam] if isinstance(cam, tuple) else cam; d['cam'] = [dict(c=list(q[0]), z=q[1], p=q[2], b=q[3], **(dict(x=q[4]) if len(q) > 4 else {}), **(dict(at=q[5]) if len(q) > 5 else {})) for q in cam]
        if dur: d['cam'][-1]['dur'] = dur
    else: d['cam'] = []
    if sea: d['sea'] = [dict(to=sea[0], at=sea[1], dur=sea[2])]
    if lab: d['labels'] = [dict(text=q[0], p=q[1], at=q[2]) for q in lab]
    if big: d['big'] = [dict(q) for q in (big if isinstance(big, list) else [big])]
    if geo: d['geo'] = geo
    if ch: d['chapter'] = ch
    S.append(d)
B = lambda t, at, sub=None, **q: dict(text=t, at=at, **({'sub': sub} if sub else {}), **q)
CNT = lambda a, b, at, sub, dur=2.5: {'text': '{} m', 'from': a, 'to': b, 'at': at, 'dur': dur, 'sub': sub}
MED = [16, 38.2]
def film():
    S.clear()
    s("On Christmas Day, 1952, a man died in Munich. A car had hit his bicycle.", [([2, 40], 3.1, 0, 0), (MUN, 12.4, 58, -20)], lab=[('MUNICH', MUN, '@munich')], big=B('25 DEC 1952', '@1952'), hot=['bicycle'], dur=3.6, ch='Christmas Day, 1952')
    s("The driver, they say, was never found.", (MUN, 13.2, 66, 30), hot=['never'])
    s("His name was Herman Sörgel. He had been on his way to explain, one more time, how to drain the Mediterranean Sea.", ([14, 40], 4.6, 22, 0, 4), hot=['drain', 'mediterranean'], dur=3.8)
    s("He had worked on it for twenty-five years. And everybody has the same first thought. That's insane.", ([12, 38.6], 5.1, 35, 12, 8), big=B('25 years', '@twentyfive'), hot=['insane'])
    s("But the insane part isn't his plan. It's that this sea had probably been almost empty once before.", ([15, 37.5], 5.0, 40, -8, 14), sea=(-3200, '@probably', 2.6), hot=['empty', 'once'], hold=.5)
    s("And the way it came back may be the biggest flood in the history of this planet.", ([4, 36.6], 5.6, 52, 60, 14), sea=(0, '@came', 3.6), hot=['biggest', 'flood'])
    s("Look at what holds this whole sea together. One gap. Fourteen kilometers of water between Europe and Africa.", (GIB, 9.6, 48, 40, 2.2), lab=[('EUROPE', [-5.6, 36.35], '@europe'), ('AFRICA', [-5.5, 35.6], '@africa')], big=B('14 km', '@fourteen'), hot=['one', 'gap', 'fourteen'], dur=3.4, ch='The plug')
    s("Now do something stupid. Plug it.", (GIB, 10.6, 60, 70, 2.2), geo=dict(dam=dict(at='@plug')), hot=['plug'], hold=.5)
    s("You'd think nothing happens. Rivers still run in. The Nile. The Rhône. The Po.", ([15, 38.6], 4.7, 15, 0, 3), lab=[('NILE', [31.1, 31.4], '@nile'), ('RHÔNE', [4.8, 43.4], '@rhône'), ('PO', [12.4, 44.95], '@po')], dur=3.2)
    s("But this sea is thirsty. The sun takes more than a meter of water every year. Rain and rivers can't replace it.", ([18, 36.5], 5.3, 38, 18, 5), big=B('−1 m', '@meter', 'every year, straight into the sky'), hot=['thirsty', 'meter'])
    s("The missing water comes from the Atlantic. Through that one gap. Which you just closed.", (GIB, 9.2, 55, 95, 2.2), hot=['closed'], hold=.4, dur=2.8)
    s("At first, you barely notice. A beach gets wider. A harbor gets shallow. Boats lie down on their sides.", ([12.7, 45.2], 8.2, 45, -25, 3), sea=(-12, 0, 5), dur=4, ch='The first hundred years')
    s("Venice goes first. The sea in front of it is less than fifty meters deep. In one lifetime, Venice stands in the middle of a plain.", ([12.9, 45.1], 8.0, 58, -40, 6), sea=(-75, '@one', 3.6), lab=[('VENICE', [12.33, 45.44], '@venice')], big=dict(CNT(0, -75, '@one', 'one lifetime', 3.4)), hot=['venice', 'plain'])
    s("Sörgel loved this part. He wanted the land. Five hundred and seventy-six thousand square kilometers. About as much as France and Belgium together.", ([15.2, 41.6], 5.9, 45, -30, 9), sea=(-200, '@land', 4), big=B('576,000 km²', '@five', 'of new land'), hot=['land', 'france', 'belgium'])
    s("He drew a dam thirty-five kilometers long, with a tower four hundred meters high. And power, he said, for all of Europe.", (GIB, 9.4, 62, 60, 2.6), big=[B('35 km', '@thirtyfive'), B('400 m tower', '@tower')], hot=['dam', 'tower'], dur=3)
    s("And then he would have stopped. Minus one hundred meters in the west. Minus two hundred in the east.", ([17, 37.6], 4.9, 30, 0, 9), lab=[('−100 m', [6, 39], '@one'), ('−200 m', [24, 34.8], '@two')], hot=['stopped'], dur=2.6)
    s("But what if nobody stops?", ([12, 37.4], 5.4, 45, 15, 12), sea=(-450, '@nobody', 2.8), hot=['nobody'], hold=.6, ch='Nobody stops')
    s("A few centuries later, you can walk from Tunisia to Sicily.", ([12.2, 37.0], 7.0, 55, 35, 9), sea=(-620, 0, 4), lab=[('TUNISIA', [10.9, 36.9], '@tunisia'), ('SICILY', [13.6, 37.6], '@sicily')], hot=['walk'], hold=.3)
    s("Majorca, Sardinia, Crete. Not islands anymore. Mountains.", [([6, 39.6], 6.0, 55, -20, 12)], sea=(-1500, '@not', 3), lab=[('MAJORCA', [2.95, 39.65], '@majorca'), ('SARDINIA', [9.0, 40.1], '@sardinia')], hot=['mountains'], hold=.3)
    s("The sea breaks in two. Then into lakes. Each one saltier than the last.", ([16, 37], 5.2, 42, 10, 14), sea=(-2700, '@breaks', 5), big=dict(CNT(-1500, -2700, '@breaks', 'below the old beach', 4.5)), hot=['two', 'lakes'])
    s("And after about a thousand years, it's almost gone.", ([19.5, 35.8], 5.5, 48, 30, 14), sea=(-3700, '@almost', 3), big=B('1,000 years', '@thousand'), hot=['gone'], hold=.4)
    s("You're standing at the edge of a hole up to five kilometers deep. The floor is white. Salt, all the way to the horizon.", ([20.6, 36.4], 7.0, 66, 38, 9), hot=['five', 'white', 'salt'], hold=.3, dur=3.4)
    s("Would you go down? Seriously. Almost nobody has ever seen what's down there.", ([20.8, 36.9], 7.5, 70, 62, 9), hot=['down'], hold=.8)
    s("By now you're probably thinking: nice fantasy.", ([10, 39], 5.0, 30, 0, 10), sea=(0, '@fantasy', 2.4), ch='Nice fantasy', dur=2.4)
    s("In 1970, a research ship drilled into the bottom of the Mediterranean. And pulled up salt.", ([5.5, 39.4], 6.4, 40, 25, 6), big=B('1970', '@research'), lab=[('DRILL SHIP', [5.6, 39.2], '@ship')], hot=['salt'])
    s("Not a little. In places, the layer is about three kilometers thick.", ([5.5, 38.6], 6.9, 55, 45, 8), big=B('3 km', '@three', 'of salt under the seabed'), hot=['three'])
    s("The best explanation for that much salt? You evaporate a sea. Again and again.", ([14, 36.6], 5.3, 42, 15, 12), sea=(-3000, '@evaporate', 2.6), hot=['evaporate', 'again'])
    s("Almost six million years ago, the links to the Atlantic really closed. Nobody needed a dam. The Earth did it on its own.", (GIB, 8.0, 58, 75, 4), geo=dict(dam=dict(at='@really')), big=B('6 million years ago', '@six'), hot=['really', 'closed'], dur=3.2)
    s("Another clue runs under Egypt. Deep below the Nile lies a buried canyon, bigger than the Grand Canyon.", ([31.0, 30.6], 7.6, 55, 0, 5), lab=[('CAIRO', [31.23, 30.05], '@egypt')], hot=['canyon'], dur=3.2)
    s("Rivers don't dig below the sea. Unless the sea has dropped.", ([31.0, 31.0], 6.6, 60, -25, 10), hot=['dropped'], hold=.4)
    s("Scientists still argue about how low the water fell. But much of the sea was probably missing. And then, it came back.", ([4, 36.2], 5.6, 45, 60, 12), hot=['back'], hold=.3, dur=3.2)
    s("Five point three million years ago, the Atlantic found a crack.", (GIB, 8.8, 66, 88, 4), big=B('5.3 million years ago', '@five'), geo=dict(dam=dict(out='@crack')), hot=['crack'], hold=.3, ch='The flood')
    s("At first, just a stream. Maybe for thousands of years.", ([-4.9, 36.0], 9.2, 70, 86, 4), hot=['stream'])
    s("But water cuts rock. The deeper the cut, the more water. The more water, the deeper the cut.", ([-4.2, 36.0], 8.2, 66, 84, 6), sea=(-2700, '@rock', 5), hot=['deeper', 'more'])
    s("At its peak, maybe one hundred million cubic meters. Every second. About five hundred Amazon rivers through one gap.", ([-2.5, 36.0], 7.2, 62, 82, 9), sea=(-2300, 0, 6), big=B('500 × AMAZON', '@five'), hot=['five', 'amazon'], hold=.3)
    s("The sea may have risen up to ten meters. Per day.", ([3, 37.8], 5.9, 48, 60, 12), sea=(-1500, 0, 3.6), big=B('10 m / day', '@ten'), hot=['ten', 'day'], hold=.4)
    s("At Sicily, it piled up against a ridge. And then it went over. More than three hundred scars in the rock still point the way.", ([13.8, 36.7], 6.9, 60, 100, 9), sea=(-480, 0, 4), lab=[('SICILY', [14.3, 37.4], '@sicily')], big=B('300+ scars', '@three'), hot=['over'])
    s("Most of the Mediterranean may have filled in less than two years. A newer study says two to sixteen.", ([17, 37.4], 5.0, 34, 10, 9), sea=(0, 0, 6), big=B('< 2 years', '@less'), hot=['two', 'years'], hold=.3)
    s("Sörgel wanted to build in a century what the Earth had already done. But no dam can promise that it stays closed forever.", (GIB, 9.0, 55, 60, 2.4), hot=['forever'], dur=3.2, ch='One gap')
    s("And the longer it holds, the deeper the hole behind it.", ([-1, 36.2], 6.4, 60, 80, 10), sea=(-2600, '@longer', 2.8), hot=['deeper'], hold=.3)
    s("Every beach you have ever loved in Italy, Spain or Greece is there because of fourteen kilometers of open water.", ([14, 39.4], 4.7, 20, 0, 3), sea=(0, 0, 3), lab=[('SPAIN', [-0.4, 39.4], '@spain'), ('ITALY', [14.2, 40.8], '@italy'), ('GREECE', [23.7, 37.9], '@greece')], hot=['fourteen'], dur=2.8)
    s("So if you could close it for a thousand years, just to see what's down there... would you?", (GIB, 8.4, 45, 30, 2.4), hot=['would', 'you'], hold=1.6, dur=3.4)
    return list(S)
def out(name, **q):
    json.dump(q, open(os.path.join(Q, name), 'w'), ensure_ascii=False, indent=1); print(name, sum(len(x['say'].split()) for x in q['scenes']))
LONG = '2026-12-25_drain_the_mediterranean.json'; T = 'He Tried to Drain the Mediterranean. It Had Happened Before.'
F = film()
out(LONG, slug='drain_med', kind='long', date='2026-12-25', mood='mystery', exag=1.6, geo=GEO, scenes=F, sources=SRC, thumb_file='thumbs/drain_med.jpg', note='OPRAVENÁ VERZIA: tichší zvuk pri pohybe kamery a nová náhľadovka. Staršiu z noci nepoužívaj.',
    post=dict(title=T, description="Herman Sörgel spent 25 years on a plan to dam Gibraltar and lower the Mediterranean. He died on Christmas Day 1952. But the sea had already dried up once, almost six million years ago, and came back in what may be the biggest flood on Earth.\n\nWhat is certain and what is not: the salt, the canyons and the flood traces are real; how low the water fell and how fast it returned is still debated. The 'plug it today' part is a thought experiment.\n\nSources:\n" + '\n'.join(SRC), hashtags='#geography #mediterranean #maps #atlantropa #history', question='Would you close the gap for a thousand years, just to see the bottom?'))
def short(name, slug, angle, title, desc, words, t, f):
    S.clear(); f(); out(name, slug=slug, kind='short', angle=angle, pair=LONG, pair_title=T, mood='mystery', geo=GEO, scenes=list(S), thumb=dict(t=t[0], plus=t[1], words=words, y=.17), post=dict(title=title, description=desc, hashtags='#geography #mediterranean #maps #shorts', question='Would you do it?'))
def a():
    s("On Christmas Day, 1952, a man died in Munich. A car had hit his bicycle.", [([4, 42], 3.2, 0, 0), (MUN, 12.2, 58, -20)], lab=[('MUNICH', MUN, '@munich')], big=B('1952', '@1952'), hot=['bicycle'], dur=3.8)
    s("He had been on his way to explain how to drain the Mediterranean Sea.", ([14, 39], 4.3, 20, 0, 6), sea=(-3000, '@drain', 3), hot=['drain', 'mediterranean'], hold=.3, dur=3)
    s("His plan? A dam at Gibraltar, thirty-five kilometers long.", (GIB, 9.0, 55, 60, 2.4), sea=(0, 0, 1.5), geo=dict(dam=dict(at='@dam')), big=B('35 km', '@thirtyfive'), hot=['dam'], dur=2.8)
    s("No Atlantic water, and the sun does the rest. More than a meter gone, every year.", ([10, 38.5], 5.0, 40, 10, 9), sea=(-200, '@sun', 4), big=B('−1 m / year', '@more'), hot=['sun'])
    s("People called him insane. Then scientists found salt under the seabed. About three kilometers of it.", ([6, 38.6], 5.6, 48, 30, 12), sea=(-2800, '@salt', 3), big=B('3 km', '@three', 'of salt'), hot=['salt', 'three'], hold=.3)
    s("This sea had probably been almost empty once before. How it came back is in the full video.", ([15, 37], 4.6, 40, 50, 12), sea=(0, '@back', 2.6), hot=['empty', 'once'], hold=.8)
def b():
    s("Someone plugs this gap tonight.", [([-9, 36], 5.2, 20, 60, 3), (GIB, 9.6, 58, 60, 2.4)], geo=dict(dam=dict(at='@plugs')), hot=['plugs'], hold=.3, dur=2.0)
    s("In one lifetime, Venice stands in the middle of a plain.", ([12.9, 45.0], 7.6, 55, -30, 6), sea=(-75, '@lifetime', 2.4), lab=[('VENICE', [12.33, 45.44], '@venice')], hot=['venice', 'plain'], dur=2.4)
    s("In a few centuries, you walk from Africa to Sicily.", ([12.1, 37.0], 6.6, 52, 30, 9), sea=(-620, '@few', 2.6), lab=[('AFRICA', [10.7, 36.8], '@africa'), ('SICILY', [13.6, 37.6], '@sicily')], hot=['walk'], dur=2.2)
    s("In a thousand years, you stand at the edge of a hole up to five kilometers deep.", ([19.8, 36.2], 6.2, 60, 30, 11), sea=(-3700, '@thousand', 3), big=B('5 km deep', '@five'), hot=['five', 'deep'], hold=.3)
    s("The floor is white salt. The air gets hotter with every step.", ([20.4, 35.6], 7.2, 66, 55, 9), hot=['salt', 'hotter'])
    s("Do you go down, or do you break the dam and let the ocean back in?", ([-3.4, 36], 7.2, 62, 84, 9), big=[B('DOWN?', '@down'), B('BREAK IT?', '@break')], hot=['down', 'break'], hold=.4, dur=3)
    s("Careful. The last time that dam broke, something terrible happened.", ([2, 37.4], 5.0, 45, 60, 12), sea=(-900, '@broke', 3), geo=dict(dam=dict(out='@broke')), hot=['broke'], hold=.8)
def c():
    s("This sea may once have risen ten meters. Per day.", [([12, 37.5], 4.7, 30, 0, 12), ([8, 38], 5.2, 45, 25, 12)], sea=(-1800, 0, .1), big=B('10 m / day', '@ten'), hot=['ten', 'day'], hold=.3, dur=2)
    s("Almost six million years ago, the gate to the Atlantic closed, and the Mediterranean dried up.", (GIB, 7.6, 52, 70, 5), sea=(-2900, 0, 3), geo=dict(dam=dict(at='@gate')), hot=['closed'], dur=2.6)
    s("Then the Atlantic found a crack.", (GIB, 9.2, 66, 86, 4), geo=dict(dam=dict(out='@crack')), hot=['crack'], hold=.2)
    s("At its peak, maybe one hundred million cubic meters a second. About five hundred Amazon rivers at once.", ([-2.5, 36], 6.8, 60, 82, 10), sea=(-2200, 0, 4), big=B('500 × AMAZON', '@five'), hot=['five', 'amazon'])
    s("Most of the sea may have been back in less than two years.", ([14, 37.6], 4.6, 32, 10, 9), sea=(0, 0, 4), big=B('< 2 years', '@less'), hot=['two', 'years'], hold=.2)
    s("And in 1928, a man wanted to close that gap again. On purpose.", (GIB, 8.8, 55, 40, 2.6), geo=dict(dam=dict(at='@close', out=99)), big=B('1928', '@1928'), hot=['again', 'purpose'], hold=.8, dur=2.8)
short('2026-12-26_drain_med_1_shock.json', 'drain_med_shock', 'shock', 'He Died on Christmas Day With a Plan to Drain a Sea', 'Herman Sörgel, Atlantropa, 1952.', ['DRAIN', '*THE SEA*'], ('drain', 3.0), a)
short('2026-12-27_drain_med_2_choice.json', 'drain_med_choice', 'choice', 'Go Down, or Let the Ocean Back In?', 'A thought experiment on real depth data.', ['GO', '*DOWN?*'], ('thousand', 3.2), b)
short('2026-12-28_drain_med_3_number.json', 'drain_med_number', 'number', 'This Sea May Have Risen 10 Meters a Day', 'The Zanclean flood, 5.3 million years ago (peak estimate, Nature 2009).', ['10 METERS', '*A DAY*'], ('ten', .6), c)
