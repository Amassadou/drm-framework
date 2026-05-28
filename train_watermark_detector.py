#!/usr/bin/env python3
"""
Train a simple watermark detector on top of frozen ResNet features.

Expected dataset layout:
    data/
      train/images/*.png
      val/images/*.png
      test/images/*.png

For each source image, the script creates:
    - label 0: original image
    - label 1: FWHT-watermarked image
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset

from ai.resnet_analyzer import extract_features_batch
from watermarking.fwht import embed_watermark


IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}


class DetectorHead(nn.Module):
    def __init__(self, input_dim: int):
        super().__init__()
        self.layers = nn.Sequential(
            nn.Linear(input_dim, 512),
            nn.ReLU(),
            nn.Dropout(0.2),
            nn.Linear(512, 2),
        )

    def forward(self, features: torch.Tensor) -> torch.Tensor:
        return self.layers(features)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train a watermark detector on a prepared dataset.")
    parser.add_argument("--data-dir", type=Path, default=Path("data"), help="Dataset root directory.")
    parser.add_argument("--model", default="resnet50", choices=["resnet50", "resnet101"], help="Frozen feature extractor.")
    parser.add_argument("--alpha", type=float, default=0.005, help="Watermark embedding strength.")
    parser.add_argument("--epochs", type=int, default=8, help="Training epochs.")
    parser.add_argument("--batch-size", type=int, default=32, help="Classifier training batch size.")
    parser.add_argument("--feature-batch-size", type=int, default=8, help="Feature extraction batch size.")
    parser.add_argument("--learning-rate", type=float, default=1e-3, help="Classifier learning rate.")
    parser.add_argument("--max-images", type=int, default=0, help="Limit images per split for fast experiments.")
    parser.add_argument("--output", type=Path, default=Path("artifacts/watermark_detector.pt"), help="Checkpoint output path.")
    return parser.parse_args()


def list_images(split_dir: Path, max_images: int = 0) -> list[Path]:
    image_paths = sorted(
        path for path in split_dir.glob("*")
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
    )
    if max_images > 0:
        image_paths = image_paths[:max_images]
    return image_paths


def load_split_features(
    image_paths: list[Path],
    model_name: str,
    alpha: float,
    batch_size: int,
) -> tuple[torch.Tensor, torch.Tensor]:
    features: list[torch.Tensor] = []
    labels: list[int] = []

    for start in range(0, len(image_paths), batch_size):
        batch_paths = image_paths[start : start + batch_size]
        originals = [path.read_bytes() for path in batch_paths]
        watermarked = [
            embed_watermark(image_bytes, f"{path.stem}-wm", alpha=alpha)[0]
            for path, image_bytes in zip(batch_paths, originals)
        ]

        batch_features = extract_features_batch(originals + watermarked, model_name=model_name)
        split_features = torch.tensor(batch_features, dtype=torch.float32)
        features.append(split_features)
        labels.extend([0] * len(originals))
        labels.extend([1] * len(watermarked))

    if not features:
        raise ValueError("No images found for this split.")

    return torch.cat(features, dim=0), torch.tensor(labels, dtype=torch.long)


def evaluate(model: nn.Module, features: torch.Tensor, labels: torch.Tensor, batch_size: int, device: torch.device) -> dict:
    loader = DataLoader(TensorDataset(features, labels), batch_size=batch_size, shuffle=False)
    criterion = nn.CrossEntropyLoss()

    model.eval()
    total_loss = 0.0
    correct = 0
    total = 0

    with torch.no_grad():
        for batch_features, batch_labels in loader:
            batch_features = batch_features.to(device)
            batch_labels = batch_labels.to(device)
            logits = model(batch_features)
            loss = criterion(logits, batch_labels)

            total_loss += loss.item() * batch_labels.size(0)
            preds = logits.argmax(dim=1)
            correct += (preds == batch_labels).sum().item()
            total += batch_labels.size(0)

    return {
        "loss": round(total_loss / max(total, 1), 6),
        "accuracy": round(correct / max(total, 1), 6),
        "samples": total,
    }


def main() -> None:
    args = parse_args()
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    split_dirs = {
        "train": args.data_dir / "train" / "images",
        "val": args.data_dir / "val" / "images",
        "test": args.data_dir / "test" / "images",
    }

    for name, split_dir in split_dirs.items():
        if not split_dir.exists():
            raise FileNotFoundError(f"Missing split directory: {split_dir}")

    image_splits = {
        name: list_images(split_dir, max_images=args.max_images)
        for name, split_dir in split_dirs.items()
    }

    datasets = {
        name: load_split_features(paths, args.model, args.alpha, args.feature_batch_size)
        for name, paths in image_splits.items()
    }

    train_features, train_labels = datasets["train"]
    val_features, val_labels = datasets["val"]
    test_features, test_labels = datasets["test"]

    model = DetectorHead(input_dim=train_features.shape[1]).to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=args.learning_rate)
    criterion = nn.CrossEntropyLoss()

    train_loader = DataLoader(
        TensorDataset(train_features, train_labels),
        batch_size=args.batch_size,
        shuffle=True,
    )

    history: list[dict[str, float | int]] = []
    best_val_accuracy = -1.0
    best_state: dict[str, torch.Tensor] | None = None

    for epoch in range(1, args.epochs + 1):
        model.train()
        epoch_loss = 0.0
        seen = 0

        for batch_features, batch_labels in train_loader:
            batch_features = batch_features.to(device)
            batch_labels = batch_labels.to(device)

            optimizer.zero_grad()
            logits = model(batch_features)
            loss = criterion(logits, batch_labels)
            loss.backward()
            optimizer.step()

            epoch_loss += loss.item() * batch_labels.size(0)
            seen += batch_labels.size(0)

        train_metrics = {
            "loss": round(epoch_loss / max(seen, 1), 6),
            "accuracy": round(
                (model(train_features.to(device)).argmax(dim=1) == train_labels.to(device)).float().mean().item(),
                6,
            ),
        }
        val_metrics = evaluate(model, val_features, val_labels, args.batch_size, device)
        history.append(
            {
                "epoch": epoch,
                "train_loss": train_metrics["loss"],
                "train_accuracy": train_metrics["accuracy"],
                "val_loss": val_metrics["loss"],
                "val_accuracy": val_metrics["accuracy"],
            }
        )
        print(json.dumps(history[-1], ensure_ascii=True))

        if val_metrics["accuracy"] > best_val_accuracy:
            best_val_accuracy = val_metrics["accuracy"]
            best_state = {key: value.detach().cpu() for key, value in model.state_dict().items()}

    if best_state is None:
        raise RuntimeError("Training failed before producing a model state.")

    model.load_state_dict(best_state)
    test_metrics = evaluate(model, test_features, test_labels, args.batch_size, device)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            "model_state_dict": best_state,
            "feature_extractor": args.model,
            "alpha": args.alpha,
            "input_dim": train_features.shape[1],
            "history": history,
            "test_metrics": test_metrics,
        },
        args.output,
    )

    print(json.dumps({"checkpoint": str(args.output), "test_metrics": test_metrics}, ensure_ascii=True))


if __name__ == "__main__":
    main()
