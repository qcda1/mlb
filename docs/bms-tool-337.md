# BMS_TOOL V3.37 comparé à V3.36

Date : 2026-12-08. Source : `~/Downloads/SOP_for_Beaver48V100A_FirmwareUpdate/.../BMS V3.37 monitor software/BMS_TOOL.exe`
(daté du 2023-01-06), décompilé avec ILSpy (analyse statique seulement, rien n'a été exécuté). Comparé à la source 3.36 téléversée.

## En bref

- **Pour Daniel, l'application 3.37 en offre moins, pas plus.** Elle est compilée en « mode client final »
  (`IsEndCustomerMode = true`, projet « stockage d'énergie ») : les onglets Paramètres, Autres (infos batterie),
  Données tabulées, Étalonnage, Petits outils et Aide sont **cachés**. Il reste Surveillance, Parallèle, Historique,
  Réglages système et Mise à jour du firmware. Pour lire ou régler les paramètres, la 3.36 reste plus utile.
- **Le code, lui, contient trois nouveautés de protocole intéressantes pour mlb** (ci-dessous). Le format des trames
  Topband (`TopbandCmd.cs`) n'a pas changé.

## 1. Nouvelles commandes Topband

Toutes au format habituel `EF ADR CMD LEN DATA CHK_H CHK_L 16`. Trames calculées pour le pack 0 (maître).

| CMD | Fonction | Requête (pack 0) | Intérêt pour mlb |
|---|---|---|---|
| **0x73** | **Données agrégées du parallèle** (toute la banque, vue par le maître) | `EF 00 73 00 FF 8D 16` | **Élevé** : contourne la limite « seul le maître répond » |
| **0x74** | Lire / régler le **protocole onduleur** du BMS | lire : `EF 00 74 01 55 FF 36 16` ; régler : DATA = `AA` + index | Moyen : afficher le protocole actif |
| 0xBE | Lire / écrire des chaînes ASCII (projet Shuangdeng seulement) | — | Aucun |

### 0x73 : réponse décodée par la 3.37 (big-endian, après l'octet de statut)

| Champ | Taille | Échelle |
|---|---|---|
| Version, nombre de packs en parallèle | 1 + 1 | brut |
| Tension | 2 | ÷100 V |
| Courant (signé) | 2 | ÷10 A |
| Capacité de conception, pleine, restante | 2 × 3 | ÷10 Ah |
| SOC, SOH | 2 × 2 | ÷100 % |
| Limite courant charge, tension charge, courant décharge, tension décharge | 2 × 4 | ÷10 A, ÷100 V |
| Cellule max, cellule min | 2 × 2 | mV |
| Index cellule max, index cellule min | (1 + 1) × 2 | « pack--cellule » |
| Temp. cellules max, min | 2 × 2 | (brut − 2731) ÷ 10 °C |
| Index temp. cellules max, min | (1 + 1) × 2 | « pack--sonde » |
| Temp. ambiante max, min + index | 2 × 2 + 4 | idem |
| Temp. MOSFET max, min + index | 2 × 2 + 4 | idem |
| Cycles max, cycles moyens | 2 × 2 | brut |

Si le maître répond à 0x73, mlb obtient d'un seul coup les totaux de la banque et **l'emplacement (pack et cellule)
de la cellule la plus haute et la plus basse**, sans interroger les esclaves.

### 0x74 : liste des protocoles onduleur (index 0 à 15)

Défaut, Deye, PYLONTECH, Growatt, Pengcheng (鹏程), GOODWE, Victron, Sofarsolar, SMA, Riyueyuan (日月元), SOL-ARK, SRNE,
Must (美世乐), SOROTEC, BLUESUM, LUXPOWERTEK.
Sur un BMS « CN20.01 », c'est le registre 68 (lecture 0x83, écriture 0x90) qui sert à la place.

## 2. Nouveau type de BMS « CN20.01 » et détection par 0xFB

La 3.37 envoie 0xFB (`EF 00 FB 00 FF 05 16`) et lit une chaîne de version : `HD20.01`, `HD35.01` ou **`CN20.01`** (nouveau).
En mode CN20, elle lit les mesures en binaire avec 0xDB / 0xDC (déjà utilisées en 3.36 pour les BMS HD) et décode
**12 octets d'état** (environ 90 indicateurs), par exemple : MOSFET charge/décharge/précharge, chauffage, pleine charge,
antivol gyroscope, défaut capteur de courant, défaut AFE, cellule endommagée, SOH anormal, écart de cellules,
écart de température, relais, demande de charge forcée.
En mode CN20, la table de paramètres change aux registres 64 à 70 : seuils de **charge forcée** (tension et SOC)
et **courants de charge et de décharge demandés** remplacent les seuils de température ambiante.

À vérifier : ce que notre maître répond à 0xFB. S'il répond `CN20.01`, mlb peut utiliser 0xDB / 0xDC et le décodage
d'état complet ; sinon, on reste sur YD/T 1363 (0x42 / 0x44) comme aujourd'hui.

## 3. Dix nouveaux registres de paramètres (table par défaut)

Ajoutés à la fin de `parametres-bms.csv`, marqués « (3.37) », non validés sur la batterie :

| Registre | Paramètre | Requête de lecture (pack 0) |
|---|---|---|
| 124 | Courant « effectif » (seuil de détection charge/décharge), ÷100 A | `EF 00 83 04 00 7C 00 01 FE FC 16` |
| 157, 158 | Tension et courant de pleine charge | `EF 00 83 04 00 9D 00 02 FE DA 16` |
| 170 à 172 | Protection écart de température ; tension et délai de mise en veille à faible capacité | `EF 00 83 04 00 AA 00 03 FE CC 16` |
| 272 à 275 | Protection pleine charge cellule et pack (+ retour) | `EF 00 83 04 01 10 00 04 FF 64 16` |

Les 128 autres registres sont identiques à la 3.36.

## 4. Autres changements, peu utiles pour mlb

- Historique : nouveau format d'enregistrement « 05 » (180 octets).
- Vue Parallèle : colonnes SOE et limite de décharge (BMS HD35 seulement), 8 sondes au lieu de 7.
- Décodage d'état DTU (module de télécommunication) : 4 nouvelles protections.
- Nouveaux types de batterie dans les listes (stockage A/B, échange A à D, station de base).
- Le module de mise à jour contacte toujours `http://8.129.118.25/远程更新总目录/BMS上位机/`.

## 5. Essais proposés (lecture seule, sur rasp02 en RS485)

Le script `tools/tb337_probe.py` envoie toutes ces trames et décode les réponses.

1. `EF 00 FB 00 FF 05 16` : quel type de BMS ?
2. `EF 00 73 00 FF 8D 16` : données du parallèle. Si ça répond, c'est la piste la plus utile pour mlb.
3. `EF 00 74 01 55 FF 36 16` : protocole onduleur actif (devrait être PYLONTECH, index 2).
4. Les quatre lectures de registres du tableau 3.

## 6. Résultat de l'essai sur la banque (2026-12-08, rasp02, pack 0 = maître)

| Essai | Réponse | Lecture |
|---|---|---|
| 0xFB type de BMS | statut 0x81 | commande inconnue du firmware |
| 0x73 données du parallèle | statut 0x81 | commande inconnue |
| 0x74 protocole onduleur | statut 0x81 | commande inconnue |
| registres 124, 157, 158 | 0xFFFF | registres non implantés |
| registres 170, 171, 172 | 2431, 2481, 8 | valeurs plausibles (voir ci-dessous) |
| registres 272 à 275 | statut 0x82 | adresse de registre hors plage |
| registre 68 | 8 | sens de la table par défaut (délai ×2, donc 4 s), pas celui de CN20 |

Les statuts ressemblent aux codes d'exception Modbus : 0x81 = fonction non prise en charge, 0x82 = adresse invalide.

**Conclusion** : notre BMS (`RS_GA02V01_51100`) a l'ancien firmware. Il ne répond pas à 0xFB, donc BMS_TOOL 3.37
le traiterait exactement comme la 3.36 (détection par 0xC2 puis 0x04). Les nouveautés de la 3.37 visent des BMS plus
récents (HD35.01, CN20.01) et ne s'appliquent pas à nos packs. La limite « seul le maître répond » reste entière.

Seule trouvaille possible : les registres 170 à 172 existent. 171 = 2481 mV et 172 = 8 min collent avec « tension et
délai de veille à faible capacité ». Pour 170, l'échelle ×10 de la 3.37 donne 243,1 °C, ce qui est absurde ; en
déci-kelvins, 2431 donne −30,0 °C, donc ce registre a probablement un autre sens sur ce firmware. À ne pas utiliser
sans confirmation.
