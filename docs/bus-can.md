# Bus CAN de la banque (2026-12-06)

rasp02 est sur le bus CAN (can0, 500 kbit/s), via le Link IN du maître. Le CAN traverse toute la chaîne Link (les esclaves y sont visibles).

## Commandes Topband en CAN

Même encapsulation que BMS_TOOL : trames de données sur l'ID étendu `0x0010AA00` (AA = adresse), octet 0 = numéro de segment,
7 octets de trame Topband par segment, puis `A5 5A F0 0F` sur `0x0011AA00`. Test `tb_can_test.py` : **seul le maître (adresse 0) répond**,
les adresses 1 à 5 ne répondent pas. Même limite qu'en RS485.

## Trafic spontané (capture de 120 s, 7288 trames, 69 ID)

- Maître → onduleur (Pylontech CAN, protocole ID0), toutes les 0,3 s : 0x351 (CVL 54,6 V, CCL 350 A, DCL 500 A, 48,0 V), 0x355 (SOC, SOH),
  0x356 (tension, courant, température), 0x35A (alarmes, toutes OK), 0x35E (« Lithium »), 0x35F. Plus 0x1580FF00 = `BB 00…` (synchro du maître?).
- **Esclaves → maître**, ID `0x16XX000N` (N = adresse 1 à 4), toutes les 1,5 s (2,1 s pour le RUiXU). Le maître n'émet pas cette série.
  Aucun numéro de série diffusé.

| ID | Contenu (big-endian) | Confiance |
|---|---|---|
| 0x1690000N | tension ×0,01 V, courant signé ×0,01 A, cycles, SOH % | sûr |
| 0x1691000N | cellule max mV, cellule min mV, temp. max, temp. min (déci-kelvins : (v-2731)/10) | sûr |
| 0x1692000N | `00 06 40 00…` constant : bits d'état | à décoder |
| 0x1693000N | bits d'alarme? (`…08` Maple Leaf, `01 02` aux octets 4-5 pour le RUiXU) | à décoder |
| 0x1694000N | capacité restante ×0,01 Ah, pleine ×0,01 Ah, nominale ×0,01 Ah, octet 6 = SOC % (RUiXU seulement, 0 sur Maple Leaf) | sûr |
| 0x1695000N | limite de courant de charge ×0,1 A (70,0 A), limite de décharge ×0,1 A (100,0 A) ; le 0x351 du maître en fait la somme (350 A, 500 A) | sûr |
| 0x1696000N | deux compteurs cumulés 32 bits (charge, décharge); rapport décharge/cycles ≈ 43 sur les 4 packs, unité probable 0,1 kWh | probable |
| 0x1697000N | nb cellules (16), nb sondes (8), index cellule max, index cellule min (base 0), index temp. max, index temp. min, temp. moyenne des cellules | sûr |
| 0x1698000N / 0x1699000N | 8 températures : T1-T4 cellules, T5 équilibrage, T6 ambiante, T7 MOSFET, T8 = copie de T5 | sûr |
| 0x169A000N à 0x169D000N | 16 tensions de cellule, mV | sûr |
| 0x169E–0x16A0, 0x16AB–0x16AD | RUiXU seulement : texte ASCII inversé « BMS4503004640000SZTB » et « RX48100HSEBMS 000 » | sûr |

Correspondance adresses ↔ packs (par les cycles) : 0 = …0172 (maître), 1 = …0175, 2 = …0176, 3 = …0171, 4 = RUiXU RXF6C01328.

## RUiXU seul (2026-12-07, capture de 120 s, pack isolé = son propre maître)

- Il diffuse sa propre série 0x169X avec l'adresse **0xAA** (0x169000AA…) et une synchro 0x16AE00AA = `BB 00…`.
- 0x351 : CVL 55,6 V, CCL 70,0 A, DCL 100,0 A, 48,0 V (= ses limites seules). 0x35E = « RX48100H », 0x35F octet 4 = 100 (Ah).
- Série de banque `0x16A2000B` à `0x16AA000B`, absente quand le maître est un Maple Leaf :
  - 0x16A2 : tension ×0,01 V, courant ×0,01 A, température 0,1 K? (0xB5), SOC %, SOH % (comme 0x355/0x356);
  - 0x16A3 : CVL ×0,1 V (55,6), tension de fin de décharge ×0,1 V (48,0), CCL ×0,1 A (70,0), DCL ×0,1 A (100,0);
  - 0x16A7 : cellule max / min de la banque (mV) et leur position (pack, cellule : 0x0110 = pack 1 cellule 16);
  - 0x16A9 : horloge du BMS, AA MM JJ HH MM SS (26-12-07 10:10:58, une heure d'avance sur l'heure normale de l'Est);
  - 0x16A4, 0x16A5, 0x16A8, 0x16AA : à décoder.

## Micro-interrupteurs 2-5 (2026-12-07, essai sur le RUiXU isolé)

- DIP 2 ON : le pack ne répond plus à aucune adresse (0x00-0xFF), même après redémarrage.
- DIP 5 ON : les 4 voyants de charge s'allument et des relais claquent (mode usine ou test?). Remis à OFF aussitôt.
- Conclusion : les DIP 2-5 ne donnent pas d'adresse de pack. **Ne pas y toucher.**
