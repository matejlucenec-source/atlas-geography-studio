"""Writes the long "We Raised the Sea Until Switzerland Got a Beach" and its 3 Shorts. python3 geo3d/swiss.py
The whole ocean rises (item "rise": true, globe.c set_rise): "sea" = metres ABOVE today's sea level, a simple bathtub map (everything lower floods).
"lake" = the water level (m) of the old sea on the Swiss Plateau inside "lakepoly" (globe.c set_lakepoly), 20 million years ago, drawn on today's land."""
import json, math, os
Q = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'queue')
CH = [8.2, 46.8]; BERN = [7.45, 46.95]; ZRH = [8.54, 47.37]; GVA = [6.14, 46.2]; BSL = [7.59, 47.56]; LOC = [8.79, 46.17]; MAG = [8.62, 45.95]; ROSA = [7.87, 45.94]
CPH = [12.57, 55.68]; DK = [9.6, 56.0]; AMS = [4.9, 52.37]; LON = [-0.12, 51.5]; PAR = [2.35, 48.86]; VEN = [12.33, 45.44]; MIL = [9.19, 45.46]; MOLLE = [9.94, 56.02]
RTM = [4.1, 51.95]; COR = [9.1, 42.4]; STR = [7.75, 48.58]; EU = [8, 49]
PLATEAU = [[5.95, 46.12], [6.45, 46.6], [6.95, 46.95], [7.45, 47.22], [7.95, 47.42], [8.5, 47.62], [9.1, 47.72], [9.75, 47.6], [9.62, 47.38], [9.2, 47.25],
           [8.6, 47.02], [8.0, 46.88], [7.4, 46.72], [6.95, 46.52], [6.6, 46.38], [6.25, 46.22]]
BEACH = 204        # the picture at the Swiss beach moment: the real threshold is 194 m (Lake Maggiore 193 m), but the coarse elevation data smooths the narrow Ticino valley, so the water is drawn 10 m higher (the counters say 194)
OLD = 700          # the plateau sea on today's land: water up to about 700 m inside the polygon (an illustration, said aloud)
SRC = ['en.wikipedia.org/wiki/List_of_extreme_points_of_Switzerland (lowest point: Lake Maggiore, 193 m; highest: Monte Rosa, 4,634 m)',
       'hydrodaten.admin.ch station 2289 Rhein - Basel, Rheinhalle (water level about 245 m above sea level)',
       'usgs.gov FAQ: How would sea level change if all glaciers melted? (about 70 m)',
       'en.wikipedia.org/wiki/Møllehøj (Denmark\'s highest natural point, 170.86 m)',
       'blog.nationalmuseum.ch 2020-04 Swiss maritime shipping (April 1941 decision, Calanda, Maloja, St Gotthard, Generoso; Rhine blockade; Maloja sunk 7 Sep 1943 off Corsica by British planes in error, three dead; Barcelona 1921; home port Basel)',
       'swissinfo.ch: Flying the Swiss flag on the high seas (home port Basel, the ships "never sail within sight of Swiss soil")',
       'swissinfo.ch: Switzerland rescues its merchant fleet (2017 bankruptcy cost the government CHF 215 million)',
       'en.wikipedia.org/wiki/Merchant_Marine_of_Switzerland (founded 1941; 14 ships in 2022)',
       'media.uzh.ch 2022 press release: dolphin ear bones from the Upper Marine Molasse, about 20 million years ago (Aguirre-Fernández, Jost, Hilfiker, PeerJ 2022, doi 10.7717/peerj.13251)']
