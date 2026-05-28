# DRM Framework

Systeme DRM pour images base sur :

```text
Image source -> Watermark FWHT -> Analyse IA ResNet -> IPFS (Pinata) -> Blockchain
```

Ce README sert a la fois de documentation projet et de memo pour reprendre le travail plus tard.

## Objectif

Le projet protege une image en plusieurs etapes :

1. validation de l'image
2. insertion d'un watermark invisible avec FWHT
3. extraction de features visuelles via ResNet
4. generation d'un `watermarkHash`
5. envoi sur IPFS
6. enregistrement sur blockchain

Le projet permet aussi maintenant :

- de preparer un dataset d'images et de videos
- d'entrainer un detecteur simple sur dataset
- de benchmarker la robustesse du watermark face a plusieurs attaques

## Architecture

```text
┌─────────────┐     ┌──────────────┐     ┌─────────────┐     ┌──────────────────┐
│ Image       │ --> │ FWHT         │ --> │ ResNet      │ --> │ IPFS             │
│ source      │     │ watermark    │     │ analysis    │     │ Pinata           │
└─────────────┘     └──────────────┘     └─────────────┘     └────────┬─────────┘
                                                                      │
                                                                      v
                                                           ┌──────────────────┐
                                                           │ Blockchain       │
                                                           │ smart contract   │
                                                           └──────────────────┘
```

## Structure Du Projet

```text
drm-framework/
├── app/                           # Application FastAPI
├── api/                           # Endpoints API + schemas
├── core/                          # Config, logs, auth, validateurs
├── watermarking/                  # Watermark FWHT
├── ai/                            # Analyse ResNet
├── ipfs/                          # Client Pinata/IPFS
├── blockchain/                    # ABI + client Web3
├── contracts/                     # Contrat Solidity
├── scripts/                       # Scripts de deploiement Hardhat
├── templates/                     # Dashboard HTML
├── tests/                         # Tests Python
├── cli.py                         # CLI locale
├── prepare_dataset.py             # Preparation dataset
├── train_watermark_detector.py    # Entrainement sur dataset
├── benchmark_watermark_robustness.py
├── Dockerfile
├── docker-compose.yml
├── hardhat.config.js
├── pyproject.toml
└── package.json
```

## Dossiers Importants

- `app/main.py` : point d'entree FastAPI
- `api/routes.py` : routes `/auth`, `/protect`, `/verify`, `/register`, `/health`
- `watermarking/fwht.py` : insertion et extraction du watermark
- `ai/resnet_analyzer.py` : extraction de features ResNet et hash
- `blockchain/web3_client.py` : enregistrement et verification sur blockchain
- `ipfs/pinata_client.py` : upload sur Pinata
- `prepare_dataset.py` : telechargement et preparation des datasets
- `train_watermark_detector.py` : entrainement d'un detecteur binaire
- `benchmark_watermark_robustness.py` : test de robustesse du watermark

## Stack Technique

### Python

- FastAPI
- Uvicorn
- Pydantic
- Typer
- NumPy
- SciPy
- Pillow
- PyTorch
- Torchvision
- Web3.py
- Redis
- Sentry SDK
- SlowAPI

### JavaScript

- Hardhat
- Ethers
- Dotenv

## Installation

### 1. Installer Python

```bash
pip install -e ".[dev]"
```

### 2. Installer Hardhat

```bash
npm install
```

### 3. Configurer l'environnement

```bash
cp .env.example .env
```

Variables principales a renseigner dans `.env` :

- `SECRET_KEY`
- `API_ADMIN_USERNAME`
- `API_ADMIN_PASSWORD`
- `PINATA_JWT`
- `PRIVATE_KEY`
- `RPC_URL`
- `CONTRACT_ADDRESS`
- `CHAIN_ID`

Variables optionnelles :

- `SENTRY_DSN`
- `REDIS_URL`

## Lancement

### API

```bash
uvicorn app.main:app --reload
```

### Docker

```bash
docker-compose up -d
```

### Acces

- Dashboard : `http://localhost:8000`
- Swagger UI : `http://localhost:8000/docs`
- ReDoc : `http://localhost:8000/redoc`

## API

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| POST | `/api/v1/auth/token` | Recuperer un token JWT | Non |
| POST | `/api/v1/protect` | Pipeline DRM complet | Oui |
| GET | `/api/v1/verify/{cid}` | Verifier un CID | Non |
| POST | `/api/v1/register` | Enregistrement manuel | Admin |
| GET | `/api/v1/health` | Etat du service | Non |

## CLI

### Protection complete

```bash
python cli.py protect image.png
```

### Protection locale uniquement

```bash
python cli.py protect image.png --skip-ipfs --skip-blockchain
```

### Verification blockchain

```bash
python cli.py verify <cid>
```

### Enregistrement manuel

```bash
python cli.py register <cid> <watermark_hash>
```

## Smart Contract

### Compiler

```bash
npm run compile
```

### Deployer sur Polygon Amoy

```bash
npm run deploy:amoy
```

### Deployer sur Polygon Mainnet

```bash
npm run deploy:polygon
```

Apres deploiement, copier l'adresse du contrat dans `.env` via `CONTRACT_ADDRESS`.

## Tests

```bash
pytest tests/ -v --cov
```

## Datasets

Le script [prepare_dataset.py](/home/ghoster/Bureau/drm-framework/prepare_dataset.py) prepare les jeux de donnees pour les experiences.

Datasets pris en charge :

- DIV2K pour les images
- DAVIS 2017 pour les videos

### Preparation images

```bash
python prepare_dataset.py --images --output-dir ./data
```

### Preparation videos

```bash
python prepare_dataset.py --videos --output-dir ./data
```

