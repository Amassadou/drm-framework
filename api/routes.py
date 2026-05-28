"""FastAPI routes for the DRM framework."""
import time
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from slowapi import Limiter
from slowapi.util import get_remote_address

from core.config import get_settings
from core.security import (
    verify_password,
    hash_password,
    create_access_token,
    get_current_user,
)
from core.validators import validate_image
from core.logging import get_logger
from watermarking.fwht import embed_watermark
from api.schemas import (
    TokenResponse,
    ProtectResponse,
    VerifyResponse,
    RegisterRequest,
    HealthResponse,
)

logger = get_logger(__name__)
router = APIRouter(prefix="/api/v1")
limiter = Limiter(key_func=get_remote_address)

# Precomputed admin hash (loaded once)
_admin_hash: str | None = None


def _get_admin_hash() -> str:
    global _admin_hash
    if _admin_hash is None:
        _admin_hash = hash_password(get_settings().API_ADMIN_PASSWORD)
    return _admin_hash


# ── Auth ────────────────────────────────────────────────────────────────
@router.post("/auth/token", response_model=TokenResponse, tags=["Auth"])
async def login(form: OAuth2PasswordRequestForm = Depends()):
    settings = get_settings()
    if form.username != settings.API_ADMIN_USERNAME or not verify_password(
        form.password, _get_admin_hash()
    ):
        raise HTTPException(401, "Invalid credentials")

    token = create_access_token({"sub": form.username, "role": "admin"})
    return TokenResponse(access_token=token)


# ── Health ──────────────────────────────────────────────────────────────
@router.get("/health", response_model=HealthResponse, tags=["System"])
async def health():
    settings = get_settings()
    if not settings.CONTRACT_ADDRESS:
        return HealthResponse(status="ok", blockchain_connected=False)

    try:
        from blockchain.web3_client import get_blockchain_client

        bc = get_blockchain_client()
        bc_ok = bc.is_connected
    except Exception:
        bc_ok = False
    return HealthResponse(status="ok", blockchain_connected=bc_ok)


# ── Protect ─────────────────────────────────────────────────────────────
@router.post("/protect", response_model=ProtectResponse, tags=["DRM"])
async def protect_image(
    file: UploadFile = File(...),
    user: dict = Depends(get_current_user),
):
    """
    Full DRM protection pipeline:
    1. Validate image
    2. Embed FWHT watermark
    3. Analyze with ResNet → generate watermarkHash
    4. Upload to IPFS via Pinata
    5. Register on blockchain
    """
    logger.info("protect_start", filename=file.filename, user=user.get("sub"))

    # 1. Validate
    image_bytes = await validate_image(file)

    # 2. Watermark
    watermark_key = f"drm-{user.get('sub', 'default')}-{int(time.time())}"
    wm_bytes, wm_metrics = embed_watermark(image_bytes, watermark_key)

    # 3. AI Analysis
    from ai.resnet_analyzer import analyze_image

    ai_result = analyze_image(wm_bytes)

    # 4. IPFS Upload
    try:
        from ipfs.pinata_client import get_pinata_client

        pinata = get_pinata_client()
        ipfs_result = await pinata.pin_file(
            wm_bytes,
            filename=f"drm_{file.filename}",
            metadata={"watermarkHash": ai_result["watermarkHash"]},
        )
    except Exception as e:
        logger.error("ipfs_error", error=str(e))
        ipfs_result = {"cid": "skipped", "status": "skipped", "error": str(e), "gateway_url": None}

    # 5. Blockchain Registration
    if ipfs_result.get("cid") == "skipped":
        bc_result = {"status": "skipped", "error": "IPFS upload skipped"}
    else:
        try:
            from blockchain.web3_client import get_blockchain_client

            bc = get_blockchain_client()
            bc_result = bc.register_asset(
                cid=ipfs_result["cid"],
                watermark_hash=ai_result["watermarkHash"],
            )
        except Exception as e:
            logger.error("blockchain_error", error=str(e))
            bc_result = {"status": "skipped", "error": str(e)}

    logger.info("protect_complete", cid=ipfs_result["cid"])

    return ProtectResponse(
        watermark_metrics=wm_metrics,
        ai_analysis=ai_result,
        ipfs=ipfs_result,
        blockchain=bc_result,
    )


# ── Verify ──────────────────────────────────────────────────────────────
@router.get("/verify/{cid}", response_model=VerifyResponse, tags=["DRM"])
async def verify_rights(cid: str):
    """Verify DRM rights for a given CID."""
    try:
        from blockchain.web3_client import get_blockchain_client

        bc = get_blockchain_client()
        asset = bc.get_asset_by_cid(cid)
    except Exception as e:
        raise HTTPException(503, f"Blockchain unavailable: {e}")

    if asset is None:
        return VerifyResponse(cid=cid, exists=False)

    return VerifyResponse(
        cid=cid,
        exists=True,
        owner=asset["owner"],
        watermarkHash=asset["watermarkHash"],
        timestamp=asset["timestamp"],
    )


# ── Register (Admin) ───────────────────────────────────────────────────
@router.post("/register", tags=["Admin"])
async def register_asset(
    req: RegisterRequest,
    user: dict = Depends(get_current_user),
):
    """Manual asset registration (admin only)."""
    if user.get("role") != "admin":
        raise HTTPException(403, "Admin access required")

    try:
        from blockchain.web3_client import get_blockchain_client

        bc = get_blockchain_client()
        result = bc.register_asset(
            cid=req.cid,
            watermark_hash=req.watermarkHash,
            timestamp=req.timestamp,
        )
    except Exception as e:
        raise HTTPException(500, f"Registration failed: {e}")

    return {"status": "registered", **result}