GEO = dict(rhine=dict(line=[[4.1, 51.95], [5.9, 51.85], [6.77, 51.23], [7.1, 50.73], [7.6, 50.35], [7.85, 49.95], [8.27, 50.0], [8.45, 49.48], [8.2, 48.98], [7.8, 48.6], [7.58, 48.1], [7.59, 47.56]], color='#ffd23c', w=4, grow=True, draw=2.6),
           ticino=dict(line=[[12.35, 44.97], [11.2, 45.05], [10.0, 45.1], [9.15, 45.15], [8.72, 45.7], [8.62, 45.95], [8.79, 46.17]], color='#4fd2ff', w=4, grow=True, draw=2.4),
           border=dict(line=[[6.14, 46.2], [6.8, 46.4], [6.95, 46.85], [7.0, 47.45], [7.59, 47.58], [8.6, 47.8], [9.55, 47.55], [9.6, 47.06], [10.45, 46.95], [10.1, 46.4], [9.05, 45.84], [8.82, 46.1], [8.45, 46.25], [7.87, 45.92], [7.04, 45.92], [6.14, 46.2]], color='#ff4a2e', w=3, grow=True, draw=2.2))
for k_ in ('border2', 'border3'): GEO[k_] = dict(GEO['border'])
S = []; USED = {}
def s(say, cam=None, sea=None, lab=(), big=None, hot=(), hold=.12, geo=None, ch=None, dur=None, lake=None):
    d = dict(say=say, hold=hold, hot=list(hot))
    cam = [cam] if isinstance(cam, tuple) else cam
    nb = lambda b: max(-30, min(30, ((b + 180) % 360) - 180 if abs(((b + 180) % 360) - 180) <= 90 else (((b + 180) % 360) - 180) * .15))     # north stays up (a map seen upside down confuses)
    d['cam'] = [dict(c=list(q[0]), z=q[1], p=min(q[2], 52), b=round(nb(q[3])) if len(q) > 3 and q[3] is not None else round(18 * math.sin(len(S) * .9 + k * .5)), x=min(q[4] if len(q) > 4 else 2.5, 3 if q[1] < 9 else 2.2), **(dict(at=q[5]) if len(q) > 5 else {})) for k, q in enumerate(cam)]
    if geo:                                          # every use of a line is its own copy that ends with the sentence (geo.py "geo_scene_out")
        g2 = {}
        for k, v in geo.items():
            USED[k] = USED.get(k, 0) + 1; nk = k if USED[k] == 1 else f'{k}_{USED[k]}'
            if nk not in GEO: GEO[nk] = dict(GEO[k])
            g2[nk] = v
        geo = g2
    if dur: d['cam'][-1]['dur'] = dur
    if sea is not None: d['sea'] = [dict(to=q[0], at=q[1], dur=q[2]) for q in (sea if isinstance(sea, list) else [sea])]
    if lake is not None: d['lake'] = [dict(to=q[0], at=q[1], dur=q[2]) for q in (lake if isinstance(lake, list) else [lake])]
    if lab: d['labels'] = [dict(text=q[0], p=q[1], at=q[2]) for q in lab]
    if big: d['big'] = [dict(q) for q in (big if isinstance(big, list) else [big])]
    if geo: d['geo'] = geo
    if ch: d['chapter'] = ch
    S.append(d)
B = lambda t, at, sub=None, **q: dict(text=t, at=at, **({'sub': sub} if sub else {}), **q)
UP = lambda a, b, at, sub, dur=3.0: {'text': '+{} m', 'from': a, 'to': b, 'at': at, 'dur': dur, 'sub': sub}


