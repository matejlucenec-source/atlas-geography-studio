"""Writes the long "This sea is a mistake. It keeps coming back." (Salton Sea / Lake Cahuilla) and its 3 Shorts. python3 geo3d/salton.py
The water lives in a closed basin (item "basin": box + lake floor, see globe.c set_basin): "sea" is the absolute water level in metres there.
DRY = the lake bed is a salt flat (before 1905), NOW = today's sea, Y1907 = the flood lake, CAH = Lake Cahuilla at +12 m."""
import json, math, os
Q = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'queue')
SS = [-115.83, 33.30]; BAS = [-115.55, 33.02]; INT = [-114.77, 32.67]; PK = [-114.75, 32.73]; MXL = [-115.47, 32.63]; PS = [-116.54, 33.83]; SALTON = [-115.88, 33.38]
TRAV = [-116.09, 33.47]; IND = [-116.22, 33.72]; BOMB = [-115.73, 33.35]; GULF = [-114.80, 31.72]
DRY, NOW, Y1907, CAH = -95, -66.5, -63, 12      # the lake bed in the elevation data lies at about -69 m
BASIN = dict(box=[-116.75, -114.9, 32.3, 34.05], floor=-67.5)
SRC = ['en.wikipedia.org/wiki/Salton_Sea (1905-1907 flood, town of Salton, half of the Torres-Martinez reservation, closed 11 Feb 1907, salinity about double the ocean)',
       'en.wikipedia.org/wiki/Alamo_Canal (1904 intake in Mexico without headgates, about 4 miles south of the old gate)',
       'earthmagazine.org: Benchmarks, July 26, 1905 (about 70 m below sea level, gorges 15-25 m deep, rock trains for three weeks from quarries up to 180 km away)',
       'en.wikipedia.org/wiki/Lake_Cahuilla (about +12 m, 160 km long, filling 12-20 years, drying about 53 years, about 650 fish traps)',
       'kpbs.org 2022-08-09 (six fillings in 1,100 years, from Palm Springs to beyond Mexicali, last around 1733)',
       'nature.com/articles/s41586-023-06058-9 (Hill et al. 2023: major southern San Andreas earthquakes and lake filling)',
       'eos.org: On-again, off-again Lake Cahuilla likely enhanced earthquakes (last five earthquakes match the high water)',
       'sdsu.edu/news/2023/07 (no major earthquake on this part of the fault in more than 300 years)',
       'watereducation.org 2020-06-22 (new research: the sea was inevitable regardless of the 1905 breach)']
L_ = lambda pts: [list(p) for p in pts]
GEO = dict(
    canal=dict(line=L_([PK, [-114.77, 32.66], [-114.95, 32.62], [-115.2, 32.62], [-115.30, 32.68], [-115.40, 32.80]]), color='#ffd23c', w=3, grow=True, draw=2.2),
    flood=dict(line=L_([INT, [-115.0, 32.62], [-115.3, 32.66], [-115.47, 32.64], [-115.55, 32.78], [-115.60, 32.95], [-115.72, 33.10]]), color='#4fd2ff', w=5, grow=True, draw=2.6),
    alamo=dict(line=L_([[-115.3, 32.66], [-115.40, 32.82], [-115.50, 33.0], [-115.59, 33.19]]), color='#4fd2ff', w=5, grow=True, draw=2.2),
    gulf=dict(line=L_([[-114.70, 32.74], [-114.78, 32.45], [-114.90, 32.12], [-114.84, 31.82]]), color='#4fd2ff', w=4, grow=True, draw=2.0),
    fault=dict(line=L_([BOMB, [-115.93, 33.52], [-116.05, 33.62], [-116.18, 33.72], [-116.39, 33.82], [-116.62, 33.93]]), color='#ff4a2e', w=4, grow=True, draw=2.4))
