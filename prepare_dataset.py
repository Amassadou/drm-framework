#!/usr/bin/env python3
"""
DRM Framework - Dataset Preparation Script
Télécharge et prépare DIV2K (images) et DAVIS (vidéos) pour l'entraînement.
Usage: python prepare_dataset.py [--images] [--videos] [--all] [--output-dir ./data]
"""

import os
import sys
import argparse
import hashlib
import zipfile
import shutil
import logging
from pathlib import Path
from urllib.request import urlretrieve, urlopen
from urllib.error import URLError, HTTPError
import json
import time

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S"
)
log = logging.getLogger(__name__)

# ──────────────────────────────────────────────
# Configuration des datasets
# ──────────────────────────────────────────────
DATASETS = {
    "div2k_train": {
        "url": "http://data.vision.ee.ethz.ch/cvl/DIV2K/DIV2K_train_HR.zip",
        "filename": "DIV2K_train_HR.zip",
        "size_mb": 3530,
        "description": "DIV2K Training set - 800 images haute résolution",
        "type": "images",
        "subfolder": "DIV2K_train_HR",
    },
    "div2k_val": {
        "url": "http://data.vision.ee.ethz.ch/cvl/DIV2K/DIV2K_valid_HR.zip",
        "filename": "DIV2K_valid_HR.zip",
        "size_mb": 432,
        "description": "DIV2K Validation set - 100 images haute résolution",
        "type": "images",
        "subfolder": "DIV2K_valid_HR",
    },
    "davis_2017": {
        "url": "https://data.vision.ee.ethz.ch/csergi/share/davis/DAVIS-2017-trainval-480p.zip",
        "filename": "DAVIS-2017-trainval-480p.zip",
        "size_mb": 2100,
        "description": "DAVIS 2017 - 90 séquences vidéo HD 480p",
        "type": "videos",
        "subfolder": "DAVIS",
    },
}

# Structure cible du dataset DRM
DRM_STRUCTURE = {
    "train": {
        "images": [],
        "videos": [],
    },
    "val": {
        "images": [],
        "videos": [],
    },
    "test": {
        "images": [],
        "videos": [],
    },
}

# Splits (train/val/test)
SPLITS = {
    "images": {"train": 0.80, "val": 0.10, "test": 0.10},
    "videos": {"train": 0.75, "val": 0.15, "test": 0.10},
}


# ──────────────────────────────────────────────
# Utilitaires
# ──────────────────────────────────────────────
class ProgressBar:
    def __init__(self, filename: str, total_mb: float):
        self.filename = filename
        self.total = total_mb * 1024 * 1024
        self.start = time.time()

    def __call__(self, count, block_size, total_size):
        if total_size > 0:
            self.total = total_size
        downloaded = count * block_size
        pct = min(100, downloaded / self.total * 100)
        elapsed = time.time() - self.start
        speed = downloaded / (elapsed + 1e-9) / (1024 * 1024)
        bar = "█" * int(pct / 2) + "░" * (50 - int(pct / 2))
        print(
            f"\r  [{bar}] {pct:5.1f}%  {speed:.1f} MB/s",
            end="",
            flush=True,
        )
        if pct >= 100:
            print()


def check_disk_space(path: Path, required_mb: int) -> bool:
    stat = shutil.disk_usage(path)
    free_mb = stat.free / (1024 * 1024)
    if free_mb < required_mb * 1.2:
        log.error(
            f"Espace insuffisant: {free_mb:.0f} MB disponible, {required_mb} MB requis"
        )
        return False
    return True


def md5_file(path: Path, chunk=8192) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        while chunk_data := f.read(chunk):
            h.update(chunk_data)
    return h.hexdigest()