def film():
    S.clear()
    s("To give Switzerland a beach, the sea must rise almost two hundred meters.", [([2, 44], 3.2, 0, 0), (CH, 7.4, 40, -15, 3)], sea=(BEACH, '@sea', 4.5), big=dict(UP(0, 194, '@sea', 'above today\'s sea', 4.2)), hot=['beach', 'two'], dur=4.0, ch='+193 m')
    s("By then, mainland Denmark is gone.", (DK, 6.6, 30, 10, 3), lab=[('DENMARK', DK, '@denmark')], hot=['denmark'], hold=.4)
    s("And yet Switzerland has been sending its own ships across the oceans since 1941.", ([4, 47], 5.2, 35, 20, 3), sea=(0, '@yet', 2.4), big=B('1941', '@1941'), hot=['ships', 'oceans'])
    s("Let's raise the sea, meter by meter. Where it first touches Switzerland isn't where you'd guess.", (CH, 7.4, 40, 20, 3), geo=dict(border=dict(at='@touches', out='@guess')), hot=['first', 'guess'], hold=.4)
    # ---- +10 m
    s("Simple rule on this map: everything lower than the line floods.", ([3, 50], 5.4, 30, 0, 3), hot=['lower'], ch='+10 m')
    s("Plus ten meters. Europe's first big loser is the country that fought the sea for a thousand years.", ([5.2, 52.3], 7.2, 45, -20, 4), sea=(10, '@plus', 4), big=dict(UP(0, 10, '@plus', 'sea level', 3)), hot=['ten', 'loser'], dur=3.4)
    s("Amsterdam, Rotterdam, the farmland behind the dikes. Under water.", (AMS, 8.6, 55, 10, 4), lab=[('AMSTERDAM', AMS, '@amsterdam'), ('ROTTERDAM', RTM, '@rotterdam')], hot=['under'])
    s("Venice sinks into its own lagoon. And Switzerland? Not a drop.", [(VEN, 9.4, 55, 30, 4), (CH, 7.6, 35, 0, 3, '@switzerland')], lab=[('VENICE', VEN, '@venice')], geo=dict(border=dict(at='@switzerland', out='@drop')), hot=['venice', 'drop'], hold=.3)
    # ---- +70 m
    s("Now melt all the ice on Earth. Every glacier, Greenland, Antarctica. The US Geological Survey says that gives you about seventy meters.", ([10, 50], 4.6, 20, 0, 3), sea=(70, '@melt', 6), big=dict(UP(10, 70, '@melt', 'all the ice on Earth', 5.5)), hot=['all', 'seventy'], ch='+70 m', dur=4)
    s("Copenhagen is under water. So is Hamburg. So is much of Paris.", [(CPH, 7.6, 45, 20, 4), (PAR, 8.4, 50, -10, 4, '@paris')], lab=[('COPENHAGEN', CPH, '@copenhagen'), ('PARIS', PAR, '@paris')], hot=['gone', 'paris'])
    s("Central London is a bay.", (LON, 8.4, 50, 15, 4), lab=[('LONDON', LON, '@london')], hot=['bay'], hold=.3)
    s("And Switzerland? Still dry. Not even close.", (CH, 6.6, 35, -10, 3), geo=dict(border=dict(at='@switzerland', out='@close')), hot=['dry'], hold=.4)
    s("You're probably thinking: climate change will get it there anyway. Give it time.", ([8, 47], 6.0, 30, 0, 3), hot=['anyway'], ch='Not enough water')
    s("Fair. The sea really is rising. But all the ice on the planet stops at about seventy meters. Then there's nothing left to melt.", ([8, 47], 5.6, 30, 15, 3), big=B('~70 m', '@seventy', 'and then nothing'), hot=['seventy', 'nothing'])
    s("For a Swiss beach you'd need almost three times that. Water that doesn't exist.", (CH, 6.8, 35, 0, 3), big=B('≈ 3 ×', '@three', 'all the ice on Earth'), hot=['three', 'exist'], hold=.4)
    s("So we cheat. We keep pouring.", ([9, 46], 6.2, 35, 20, 3), sea=(150, '@pouring', 5), hot=['cheat', 'pouring'], hold=.3)
    # ---- +120 m
    s("Plus one hundred and fifty. Milan is under water.", (MIL, 8.4, 50, 10, 4), big=dict(UP(70, 150, '@plus', 'sea level', 1.5)), lab=[('MILAN', MIL, '@milan')], hot=['milan'], ch='+150 m')
    s("The plain of the river Po is a long sea arm, reaching from the Adriatic deep into Italy.", ([10.5, 45.1], 7.2, 45, -15, 4), lab=[('ADRIATIC', [12.9, 44.6], '@adriatic')], hot=['sea', 'arm'])
    s("In the north, the Rhine valley is filling too. The North Sea is coming upriver.", ([7.8, 49.4], 7.0, 45, 170, 4), geo=dict(rhine=dict(at='@north')), lab=[('RHINE', [7.85, 49.95], '@rhine')], hot=['north', 'upriver'])
    s("So here's your choice. Which sea reaches Switzerland first? The North Sea, through the Rhine? Or the Mediterranean, through Italy? Pick one.", (CH, 6.2, 30, 0, 3), big=[B('NORTH?', '@north'), B('SOUTH?', '@mediterranean')], hot=['north', 'mediterranean'], hold=2.2, ch='Which sea?')
    s("The north feels obvious. Basel sits right on the Rhine.", (BSL, 9.6, 55, 20, 4), lab=[('BASEL', BSL, '@basel')], hot=['obvious', 'basel'])
    s("But the Rhine at Basel flows at about two hundred and forty-five meters.", (BSL, 11.0, 62, 40, 4), big=B('245 m', '@two', 'the Rhine at Basel'), hot=['two'])
    s("Switzerland's lowest point is in the south. Lake Maggiore, at a hundred and ninety-three.", (MAG, 9.4, 55, 160, 4), lab=[('LAKE MAGGIORE', MAG, '@maggiore')], big=B('193 m', '@ninetythree', "Switzerland's lowest point"), hot=['south', 'maggiore'], dur=3.2)
    # ---- +171 m
    s("Plus one hundred seventy-one. Denmark's highest natural hill goes under. Mainland Denmark is gone.", (MOLLE, 7.8, 45, -10, 4), sea=(171, '@plus', 4), big=dict(UP(150, 171, '@plus', 'sea level', 3.5)), lab=[('MØLLEHØJ', MOLLE, '@highest')], hot=['highest', 'gone'], ch='+171 m', dur=3.4)
    s("In Italy, the water climbs up the river Ticino. Toward Lake Maggiore.", ([8.75, 45.45], 8.6, 55, 175, 4), geo=dict(ticino=dict(at='@ticino')), hot=['ticino', 'maggiore'])
    s("Plus one hundred ninety-four. The Adriatic pours into the lake.", (MAG, 9.2, 55, 185, 4), sea=(BEACH, '@plus', 3.5), big=dict(UP(171, 194, '@plus', 'sea level', 3)), hot=['pours'], ch='+194 m')
    s("And this is Switzerland's first beach. Locarno. In the Italian-speaking south, where palm trees already grow along the lake.", (LOC, 11.4, 62, 200, 6), lab=[('LOCARNO', LOC, '@locarno')], hot=['first', 'locarno', 'palm'], dur=3.4)
    s("In this flooded world, a ship from Venice could sail all the way to Locarno.", ([10.6, 45.3], 7.0, 45, 195, 4), lab=[('VENICE', VEN, '@venice'), ('LOCARNO', LOC, '@locarno')], hot=['venice', 'locarno'])
    s("Switzerland's first sea isn't the North Sea. It's the Mediterranean.", [(LOC, 9.8, 50, 210, 4), ([10, 44.5], 6.2, 30, 190, 3, '@mediterranean')], hot=['mediterranean'], hold=.5)
    # ---- +245 m
    s("Keep pouring. Plus two hundred and forty-five.", ([7.6, 48.4], 7.6, 45, 175, 4), sea=(245, '@pouring', 5), big=dict(UP(194, 245, '@pouring', 'sea level', 4)), hot=['pouring'], ch='+245 m')
    s("Now the North Sea reaches Basel too. Up the whole length of the Rhine.", (BSL, 9.8, 58, 190, 5), geo=dict(rhine=dict(at='@north')), lab=[('BASEL', BSL, '@basel')], hot=['basel', 'whole'], dur=3.2)
    s("A landlocked country with two coasts, on two different seas. Bellinzona, Ticino's capital, is on the water too. Geneva, Zurich and Bern stay high and dry.", (CH, 7.2, 40, 160, 4), geo=dict(border2=dict(at='@landlocked', out='@dry')), lab=[('BELLINZONA', [9.02, 46.19], '@bellinzona'), ('GENEVA', GVA, '@geneva'), ('ZURICH', ZRH, '@zurich'), ('BERN', BERN, '@bern')], hot=['two', 'coasts'], dur=3.4)
    s("And here's the strange part. Basel already is a sea port. On paper.", (BSL, 10.6, 60, 200, 5), sea=(0, '@strange', 9), hot=['already', 'paper'], hold=.4, ch='The home port')
    s("Look at the back of a Swiss ocean ship. Under its name, it says Basel.", (BSL, 11.6, 64, 215, 5), big=B('BASEL', '@basel', 'home port'), hot=['basel'])
    s("And swissinfo says these ships never even sail within sight of Swiss soil. So why would a country with no sea buy ocean ships?", ([5.5, 51.2], 7.4, 50, 175, 4), geo=dict(rhine=dict(at='@ships', out='@buy')), lab=[('ROTTERDAM', RTM, '@sight')], hot=['never', 'why'], hold=.4, dur=3.4)
    s("Because in 1939, war closed the Rhine. Switzerland lost about a third of its foreign trade.", ([7, 48], 6.4, 35, 20, 3), big=[B('1939', '@1939'), B('−1/3', '@third', 'of its foreign trade')], hot=['war', 'third'])
    s("Food and coal had to come by sea, on someone else's ships. So in April 1941, Switzerland became a seafaring nation.", (BERN, 10.2, 55, 40, 4), lab=[('BERN', BERN, '@switzerland')], big=B('APRIL 1941', '@april'), hot=['seafaring'])
    s("A 1921 agreement let it fly its own flag at sea. The first four ships: Calanda. Maloja. Saint Gotthard. Generoso.", ([1, 39], 6.0, 40, 30, 3), big=[B('1921', '@1921', 'Barcelona'), B('CALANDA', '@calanda'), B('MALOJA', '@maloja'), B('ST GOTTHARD', '@saint'), B('GENEROSO', '@generoso')], hot=['flag', 'four'], dur=3.4)
    s("On the seventh of September 1943, off Corsica, planes sank the Maloja. Most accounts say British, by mistake. Three sailors died.", (COR, 8.2, 55, 30, 4), lab=[('CORSICA', [9.05, 42.15], '@corsica')], big=B('7 SEP 1943', '@seventh'), hot=['mistake', 'three'], hold=.3, dur=3.2)
    s("Four Swiss ships were lost in that war. Generoso among them. The rest kept sailing.", ([4, 41], 5.8, 40, 45, 3), hot=['four', 'generoso'])
    s("Then the fleet shrank. Forty-nine ships in 2016. Fourteen in 2022.", ([2, 45], 5.2, 30, 20, 3), big=B('49 → 14', '@fourteen', 'ships under the Swiss flag'), hot=['fortynine', 'fourteen'])
    s("In 2017, a Swiss shipowner collapsed, and taxpayers lost two hundred and fifteen million francs on state guarantees.", (BERN, 9.0, 50, 0, 4), big=B('CHF 215 million', '@two', '2017'), hot=['collapsed', 'fifteen'])
    s("So Switzerland has ocean ships, a flag at sea and a home port. Everything except a sea.", (BSL, 9.2, 50, 15, 4), hot=['except', 'sea'], hold=.5)
    s("But it hasn't always been missing. Switzerland's real sea floor is twenty million years old.", (CH, 7.4, 40, 0, 3), hot=['missing', 'twenty'], hold=.3, ch='20 million years ago')
    s("Around twenty million years ago, the young Alps were so heavy they pressed the land in front of them down. A warmer climate raised the sea, and it flooded in.", (CH, 7.6, 40, 20, 3), lake=(OLD, '@sea', 5), big=B('20 million years ago', '@twenty'), hot=['sea'], dur=3.6)
    s("Right where Bern and Zurich are now, dolphins swam. Sharks too. Switzerland was part of an island landscape.", [(BERN, 9.0, 50, 25, 4), (ZRH, 9.2, 50, 40, 4, '@zurich')], lab=[('BERN', BERN, '@bern'), ('ZURICH', ZRH, '@zurich')], hot=['dolphins', 'sharks'])
    s("We know because their ear bones turn up in Swiss rock. In 2022, Zurich researchers identified two dolphin families new to Switzerland.", ([8.0, 47.2], 9.4, 55, 60, 4), big=B('2022', '@2022'), hot=['ear', 'bones'])
    s("The map is a sketch. The bones are real.", (CH, 7.2, 40, 70, 3), hot=['sketch', 'real'])
    s("Then the land rose, and the sea drained away.", (ROSA, 9.0, 60, 80, 4), lake=(0, '@drained', 5), lab=[('MONTE ROSA', ROSA, '@land')], hot=['rose', 'drained'], ch='The real sea floor')
    s("So Switzerland's real sea floor isn't on the map. It's the sandstone of Bern's old town.", (BERN, 10.6, 60, 90, 4), hot=['sandstone', 'bern'], hold=.4)
    s("Melting ice will never bring that sea back. Twenty million years ago, the land itself went down to meet it.", (CH, 6.8, 30, 60, 3), lake=(OLD, '@twenty', 4), hot=['never', 'down'])
    s("So if Switzerland got one beach tomorrow, which would you pick: Locarno on the Mediterranean, or Basel on the North Sea?", (CH, 6.4, 30, 40, 3), lake=(0, '@tomorrow', 3), lab=[('LOCARNO', LOC, '@locarno'), ('BASEL', BSL, '@basel')], hot=['locarno', 'basel'], hold=1.6, dur=3.4)
    return list(S)


