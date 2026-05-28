"""
IPFS integration via Pinata API.

Handles upload, pinning, and retrieval of watermarked images.
"""
import httpx
from core.config import get_settings
from core.logging import get_logger

logger = get_logger(__name__)

PINATA_API_URL = "https://api.pinata.cloud"


class PinataClient:
    """Async Pinata IPFS client."""

    def __init__(self, jwt: str | None = None):
        settings = get_settings()
        self.jwt = jwt or settings.PINATA_JWT
        self.gateway = settings.PINATA_GATEWAY
        self.headers = {"Authorization": f"Bearer {self.jwt}"} if self.jwt else {}

    async def test_authentication(self) -> bool:
        """Test Pinata JWT validity."""
        async with httpx.AsyncClient() as client:
            r = await client.get(
                f"{PINATA_API_URL}/data/testAuthentication",
                headers=self.headers,
                timeout=10,
            )
            return r.status_code == 200

    async def pin_file(
        self,
        file_bytes: bytes,
        filename: str,
        metadata: dict | None = None,
    ) -> dict:
        """
        Upload and pin a file to IPFS via Pinata.

        Args:
            file_bytes: File content
            filename: Original filename
            metadata: Optional Pinata metadata (keyvalues)

        Returns:
            Dict with IpfsHash (CID), PinSize, Timestamp
        """
        if not self.jwt:
            raise ValueError("PINATA_JWT is not configured")

        pinata_metadata = {"name": filename}
        if metadata:
            pinata_metadata["keyvalues"] = metadata

        files = {"file": (filename, file_bytes)}
        data = {"pinataMetadata": str(pinata_metadata)}

        async with httpx.AsyncClient() as client:
            r = await client.post(
                f"{PINATA_API_URL}/pinning/pinFileToIPFS",
                headers=self.headers,
                files=files,
                data={
                    "pinataMetadata": '{"name": "' + filename + '"}',
                    "pinataOptions": '{"cidVersion": 1}',
                },
                timeout=120,
            )
            r.raise_for_status()
            result = r.json()

        cid = result.get("IpfsHash", "")
        logger.info("file_pinned", cid=cid, size=result.get("PinSize"), filename=filename)
        return {
            "cid": cid,
            "pin_size": result.get("PinSize"),
            "timestamp": result.get("Timestamp"),
            "gateway_url": f"{self.gateway}/ipfs/{cid}",
        }

    async def unpin(self, cid: str) -> bool:
        """Unpin a file from Pinata."""
        async with httpx.AsyncClient() as client:
            r = await client.delete(
                f"{PINATA_API_URL}/pinning/unpin/{cid}",
                headers=self.headers,
                timeout=30,
            )
            return r.status_code == 200

    async def get_pin_list(self, status: str = "pinned", limit: int = 10) -> list[dict]:
        """List pinned files."""
        async with httpx.AsyncClient() as client:
            r = await client.get(
                f"{PINATA_API_URL}/data/pinList",
                headers=self.headers,
                params={"status": status, "pageLimit": limit},
                timeout=30,
            )
            r.raise_for_status()
            return r.json().get("rows", [])


def get_pinata_client() -> PinataClient:
    return PinataClient()
