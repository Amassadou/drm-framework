"""
ResNet-based image analysis for watermark hash generation.

Uses a pre-trained ResNet50/101 model in inference mode to extract
deep features from images, then generates a unique SHA-256 hash
(watermarkHash) from those features.
"""
import io
import hashlib
import numpy as np
import torch
import torch.nn as nn
from torchvision import models, transforms
from PIL import Image
from core.logging import get_logger

logger = get_logger(__name__)

# Singleton model cache
_model_cache: dict[str, nn.Module] = {}


def _get_model(model_name: str = "resnet50") -> nn.Module:
    """Load and cache ResNet model (inference mode, no grad)."""
    if model_name not in _model_cache:
        logger.info("loading_model", model=model_name)
        try:
            if model_name == "resnet101":
                model = models.resnet101(weights=models.ResNet101_Weights.DEFAULT)
            else:
                model = models.resnet50(weights=models.ResNet50_Weights.DEFAULT)
        except Exception as exc:
            logger.warning("model_weights_unavailable", model=model_name, error=str(exc))
            if model_name == "resnet101":
                model = models.resnet101(weights=None)
            else:
                model = models.resnet50(weights=None)

        # Remove final classification layer — we want features
        model = nn.Sequential(*list(model.children())[:-1])
        model.eval()

        # Move to GPU if available
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        model = model.to(device)
        _model_cache[model_name] = model
        logger.info("model_loaded", model=model_name, device=str(device))

    return _model_cache[model_name]


# Standard ImageNet preprocessing
_preprocess = transforms.Compose([
    transforms.Resize(256),
    transforms.CenterCrop(224),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
])


def _preprocess_image_bytes(image_bytes: bytes) -> torch.Tensor:
    """Convert raw image bytes into a normalized input tensor."""
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    return _preprocess(img)


def extract_features_batch(
    image_batch: list[bytes],
    model_name: str = "resnet50",
) -> np.ndarray:
    """
    Extract deep features for a batch of images.

    Args:
        image_batch: List of raw image bytes
        model_name: "resnet50" or "resnet101"

    Returns:
        Array of shape (batch_size, feature_dim)
    """
    if not image_batch:
        return np.empty((0, 0), dtype=np.float32)

    model = _get_model(model_name)
    device = next(model.parameters()).device

    tensors = torch.stack([_preprocess_image_bytes(image_bytes) for image_bytes in image_batch])
    tensors = tensors.to(device)

    with torch.no_grad():
        features = model(tensors)

    feature_matrix = features.flatten(start_dim=1).cpu().numpy()
    logger.info("batch_features_extracted", batch_size=len(image_batch), shape=feature_matrix.shape, model=model_name)
    return feature_matrix


def extract_features(image_bytes: bytes, model_name: str = "resnet50") -> np.ndarray:
    """
    Extract deep features from an image using ResNet.

    Args:
        image_bytes: Raw image bytes
        model_name: "resnet50" or "resnet101"

    Returns:
        Feature vector (numpy array, shape: (2048,) for ResNet50)
    """
    feature_vector = extract_features_batch([image_bytes], model_name)[0]
    logger.info("features_extracted", shape=feature_vector.shape, model=model_name)
    return feature_vector


def generate_watermark_hash(image_bytes: bytes, model_name: str = "resnet50") -> str:
    """
    Generate a unique SHA-256 watermarkHash from image features.

    The hash is deterministic for the same image content, making it
    suitable for blockchain registration and verification.

    Args:
        image_bytes: Raw image bytes
        model_name: ResNet variant to use

    Returns:
        SHA-256 hex digest string (64 chars)
    """
    features = extract_features(image_bytes, model_name)

    # Quantize features to ensure deterministic hashing
    # Round to 6 decimal places to handle floating point variations
    quantized = np.round(features, decimals=6)

    # Create hash from feature bytes
    feature_bytes = quantized.tobytes()
    watermark_hash = hashlib.sha256(feature_bytes).hexdigest()

    logger.info("watermark_hash_generated", hash=watermark_hash[:16] + "...")
    return watermark_hash


def analyze_image(image_bytes: bytes, model_name: str = "resnet50") -> dict:
    """
    Full analysis pipeline: extract features + generate hash.

    Returns:
        Dict with watermarkHash, feature stats, and model info.
    """
    features = extract_features(image_bytes, model_name)
    quantized = np.round(features, decimals=6)
    watermark_hash = hashlib.sha256(quantized.tobytes()).hexdigest()

    return {
        "watermarkHash": watermark_hash,
        "model": model_name,
        "feature_dim": int(features.shape[0]),
        "feature_mean": round(float(features.mean()), 6),
        "feature_std": round(float(features.std()), 6),
        "feature_norm": round(float(np.linalg.norm(features)), 6),
    }