for k_ in ('gulf2', 'gulf3'): GEO[k_] = dict(GEO['gulf'])
GEO['fault0'] = dict(GEO['fault'])
S = []
def s(say, cam=None, sea=None, lab=(), big=None, hot=(), hold=.12, geo=None, ch=None, dur=None):
    d = dict(say=say, hold=hold, hot=list(hot))
    cam = [cam] if isinstance(cam, tuple) else cam; d['cam'] = [dict(c=list(q[0]), z=q[1], p=q[2], b=round(22 * math.sin(len(S) * .9 + k * .5)), **(dict(x=min(6, q[4])) if len(q) > 4 else {}), **(dict(at=q[5]) if len(q) > 5 else {})) for k, q in enumerate(cam)]
    if dur: d['cam'][-1]['dur'] = dur
    if sea: d['sea'] = [dict(to=q[0], at=q[1], dur=q[2]) for q in (sea if isinstance(sea, list) else [sea])]
    if lab: d['labels'] = [dict(text=q[0], p=q[1], at=q[2]) for q in lab]
    if big: d['big'] = [dict(q) for q in (big if isinstance(big, list) else [big])]
    if geo: d['geo'] = geo
    if ch: d['chapter'] = ch
    S.append(d)
B = lambda t, at, sub=None, **q: dict(text=t, at=at, **({'sub': sub} if sub else {}), **q)


