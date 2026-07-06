# Photo retouch control

Petit projet Python autonome pour appliquer des retouches réglables sur des photos, puis générer un rapport de contrôle qualité visuel.

Le flux est volontairement simple :

```text
annonces / dossier source
        ↓
retouches réglées manuellement
        ↓
local/photo_retouch_runs/<date>/
        ├── images/
        ├── report.json
        ├── report.csv
        ├── report.html
        └── contact_sheet.jpg
```

## Ce que fait le projet

- Lit un dossier complet d'images.
- Applique un profil de retouche configurable : luminosité, contraste, saturation, netteté, chaleur, gamma, rotation légère, recadrage léger, compression JPEG.
- Permet de modifier les paramètres depuis un fichier `config.yaml` ou depuis la ligne de commande avec `--set`.
- Génère des sorties propres pour validation client :
  - images retouchées ;
  - rapport JSON ;
  - rapport CSV ;
  - rapport HTML ;
  - planche avant/après.

## Cadre d'utilisation

Ce projet est prévu pour de la retouche photographique et du contrôle qualité client.  
Il n'intègre pas de recherche automatique de seuil, pas de classement "accepté/refusé", et pas de logique d'optimisation contre un système externe. Le but est de garder une retouche lisible, cohérente et contrôlable.

## Installation

Depuis le dossier du projet :

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Utilisation avec le dossier `annonces`

Par défaut, le code cherche les annonces ici :

```text
C:\Users\yanis\Documents\Code\Bot-Vinted\annonces
```

Tu peux lancer une annonce précise :

```powershell
python -m common.photo_retouch_control.apply_filters --listing bijoux/O18 --config config.example.yaml --profile gentle
```

Le résolveur teste automatiquement :

```text
annonces\bijoux\O18
annonces\bijoux\O\O18
```

Tu peux aussi donner un dossier source explicite :

```powershell
python -m common.photo_retouch_control.apply_filters --input "C:\Users\yanis\Documents\Code\Bot-Vinted\annonces\bijoux\O\O18" --config config.example.yaml --profile balanced
```

## Modifier rapidement les réglages

Exemple avec un profil de base, puis surcharge manuelle :

```powershell
python -m common.photo_retouch_control.apply_filters `
  --listing bijoux/O18 `
  --config config.example.yaml `
  --profile balanced `
  --set brightness=1.04 `
  --set contrast=1.06 `
  --set warmth=0.04 `
  --set rotate_deg=0.3 `
  --set crop_pct=0.005
```

## Variables d'environnement utiles

```powershell
$env:PHOTO_RETOUCH_ANNONCES_ROOT = "C:\Users\yanis\Documents\Code\Bot-Vinted\annonces"
$env:PHOTO_RETOUCH_OUTPUT_ROOT = "C:\Users\yanis\Documents\Code\photo-retouch-control\local\photo_retouch_runs"
```

## Structure

```text
common/photo_retouch_control/
  apply_filters.py     CLI principale
  filters.py           fonctions de retouche
  reporting.py         rapports JSON/CSV/HTML et planche avant/après
  local_paths.py       chemins locaux et résolution des annonces
config.example.yaml    profils de retouche
run_retouch.ps1        raccourci PowerShell
requirements.txt       dépendances
```

## Conseils de réglage

- Commencer avec `gentle`.
- Passer à `balanced` si le client veut une retouche plus visible mais encore naturelle.
- Utiliser `--set` pour ajuster uniquement 1 ou 2 paramètres sans modifier le fichier YAML.
- Vérifier `report.html` et `contact_sheet.jpg` avant livraison.
