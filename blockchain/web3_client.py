"""
Blockchain interaction via web3.py.

Handles smart contract calls for DRM asset registration and verification.
"""
import time
from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware
from core.config import get_settings
from core.logging import get_logger
from blockchain.contract_abi import DRM_CONTRACT_ABI

logger = get_logger(__name__)


class BlockchainClient:
    """Web3 client for DRM smart contract interaction."""

    def __init__(self):
        settings = get_settings()
        self.w3 = Web3(Web3.HTTPProvider(settings.RPC_URL, request_kwargs={"timeout": 2}))
        # PoA middleware for Polygon
        self.w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
        self.chain_id = settings.CHAIN_ID
        self.private_key = settings.PRIVATE_KEY
        self.account = self.w3.eth.account.from_key(self.private_key) if self.private_key else None
        self.contract_address = settings.CONTRACT_ADDRESS

        if self.contract_address:
            self.contract = self.w3.eth.contract(
                address=Web3.to_checksum_address(self.contract_address),
                abi=DRM_CONTRACT_ABI,
            )
        else:
            self.contract = None

    @property
    def is_connected(self) -> bool:
        return self.w3.is_connected()

    def _build_and_send_tx(self, fn) -> dict:
        """Build, sign, and send a transaction."""
        if not self.account:
            raise ValueError("No private key configured")

        nonce = self.w3.eth.get_transaction_count(self.account.address)
        tx = fn.build_transaction({
            "from": self.account.address,
            "nonce": nonce,
            "chainId": self.chain_id,
            "gas": 3000000,
            "gasPrice": self.w3.to_wei("20", "gwei"),
            
        })

        signed = self.w3.eth.account.sign_transaction(tx, self.private_key)
        tx_hash = self.w3.eth.send_raw_transaction(signed.raw_transaction)
        receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)

        result = {
            "tx_hash": receipt.transactionHash.hex(),
            "block_number": receipt.blockNumber,
            "gas_used": receipt.gasUsed,
            "status": "success" if receipt.status == 1 else "failed",
        }
        logger.info("tx_sent", **result)
        return result

    def register_asset(self, cid: str, watermark_hash: str, timestamp: int | None = None) -> dict:
        """
        Register a DRM asset on-chain.

        Args:
            cid: IPFS Content Identifier
            watermark_hash: SHA-256 hash from ResNet features
            timestamp: Unix timestamp (defaults to current time)

        Returns:
            Transaction receipt dict
        """
        if not self.contract:
            raise ValueError("Contract address not configured")

        ts = timestamp or int(time.time())
        fn = self.contract.functions.registerAsset(cid, watermark_hash, ts)
        return self._build_and_send_tx(fn)

    def verify_rights(self, address: str) -> list[dict]:
        """
        Verify DRM rights for an address.

        Returns:
            List of assets owned by the address
        """
        if not self.contract:
            raise ValueError("Contract address not configured")

        checksum = Web3.to_checksum_address(address)
        assets = self.contract.functions.verifyRights(checksum).call()

        return [
            {
                "owner": a[0],
                "cid": a[1],
                "watermarkHash": a[2],
                "timestamp": a[3],
                "exists": a[4],
            }
            for a in assets
            if a[4]  # only existing assets
        ]

    def get_asset_by_cid(self, cid: str) -> dict | None:
        """Get asset details by CID."""
        if not self.contract:
            raise ValueError("Contract address not configured")

        asset = self.contract.functions.getAssetByCid(cid).call()
        if not asset[4]:  # exists == False
            return None

        return {
            "owner": asset[0],
            "cid": asset[1],
            "watermarkHash": asset[2],
            "timestamp": asset[3],
        }


def get_blockchain_client() -> BlockchainClient:
    return BlockchainClient()