def out(name, **q):
    json.dump(q, open(os.path.join(Q, name), 'w'), ensure_ascii=False, indent=1); print(name, sum(len(x['say'].split()) for x in q['scenes']), 'words', len(q['scenes']), 'scenes')
LONG = '2027-01-03_swiss_beach.json'; T = 'We Raised the Sea Until Switzerland Got a Beach'
T5 = [T, 'How High Must the Sea Rise for a Swiss Beach?', 'Switzerland Has Ocean Ships. It Has No Sea.', 'Switzerland Gets a Coast. Denmark Is Gone.', "Switzerland's Real Coastline Is 20 Million Years Old"]
COMMON = dict(geo_scene_out=True, rise=True, lakepoly=PLATEAU, geo=GEO, mood='mystery')
if __name__ == '__main__':
    import sys
    F = film()
    REV = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'swiss_review.json'))) if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'swiss_review.json')) else []
    out(LONG, slug='swiss_beach', kind='long', spin=.03, date='2027-01-03', exag=1.6, **COMMON, scenes=F, sources=SRC, thumb_file='thumbs/swiss_beach.jpg', title5=T5, review=REV,
        twist="All the ice on Earth gives only about 70 m; Switzerland needs 193 m, and the first beach is in the Italian-speaking south, not on the Rhine. Yet Switzerland has had ocean ships with home port Basel since 1941, and 20 million years ago the Swiss Plateau itself was sea.",
        status='NOT READY: tension stayed 6/10 in 4 independent reviews (gate: 7). Per PRAVIDLA_DLHE.md the topic is dropped; not in week/sets.json.', better_than="Sea-level-rise map videos stop at 'all ice melted'; ours goes past it to the exact level where a landlocked country gets a coast, and ties it to real ships and a real fossil sea.",
        post=dict(title=T, description="How high would the sea have to rise before Switzerland gets a beach? 193 meters, and the first Swiss beach would be Locarno, reached by the Adriatic through Italy, long before the North Sea climbs the Rhine to Basel at about 245 m. All the ice on Earth gives only about 70 m. Yet Switzerland has had its own ocean ships since 1941, all registered in Basel. And about 20 million years ago, the Swiss Plateau really was a sea, with dolphins.\n\nWhat is certain and what is not: the heights, the 70 m figure and the history of the Swiss merchant fleet are documented. The rising-sea map is a simple bathtub model (everything lower than the line floods); real coasts would differ. The old sea on the Swiss Plateau is drawn on today's land as a sketch, not an exact reconstruction.\n\nSources:\n" + '\n'.join(SRC),
                  hashtags='#geography #switzerland #sealevel #maps #history', question='If Switzerland got one beach tomorrow, Locarno on the Mediterranean or Basel on the North Sea?',
                  tags='switzerland beach, switzerland coastline, sea level rise map, what if sea level rose, landlocked country, swiss merchant navy, lake maggiore, basel rhine, geography, maps, denmark under water',
                  caption='How high must the sea rise before Switzerland gets a beach? 193 m. And it doesn\'t arrive where you think. 🌊'))


