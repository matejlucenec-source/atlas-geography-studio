# Oprava všetkých kanálov (majiteľ 31. 12. 2026: „daj všetky kanály do opravy, všetko nastav tak, ako to má byť“)
Platí pre každý kanál a každý Short, pred všetkými staršími pravidlami. Shorty sa u nás zastavia na 1,5 až 3 tisícoch zhliadnutí, niektoré majú 0.

## Prečo (zdroje dole)
- YouTube každý Short najprv ukáže malej skúšobnej skupine ľudí. Ak tá skupina video odswipuje, video ďalej nejde (Todd Sherman, YouTube Shorts, TechCrunch 2023).
  1,5 až 3 tisíc zhliadnutí je práve tá skupina. Naše „Pozerané vs. preswipované“: EN 67–73 %, SK pod 60 %. Videá, ktoré vyskočia, majú zvyčajne 70–90 %.
- Dopozeranie nestačí: krivka udržania počíta len ľudí, ktorí v prvej sekunde neodišli.
- Kanál potrebuje stáleho diváka (vidIQ): témy skáču (veľryba, mačka, Hitler, Harry Potter), takže YouTube vždy hľadá novú skupinu od nuly.
- Pravidlá o „neautentickom obsahu“ (júl 2025, sprísnené 2026): veľa videí z jednej šablóny s malými rozdielmi = riziko pre celý kanál (posledných ~30 videí).
- 0 zhliadnutí od začiatku = YouTube video takmer nikomu neukázal: nie je verejné, „pre deti“, nárok na autorské práva, nie je na výšku / dlhšie než 3 min, vyzerá ako kópia, problém celého kanála.

## Čo je odteraz povinné
1. **Kalendár:** dlhé + SHORT 1 v deň kanála, SHORT 2 o 2 dni, SHORT 3 o 4 dni (`week/week.py` OFF). Žiadny kanál 4 dni ticho.
2. **Prvá sekunda (kontroluje `week/gate.py`):** prvá veta najviac 12 slov, žiadne „So / Today / Did you know / Imagine / Dnes / Predstav si / Vedeli ste“.
   Prvý záber = vec v pohybe + hrozba alebo veľké číslo, text na obrazovke v prvej sekunde. Cieľ: „Pozerané vs. preswipované“ aspoň 70 %.
3. **Jeden divák na kanál (témy len z tejto rodiny):**
   - Get New Infos: čo sa stane TEBE / tvojim veciam, keď… (nebezpečenstvo, telefón, peniaze, telo) a „ako funguje obrovská vec“.
   - Naučíme sa: to isté po slovensky, slovenský svet (Slovensko, ceny, obchody, telo, bezpečnosť); Nori.
   - nowMation: zvieratá, ktoré robia niečo nečakané (jeden hrdina, jedno nebezpečenstvo, jeden zvrat).
   - Príbehobox: temné príbehy zo Slovenska a strednej Európy, jedna noc / jeden deň, jedna hrozba.
   - Quietly Legendary: jeden skutočný človek, jedna sekunda, ktorá zmenila všetko.
   - Simply Geographic: mapa, ktorá sa pred očami zmení.
   - 3D Versteht (nemecky): ako sa stavia — dom, bazén, studňa, most, tunel, vrstva po vrstve v 3D reze (témy: build3d/TOPICS.md, časť „BAU“).
   - They Sealed the Door: 100–200 ľudí zavretých na jednom mieste, simulácia rozhodne.
4. **Zdieľanie:** posledná veta buď vracia na prvý záber (slučka), alebo vyzve poslať video konkrétnemu človeku („pošli to kamošovi, ktorý…“). Nikdy „daj odber“ v Shorte.
5. **Žiadna šablóna:** dva Shorty po sebe na jednom kanáli nesmú začínať rovnakými slovami ani rovnakým prvým záberom.
6. **Nikdy nemazať a znova nenahrávať** (YouTube to berie ako spam). Short s 0 zhliadnutiami: prepnúť na neverejný, opraviť príčinu, nahrať opravený ako nový.
7. „Made for kids“ nikde (StoryBox už nemáme, na jeho mieste je 3D Versteht). Vlastná hudba, žiadne licencované skladby.
8. **Get New Infos každý deň (majiteľ 31. 12.):** okrem sady (dlhé + 3 Shorty) dostane GNI jeden Short navyše v každý deň, keď nejde iný GNI balík. Súbory sa pridávajú do `week/sets.json` pod `"gni_daily"` (poradie = poradie odosielania). Len silné témy (tabuľka nižšie), každá cez `nowmation/topics.py check`. Nič sa nepozastavuje, iba pridáva.

