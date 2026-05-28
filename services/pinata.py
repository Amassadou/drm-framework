import json
import os
from pathlib import Path

import requests

PINATA_URL = "https://api.pinata.cloud/pinning/pinFileToIPFS"
PINATA_GATEWAY = os.getenv("PINATA_GATEWAY", "https://gateway.pinata.cloud")


def upload_to_ipfs(filepath: str) -> dict:
    """Upload a local file to Pinata and return its CID details."""
    jwt = os.getenv("PINATA_JWT")
    if not jwt:
        raise ValueError("PINATA_JWT is not configured")

    file_path = Path(filepath)
    if not file_path.is_file():
        raise FileNotFoundError(f"File not found: {filepath}")

    headers = {"Authorization": f"Bearer {jwt}"}
    data = {
        "pinataMetadata": json.dumps({"name": file_path.name}),
        "pinataOptions": json.dumps({"cidVersion": 1}),
    }

    with file_path.open("rb") as file_handle:
        response = requests.post(
            PINATA_URL,
            files={"file": (file_path.name, file_handle)},
            data=data,
            headers=headers,
            timeout=120,
        )

    try:
        response.raise_for_status()
    except requests.HTTPError as exc:
        raise RuntimeError(f"Pinata upload failed: {response.text}") from exc

    payload = response.json()
    cid = payload["IpfsHash"]

    return {
        "cid": cid,
        "size": payload.get("PinSize"),
        "timestamp": payload.get("Timestamp"),
        "gateway_url": f"{PINATA_GATEWAY}/ipfs/{cid}",
    }