def film():
    S.clear()
    s("In 1905, a river got lost. Two years later, California had a new sea.", [([-100, 36], 3.0, 0, 0), (BAS, 8.8, 35, -20, 8)], sea=[(DRY, 0, .1), (Y1907, '@new', 3.2)], big=B('1905', '@1905'), hot=['lost', 'sea'], dur=4.2, ch='1905')
    s("Ask anyone here, and they'll tell you it was an accident. A mistake that should never have happened.", (SS, 10.0, 55, -35, 9), hot=['accident', 'mistake'])
    s("But this sea isn't just a mistake. It's a repeat.", ([-115.9, 33.35], 9.6, 40, 20, 8), sea=(DRY, '@repeat', 2.4), hot=['repeat'], hold=.4)
    s("And the last times this valley filled, America's most famous fault seems to have noticed. By the end, you'll see why.", ([-115.9, 33.2], 8.6, 45, 40, 8), sea=(CAH, '@valley', 4), geo=dict(fault0=dict(at='@famous', out='@end')), hot=['famous', 'fault'], dur=3.4)
    s("This is the Salton Sink. A desert valley, lower than the ocean.", ([-115.8, 33.15], 9.4, 50, -10, 10), sea=(DRY, 0, 2.5), lab=[('SALTON SINK', [-115.85, 33.25], '@salton')], hot=['lower'], ch='The sink')
    s("Its lowest point lies about eighty-five meters below sea level.", ([-115.85, 33.25], 10.2, 62, 15, 12), big=B('−85 m', '@eightyfive', 'below sea level'), hot=['eightyfive'])
    s("Only one thing keeps the ocean out. A low ridge of mud, dropped by the Colorado River.", ([-114.95, 32.2], 8.4, 45, 160, 8), lab=[('GULF OF CALIFORNIA', [-114.6, 31.5], '@ocean'), ('COLORADO RIVER', [-114.8, 32.3], '@colorado')], geo=dict(gulf=dict(at='@colorado')), hot=['ridge', 'mud'], dur=3.4)
    s("Around 1900, men looked at this valley and saw farmland. Sun all year. All it needed was water.", ([-115.4, 32.85], 9.6, 50, 0, 8), lab=[('IMPERIAL VALLEY', [-115.5, 32.85], '@farmland')], big=B('1900', '@1900'), hot=['farmland', 'water'])
    s("So they dug a canal from the river. In 1901, the first water arrived.", ([-115.05, 32.7], 10.0, 48, 20, 8), geo=dict(canal=dict(at='@canal')), big=B('1901', '@1901'), hot=['canal'])
    s("The farms boomed. But river mud kept choking the canal.", ([-114.9, 32.66], 11.0, 58, 40, 8), hot=['mud', 'choking'])
    s("So in 1904, they cut a new opening into the riverbank, just across the border in Mexico. With no gates to close it.", (INT, 12.2, 62, 70, 6), lab=[('MEXICO', [-114.85, 32.6], '@mexico')], big=B('1904', '@1904'), hot=['no', 'gates'], hold=.4, dur=3)
    s("Then the floods came. One after another.", (INT, 12.6, 66, 100, 6), hot=['floods'], ch='The river turns')
    s("The river tore the new cut wider. And then it simply turned.", ([-114.9, 32.65], 11.2, 60, 120, 7), geo=dict(flood=dict(at='@turned'), canal=dict(out='@turned')), hot=['turned'], hold=.3)
    s("At times, the whole Colorado River now poured north. Downhill. Into the sink.", ([-115.3, 32.8], 9.4, 50, 160, 8), geo=dict(alamo=dict(at='@north'), gulf=dict(out='@whole')), hot=['whole', 'north'])
    s("It ran down two dry riverbeds and turned them into real rivers. The New River. The Alamo.", ([-115.5, 32.85], 10.0, 55, 180, 9), lab=[('NEW RIVER', [-115.58, 32.9], '@new'), ('ALAMO RIVER', [-115.46, 32.95], '@alamo')], hot=['real'], dur=3.2)
    s("Water cuts loose ground fast. Gorges up to twenty-five meters deep opened across the valley.", ([-115.56, 32.8], 11.6, 68, 200, 12), big=B('25 m', '@twentyfive', 'deep gorges'), hot=['gorges', 'twentyfive'])
    s("And at the bottom of the sink, a lake began to rise.", (SS, 9.8, 55, 220, 9), sea=(-80, '@rise', 4), hot=['rise'], hold=.3)
    s("There was a town down there. Salton. A railway stop and a salt works.", (SALTON, 11.4, 62, 230, 10), lab=[('SALTON', SALTON, '@salton')], hot=['town'], ch='The town')
    s("The water reached the tracks. The railroad moved them higher. The water followed.", ([-115.8, 33.4], 10.8, 58, 250, 10), sea=(-72, '@followed', 3), hot=['followed'])
    s("Salton went under. Over time, so did nearly half of the Torres Martinez reservation.", (SS, 10.2, 52, 270, 9), sea=(-67, '@under', 3), hot=['under', 'half'], hold=.3)
    s("If this were your town, would you stay and fight, or pack up today?", ([-115.9, 33.45], 11.0, 66, 290, 10), hot=['stay', 'pack'], hold=.9)
    s("Only one company had the trains, the rock and a reason to fight. The railroad. Its main line was going under.", (INT, 11.4, 55, 320, 6), lab=[('THE BREAK', INT, '@company')], hot=['railroad'], ch='Trains of rock', dur=3.2)
    s("Earlier dams had failed. The river tore them out.", (INT, 12.4, 64, 340, 6), hot=['failed'])
    s("So they dumped rock straight from the trains. Day and night, for about three weeks, from quarries up to a hundred and eighty kilometers away.", (INT, 12.0, 60, 360, 6), big=[B('3 weeks', '@three'), B('180 km', '@hundred', 'to the quarries')], hot=['rock', 'trains'])
    s("In February 1907, the river was finally forced back toward the Gulf.", ([-114.85, 32.4], 9.4, 45, 380, 7), geo=dict(flood=dict(out='@forced'), alamo=dict(out='@forced'), gulf2=dict(at='@back')), big=B('FEB 1907', '@february'), hot=['back'], hold=.3)
    s("Behind it lay California's largest lake. Born in less than two years.", (SS, 9.6, 48, 400, 9), sea=(Y1907, 0, 3), big=B('< 2 years', '@less'), hot=['largest', 'two'], hold=.4)
    s("Case closed, you'd think. A bad canal, a lost river, a mess people made.", ([-115.7, 33.1], 9.2, 40, 410, 8), hot=['closed'], ch='The lost lake')
    s("But in 1853, half a century before the flood, a geologist walked through this dry valley and noticed something odd.", ([-116.0, 33.4], 10.4, 55, 440, 10), sea=(DRY, 0, 3), big=B('1853', '@1853'), hot=['odd'])
    s("Old beaches on the mountainsides. Pale rock crusts, high above the desert floor.", (TRAV, 12.0, 66, 470, 12), lab=[('TRAVERTINE POINT', TRAV, '@old')], hot=['beaches'], dur=3)
    s("A lake had been here. A big one. Later it was named after the Cahuilla people, whose stories remembered it.", ([-116.1, 33.5], 10.8, 58, 490, 10), hot=['lake', 'cahuilla'])
    s("Here's what the river really does. Usually it runs south, into the sea.", ([-114.85, 32.2], 8.8, 45, 520, 8), hot=['south'], ch='Again and again')
    s("But in a big flood, it can swing north. Into the sink. And then it doesn't stop where today's sea sits.", ([-115.4, 32.9], 8.6, 45, 545, 8), sea=(-40, '@north', 4), geo=dict(gulf2=dict(out='@north')), hot=['north', 'stop'])
    s("It fills the whole valley. Up to about twelve meters above sea level.", ([-115.6, 33.05], 8.3, 40, 560, 8), sea=(CAH, '@fills', 5), big=B('+12 m', '@twelve', 'above sea level'), hot=['whole', 'twelve'])
    s("From where Indio is today to just past Mexicali. A hundred and sixty kilometers of water.", ([-115.8, 33.15], 8.1, 35, 570, 8), lab=[('INDIO', IND, '@indio'), ('MEXICALI', MXL, '@mexicali')], big=B('160 km', '@hundred'), hot=['hundred'], dur=3.2)
    s("Scientists call it Lake Cahuilla. About six times the size of today's sea.", ([-115.8, 33.1], 8.4, 42, 585, 8), big=B('6 ×', '@six', "today's sea"), hot=['six'])
    s("Filling it took maybe twelve to twenty years. Then the river swung back south, and the sun drank the lake in about fifty.", ([-115.7, 33.0], 8.6, 45, 600, 8), sea=(DRY, '@swung', 6), hot=['twelve', 'fifty'], dur=3.4)
    s("Then it happened again. And again. Six times in about eleven hundred years, by one count.", ([-115.7, 33.05], 8.4, 40, 620, 8), sea=[(CAH, '@again', 2.2), (DRY, '@six', 2.4)], big=B('6 times', '@six', 'in 1,100 years'), hot=['again', 'six'])
    s("People built stone fish traps along its shores. Hundreds of them have been found. On dry hillsides.", ([-116.05, 33.45], 11.2, 64, 640, 12), hot=['fish', 'dry'])
    s("The last big lake was here about three hundred years ago.", ([-115.85, 33.3], 9.2, 50, 660, 9), sea=(CAH, '@last', 3), big=B('~1730', '@three'), hot=['three'], hold=.3)
    s("So in 1905, the river didn't just get lost. It took a road it had taken many times before.", ([-115.85, 33.3], 9.0, 42, 670, 8), sea=(Y1907, '@road', 3.4), hot=['many', 'before'], hold=.6)
    s("One newer study even argues this sea was coming anyway. Canal or no canal. Not everyone agrees.", (SS, 9.8, 50, 680, 9), hot=['anyway'])
    s("And there's one more thing along that shore.", (BOMB, 11.0, 62, 300, 10), sea=(NOW, 0, 3), hot=['one'], ch='The fault')
    s("The San Andreas Fault. Its southern end runs right here.", ([-116.0, 33.6], 9.8, 55, 320, 10), geo=dict(fault=dict(at='@san')), lab=[('SAN ANDREAS FAULT', [-116.18, 33.72], '@andreas')], hot=['andreas'], dur=3)
    s("In 2023, scientists modelled what the old lake's weight did to the fault.", ([-116.0, 33.5], 9.4, 50, 340, 10), big=B('2023', '@2023'), hot=['earthquakes'])
    s("Digs along the fault had already hinted at it. The last six big earthquakes all seem to have struck while the lake was high.", ([-115.9, 33.35], 9.0, 45, 360, 9), sea=[(CAH, '@high', 3), (DRY, '@seem', 2.6)], big=B('6 of 6', '@six'), hot=['six', 'high'], hold=.4)
    s("Their idea: water pressing into the rock helps unlock the fault. It's a strong hypothesis, not a proof.", ([-116.1, 33.65], 10.4, 60, 380, 12), hot=['unlock', 'hypothesis'])
    s("The last big lake was gone by the 1770s. And this part of the fault hasn't had a major earthquake in about three hundred years.", ([-116.2, 33.75], 10.0, 58, 395, 12), big=B('~300 years', '@three', 'without a major earthquake'), hot=['three'], dur=3.2)
    s("Today's sea is far too small to load the fault much. And it's shrinking. Twice as salty as the ocean, with dust blowing off its new beaches.", (SS, 10.2, 55, 410, 10), sea=(-68, 0, 6), big=B('2 ×', '@twice', 'saltier than the ocean'), hot=['shrinking', 'twice'])
    s("And here's the strangest part. Researchers think the drying may even help, a little, to keep the fault clamped shut.", ([-116.1, 33.7], 10.2, 60, 420, 12), hot=['help', 'clamped'], hold=.4, ch='The missing weight')
    s("But the strain doesn't go away. It keeps building, every year. Sooner or later, it will slip.", ([-116.3, 33.8], 9.6, 55, 440, 10), hot=['building', 'go'], hold=.4)
    s("And the river? Dams hold it now. Most years it never reaches the sea.", ([-114.85, 32.3], 8.8, 45, 455, 8), geo=dict(gulf3=dict(at='@river', out='@never')), hot=['dams', 'never'], hold=.4)
    s("So the sea everyone calls a mistake is dying. And the fault the old lake seemed to wake is still waiting.", ([-115.8, 33.2], 8.6, 40, 450, 8), hot=['mistake', 'waiting'], hold=.3)
    s("If you lived on this shore, would you want the lake back, knowing what it might do to the fault?", ([-115.85, 33.3], 9.4, 48, 470, 9), hot=['lake', 'fault'], hold=1.6, dur=3.4)
    return list(S)