def short(name, slug, angle, title, desc, thumb, f, cap, question='Did you know this?'):
    S.clear(); f(); out(name, slug=slug, kind='short', spin=.15, angle=angle, pair=LONG, pair_title=T, **COMMON, scenes=list(S), thumb_file=thumb,
                        post=dict(title=title, description=desc + '\n\nThe full story: "' + T + '" on our channel.', hashtags='#geography #switzerland #maps #shorts', question=question,
                                  tags='switzerland, sea level, landlocked, geography, maps', caption=cap))
def a():      # SHORT 1: the shock, the sea rises until Switzerland gets a beach
    s("Switzerland gets its first beach when the sea rises a hundred and ninety-four meters.", [(CH, 6.8, 30, 0, 3), (MAG, 8.6, 50, 175, 4)], sea=(BEACH, 0, 7), big=dict(UP(0, 194, 0, 'sea level', 6.5)), hot=['first', 'ninetyfour'], dur=6.5)
    s("Denmark, gone. Milan, gone.", (MIL, 7.8, 45, 180, 4), lab=[('MILAN', MIL, '@milan')], hot=['gone'], dur=2)
    s("And the beach isn't in the north, on the Rhine. It's in the south.", ([7.6, 48.5], 7.4, 40, 175, 4), geo=dict(rhine=dict(at='@rhine')), hot=['south'], dur=2.2)
    s("The Adriatic climbs the river Ticino and pours into Lake Maggiore. Locarno is a seaside town. With palm trees. A ship from Venice could sail right up to it.", (LOC, 10.6, 60, 200, 6), geo=dict(ticino=dict(at='@adriatic')), lab=[('LOCARNO', LOC, '@locarno')], hot=['adriatic', 'locarno'], dur=2.6)
    s("The catch? Melt all the ice on Earth, and you only get about seventy meters.", ([8, 47], 5.8, 30, 160, 3), sea=(70, '@catch', 2.5), big=B('~70 m', '@seventy', 'all the ice on Earth'), hot=['seventy'])
    s("And the strangest part: Switzerland already has a sea port. Basel. Why is in the long video.", (CH, 6.8, 35, 150, 3), sea=(BEACH, '@strangest', 3), lab=[('BASEL', BSL, '@basel')], hot=['port', 'basel'], hold=.8)