def extract_zip(zip_path: Path, dest: Path):
    log.info(f"Extraction de {zip_path.name} → {dest}")
    with zipfile.ZipFile(zip_path, "r") as z:
        members = z.infolist()
        total = len(members)
        for i, member in enumerate(members):
            z.extract(member, dest)
            if i % 50 == 0:
                pct = i / total * 100
                print(f"\r  Extraction: {pct:.0f}%", end="", flush=True)
    print()
    log.info("Extraction terminée")


# ──────────────────────────────────────────────
# Téléchargement
# ──────────────────────────────────────────────
def download_dataset(key: str, cfg: dict, download_dir: Path) -> bool:
    dest = download_dir / cfg["filename"]

    if dest.exists():
        log.info(f"[SKIP] {cfg['filename']} déjà téléchargé")
        return True

    log.info(f"Téléchargement: {cfg['description']}")
    log.info(f"  URL    : {cfg['url']}")
    log.info(f"  Taille : ~{cfg['size_mb']} MB")

    if not check_disk_space(download_dir, cfg["size_mb"]):
        return False

    try:
        progress = ProgressBar(cfg["filename"], cfg["size_mb"])
        urlretrieve(cfg["url"], dest, reporthook=progress)
        log.info(f"Téléchargé: {dest}")
        return True
    except (URLError, HTTPError) as e:
        log.error(f"Erreur téléchargement {key}: {e}")
        if dest.exists():
            dest.unlink()
        return False


# ──────────────────────────────────────────────
# Préparation des images (DIV2K)
# ──────────────────────────────────────────────
def prepare_images(download_dir: Path, output_dir: Path) -> dict:
    log.info("=== Préparation des images DIV2K ===")

    images_dir = output_dir / "raw" / "images"
    images_dir.mkdir(parents=True, exist_ok=True)

    all_images = []

    for key in ["div2k_train", "div2k_val"]:
        cfg = DATASETS[key]
        zip_path = download_dir / cfg["filename"]

        if not zip_path.exists():
            log.warning(f"{cfg['filename']} introuvable, skip")
            continue

        extract_dir = download_dir / "extracted"
        extract_dir.mkdir(exist_ok=True)
        src_dir = extract_dir / cfg["subfolder"]

        if not src_dir.exists():
            extract_zip(zip_path, extract_dir)

        imgs = sorted(src_dir.glob("*.png")) + sorted(src_dir.glob("*.jpg"))
        log.info(f"  {key}: {len(imgs)} images trouvées")
        all_images.extend(imgs)

    if not all_images:
        log.error("Aucune image trouvée !")
        return {}

    # Split train/val/test
    import random
    random.seed(42)
    random.shuffle(all_images)

    n = len(all_images)
    n_train = int(n * SPLITS["images"]["train"])
    n_val = int(n * SPLITS["images"]["val"])

    splits = {
        "train": all_images[:n_train],
        "val": all_images[n_train : n_train + n_val],
        "test": all_images[n_train + n_val :],
    }

    stats = {}
    for split_name, imgs in splits.items():
        dest_dir = output_dir / split_name / "images"
        dest_dir.mkdir(parents=True, exist_ok=True)
        for img in imgs:
            dst = dest_dir / img.name
            if not dst.exists():
                shutil.copy2(img, dst)
        stats[split_name] = len(imgs)
        log.info(f"  {split_name}: {len(imgs)} images → {dest_dir}")

    return stats


# ──────────────────────────────────────────────
# Préparation des vidéos (DAVIS)
# ──────────────────────────────────────────────
def resolve_davis_source(download_dir: Path, local_videos_dir: Path | None = None) -> Path | None:
    candidates = []

    if local_videos_dir is not None:
        candidates.append(local_videos_dir)

    candidates.extend(
        [
            download_dir / "extracted" / DATASETS["davis_2017"]["subfolder"],
            Path("./DAVIS-2017-trainval-480p") / "DAVIS",
        ]
    )

    for candidate in candidates:
        jpeg_root = candidate / "JPEGImages" / "480p"
        if jpeg_root.exists():
            log.info(f"Source DAVIS détectée: {candidate.resolve()}")
            return candidate

    return None


