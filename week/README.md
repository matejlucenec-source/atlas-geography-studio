# Jeden kalendár a jeden formát správ pre všetky kanály (majiteľ, 25. 12. 2026)

| Deň | LONG + SHORT 1 | SHORT 2 | SHORT 3 | kľúč | repozitár |
|---|---|---|---|---|---|
| Po | Príbehobox | ut | st | pribehobox | what-if (nowmation/shadow) |
| Ut | Get New Infos | st | št | gni | what-if (nowmation/collage) |
| St | 3D Versteht (DE) | št | pi | 3d | what-if (build3d/episodes) |
| Št | nowMation | pi | so | nowmation | what-if (nowmation/nature) |
| Pi | Naučíme sa | so | ne | naucime | what-if (nori/videos, meno bez _sk) |
| So | Quietly Legendary | ne | po | ql | realistic-cartoon (ql/queue) |
| Ne | Simply Geographic | po | ut | geo | atlas-geography (geo3d/queue) |

Správy (week/tgpack.py), vždy presne 7 a nič iné: 1 `KANÁL – LONG` / `KANÁL – SHORT 1`, 2 video, 3 náhľadovka, 4 názov, 5 popis, 6 tagy, 7 text na Instagram + TikTok.
Správy 4 – 7 sú kopírovacie okná bez nadpisov. Neúplný balík (chýba náhľadovka, názov, popis, tagy alebo text) sa neodošle.

- `week/sets.json`: poradie sád `{id, long, shorts:[1,2,3]}`. Sada ide von, len keď existujú všetky 4 súbory. SHORT 1 = najsilnejší. Všetky tri sú o tej istej téme a ich posledná veta vedie k dlhému videu (Súvisiace video).
- `week/log.txt`: čo sa vyrába, čo odišlo. `python3 week/week.py stock` ukáže, komu chýba sada.
- tgpack.py, week.py a copyblocks.py sú rovnaké vo všetkých troch repozitároch. Zmeniť vždy vo všetkých.
- Iné časovače, ktoré posielajú videá, neexistujú a nepridávajú sa.
- **Témy na najbližšie dni v poradí: what-if-stickman-studio/week/TEMY.md.** Kresby pre koláž bez licencií: nowmation/collage/props.py.

## Náhľadovky (majiteľ, 25. 12. 2026: „text je prekrytý údajom o dĺžke videa“, „náhľadovka, ktorá nikoho v živote nepriláka“)
Pred zápisom do sets.json každá náhľadovka sady (LONG aj 3 Shorts) musí prejsť: `python3 week/thumbguard.py obrazok.jpg ...` (treba `tesseract-ocr`). WRONG = sada nie je hotová.
1. 16:9: pravý dolný roh (x nad 66 %, y nad 74 %) patrí YouTube, je tam dĺžka videa. Žiadne slovo ani tvár. Slová hore alebo vľavo.
2. 9:16: slová len medzi 6 % a 72 % výšky. Pod tým YouTube kreslí názov a zhliadnutia.
3. Jeden obrovský hlavný predmet alebo tvár, aspoň polovica výšky. Žiadna fotka, kde sú ľudia maličkí a zvyšok je obloha. 2 až 4 slová, ktoré vyvolajú otázku a sú pravdivé.
4. Pozri si ju zmenšenú na 160 px. Ak nevieš hneď povedať, čo na nej je, urob inú.
5. Quietly Legendary: `ql/poster.py` (vystrihnutá čiernobiela postava, červené pozadie z tej istej udalosti, krémové a zlaté slová). Kľúče v "thumb": img, bg, keep, l1, l2, kicker, mode photo + focus + zoom. Skús: `python3 ql/poster.py ql/queue/x.json out.jpg`.

## Zmeny 27. 12. 2026 (majiteľ: „chyby a problémy všetky oprav“)
- `sets.json`: každá sada môže mať `"title"` = názov dlhého videa. Správa 1 každého Shortu potom obsahuje „Súvisiace video“ a text pripnutého komentára (kópia jedným ťuknutím). Počet správ ostáva 7.
- `tgpack.py` zmeria hlasitosť hotového videa (EBU R128). Keď je mimo -14 ±1 LUFS alebo špička nad -1 dBTP, zvuk vyrovná (obraz sa nemení). Balík pre to nikdy nezastaví.
- `thumbguard.py`: bez programu tesseract už náhľadovka neprejde bez kontroly slov. studio.yml ho inštaluje pred qc.py.
- studio.yml bez súboru nič nevyrobí (jediný plánovač je week.yml). Staré plánovače (long, nowmation, gni, watchdog, make-short) a staré ATLAS a cartoon workflowy sú zmazané.
- `copyblocks.py` je teraz vo všetkých repozitároch rovnaký (aj nemecký riadok).

## Zmena 28. 12. 2026 (majiteľ: „musí sa spúšťať sám, nie s tvojou pomocou“)
- GitHub v noci plánované behy vynecháva a ostatné spúšťa o 3 – 4 hodiny neskôr (28. 12. ráno nebežalo nič). Preto week.yml, geo3d.yml a make-ql.yml teraz štartujú **každú hodinu**. Beh bez ničoho na rade skončí za pár sekúnd, rozrobený balík blokuje ďalší (week.py), tri pokusy za deň na balík. Repozitáre sú verejné, minúty sa neplatia.