## Čo ukázali skutočné čísla (yt/stats, 31. 12. 2026, 164 verejných videí zo 7 kanálov)
- Žiadne video nemá „pre deti“, vekový limit ani obmedzenie podľa krajiny: tieto príčiny nulových zhliadnutí sú vylúčené.
- Shorty s 0–4 zhliadnutiami vznikli takmer vždy, keď boli nahrané pár minút po inom videu toho istého kanála (Simply Geographic 28. 12.: dlhé 19:14, Shorty 21:00 a 21:16 = 1 a 1;
  nowMation 26. 12.: dlhé 15:21, Short 15:23 = 4; 3D Versteht 30. 12.: dlhé 14:14, Short 14:59 = 2; Geo 26. 12. = 0). Ten istý typ Shortu o deň neskôr: 727–3 491.
  Pravidlo: Short najskôr 3 hodiny po inom videu toho istého kanála (správa 1 v Telegrame to teraz pripomína). Je to vzor z našich čísel, nie oficiálne pravidlo YouTube.
- Dĺžka: Shorty nad 60 s mali 7–550 zhliadnutí, 27–45 s väčšinou 500–3 500. Držať 30–45 s (gate: najviac 100 slov EN / 95 SK).
- Medián Shortov: 3D Versteht 1 320, Simply Geographic 1 240, nowMation 1 063, GNI 1 039, Príbehobox 553, Naučíme sa 535, Quietly Legendary 109 (najslabší).
- Dlhé videá: medián 1–18 zhliadnutí na všetkých kanáloch (YouTube ich takmer nikomu neukazuje). Shorty musia na dlhé odkazovať (Súvisiace video).

## Silné témy pre Get New Infos každý deň (fakty overiť pri výrobe, nič nevymýšľať)
Rodina 1 „čo sa stane TEBE, keď…“ (naše najlepšie Shorty: lietadlo 66,9 %, heslo 69 %) a rodina 2 „obrovská vec a veľké číslo“ (lode cez kopec 73,1 %).
1. What happens if your phone dies and you can't pay for anything?  2. What happens if you fall asleep on a train to the end of the line?
3. What happens if a plane door opens at 35,000 feet?  4. What happens if you get locked in a car on a hot day? (bez rád o zdraví, len fyzika)
5. What happens to your money if your bank collapses?  6. What happens if you swallow chewing gum?  7. What happens if you don't sleep for 3 days?
8. How does a 400 m ship turn without brakes?  9. How do they move a whole house in one piece?  10. How a skyscraper survives a 200 km/h wind.
11. What happens to your luggage after check-in?  12. What happens if you press the emergency stop on an escalator?
13. What happens if you stop paying a parking ticket?  (len všeobecne, žiadna právna rada)  14. How an airport stops birds from hitting planes.

## Čo musí urobiť majiteľ (Claude to nevidí, kľúče na YouTube boli 27. 12. zmazané)
- Pre každý Short s 0 zhliadnutiami v Štúdiu skontrolovať: Viditeľnosť, „Pre deti“, Autorské práva, a Kanál > Dostupnosť funkcií (upozornenia).
- Poslať snímky „Pozerané vs. preswipované“ + krivku udržania pre 3–5 Shortov a Zdroje návštevnosti; podľa nich sa upraví začiatok, stred alebo témy.
- Rozhodnúť: zúžiť na 1–2 kanály s Shortom každý deň na 4–6 týždňov (najsilnejší podľa čísel: Get New Infos)? Vlastný hlas alebo občas tvár by kanály odlíšili od AI šablón.

Zdroje: techcrunch.com/2023/08/25/youtube-demystifies-the-shorts-algorithm-views-and-answers-other-creator-questions ·
vidiq.com/blog/post/youtube-shorts-algorithm · searchengineland.com/youtube-ai-shorts-duplicate-content-460353 ·
tubefilter.com/2026/07/13/youtube-inauthentic-content-monetization-policy-update · thenextweb.com/news/youtube-ai-slop-crackdown-faceless-creators-collateral-damage ·
sprizzy.com/blog/youtube-shorts-0-views
