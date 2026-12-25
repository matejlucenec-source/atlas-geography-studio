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
