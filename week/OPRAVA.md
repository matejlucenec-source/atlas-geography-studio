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
   - 3D Versteht: vec, ktorú máš doma, a čo o nej nevieš.
   - They Sealed the Door: 100–200 ľudí zavretých na jednom mieste, simulácia rozhodne.
4. **Zdieľanie:** posledná veta buď vracia na prvý záber (slučka), alebo vyzve poslať video konkrétnemu človeku („pošli to kamošovi, ktorý…“). Nikdy „daj odber“ v Shorte.
5. **Žiadna šablóna:** dva Shorty po sebe na jednom kanáli nesmú začínať rovnakými slovami ani rovnakým prvým záberom.
6. **Nikdy nemazať a znova nenahrávať** (YouTube to berie ako spam). Short s 0 zhliadnutiami: prepnúť na neverejný, opraviť príčinu, nahrať opravený ako nový.
7. „Made for kids“ len na StoryBoxe. Vlastná hudba, žiadne licencované skladby.

## Čo musí urobiť majiteľ (Claude to nevidí, kľúče na YouTube boli 27. 12. zmazané)
- Pre každý Short s 0 zhliadnutiami v Štúdiu skontrolovať: Viditeľnosť, „Pre deti“, Autorské práva, a Kanál > Dostupnosť funkcií (upozornenia).
- Poslať snímky „Pozerané vs. preswipované“ + krivku udržania pre 3–5 Shortov a Zdroje návštevnosti; podľa nich sa upraví začiatok, stred alebo témy.
- Rozhodnúť: zúžiť na 1–2 kanály s Shortom každý deň na 4–6 týždňov (najsilnejší podľa čísel: Get New Infos)? Vlastný hlas alebo občas tvár by kanály odlíšili od AI šablón.

Zdroje: techcrunch.com/2023/08/25/youtube-demystifies-the-shorts-algorithm-views-and-answers-other-creator-questions ·
vidiq.com/blog/post/youtube-shorts-algorithm · searchengineland.com/youtube-ai-shorts-duplicate-content-460353 ·
tubefilter.com/2026/07/13/youtube-inauthentic-content-monetization-policy-update · thenextweb.com/news/youtube-ai-slop-crackdown-faceless-creators-collateral-damage ·
sprizzy.com/blog/youtube-shorts-0-views
