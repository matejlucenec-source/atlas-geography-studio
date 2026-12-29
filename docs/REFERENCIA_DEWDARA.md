# Majiteľova referencia pre Simply Geographic (29. 12. 2026)
Video: Dewdara, „Why Switzerland Is So Much Richer Than Austria“ (16:9, ~83 s ukážky). Majiteľ: „tento štýl sa mi veľmi páči aj pre náš atlas, také zaujímavé náučné videá“.
NOVÝ VZHĽAD SA NEPOUŽIJE VO VIDEU, KÝM MAJITEĽ NESCHVÁLI VZORKY (geo3d/thumbs/flat_A_oil.jpg, flat_B_fund.jpg, flat_C_short.jpg z geo3d/flatmap.py; skutočný satelit len na GitHube: workflow flat-samples.yml -> vetva preview-flat, nič neodosiela).
Majiteľ 29. 12. po 1. kole: „radšej nech je to o iných krajinách, nie SK CZ. Ale graficky lepšie, o dosť lepšie, na štýl toho videa.“ 2. kolo: Nórsko a Švédsko, satelit, hory vytlačené na doskách.

## Čo robí (rozbor záberov a prepisu)
- Krajiny sú HRUBÉ VYSTRČENÉ DOSKY (ako dieliky stolovej hry): jedna sýta farba každá (červená vs. fialová), tmavá bočná stena, tieň, tenký biely okraj, žltá žiara na krajine, o ktorej sa práve hovorí. Niekedy natreté vlajkou.
- Podklad: zblízka satelitný reliéf (Alpy), zďaleka papierová mapa (béžová zem, tyrkysové more, tenké hnedé hranice). Prepína podľa toho, či ide o detail alebo svet.
- Nadpis vľavo hore: hrubé veľké písmená (biele / žlté / zelené) alebo veľký kurzívny rok („1919“, „1870“). 1–3 slová, mení sa každých 2–4 s.
- Čierne štítky s menom krajiny, zástavky na stožiaroch, veľké čísla so zeleným/žltým písmom a tmavým obrysom („80% YES“, „$115,000“, „~9 MILLION EACH“).
- Ploché ikony s čiernym obrysom (čokoláda, žetóny, koruna, vozík s uhlím, kotva s X, kostol, ozubené kolesá, panáčikovia = ľudia).
- Prirovnanie do obrazu: „dvaja horolezci na tej istej hore“ = ilustrovaná hora so zástavkami a lanom.
- Titulky dole malé, biele, jeden riadok (nie karaoke).
- Scenár: háčik = zvláštny fakt s rokom a číslom (1919, 80 % chcelo do Švajčiarska, Švajčiarsko povedalo nie) → otázka „na papieri sú dvojčatá, tak prečo?“ → „a nie, nie je to čokoláda“ (námietka) → stávka „na koho by si vsadil?“ → historické dôvody s číslami → „to je skutočné tajomstvo“. Vety 3–10 slov, nový obraz každé 2–3 s.

## Ako to robíme my (vlastná kresba, vlastné témy, nič nekopírujeme)
- geo3d/flatmap.py: hranice Natural Earth 1:50m (public domain), dosky, vlajky (SK so znakom, CZ s klinom), štítky, zástavky, čísla, ikona auta. Reliéf vo vzorke B je vypočítaný; vo výrobe na GitHube pôjde pod dosky skutočný satelit a výškový model z geo.py (tento cloud k dlaždiciam nemá prístup).
- Témy ostávajú naše („mapa sa zmení pred očami“), nikdy nie Dewdarove názvy ani poradie.