def out(name, **q):
    json.dump(q, open(os.path.join(Q, name), 'w'), ensure_ascii=False, indent=1); print(name, sum(len(x['say'].split()) for x in q['scenes']))
LONG = '2026-12-27_salton_sea.json'; T = 'This Sea Is a Mistake. It Keeps Coming Back.'
T5 = [T, 'A River Got Lost and Made a Sea in Two Years', 'They Call This Sea an Accident. The Map Disagrees.', 'The Desert That Keeps Turning Into a Sea', 'California Made a Sea by Mistake. Or Did It?']
if __name__ == '__main__':
    F = film()
    out(LONG, slug='salton_sea', kind='long', spin=.03, date='2026-12-27', mood='mystery', exag=1.6, basin=BASIN, geo=GEO, scenes=F, sources=SRC, thumb_file='thumbs/salton_sea.jpg', title5=T5,
        review=[dict(who='fakty', round=1, hook=7, twist=5, tension=7, truth=6, weakest="Thesis lines overstated ('isn't a mistake, it's a return'); floor -70 m was the water surface; Palm Springs too high; 'last five' should be six."),
                dict(who='fakty', round=2, hook=8, twist=7, tension=7, truth=9, weakest="Final question stepped away from the fault payoff; 'Case closed' lines were filler before the reveal (both fixed after this review).")],
        twist='The famous "accidental" sea is a return: the Colorado filled this basin as Lake Cahuilla again and again; the last time about 300 years ago.',
        post=dict(title=T, description="In 1905 the Colorado River broke through an irrigation cut in Mexico and poured into the Salton Sink, a desert valley about 70 meters below sea level. In less than two years California had its largest lake. Everyone calls it an accident. But the river had filled this valley many times before, as Lake Cahuilla, about six times the size of today's sea, the last time about 300 years ago. And a 2023 study links those old lake levels to big earthquakes on the San Andreas Fault.\n\nWhat is certain and what is not: the 1905-1907 flood, the closure by rock trains and Lake Cahuilla are well documented; the number of old fillings and their dates differ between studies; the earthquake link is a hypothesis. Water levels on the map are simplified.\n\nSources:\n" + '\n'.join(SRC),
                  hashtags='#geography #saltonsea #california #maps #history', question='If you lived on this shore, would you want the lake back, knowing what it might do to the fault?',
                  tags='salton sea, salton sea history, lake cahuilla, colorado river, imperial valley, san andreas fault, california geography, geography, maps, accidental lake, 1905 flood',
                  caption='In 1905 a river got lost and made a sea in two years. Except it wasn\'t lost. 🌊'))