def b():      # SHORT 2: the choice, which sea gets there first
    s("Raise the sea until it touches Switzerland. Which sea gets there first?", [(CH, 6.6, 30, 0, 3), (CH, 6.2, 30, 10, 3)], sea=(150, 0, 6), geo=dict(border=dict(at=0.1)), big=B('WHICH SEA?', '@which'), hot=['first'], dur=3)
    s("The North Sea, up the Rhine to Basel?", (BSL, 8.6, 50, 175, 4), geo=dict(rhine=dict(at='@rhine')), lab=[('BASEL', BSL, '@basel')], big=B('NORTH?', '@north'), hot=['north', 'basel'], dur=2.2)
    s("Or the Mediterranean, all the way up through Italy?", (MAG, 8.2, 45, 180, 4), big=B('SOUTH?', '@mediterranean'), hot=['mediterranean'], dur=2.0)
    s("Pick one now, before I tell you. The north feels obvious.", (CH, 6.6, 30, 160, 3), hot=["obvious"], hold=.6)
    s("But the Rhine at Basel flows at about two hundred forty-five meters. Lake Maggiore lies at one hundred ninety-three.", [(BSL, 10.4, 60, 190, 5), (MAG, 9.2, 55, 170, 4, '@lake')], big=[B('245 m', '@two'), B('193 m', '@ninetythree')], hot=['two', 'ninetythree'], dur=2.4)
    s("So the south wins. At plus one ninety-four, the Adriatic pours in, and Locarno has a beach.", (LOC, 10.4, 60, 200, 6), sea=(BEACH, '@south', 4), geo=dict(ticino=dict(at='@adriatic')), lab=[('LOCARNO', LOC, '@locarno')], hot=['south', 'locarno'])
    s("Basel has to wait fifty more meters. And why Basel is already a sea port is in the long video.", (BSL, 9.8, 55, 200, 5), sea=(245, '@wait', 4), hot=['fifty', 'home'], hold=.8)