def prepare_videos(download_dir: Path, output_dir: Path, local_videos_dir: Path | None = None) -> dict:
    log.info("=== Préparation des vidéos DAVIS ===")

    cfg = DATASETS["davis_2017"]
    zip_path = download_dir / cfg["filename"]
    src_dir = resolve_davis_source(download_dir, local_videos_dir)

    if src_dir is None:
        if not zip_path.exists():
            log.warning(
                f"{cfg['filename']} introuvable et aucune source DAVIS extraite détectée, skip"
            )
            return {}

        extract_dir = download_dir / "extracted"
        extract_dir.mkdir(exist_ok=True)
        src_dir = extract_dir / cfg["subfolder"]

        if not src_dir.exists():
            extract_zip(zip_path, extract_dir)

    # DAVIS est structuré: DAVIS/JPEGImages/480p/<sequence>/<frame>.jpg
    jpeg_root = src_dir / "JPEGImages" / "480p"
    if not jpeg_root.exists():
        log.error(f"Structure DAVIS inattendue: {src_dir}")
        return {}

    sequences = sorted([d for d in jpeg_root.iterdir() if d.is_dir()])
    log.info(f"  {len(sequences)} séquences vidéo trouvées")

    # Split par séquences (pas par frames)
    import random
    random.seed(42)
    random.shuffle(sequences)

    n = len(sequences)
    n_train = int(n * SPLITS["videos"]["train"])
    n_val = int(n * SPLITS["videos"]["val"])

    seq_splits = {
        "train": sequences[:n_train],
        "val": sequences[n_train : n_train + n_val],
        "test": sequences[n_train + n_val :],
    }

    stats = {}
    for split_name, seqs in seq_splits.items():
        dest_dir = output_dir / split_name / "videos"
        dest_dir.mkdir(parents=True, exist_ok=True)
        total_frames = 0
        for seq in seqs:
            seq_dest = dest_dir / seq.name
            if not seq_dest.exists():
                shutil.copytree(seq, seq_dest)
            frames = list(seq.glob("*.jpg")) + list(seq.glob("*.png"))
            total_frames += len(frames)
        stats[split_name] = {"sequences": len(seqs), "frames": total_frames}
        log.info(
            f"  {split_name}: {len(seqs)} séquences ({total_frames} frames) → {dest_dir}"
        )

    return stats


# ──────────────────────────────────────────────
# Génération du manifeste JSON
# ──────────────────────────────────────────────
def generate_manifest(output_dir: Path, img_stats: dict, vid_stats: dict):
    manifest = {
        "version": "1.0",
        "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "framework": "drm-framework",
        "datasets": {
            "images": {
                "source": "DIV2K (ETHZ)",
                "license": "https://data.vision.ee.ethz.ch/cvl/DIV2K/",
                "splits": img_stats,
            },
            "videos": {
                "source": "DAVIS 2017 (ETHZ)",
                "license": "https://davischallenge.org/",
                "splits": vid_stats,
            },
        },
        "structure": {
            "train/images/": "Images d'entraînement haute résolution",
            "train/videos/": "Séquences vidéo d'entraînement (sous-dossiers par séquence)",
            "val/images/": "Images de validation",
            "val/videos/": "Séquences vidéo de validation",
            "test/images/": "Images de test final",
            "test/videos/": "Séquences vidéo de test final",
        },
        "watermark_config": {
            "image_size": [256, 256],
            "watermark_bits": 64,
            "fwht_block_size": 8,
            "arnold_iterations": 3,
        },
    }

    manifest_path = output_dir / "dataset_manifest.json"
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    log.info(f"Manifeste généré: {manifest_path}")
    return manifest_path