def short(name, slug, angle, title, desc, words, t, f, cap):
    S.clear(); f(); out(name, slug=slug, kind='short', spin=.15, angle=angle, pair=LONG, pair_title=T, mood='mystery', basin=BASIN, geo=GEO, scenes=list(S), thumb=dict(t=t[0], plus=t[1], words=words, y=.17),
                        post=dict(title=title, description=desc + '\n\nThe full story: "' + T + '" on our channel.', hashtags='#geography #saltonsea #california #maps #shorts', question='Would you stay?' if angle == 'choice' else 'Did you know this?',
                                  tags='salton sea, lake cahuilla, colorado river, california, geography, maps', caption=cap))
def a():
    s("In 1905, the Colorado River broke through a canal cut and turned north. Into a desert.", [([-114.9, 32.7], 10.6, 55, 120), ([-115.2, 32.75], 9.8, 50, 150)], sea=(DRY, 0, .1), geo=dict(flood=dict(at='@broke'), alamo=dict(at='@north')), big=B('1905', '@1905'), hot=['north', 'desert'], dur=3.2)
    s("A valley more than seventy meters below sea level. Bone dry.", ([-115.85, 33.25], 9.8, 58, 190, 10), big=B('−70 m', '@seventy'), hot=['dry'], dur=2.4)
    s("The water cut gorges up to twenty-five meters deep. Then it hit the bottom and started to rise.", ([-115.56, 32.85], 10.8, 64, 210, 12), sea=(-78, '@rise', 2.6), hot=['gorges', 'rise'], dur=2.6)
    s("A town went under. The railroad tracks went under. Rock trains fought it for weeks.", ([-115.85, 33.38], 10.8, 60, 240, 10), sea=(-68, '@town', 3), lab=[('SALTON', SALTON, '@town')], hot=['under', 'trains'], dur=2.4)
    s("In less than two years, California had its largest lake. Everyone calls it an accident.", (SS, 9.4, 45, 270, 9), sea=(Y1907, 0, 2.4), big=B('< 2 years', '@less'), hot=['largest', 'accident'])
    s("Except the river had done this before. Many times. And back then, the San Andreas Fault seems to have noticed. The full story is in the long video.", ([-115.7, 33.05], 8.4, 40, 300, 8), sea=(CAH, '@before', 4), geo=dict(fault=dict(at='@andreas')), hot=['before', 'andreas'], hold=.8)
