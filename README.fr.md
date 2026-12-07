# MapleLeaf BMS : collecteur et serveur web (étape 7)

Le collecteur est le **seul** programme qui interroge la banque de batteries. Il remplace `bdata.py`
sur rasp02 : un bus RS485 n'accepte qu'un maître à la fois.

```
batteries ──RS485── mlb_collector.py ──┬── mlb.db ──► mlb_web.py ──► http://rasp02:8080
                                       └── BD.db  ──► Grafana (mêmes lignes que bdata.py)
```

## Fichiers

| Fichier | Rôle |
|---|---|
| `mlb_collector.py` | Service : lit le bus et écrit dans les deux bases |
| `mlb_db.py` | Schéma et accès à `mlb.db` (le serveur web l'utilisera aussi) |
| `MapleLeafBeaver.py` | Copie du module (branche `develop`, avec `get_alarms()` et `get_history()`) |
| `mlb-collector.service` | Unité systemd du collecteur |
| `mlb_web.py` | Serveur web (Bottle) : lit `mlb.db`, ne parle jamais aux batteries |
| `mlb_i18n.py` | Textes français des pages (et des alarmes et événements du BMS) |
| `views/*.tpl`, `static/style.css` | Pages et style (même apparence que les maquettes) |
| `mlb-web.service` | Unité systemd du serveur web |

## Ce que fait le collecteur

| Quand | Quoi | Où |
|---|---|---|
| Toutes les 30 s | Mesures (42H) et alarmes (44H) de chaque pack | `mlb.db` : `latest`, `readings`, `events` |
| Toutes les 5 min, calées sur l'horloge (:00, :05…) | **Les mêmes lignes que bdata.py** : une ligne `BData` par pack, mise à jour de `NbCycles`, heure UTC | `BD.db` |
| Au démarrage, puis toutes les 6 h | Paramètres (83H) et identification (BDH) du pack 0 (maître) | `mlb.db` : `parameters`, `device_info` |
| Au démarrage, puis toutes les heures | Historique du pack 0 (complet la 1re fois, ensuite les 10 plus récents) | `mlb.db` : `history` |
| Toutes les heures | Nouveau balayage du bus (pack ajouté ou retiré) | `mlb.db` : `packs` |

**Compatibilité Grafana :** l'insertion dans `BData` est positionnelle, avec les mêmes colonnes dans le même
ordre que `bdata.py` (même fonction de décodage 42H, même heure UTC pour toutes les lignes d'un cycle),
et `NbCycles` est mis à jour avec les mêmes requêtes. Le seul changement : les lignes tombent à heure fixe
(:00, :05, :10…) au lieu de 5 min après le démarrage du programme.

**Nouveau :** la table `events` note chaque début et fin d'alarme, de protection, de défaut,
de changement d'état (charge, décharge, chauffage…) et de perte de communication, **pour tous les packs**.
C'est l'historique de banque que le BMS ne fournit pas (seul le pack 0 a le sien).

Le cycle de 30 s occupe le bus environ 3 s pour 5 packs. Les paramètres et l'identification prennent environ 10 s
toutes les 6 h, et l'historique complet environ 45 s au démarrage.

## Installation sur rasp02

1. **Vérifier le schéma de BData** (il doit avoir 36 colonnes, comme les lignes de bdata.py) :
   ```
   sqlite3 BD.db ".schema BData" ".schema NbCycles"
   ```
2. Copier le dossier, par exemple dans `/home/pi/mlb/`, puis faire un essai d'un seul cycle
   **avec bdata.py arrêté**, sur une copie de BD.db :
   ```
   cp /home/pi/bdata/BD.db /tmp/BD-test.db
   python3 mlb_collector.py --once --db /tmp/mlb-test.db --bdata-db /tmp/BD-test.db --log-level DEBUG
   sqlite3 /tmp/BD-test.db "SELECT * FROM BData ORDER BY rowid DESC LIMIT 5"
   ```
3. Arrêter et désactiver bdata.py (cron, systemd ou autre).
4. Ajuster `User`, `WorkingDirectory` et les chemins dans `mlb-collector.service`, puis :
   ```
   sudo cp mlb-collector.service /etc/systemd/system/
   sudo systemctl daemon-reload
   sudo systemctl enable --now mlb-collector
   journalctl -u mlb-collector -f
   ```

Python : `pyserial` seulement (déjà installé). Le port est trouvé par sa description « USB2.0-Serial »,
comme dans bdata.py, ou imposé avec `--device`.

## Vérifier que tout tourne

```
sqlite3 /home/pi/mlb/mlb.db "SELECT key, value FROM collector"
sqlite3 /home/pi/mlb/mlb.db "SELECT * FROM events ORDER BY id DESC LIMIT 20"
sqlite3 /home/pi/bdata/BD.db "SELECT dtm, NPack, BatVolt, Current FROM BData ORDER BY rowid DESC LIMIT 5"
```

`heartbeat` dans la table `collector` est mis à jour à chaque cycle : le serveur web s'en servira pour
afficher « données périmées » si le collecteur s'arrête.

## Options

```
--device /dev/ttyUSB0   port série (défaut : adaptateur « USB2.0-Serial »)
--db mlb.db             base de l'application
--bdata-db BD.db        base de bdata.py pour Grafana ('' pour désactiver)
--interval 30           période des mesures, s
--bdata-interval 300    période de BD.db, s
--param-interval 21600  période des paramètres, s
--history-interval 3600 période de l'historique, s
--once                  un seul cycle (BD.db écrit tout de suite), pour les essais
```

## Serveur web

`mlb_web.py` sert les quatre écrans des maquettes à partir de `mlb.db`, en lecture seule :

| Adresse | Contenu |
|---|---|
| `/` | Vue de la banque : SOC, Ah, kWh, tension, courant, puissance, alarmes, une carte par pack (rafraîchie toutes les 30 s) |
| `/pack/<n>` | Détail d'un pack : 16 cellules, 7 températures (cellules 1-4, équilibrage, ambiante, MOSFET), états, alarmes, événements récents, identification |
| `/parameters` | Paramètres en tableaux; les réglages qui diffèrent d'un pack à l'autre sont surlignés |
| `/history` | Historique du BMS (pack 0) avec filtres, et événements de la banque (tous les packs) notés par le collecteur |
| `/api/bank`, `/api/pack/<n>`, `/api/events` | Les mêmes données en JSON (pour Home Assistant ou autre) |
| `/export/parameters.csv`, `/export/history.csv`, `/export/events.csv` | Exports CSV |

Si le collecteur ne met plus `mlb.db` à jour (plus de 90 s sans cycle), chaque page affiche un bandeau rouge
« Data is not up to date ».

Installation (Bottle est déjà sur rasp02 pour conda; pour le Python système : `sudo apt install python3-bottle`) :
```
/usr/bin/python3 -c "import bottle; print(bottle.__version__)"
sudo cp mlb-web.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now mlb-web
```
Puis ouvrir `http://rasp02:8080` (ou l'adresse IP de rasp02). Pour changer de port : `--port` dans `mlb-web.service`.

## Mise à jour du 2026-12-05

- `MapleLeafBeaver.py` : une commande restée sans réponse est renvoyée une fois avant d'abandonner.
- `mlb_collector.py` : l'événement « Pack not answering » est noté « started » à la perte et « ended » au retour.

Après avoir copié les fichiers : `sudo systemctl restart mlb-collector`.

## Mise à jour du 2026-12-05 (midi)

- `mlb_db.py` : les enregistrements d'historique sans date valide étaient ajoutés de nouveau à chaque lecture
  (« 10 new record(s) » à chaque démarrage). Corrigé, et les doublons déjà enregistrés sont supprimés
  automatiquement au prochain démarrage du collecteur.
- `MapleLeafBeaver.py` : un refus du BMS indique maintenant le pack et la trame.

Copier `mlb_db.py` et `MapleLeafBeaver.py`, puis `sudo systemctl restart mlb-collector mlb-web`.

## Mise à jour du 2026-12-05 (après-midi) : pages web

- **Alarmes visibles partout** : un bandeau rouge en haut de chaque page liste les alarmes, protections,
  défauts, cellules ou sondes anormales et packs muets, avec un lien vers le pack. La carte du pack est encadrée en rouge.
- **Mode clair ou sombre** selon le réglage du navigateur ou du système.
- **Impression / PDF 8,5 × 11** : bouton « Print / PDF » sur chaque page (le navigateur propose « Enregistrer en PDF »).
  À l'impression : couleurs claires, sans menu ni boutons, avec le titre et la date en tête.
- **Français et anglais** : bouton FR / EN dans l'en-tête (mémorisé dans le navigateur). Par défaut, la langue du navigateur.
  Les alarmes et les événements de l'historique sont traduits aussi.

Fichiers à copier : `mlb_web.py`, `mlb_i18n.py` (nouveau), `views/*.tpl`, `static/style.css`, `MapleLeafBeaver.py`.
Puis `sudo systemctl restart mlb-web` (et `mlb-collector` pour le nouveau `MapleLeafBeaver.py`).

## Test : l'historique des autres packs

Sur le bus, seul le pack 0 répond aux commandes d'historique. Pour vérifier si les autres packs gardent
leur propre historique, brancher le câble RS485 sur un seul pack à la fois (voir la section suivante) :

```
sudo systemctl stop mlb-collector
# brancher le câble sur le pack P seul (P = 1, 2, 3 ou 4)
# seul sur le câble, le pack est à l'adresse 0
/usr/bin/python3 MapleLeafBeaver.py --last 0 --history 200 --history-pack 0 > history-packP.txt
# remettre le câble comme avant
sudo systemctl start mlb-collector
```

« Pack P does not answer history requests » : ce pack ne garde pas d'historique accessible.
Sinon le fichier contient ses événements. Envoyer les fichiers obtenus.

## Mise à jour du 2026-12-05 (soir) : seul le maître répond aux commandes Topband

Le journal de BMS_TOOL l'a montré : dans la chaîne Link IN/OUT, seul le pack maître (adresse 0) répond
vraiment aux commandes Topband (identification, paramètres, historique, écritures). Aux lectures envoyées
aux adresses 1 à 4, il répond avec **ses propres données**; les écritures vers ces adresses restent sans
réponse. Les mesures et alarmes Pylontech (42H/44H) sont, elles, vraiment propres à chaque pack.

Un pack branché seul est à l'adresse 0 et accepte les lectures et les écritures.

- `mlb_collector.py` : identification et paramètres lus sur le pack 0 seulement.
- `mlb_db.py` : au démarrage, retire les identifications et paramètres enregistrés pour les packs 1 à 4
  (c'étaient ceux du maître).
- Page d'un pack : l'identification n'est lue que pour le pack 0. Pour les autres, un fichier facultatif
  `packs.json`, à côté de `mlb.db`, donne le numéro de série et une étiquette :

```json
{
  "1": {"serial": "CCW20240605010175", "label": "Maple Leaf, 2e à partir de la gauche"},
  "2": {"serial": "CCW20240605010176", "label": "Maple Leaf, 3e"}
}
```

- Page Paramètres : « Réglages du BMS maître (pack 0) ».

### Écrire le numéro de série d'un pack esclave

```
sudo systemctl stop mlb-collector
# câble RS485 de rasp02 sur le Link IN du pack, seul (les autres câbles Link débranchés)
/usr/bin/python3 MapleLeafBeaver.py --last 0                      # vérifier qu'il répond à l'adresse 0
/usr/bin/python3 MapleLeafBeaver.py --debug --set-info 0 PackSerialNumber CCW20240605010171
# remettre la chaîne comme avant
sudo systemctl start mlb-collector
```

## Entretien périodique (2 ou 3 fois par année)

Dans la chaîne Link, seul le maître répond aux commandes Topband. Pour lire les réglages, l'identification et
l'historique des packs esclaves, on les branche un à un, seuls. Les mesures et alarmes de chaque pack, elles, restent
lues en continu par le collecteur.

1. Arrêter le collecteur : `sudo systemctl stop mlb-collector`.
2. Pour chaque pack, câble RS485 de rasp02 sur son Link IN, les autres câbles Link débranchés (le pack seul est à l'adresse 0) :
   ```
   /usr/bin/python3 MapleLeafBeaver.py --last 0 > pack-<numéro>-AAAA-MM-JJ.txt 2>&1
   /usr/bin/python3 MapleLeafBeaver.py --last 0 --history 200 --history-pack 0 > historique-<numéro>-AAAA-MM-JJ.txt 2>&1
   ```
   Vérifier dans le fichier que `PackSerialNumber` est bien celui du pack visé.
3. Comparer les réglages d'une fois à l'autre (ils ne devraient pas changer) et noter les alarmes ou protections de l'historique.
4. Horloge : l'historique est horodaté par l'horloge du BMS. Si elle dérive (le RUiXU avait une heure d'avance le
   2026-12-07), la remettre à l'heure avec BMS_TOOL, bouton « RTC = system time », sur le pack isolé.
5. Remettre la chaîne comme avant, puis `sudo systemctl start mlb-collector`.

À ne pas toucher : les micro-interrupteurs 2 à 5 (ce ne sont pas des adresses; le 5 déclenche un mode usine ou de test).
