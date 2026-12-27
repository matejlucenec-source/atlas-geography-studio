> **NAJPRV: povinné pravidlá a kontrola v ../week/README.md, časť Náhľadovky.** Každá náhľadovka musí prejsť `python3 week/thumbguard.py`. Pravý dolný roh pri 16:9 je dĺžka videa, tam nesmie byť nič. Pri 9:16 slová len medzi 6 % a 72 % výšky.

# Návod na náhľadovku (majiteľ, 24. 12. 2026) – platí pre všetky kanály
Zdroje: vidIQ (500 najúspešnejších náhľadoviek, jún 2026), GitHub: sergebulaev/youtube-skills, Jakeschincariol/youtube-agent-skill, charlie947/social-media-skills.
1. **Jeden nápad.** Cudzí človek ho pochopí za pol sekundy. Jedna obrovská vec alebo tvár, nič navyše.
2. **Obraz vyvolá otázku**, slová ju položia, názov ju doplní. Náhľadovka nikdy neopakuje názov.
3. **2–4 slová**, také, aké by pri tom obrázku vykríkol kamarát. Jedno úderné slovo je zvýraznené. Žiadne „vysvetlenie“, „tajomstvo“, „šok“.
4. **Tvár alebo silný kontrast** (najlepšie oboje).
5. Musí sa dať prečítať **vo veľkosti 120 px**. Slová nikdy nezakrývajú tvár ani hlavnú vec.
6. Vpravo dole nič dôležité (YouTube tam dáva čas).
7. **Pravda:** video musí dať presne to, čo náhľadovka sľúbi.
8. Najprv názov a náhľadovka, až potom scenár. Dlhé video má 3 varianty na Test a porovnanie.

| Kanál | Štýl (thumbpro.py) | Podľa čoho ho spoznáš |
|---|---|---|
| Get New Infos / Naučíme sa | `wow` | jasná fotka obrej veci, šikmé bielo-žlté písmo, červená šípka; Nori iba na Naučíme sa |
| nowMation / Príbehobox | `story` | tmavá kreslená tvár zblízka, knižné písmo, jedno červené slovo |
| Atlas | `map` | satelitná mapa, vysoké úzke písmo, žltý pás, červený krúžok fixkou |
| Quietly Legendary | `legend` | čiernobiela archívna fotka, zlaté písmo, červený roztrhnutý pás, pečiatka s dátumom |
| 3D kanály | `build` | svetlé štúdio, rozrezaná vec, čierno-oranžové štítky |

Ručný zápis v epizóde (má prednosť pred Gemini): `"thumb3": {"prompt": "anglický opis obrazu", "en": "WHO LIFTS|*THIS?*", "sk": "KTO TOTO|*ZDVIHNE?*", "nori": "wow|sad|smug|happy", "target": [x, y]}` (`|` = nový riadok, `*slovo*` = úderné slovo). Každé nové dlhé video ho musí mať.

