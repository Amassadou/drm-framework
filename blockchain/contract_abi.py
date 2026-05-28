"""ABI for the DRM Smart Contract."""

DRM_CONTRACT_ABI = [
    {
        "inputs": [],
        "stateMutability": "nonpayable",
        "type": "constructor"
    },
    {
        "anonymous": False,
        "inputs": [
            {"indexed": True, "name": "owner", "type": "address"},
            {"indexed": False, "name": "cid", "type": "string"},
            {"indexed": False, "name": "watermarkHash", "type": "string"},
            {"indexed": False, "name": "timestamp", "type": "uint256"}
        ],
        "name": "AssetRegistered",
        "type": "event"
    },
    {
        "anonymous": False,
        "inputs": [
            {"indexed": True, "name": "verifier", "type": "address"},
            {"indexed": True, "name": "owner", "type": "address"},
            {"indexed": False, "name": "cid", "type": "string"},
            {"indexed": False, "name": "verified", "type": "bool"}
        ],
        "name": "RightsVerified",
        "type": "event"
    },
    {
        "inputs": [
            {"name": "_cid", "type": "string"},
            {"name": "_watermarkHash", "type": "string"},
            {"name": "_timestamp", "type": "uint256"}
        ],
        "name": "registerAsset",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function"
    },
    {
        "inputs": [{"name": "_address", "type": "address"}],
        "name": "verifyRights",
        "outputs": [
            {
                "components": [
                    {"name": "owner", "type": "address"},
                    {"name": "cid", "type": "string"},
                    {"name": "watermarkHash", "type": "string"},
                    {"name": "timestamp", "type": "uint256"},
                    {"name": "exists", "type": "bool"}
                ],
                "name": "",
                "type": "tuple[]"
            }
        ],
        "stateMutability": "view",
        "type": "function"
    },
    {
        "inputs": [{"name": "_cid", "type": "string"}],
        "name": "getAssetByCid",
        "outputs": [
            {
                "components": [
                    {"name": "owner", "type": "address"},
                    {"name": "cid", "type": "string"},
                    {"name": "watermarkHash", "type": "string"},
                    {"name": "timestamp", "type": "uint256"},
                    {"name": "exists", "type": "bool"}
                ],
                "name": "",
                "type": "tuple"
            }
        ],
        "stateMutability": "view",
        "type": "function"
    },
    {
        "inputs": [],
        "name": "paused",
        "outputs": [{"name": "", "type": "bool"}],
        "stateMutability": "view",
        "type": "function"
    },
    {
        "inputs": [],
        "name": "pause",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function"
    },
    {
        "inputs": [],
        "name": "unpause",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function"
    }
]
