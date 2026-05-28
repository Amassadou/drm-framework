#!/usr/bin/env python3
"""
Benchmark watermark robustness against common image attacks.

Expected dataset layout:
    data/
      test/images/*.png

The script:
    1. embeds a watermark in each source image
    2. applies several attacks to the watermarked image
    3. tries to extract the watermark after each attack
    4. reports aggregate robustness metrics
"""

from __future__ import annotations

import argparse
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image

from watermarking.fwht import embed_watermark, extract_watermark


IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}
RNG = np.random.default_rng(42)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Benchmark watermark robustness on a dataset split.")
    parser.add_argument("--data-dir", type=Path, default=Path("data/test/images"), help="Directory containing input images.")
    parser.add_argument("--alpha", type=float, default=0.005, help="Watermark embedding strength.")
    parser.add_argument("--max-images", type=int, default=0, help="Limit number of images for fast runs.")
    parser.add_argument("--output", type=Path, default=Path("artifacts/robustness_report.json"), help="JSON report output path.")
    return parser.parse_args()


def list_images(data_dir: Path, max_images: int = 0) -> list[Path]:
    image_paths = sorted(
        path for path in data_dir.glob("*")
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
    )
    if max_images > 0:
        image_paths = image_paths[:max_images]
    return image_paths


def image_bytes_to_array(image_bytes: bytes) -> np.ndarray:
    return np.array(Image.open(io.BytesIO(image_bytes)).convert("RGB"), dtype=np.float64)


def array_to_png_bytes(image_array: np.ndarray) -> bytes:
    image = Image.fromarray(np.clip(image_array, 0, 255).astype(np.uint8))
    buf = io.BytesIO()
    image.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def jpeg_compress(image_bytes: bytes, quality: int) -> bytes:
    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    buf = io.BytesIO()
    image.save(buf, format="JPEG", quality=quality, optimize=True)
    return buf.getvalue()


def add_gaussian_noise(image_bytes: bytes, sigma: float) -> bytes:
    arr = image_bytes_to_array(image_bytes)
    noisy = arr + RNG.normal(0, sigma, size=arr.shape)
    return array_to_png_bytes(noisy)


def center_crop_and_restore(image_bytes: bytes, crop_ratio: float) -> bytes:
    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    width, height = image.size
    new_width = max(8, int(width * crop_ratio))
    new_height = max(8, int(height * crop_ratio))
    left = (width - new_width) // 2
    top = (height - new_height) // 2
    cropped = image.crop((left, top, left + new_width, top + new_height))
    restored = cropped.resize((width, height), Image.Resampling.BICUBIC)
    buf = io.BytesIO()
    restored.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def rotate_and_restore(image_bytes: bytes, angle: float) -> bytes:
    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    rotated = image.rotate(angle, resample=Image.Resampling.BICUBIC)
    buf = io.BytesIO()
    rotated.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def resize_roundtrip(image_bytes: bytes, scale: float) -> bytes:
    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    width, height = image.size
    downscaled = image.resize(
        (max(8, int(width * scale)), max(8, int(height * scale))),
        Image.Resampling.BICUBIC,
    )
    restored = downscaled.resize((width, height), Image.Resampling.BICUBIC)
    buf = io.BytesIO()
    restored.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def compute_psnr(reference_bytes: bytes, candidate_bytes: bytes) -> float:
    ref = image_bytes_to_array(reference_bytes)
    cand = image_bytes_to_array(candidate_bytes)
    mse = np.mean((ref - cand) ** 2)
    if mse <= 1e-10:
        return 99.0
    return float(10 * np.log10((255.0 ** 2) / mse))


def build_attacks() -> dict[str, callable]:
    return {
        "clean": lambda image_bytes: image_bytes,
        "jpeg_q90": lambda image_bytes: jpeg_compress(image_bytes, quality=90),
        "jpeg_q70": lambda image_bytes: jpeg_compress(image_bytes, quality=70),
        "noise_sigma_3": lambda image_bytes: add_gaussian_noise(image_bytes, sigma=3.0),
        "noise_sigma_8": lambda image_bytes: add_gaussian_noise(image_bytes, sigma=8.0),
        "crop_90": lambda image_bytes: center_crop_and_restore(image_bytes, crop_ratio=0.90),
        "crop_75": lambda image_bytes: center_crop_and_restore(image_bytes, crop_ratio=0.75),
        "rotate_2": lambda image_bytes: rotate_and_restore(image_bytes, angle=2.0),
        "rotate_5": lambda image_bytes: rotate_and_restore(image_bytes, angle=5.0),
        "resize_75": lambda image_bytes: resize_roundtrip(image_bytes, scale=0.75),
        "resize_50": lambda image_bytes: resize_roundtrip(image_bytes, scale=0.50),
    }


def summarize(records: list[dict]) -> dict[str, float | int]:
    return {
        "samples": len(records),
        "mean_correlation": round(float(np.mean([record["correlation"] for record in records])), 6),
        "min_correlation": round(float(np.min([record["correlation"] for record in records])), 6),
        "mean_attack_psnr": round(float(np.mean([record["attack_psnr_db"] for record in records])), 6),
        "success_rate_corr_ge_0_5": round(
            float(np.mean([1.0 if record["correlation"] >= 0.5 else 0.0 for record in records])),
            6,
        ),
    }


def main() -> None:
    args = parse_args()
    image_paths = list_images(args.data_dir, max_images=args.max_images)
    if not image_paths:
        raise FileNotFoundError(f"No images found in {args.data_dir}")

    attacks = build_attacks()
    results: dict[str, list[dict]] = {attack_name: [] for attack_name in attacks}

    for image_path in image_paths:
        original_bytes = image_path.read_bytes()
        watermark_key = f"bench-{image_path.stem}"
        watermarked_bytes, embed_metrics = embed_watermark(
            original_bytes,
            watermark_key,
            alpha=args.alpha,
        )

        for attack_name, attack_fn in attacks.items():
            attacked_bytes = attack_fn(watermarked_bytes)
            _, correlation = extract_watermark(attacked_bytes, original_bytes, watermark_key)
            results[attack_name].append(
                {
                    "image": image_path.name,
                    "embed_psnr_db": embed_metrics["psnr_db"],
                    "attack_psnr_db": round(compute_psnr(watermarked_bytes, attacked_bytes), 6),
                    "correlation": round(float(correlation), 6),
                }
            )

    summary = {attack_name: summarize(records) for attack_name, records in results.items()}
    report = {
        "config": {
            "data_dir": str(args.data_dir),
            "alpha": args.alpha,
            "images_evaluated": len(image_paths),
        },
        "summary": summary,
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")

    for attack_name, metrics in summary.items():
        print(json.dumps({"attack": attack_name, **metrics}, ensure_ascii=True))
    print(json.dumps({"report": str(args.output)}, ensure_ascii=True))


if __name__ == "__main__":
    main()
