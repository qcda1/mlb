# Migration de rasp02 vers la nouvelle structure (2026-12)

Avant : fichiers à plat dans `/usr/local/bin/mlb` (`mlb_collector.py`, `mlb_web.py`...), lancés par `/usr/bin/python3`,
avec une copie de `MapleLeafBeaver.py`.
Après : paquet `mlb/`, services dans `server/`, environnement Python dans `/usr/local/bin/mlb/.venv`,
MapleLeafBeaver installé à une version fixe.

**Ne change pas :** l'emplacement du clone, `mlb.db` (même schéma, rien à convertir), `packs.json`, `BD.db`,
le port 8080, les noms des services. Les fichiers de données sont ignorés par git : `git pull` n'y touche pas.

Durée : environ 5 minutes sans collecte (une ou deux lignes de moins dans BD.db).

## 1. Préparer (services en marche)

```
cd /usr/local/bin/mlb
git status                                  # seuls des fichiers non suivis (addr_scan.py, *.log) : OK
systemctl cat mlb-collector | grep ExecStart   # noter le chemin de --bdata-db (/usr/local/bin/monbat/BD.db)
sudo apt install python3-venv python3-serial python3-bottle   # déjà là pour la plupart
mkdir -p ~/mlb-avant && sudo cp /etc/systemd/system/mlb-*.service ~/mlb-avant/
```

## 2. Arrêter et sauvegarder

```
sudo systemctl stop mlb-collector mlb-web
cp mlb.db mlb.db-wal mlb.db-shm packs.json ~/mlb-avant/ 2>/dev/null; ls -l ~/mlb-avant
```

## 3. Mettre à jour et installer

```
git pull
sh server/install.sh --bdata-db /usr/local/bin/monbat/BD.db
systemctl cat mlb-collector | grep ExecStart   # .venv/bin/python .../server/mlb-collector.py --db ... --bdata-db ...
```

`install.sh` crée `.venv/` (avec les paquets apt), y installe `mlb` et MapleLeafBeaver (depuis GitHub),
puis remplace les deux unités dans `/etc/systemd/system` avec les nouveaux chemins. Il ne démarre rien.

## 4. Redémarrer et vérifier

```
sudo systemctl start mlb-collector mlb-web
journalctl -u mlb-collector -n 30 --no-pager     # « Collector started ... sinks=BD.db (...) », puis les packs
sqlite3 mlb.db "SELECT key, value FROM collector WHERE key IN ('heartbeat', 'last_bdata')"
```

Ouvrir `http://rasp02:8080` : mêmes pages, mêmes données, étiquettes de `packs.json` sur les pages des packs.
Après 5 minutes, Grafana reçoit de nouveau ses lignes.

## 5. Ranger

```
rm -rf __pycache__                 # cache de l'ancienne structure
mv addr_scan.py tools/ && git add tools/addr_scan.py && git commit -m "Add addr_scan.py" && git push
```

Les journaux `can-*.log` peuvent rester (ignorés par git) ou aller dans `~/`.
La commande de protocole devient `/usr/local/bin/mlb/.venv/bin/mapleleafbeaver` (au lieu de `python3 MapleLeafBeaver.py`).

## Retour en arrière

```
sudo systemctl stop mlb-collector mlb-web
git checkout 074faf6                # dernière version à plat
sudo cp ~/mlb-avant/mlb-*.service /etc/systemd/system/ && sudo systemctl daemon-reload
sudo systemctl start mlb-collector mlb-web
```

`mlb.db` n'a pas changé de format : il sert tel quel dans les deux sens.
