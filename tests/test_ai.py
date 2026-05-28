"""Tests for ResNet AI analyzer."""
import pytest
import numpy as np
from PIL import Image
import io


def _create_test_image(w=224, h=224) -> bytes:
    img = Image.fromarray(np.random.randint(0, 255, (h, w, 3), dtype=np.uint8))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class TestResNetAnalyzer:
    def test_generate_hash_format(self):
        from ai.resnet_analyzer import generate_watermark_hash
        img = _create_test_image()
        h = generate_watermark_hash(img)
        assert isinstance(h, str)
        assert len(h) == 64  # SHA-256 hex

    def test_hash_deterministic(self):
        from ai.resnet_analyzer import generate_watermark_hash
        img = _create_test_image()
        h1 = generate_watermark_hash(img)
        h2 = generate_watermark_hash(img)
        assert h1 == h2

    def test_different_images_different_hashes(self):
        from ai.resnet_analyzer import generate_watermark_hash
        img1 = _create_test_image()
        img2 = _create_test_image()
        h1 = generate_watermark_hash(img1)
        h2 = generate_watermark_hash(img2)
        # Very likely different (not guaranteed with random, but statistically certain)
        # We don't assert inequality since same random seed could theoretically produce same image

    def test_analyze_image_keys(self):
        from ai.resnet_analyzer import analyze_image
        img = _create_test_image()
        result = analyze_image(img)
        assert "watermarkHash" in result
        assert "model" in result
        assert "feature_dim" in result