# ──────────────────────────────────────────────
# Vérification de la structure finale
# ──────────────────────────────────────────────
def verify_dataset(output_dir: Path):
    log.info("=== Vérification de la structure ===")
    issues = []

    for split in ["train", "val", "test"]:
        for dtype in ["images", "videos"]:
            d = output_dir / split / dtype
            if not d.exists():
                issues.append(f"Dossier manquant: {d}")
                continue
            items = list(d.iterdir())
            if not items:
                issues.append(f"Dossier vide: {d}")
            else:
                log.info(f"  ✓ {split}/{dtype}: {len(items)} éléments")

    if issues:
        log.warning("Problèmes détectés:")
        for issue in issues:
            log.warning(f"  ✗ {issue}")
    else:
        log.info("Structure validée avec succès ✓")

    return len(issues) == 0


# ──────────────────────────────────────────────
# Point d'entrée principal
# ──────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(
        description="Télécharge et prépare les datasets DIV2K et DAVIS pour le DRM framework"
    )
    parser.add_argument("--images", action="store_true", help="Télécharger DIV2K (images)")
    parser.add_argument("--videos", action="store_true", help="Télécharger DAVIS (vidéos)")
    parser.add_argument("--all", action="store_true", help="Télécharger tous les datasets")
    parser.add_argument(
        "--output-dir",
        type=str,
        default="./data",
        help="Répertoire de sortie (défaut: ./data)",
    )
    parser.add_argument(
        "--download-dir",
        type=str,
        default="./data/downloads",
        help="Répertoire de téléchargement (défaut: ./data/downloads)",
    )
    parser.add_argument(
        "--videos-source",
        type=str,
        default=None,
        help="Chemin vers un dossier DAVIS déjà extrait (contenant JPEGImages/480p)",
    )
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="Vérifier uniquement la structure existante",
    )
    args = parser.parse_args()

    if not any([args.images, args.videos, args.all, args.verify_only]):
        parser.print_help()
        print("\nExemples:")
        print("  python prepare_dataset.py --all")
        print("  python prepare_dataset.py --images --output-dir /data/drm")
        print("  python prepare_dataset.py --verify-only --output-dir ./data")
        sys.exit(0)

    output_dir = Path(args.output_dir)
    download_dir = Path(args.download_dir)
    videos_source = Path(args.videos_source) if args.videos_source else None
    output_dir.mkdir(parents=True, exist_ok=True)
    download_dir.mkdir(parents=True, exist_ok=True)

    if args.verify_only:
        verify_dataset(output_dir)
        return

    do_images = args.images or args.all
    do_videos = args.videos or args.all

    img_stats = {}
    vid_stats = {}

    # ── Téléchargements ──
    if do_images:
        for key in ["div2k_train", "div2k_val"]:
            download_dataset(key, DATASETS[key], download_dir)

    if do_videos:
        davis_source = resolve_davis_source(download_dir, videos_source)
        if davis_source is None:
            download_dataset("davis_2017", DATASETS["davis_2017"], download_dir)
        else:
            log.info("Téléchargement DAVIS ignoré: source locale disponible")

    # ── Préparation ──
    if do_images:
        img_stats = prepare_images(download_dir, output_dir)

    if do_videos:
        vid_stats = prepare_videos(download_dir, output_dir, videos_source)

    # ── Manifeste & Vérification ──
    generate_manifest(output_dir, img_stats, vid_stats)
    verify_dataset(output_dir)

    log.info("")
    log.info("══════════════════════════════════════")
    log.info("  Dataset prêt pour l'entraînement !")
    log.info(f"  Répertoire: {output_dir.resolve()}")
    log.info("══════════════════════════════════════")

    # Résumé
    if img_stats:
        total_imgs = sum(img_stats.values())
        log.info(f"  Images  : {total_imgs} total (train/val/test)")
    if vid_stats:
        total_seqs = sum(s["sequences"] for s in vid_stats.values())
        log.info(f"  Vidéos  : {total_seqs} séquences total")


if __name__ == "__main__":
    main()
