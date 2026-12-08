# Outils de diagnostic

Petits programmes autonomes pour examiner le bus, hors des services de mlb serveur.
**Arrêter le collecteur avant** (`sudo systemctl stop mlb-collector`) : un bus RS485 n'accepte qu'un maître.

| Outil | Rôle |
|---|---|
| `addr_scan.py` | Balayage des adresses des packs (à ajouter : il existe seulement sur rasp02) |
| `tb337_probe.py` | Essai en lecture seule des commandes trouvées dans BMS_TOOL 3.37 : type de BMS (0xFB), données du parallèle (0x73), protocole onduleur (0x74), nouveaux registres (voir [../docs/bms-tool-337.md](../docs/bms-tool-337.md)) |
| `tb_can_test.py` | Commandes Topband sur le bus CAN (voir [../docs/bus-can.md](../docs/bus-can.md)) (à ajouter) |

Le module de protocole s'utilise aussi en ligne de commande : `.venv/bin/mapleleafbeaver --help`.
