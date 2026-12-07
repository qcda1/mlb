# mlb bureau

Un seul programme pour surveiller la banque de batteries depuis un ordinateur Windows ou Linux,
sans Raspberry Pi : on branche l'adaptateur USB-RS485, on lance **MapleLeaf BMS**, on voit l'état des batteries.
Mêmes pages que mlb serveur (vue d'ensemble, détail d'un pack, paramètres, historique), plus une page **Réglages**.

## Ce que fait le programme

- **Collecteur** (`mlb.collector`, le même que mlb serveur) dans un fil d'exécution : mesures 42H et alarmes 44H de
  chaque pack toutes les 30 s, paramètres et identification du maître toutes les 6 h, historique du pack 0 toutes les heures.
- **Pages web** (`mlb.web`) servies seulement sur `127.0.0.1` (invisibles des autres ordinateurs), port 8581 s'il est
  libre, sinon un port libre quelconque.
- **Fenêtre** native sous Windows (pywebview, moteur Edge WebView2). Sous Linux, et sous Windows si la fenêtre ne peut pas
  s'ouvrir, le navigateur par défaut affiche les pages. Le bouton **Quitter**, en haut de chaque page, arrête mlb; sinon
  mlb s'arrête de lui-même 3 minutes après la fermeture de la dernière page (comme la fermeture de la fenêtre sous
  Windows). Tant qu'une page est ouverte, même dans un onglet en arrière-plan, la lecture continue. Relancer
  MapleLeaf BMS rouvre la page.
- **Port série trouvé automatiquement** : chaque port (adaptateurs FTDI d'abord, puis CH340, puis les autres; les ports
  Bluetooth sont ignorés) reçoit une lecture 42H à l'adresse 0. Si rien ne répond, nouvel essai toutes les 30 s. Si la
  banque ne répond plus pendant 5 min (adaptateur changé de prise USB), nouvelle recherche. On peut aussi choisir le port
  dans **Réglages**.
- **Lecture seule** : aucune écriture dans les BMS.
- **Un seul exemplaire à la fois** (fichier verrou) : un bus RS485 n'admet qu'un maître. Relancer le programme ramène la
  fenêtre déjà ouverte au premier plan.

## Données

Tout est dans le dossier de l'utilisateur, gardé à la désinstallation :

| Système | Dossier |
|---|---|
| Windows | `%LOCALAPPDATA%\mlb` (par exemple `C:\Users\<nom>\AppData\Local\mlb`) |
| Linux | `~/.local/share/mlb` |

| Fichier | Contenu |
|---|---|
| `mlb.db` | base SQLite, même format que mlb serveur |
| `settings.json` | réglages : port (`auto` ou `COM3`...), rétention, période de lecture |
| `packs.json` | facultatif : étiquettes et numéros de série des packs esclaves, comme sur rasp02 |
| `mlb.log` | journal (1 Mo, 3 copies) : chemin et dernières lignes dans Réglages > À propos > **Voir le journal** |

Rétention des lectures : **90 jours** par défaut, modifiable dans Réglages (environ 9 Mo par pack et par mois à une
lecture toutes les 30 s). Les événements, paramètres et l'historique du BMS sont gardés sans limite (ils sont petits).

## Installation (Windows 10 ou 11)

1. **Adaptateur USB-RS485** : un adaptateur à puce **FTDI** (FT232R) est recommandé, son pilote vient avec Windows.
   Un adaptateur à puce **CH340** fonctionne aussi, mais demande parfois d'installer le pilote du fabricant (WCH).
   Branchement : RJ45 sur le **Link IN du pack maître** (adresse 0) : RS485-B sur la broche 1, RS485-A sur la broche 2.