### Tout preparer

```bash
python prepare_dataset.py --all --output-dir ./data
```

### Structure attendue

```text
data/
  train/images/
  val/images/
  test/images/
  train/videos/
  val/videos/
  test/videos/
```

## Entrainement IA Sur Dataset

Important : le module IA du projet n'est pas un entrainement ResNet complet. Le fichier [ai/resnet_analyzer.py](/home/ghoster/Bureau/drm-framework/ai/resnet_analyzer.py) utilise un ResNet pre-entraine comme extracteur de features.

Le script [train_watermark_detector.py](/home/ghoster/Bureau/drm-framework/train_watermark_detector.py) ajoute au-dessus une tete de classification simple pour apprendre a distinguer :

- une image originale
- une image watermarkee par le module FWHT

### Principe

Pour chaque image du dataset :

1. on garde l'image originale comme classe `0`
2. on genere une image watermarkee comme classe `1`
3. on extrait les features ResNet par lot
4. on entraine un classifieur binaire
5. on mesure la performance sur `train`, `val`, `test`

### Lancer l'entrainement

```bash
python train_watermark_detector.py --data-dir ./data --model resnet50 --epochs 8
```

### Test rapide

```bash
python train_watermark_detector.py --data-dir ./data --model resnet50 --epochs 3 --max-images 100
```

### Options utiles

- `--model resnet50`
- `--model resnet101`
- `--alpha 0.005`
- `--epochs 8`
- `--batch-size 32`
- `--feature-batch-size 8`
- `--max-images 100`
- `--output artifacts/watermark_detector.pt`

### Resultat attendu

Le script :

- affiche les metriques d'epoch en JSON
- choisit le meilleur modele selon la validation
- evalue ensuite sur le split `test`
- sauvegarde le checkpoint dans `artifacts/watermark_detector.pt`

Ce que cela mesure :

- la separabilite entre images originales et images watermarkees
- l'effet du parametre `alpha`
- la capacite des features ResNet a detecter la presence du watermark

Ce que cela ne mesure pas :

- la robustesse du watermark face aux attaques
- la qualite blockchain
- la resistance a des transformations destructives

## Benchmark De Robustesse

Le script [benchmark_watermark_robustness.py](/home/ghoster/Bureau/drm-framework/benchmark_watermark_robustness.py) mesure jusqu'ou le watermark reste extractible apres degradation de l'image.

### Lancer le benchmark

```bash
python benchmark_watermark_robustness.py --data-dir ./data/test/images --alpha 0.005
```
python train_watermark_detector.py --data-dir ./data --output artifacts/watermark_detector.pt

### Test rapide

```bash
python benchmark_watermark_robustness.py --data-dir ./data/test/images --alpha 0.005 --max-images 20
```

### Attaques appliquees

- `clean`
- `jpeg_q90`
- `jpeg_q70`
- `noise_sigma_3`
- `noise_sigma_8`
- `crop_90`
- `crop_75`
- `rotate_2`
- `rotate_5`
- `resize_75`
- `resize_50`

### Sorties

- resume JSON dans le terminal pour chaque attaque
- rapport complet dans `artifacts/robustness_report.json`

### Metriques

- `mean_correlation` : correlation moyenne entre watermark attendu et extrait
- `min_correlation` : pire cas observe
- `mean_attack_psnr` : intensite moyenne de l'attaque sur l'image watermarkee
- `success_rate_corr_ge_0_5` : proportion d'images pour lesquelles l'extraction reste exploitable

### Interpretation rapide

- si `mean_correlation` reste eleve, le watermark tient globalement
- si `min_correlation` chute fort, il existe des cas limites
- si `success_rate_corr_ge_0_5` s'effondre sur une attaque, cette attaque casse le schema actuel
- compare plusieurs valeurs de `alpha` pour trouver le compromis entre invisibilite et robustesse

## Workflow Recommande

Quand tu reprendras le projet, suis cet ordre :

1. installer les dependances Python et Node
2. verifier `.env`
3. lancer les tests
4. preparer le dataset
5. lancer un petit entrainement avec `--max-images 100`
6. lancer un petit benchmark avec `--max-images 20`
7. augmenter progressivement la taille du dataset
8. comparer plusieurs valeurs de `alpha`

## Commandes Memo

### Lancer l'API

```bash
uvicorn app.main:app --reload
```

### Lancer les tests

```bash
pytest tests/ -v --cov
```

### Preparer le dataset images

```bash
python prepare_dataset.py --images --output-dir ./data
```

### Entrainement rapide

```bash
python train_watermark_detector.py --data-dir ./data --model resnet50 --epochs 3 --max-images 100
```

### Benchmark rapide

```bash
python benchmark_watermark_robustness.py --data-dir ./data/test/images --alpha 0.005 --max-images 20
```

## Limites Actuelles

- l'entrainement ajoute une tete de classification simple, pas un fine-tuning complet de ResNet
- le benchmark actuel vise les images, pas encore les videos
- la robustesse depend fortement du parametre `alpha`
- certaines attaques plus dures ne sont pas encore couvertes : blur, sharpen, perspective transform, gros crops, re-encoding multiples

## Suite Logique

Ameliorations pertinentes si tu continues :

- ajouter des attaques supplementaires au benchmark
- enregistrer les courbes d'entrainement dans un fichier dedie
- ajouter precision, recall, F1, matrice de confusion
- tester plusieurs strategies d'insertion FWHT
- etendre le benchmark au jeu video DAVIS

## Securite

- authentification JWT avec hash de mot de passe
- validation de format et taille d'image
- scan basique de signatures suspectes
- separation entre API, IPFS et blockchain
- support Sentry optionnel