## Majiteľ 25. 12. 2026: „náhľadovky sú slabé“ – nové záväzné pravidlo
Náhľadovka dlhého videa NIKDY nie je záber z videa s nápisom. Je to samostatne poskladaný obraz s JEDNOU myšlienkou, ktorú pochopíš za pol sekundy aj bez textu:
- jedna obrovská vec, ktorá tam nemá čo robiť (zátka z vane v Gibraltári), alebo tvár s jasnou emóciou (nahnevaná čajka nad vydeseným červíkom)
- 2–4 slová, ktoré spolu s obrazom tvoria otázku (WHERE IS THE SEA? / IT'S LYING), nikdy nie názov videa
- text nikdy nezakrýva hlavu, oči ani hlavnú vec a nikdy netečie von z obrazu; najviac tri hlavné prvky, výrazné farby, veľké oči
- vzory: nature/thumb_gull.py, atlas-geography-studio/geo3d/thumb_med.py. Hotový obrázok vždy najprv pozri zmenšený na 320 px.

## Majiteľ 27. 12. 2026: „KAŽDÝ KANÁL MÁ MAŤ INÉ NÁHĽADOVKY, INÝ ŠTÝL, KOMPLETNE INÉ ALE SILNÉ A ÚDERNÉ“ (platí pred všetkým vyššie)
Červený plagát patrí IBA Quietly Legendary. Každý kanál má svoj vlastný štýl, ktorý sa nesmie použiť na inom kanáli.

### Návod z internetu (čo funguje, 2026)
- **vidIQ, 500 náhľadoviek, ktoré prerazili (júl 2026):** tvár je na 69 % (na 80 % z top 50), silný kontrast na 56 %, tvár ALEBO kontrast na 89 %.
  Text má 72 %, väčšinou okolo 5 slov; 28 % je bez textu. Najčastejšie rozloženie: tvár na tretine obrazu + úderné slová na druhej strane.
- **1of10, 6 pravidiel:** jeden stred pozornosti; tvár s emóciou; kontrast, ktorý prežije zmenšenie na 120–150 px; 3–5 slov, ktoré PRIDAJÚ k názvu;
  video musí sľub splniť; uč sa z videí, ktoré mali 10× viac pozretí ako zvyčajne na danom kanáli.
- **MrBeastov tím (blog YouTube):** názov a náhľadovka sú jeden celok; žiadny klam; testuj 3 varianty (Test a porovnanie); niekedy je silnejšia vec bez tváre.
- **vidIQ, 12 typov:** horúca otázka, číslo/fakt, pred–po, A proti B, citát, reakcia zblízka, akcia, predmet, humor, krajina, emócia, návod.
- **Rozpoznateľnosť:** jeden stály štýl na kanál (farby, písmo, rozloženie), aby divák kanál spoznal skôr, ako prečíta meno.

### Štýly kanálov (nástroj `nowmation/thumbstyles.py`, každý návrh spustí thumbguard)
| Kanál | Štýl | Ako vyzerá |
|---|---|---|
| Naučíme sa (Nori) | `nori()` | ŽIARIVÉ kreslené: farebný prechod (tyrkys→fialová / koral→vínová / mint→petrolej), Nori obrovský s vydeseným výrazom, obrovská žiariaca vec s čiernym obrysom, šikmé písmo Montserrat Black biele + žlté, hrubá červená šípka |
| nowMation | `night()` | NOČNÝ DETAIL: scéna v tmavomodrej noci, zviera extrémne zblízka s teplým oranžovým svetlom zozadu, elegantné krémové knižné písmo (Crimson Text), jedno slovo oranžové, silná vinetácia |
| Príbehobox | `shadow()` / vlastný engine shadow | TIEŇOVÉ DIVADLO: žiariace jantárové plátno, obrovská čierna silueta, JEDEN červený detail, filmové pruhy, vysoké písmo Anton |
| Simply Geographic | `atlas()` (kópia v `atlas-geography-studio/geo3d/thumbstyles.py`) | MAPA: satelitný obraz, čierno-žlté pásy s písmom Anton, červený krúžok fixkou |
| Quietly Legendary | `ql/poster.py` | ČERVENÝ PLAGÁT: červená archívna fotka, vystrihnutá postava s bielym okrajom, písmo Abril, roztrhnutý zlatý papier |
| 3D Versteht | `blueprint()` | TECHNICKÝ VÝKRES: 3D záber v tyrkysovo-oranžových farbách, modrý panel s mriežkou výkresu, biele písmo Archivo Black + kľúčové slovo na ORANŽOVOM ŠTÍTKU s výstražnými pruhmi, oranžová kótovacia šípka (vzor `build3d/episodes/thumb_lift.py`) |
| Get New Infos | collage.py | PAPIEROVÁ KOLÁŽ: vystrihnuté fotky, páska, ručné písmo |

Spoločné pre všetky: jedna vec zaberá aspoň polovicu výšky, 1–4 slová, ktoré neopakujú názov, nič v pravom dolnom rohu (16:9), na 9:16 slová len medzi 6 % a 72 %.
Hotový obrázok vždy pozri zmenšený vedľa náhľadoviek ostatných kanálov: ak sa dva podobajú, jeden je zlý.
Vzory: `nori/examples/poster_svajci.py` (Naučíme sa), `nowmation/nature/poster_magpie.py` (nowMation). `poster_kit.py` je odteraz iba pre Quietly Legendary.

### Pravidlá vidIQ, ktoré platia pre KAŽDÚ náhľadovku každého kanála (majiteľ 27. 12. 2026: „ber pravidlá z vidIQ“)
Zdroj: vidIQ štúdia 500 náhľadoviek (jún 2026) a vidIQ návody 2026. Pred odovzdaním prejdi všetky body:
1. **1–3 slová** sú najlepšie, najviac 5. Viac ako 4 slová CTR väčšinou znižujú. Veľké hrubé bezpätkové písmo (výnimka: nowMation má knižné písmo, ale obrovské).
2. **Test palca:** zmenši na 160 px šírky (tak to vidí mobil, kde je viac ako 70 % pozretí). Za menej ako 1 sekundu musí byť jasné: čo je to, aká je emócia, čo hovoria slová.
3. **Jeden nápad**, jedna emócia, jedna hlavná vec. Najviac 1–2 ukazovatele (šípka, krúžok).
4. **Tvár alebo silný kontrast**, najlepšie oboje (89 % úspešných). Tvár zaberá štvrtinu až tretinu obrazu a je mimo textu.
   Prehnaný výraz má len 1 z 20 úspešných: výraz má byť jasný a čitateľný, nie grimasa.
5. **3 farby:** 2 kontrastné + 1 základná. Kontrast textu a pozadia aspoň 4,5 : 1. YouTube je červeno-bielo-čierny, preto ako veľké plochy fungujú
   lepšie oranžová, tyrkysová, žltá a fialová. Červená iba ako malý akcent (šípka, krúžok); výnimka je zámerne červený plagát Quietly Legendary.
6. **Pravý dolný roh prázdny** (čas videa), dôležité veci nie úplne pri okraji (mobil môže orezať). Shorty: všetko dôležité v hornej 2/3 (thumbguard: 6–72 %).
7. **1280 × 720, pod 2 MB.**
8. **Test a porovnanie** v YouTube Studio: 3 varianty, každý mení len JEDNU vec (obraz, slová alebo farbu). Nechať bežať, kým YouTube vyhlási víťaza
   (aspoň ~5 000 zobrazení na variant alebo 14 dní).
9. **Kontrola po zverejnení:** vysoké CTR + rýchly odchod = náhľadovka sľúbila viac, ako video dáva. Treba ju opraviť, nie pridať ďalší klam.
10. **Stály štýl kanála** (farby, písmo, rozloženie): podľa vidIQ až o 38 % viac klikov vďaka rozpoznateľnosti.

### Ďalšie pravidlá pre viac pozretí (vidIQ, algoritmus YouTube 2026)
- **CTR:** 2–4 % je priemer, 4–7 % je silné, nad 7 % je výborné. Porovnávaj s vlastným kanálom. Keď je CTR po 48 hodinách pod 3 %, vymeň náhľadovku alebo názov.
  Najprv skús video s najnižším CTR za posledné 3 mesiace a vždy meň len jednu vec.
- **Názov:** hlavná fráza v prvých 40 znakoch. Jeden úprimný sľub. Názov a náhľadovka sa dopĺňajú, nikdy sa neopakujú.
- **Prvých 30 sekúnd:** tu odchádza najviac ľudí. Sľub z názvu potvrď do 30 s, úvod kratší ako 10 s, žiadne logo na začiatku, žiadne ticho.
- **Udržanie:** pri videách s dĺžkou 5–15 min cieľ viac ako 40 % priemerne pozretej dĺžky, pri videách nad 15 min viac ako 30 %.
  Na grafe hľadaj prepady (vystrihnúť alebo prepísať) a vrcholy (zopakovať v ďalšom videu).
- **Otázka do komentárov okolo 60–70 % videa**, konkrétna (nie „dajte like“).
- **Koncová obrazovka:** posledných 10–20 s, JEDNO odporúčané video, ktoré odpovedá na otázku, ktorú toto video otvorilo. Treba ho aj povedať nahlas.
- **Playlisty:** poradie, kde každé video odpovedá na otázku predošlého, najsilnejšie video ide prvé.
- **Shorty → dlhé video:** Short ukáže najsilnejší moment a cez „Súvisiace video“ odkáže na dlhé video. Pozretia Shortov sa na dlhé video samé neprenesú.
- **Séria:** 2–3 opakujúce sa série s rovnakým štýlom náhľadoviek (ľudia sa vracajú).
- **Pokračovania:** z videa, ktoré uspelo, urob pokračovanie alebo hlbšie vysvetlenie.
- **Rytmus:** 1–2 silné videá týždenne sú lepšie ako denné videá so slabým udržaním. Neodbočovať od témy kanála (klik „Nemám záujem“ škodí).
- **Medzi videami:** 1–2 príspevky týždenne v karte Komunita, rýchlo odpovedať na prvé komentáre, ankety na ďalšie témy.