2. Télécharger `mlb-setup.exe` (page *Releases* du dépôt, ou artefact de l'Action *mlb bureau Windows*) et l'ouvrir.
   Aucun droit d'administrateur n'est demandé : le programme s'installe dans `%LOCALAPPDATA%\Programs\mlb`.
3. **Avertissement SmartScreen** : l'exécutable n'est pas signé (un certificat de signature est payant), Windows affiche
   donc « Windows a protégé votre ordinateur ». Cliquer **Informations complémentaires**, puis **Exécuter quand même**.
   Cet avertissement ne revient pas pour la même version.
4. Lancer **MapleLeaf BMS** depuis le menu Démarrer. La page Réglages indique le port trouvé et les packs qui répondent.

Désinstallation : Paramètres Windows > Applications > MapleLeaf BMS (mlb). Effacer ensuite `%LOCALAPPDATA%\mlb` pour
retirer aussi les données.

## Installation (Linux x86_64)

Ubuntu 22.04, Debian 12, Mint 21 ou plus récent.

1. **Adaptateur USB-RS485** : FTDI recommandé (pilote dans Linux). Avec un CH340 sous Ubuntu, le service `brltty`
   (afficheurs braille) s'empare parfois du port, qui disparaît aussitôt branché : `sudo apt remove brltty` si vous
   n'avez pas d'afficheur braille.
2. Télécharger `mlb-x86_64.AppImage` (page *Releases* du dépôt, ou artefact de l'Action *mlb bureau Linux*).
3. **Avant le premier lancement**, placer le fichier à son endroit définitif, par exemple `~/Applications/`
   (`mkdir -p ~/Applications && mv ~/Téléchargements/mlb-x86_64.AppImage ~/Applications/`), puis le rendre exécutable
   (clic droit > Propriétés > Autoriser l'exécution, ou `chmod +x ~/Applications/mlb-x86_64.AppImage`).
4. L'ouvrir d'un double-clic. Au premier lancement, **MapleLeaf BMS** s'ajoute au menu des applications
   (`~/.local/share/applications/mlb.desktop`) avec le chemin du fichier. Si le fichier est déplacé plus tard, l'icône du
   menu ne le trouve plus : l'ouvrir une fois d'un double-clic à son nouvel endroit met le menu à jour.
5. **Accès au port série** : sous Linux, le compte doit faire partie du groupe `dialout` (`uucp` sous Arch). Si ce
   n'est pas le cas, la page Réglages le dit et offre le bouton **Donner l'accès au port série** : le système demande
   le mot de passe (pkexec), puis il faut fermer la session et la rouvrir. À la main :
   `sudo usermod -aG dialout $USER`, puis fermer et rouvrir la session.

Lancé depuis un terminal (`./mlb-x86_64.AppImage`), mlb occupe ce terminal et y écrit son journal jusqu'à ce qu'il
s'arrête; lancé depuis le menu ou d'un double-clic, il n'a pas de terminal. Le journal est toujours dans
`~/.local/share/mlb/mlb.log`.

Sans adaptateur, mlb cherche la banque toutes les 30 s sur tous les ports série (`ttyUSB0`, `ttyUSB2`, `ttyACM0`,
`ttyS0`... : le nom n'a pas d'importance) et la trouve dès qu'elle est branchée. Si l'adaptateur est débranché, mlb reprend
la recherche au cycle suivant; si seul le câble de la batterie est débranché (le port reste là), après 5 min sans
réponse. Pendant la recherche, le journal n'écrit une ligne que lorsque la liste des ports change; il ne dépasse jamais
4 Mo (`mlb.log` de 1 Mo et 3 copies `mlb.log.1` à `.3`).

Désinstallation : effacer le fichier AppImage, `~/.local/share/applications/mlb.desktop`,
`~/.local/share/icons/hicolor/256x256/apps/mlb.png` et, pour les données, `~/.local/share/mlb`.

## Lancer depuis les sources (Windows ou Linux)

```
pip install ".[desktop]"          # mlb, MapleLeafBeaver, pywebview
python desktop/mlb_desktop.py     # --browser : navigateur au lieu de la fenêtre; --data-dir DOSSIER; --log-level DEBUG
python desktop/mlb_desktop.py --self-test   # vérifie les pages sans fenêtre ni batteries, code de sortie 0 si tout va bien
```

Depuis les sources sous Linux, pywebview ouvre une fenêtre si GTK (WebKit2) ou Qt est installé; sinon le navigateur
prend le relais. L'AppImage utilise toujours le navigateur (GTK et Qt ne voyagent pas bien dans un paquet unique).

## Fabrication de mlb-setup.exe (Windows)

L'Action GitHub [`.github/workflows/desktop-windows.yml`](../.github/workflows/desktop-windows.yml) le fait sur Windows :

1. `pip install ".[desktop]" pyinstaller`, puis `--self-test` depuis les sources;
2. `pyinstaller desktop/pyinstaller.spec` : dossier `dist/mlb/` avec `mlb.exe` (sans console), puis `--self-test` de l'exécutable;
3. Inno Setup (`desktop/windows/installer.iss`) : `dist/mlb-setup.exe`, en français ou en anglais selon Windows.

Elle tourne à chaque demande de fusion qui touche le programme (l'installateur est gardé 14 jours comme artefact),
à la main (*Actions > mlb bureau Windows > Run workflow*) et à chaque étiquette `v*`, où `mlb-setup.exe` est joint à la
version GitHub. La version affichée vient de `mlb/__init__.py`.

## Fabrication de l'AppImage (Linux)

L'Action [`.github/workflows/desktop-linux.yml`](../.github/workflows/desktop-linux.yml), sur Ubuntu 22.04, mêmes
déclencheurs que pour Windows :

1. `pip install . pyinstaller`, puis `--self-test` depuis les sources;
2. `pyinstaller desktop/pyinstaller.spec` : dossier `dist/mlb/` (sans pywebview sous Linux);
3. `desktop/linux/build-appimage.sh` avec [appimagetool](https://github.com/AppImage/appimagetool) :
   `dist/mlb-x86_64.AppImage`, puis `--self-test` de l'AppImage.

Une étiquette `v*` joint donc à la même version GitHub `mlb-setup.exe` et `mlb-x86_64.AppImage`.