def c():      # SHORT 3: the number nobody believes, a landlocked country's ships
    s("Every ocean ship flying the Swiss flag has the same home port. Basel.", [(BSL, 8.4, 45, 180, 4), (BSL, 10.6, 60, 200, 5)], big=B('BASEL', '@basel', 'home port'), hot=['same', 'basel'], dur=3)
    s("Far from any sea. The ships never even sail within sight of Swiss soil.", ([6.5, 50.6], 6.8, 40, 175, 4), geo=dict(rhine=dict(at='@sea')), hot=['hundreds', 'never'], dur=2.2)
    s("In 1941, war had cut Switzerland's trade on the Rhine. So it bought its own ships.", (BERN, 9.4, 50, 20, 4), big=B('1941', '@1941'), hot=['war', 'own'])
    s("In 1943, planes sank the Maloja off Corsica. Most accounts say British, by mistake. Three sailors died.", (COR, 8.0, 55, 30, 4), lab=[('CORSICA', [9.05, 42.15], '@corsica')], big=B('1943', '@1943'), hot=['mistake', 'three'])
    s("In 2017, one shipping collapse cost Swiss taxpayers two hundred fifteen million francs.", (BERN, 8.8, 45, 10, 4), big=B('CHF 215 million', '@two'), hot=['fifteen'])
    s("All this for a country without a coast. How high the sea must rise to give it one is in the long video.", (CH, 6.8, 35, 0, 3), sea=(BEACH, '@high', 4), hot=['coast', 'rise'], hold=.8)
if __name__ == '__main__':
    short('2027-01-04_swiss_1_shock.json', 'swiss_shock', 'shock', "Switzerland's First Beach Isn't Where You Think", 'A simple bathtub map: the sea rises until a landlocked country touches it.', 'thumbs/swiss_1.jpg', a,
          'Raise the sea 194 m and Switzerland finally gets a beach. Not on the Rhine. 🏖️')
    short('2027-01-05_swiss_2_choice.json', 'swiss_choice', 'choice', 'Which Sea Reaches Switzerland First?', 'Rhine at Basel about 245 m (hydrodaten.admin.ch), Lake Maggiore 193 m.', 'thumbs/swiss_2.jpg', b,
          'Raise the sea until it touches Switzerland. North Sea or Mediterranean: which gets there first? 🌊', question='North or south: which did you pick?')
    short('2027-01-06_swiss_3_number.json', 'swiss_number', 'number', 'This Landlocked Country Has Ocean Ships', 'The Swiss merchant fleet since 1941 (Swiss National Museum blog, swissinfo.ch).', 'thumbs/swiss_3.jpg', c,
          'No coast, but ocean ships since 1941. All registered in Basel. 🚢')
