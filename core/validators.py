"""Image validation utilities."""
import io
from pathlib import Path
from PIL import Image
from fastapi import UploadFile, HTTPException
from core.config import get_settings
from core.logging import get_logger

logger = get_logger(__name__)

# Basic malware signatures (magic bytes for executables)
MALWARE_SIGNATURES = [
    b"MZ",          # PE executable
    b"\x7fELF",     # ELF executable
    b"#!/",         # Script
    b"<?php",       # PHP
]


async def validate_image(file: UploadFile) -> bytes:
    """Validate uploaded image: format, size, basic malware scan."""
    settings = get_settings()

    # Check extension
    ext = Path(file.filename or "").suffix.lstrip(".").lower()
    if ext not in settings.allowed_ext_list:
        raise HTTPException(400, f"Extension .{ext} not allowed. Allowed: {settings.ALLOWED_EXTENSIONS}")

    # Read content
    content = await file.read()

    # Check size
    max_bytes = settings.MAX_IMAGE_SIZE_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(400, f"File too large. Max: {settings.MAX_IMAGE_SIZE_MB}MB")

    # Basic malware scan
    for sig in MALWARE_SIGNATURES:
        if content[:len(sig)] == sig:
            logger.warning("malware_signature_detected", filename=file.filename)
            raise HTTPException(400, "File rejected: suspicious content detected")

    # Verify it's a valid image
    try:
        img = Image.open(io.BytesIO(content))
        img.verify()
    except Exception:
        raise HTTPException(400, "Invalid image file")

    return content