def b():
    s("Salton, California, 1905. A railway town in a dry valley below sea level. And the water is coming.", [([-115.88, 33.38], 11.4, 62, 230, 10), ([-115.85, 33.4], 11.0, 58, 245, 10)], sea=[(-80, 0, .1), (-74, '@water', 2)], lab=[('SALTON', SALTON, '@salton')], big=B('1905', '@1905'), hot=['water'], dur=2.4)
    s("The Colorado River has broken through a canal cut. At times, the whole river pours north. Toward you.", ([-115.3, 32.8], 9.4, 50, 160, 8), geo=dict(flood=dict(at='@broken'), alamo=dict(at='@north')), hot=['whole', 'north'])
    s("Every week the lake creeps closer. The railroad moves its tracks higher. The water follows.", ([-115.8, 33.4], 10.6, 58, 260, 10), sea=(-70, '@creeps', 4), hot=['closer', 'follows'])
    s("Earlier dams have failed. Nobody knows when it will stop. Do you stay and fight, or pack up today?", ([-115.9, 33.45], 11.0, 66, 280, 10), big=[B('STAY?', '@stay'), B('LEAVE?', '@pack')], hot=['stay', 'pack'], hold=.5)
    s("If you stayed, the water won. Salton went under.", (SS, 10.2, 52, 300, 9), sea=(Y1907, '@won', 3), hot=['won', 'under'])
    s("But the water wasn't new here. It had filled this valley many times before. The long video shows when, and why the San Andreas Fault may care.", ([-115.7, 33.05], 8.4, 40, 320, 8), sea=(CAH, '@many', 4), hot=['before', 'andreas'], hold=.8)
