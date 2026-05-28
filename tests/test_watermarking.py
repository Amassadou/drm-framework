"""Tests for FWHT watermarking module."""
import pytest
import numpy as np
from PIL import Image
import io
from watermarking.fwht import embed_watermark, extract_watermark, fwht_1d, ifwht_1d


def _create_test_image(w=256, h=256) -> bytes:
    img = Image.fromarray(np.random.randint(0, 255, (h, w, 3), dtype=np.uint8))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class TestFWHT:
    def test_fwht_inverse(self):
        x = np.random.randn(8)
        transformed = fwht_1d(x)
        recovered = ifwht_1d(transformed)
        np.testing.assert_allclose(recovered, x, atol=1e-10)

    def test_embed_watermark_psnr(self):
        img_bytes = _create_test_image()
        wm_bytes, metrics = embed_watermark(img_bytes, "test-key")
        assert metrics["psnr_db"] >= 40.0  # Should be high
        assert 0.99 <= metrics["nc"] <= 1.0

    def test_embed_watermark_output_valid(self):
        img_bytes = _create_test_image()
        wm_bytes, _ = embed_watermark(img_bytes, "test-key")
        img = Image.open(io.BytesIO(wm_bytes))
        assert img.size == (256, 256)

    def test_extract_correlation(self):
        img_bytes = _create_test_image()
        wm_bytes, _ = embed_watermark(img_bytes, "test-key", alpha=0.01)
        _, corr = extract_watermark(wm_bytes, img_bytes, "test-key")
        assert corr > 0.5  # Should correlate

    def test_different_keys_different_watermarks(self):
        img_bytes = _create_test_image()
        wm1, _ = embed_watermark(img_bytes, "key-1")
        wm2, _ = embed_watermark(img_bytes, "key-2")
        assert wm1 != wm2