def c():
    s("This desert was once a lake a hundred and sixty kilometers long.", [([-115.8, 33.1], 8.6, 40, 0, 8), ([-115.75, 33.1], 8.2, 35, 15, 8)], sea=[(DRY, 0, .1), (CAH, '@lake', 3)], big=B('160 km', '@hundred'), hot=['lake', 'hundred'], dur=2.6)
    s("Its shore sat twelve meters above sea level. Today's sea sits about seventy below.", ([-115.85, 33.3], 9.2, 50, 15, 9), big=B('+12 m', '@twelve'), hot=['twelve', 'seventy'])
    s("From Indio to just past Mexicali. About six times bigger than today's Salton Sea.", ([-115.8, 33.15], 8.0, 35, 30, 8), lab=[('INDIO', IND, '@indio'), ('MEXICALI', MXL, '@mexicali')], big=B('6 ×', '@six'), hot=['six'])
    s("The Colorado River filled it in maybe twelve to twenty years. Then turned away, and the sun drank it dry.", ([-115.6, 33.0], 8.4, 42, 50, 8), sea=(DRY, '@turned', 4), hot=['twelve', 'dry'])
    s("Then it filled again. Six times in about eleven hundred years, by one count.", ([-115.7, 33.05], 8.3, 40, 70, 8), sea=[(CAH, '@again', 2), (DRY, '@six', 2.2)], big=B('6 times', '@six'), hot=['six'])
    s("The last time was only about three hundred years ago. Fish traps still sit on dry hillsides.", ([-116.05, 33.45], 10.8, 60, 90, 12), sea=(CAH, '@last', 2.4), hot=['three', 'fish'])
    s("And in 1905, a canal cut let it start again. The long video shows how, and why the San Andreas Fault cares.", ([-115.3, 32.8], 9.2, 48, 120, 8), sea=(Y1907, '@1905', 3), geo=dict(flood=dict(at='@canal')), big=B('1905', '@1905'), hot=['again'], hold=.8)
if __name__ == '__main__':
    short('2026-12-28_salton_1_shock.json', 'salton_shock', 'shock', 'A River Turned Around and Made a Sea in 2 Years', 'The Colorado River, the Salton Sink and the flood of 1905-1907.', ['RIVER', '*GOT LOST*'], ('largest', 0), a,
          'In 1905 the Colorado River poured into a desert. Two years later: California\'s largest lake. 🌊')
    short('2026-12-29_salton_2_choice.json', 'salton_choice', 'choice', 'The Water Is Coming. Do You Stay or Leave?', 'Salton, California, 1905-1907: a real town under a rising lake.', ['STAY OR', '*LEAVE?*'], ('stay', .3), b,
          'A town in the desert, and a lake that keeps creeping closer. Would you stay? 🏚️')
    short('2026-12-30_salton_3_number.json', 'salton_number', 'number', 'This Desert Was a Lake 160 km Long', 'Lake Cahuilla: about +12 m, about six times today\'s Salton Sea (Wikipedia, KPBS 2022).', ['160 KM', '*OF WATER*'], ('six', 0), c,
          'This desert was a lake 160 km long. The last time only about 300 years ago. 🏜️')
