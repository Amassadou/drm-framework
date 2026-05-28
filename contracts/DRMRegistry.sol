// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/**
 * @title DRMRegistry
 * @notice Immutable on-chain registry for DRM-protected digital assets.
 * @dev Stores watermarkHash + IPFS CID anchored to owner addresses.
 *      Supports pausable, admin-only registration, and public verification.
 */
contract DRMRegistry {
    // ── Types ──────────────────────────────────────────────────────────
    struct Asset {
        address owner;
        string  cid;
        string  watermarkHash;
        uint256 timestamp;
        bool    exists;
    }

    // ── State ──────────────────────────────────────────────────────────
    address public admin;
    bool    public paused;

    mapping(string => Asset)     private _assetByCid;
    mapping(address => string[]) private _ownerCids;
    string[] private _allCids;

    // ── Events ─────────────────────────────────────────────────────────
    event AssetRegistered(
        address indexed owner,
        string  cid,
        string  watermarkHash,
        uint256 timestamp
    );

    event RightsVerified(
        address indexed verifier,
        address indexed owner,
        string  cid,
        bool    verified
    );

    event Paused(address indexed by);
    event Unpaused(address indexed by);
    event AdminTransferred(address indexed prev, address indexed next_);

    // ── Modifiers ──────────────────────────────────────────────────────
    modifier onlyAdmin() {
        require(msg.sender == admin, "DRM: caller is not admin");
        _;
    }

    modifier whenNotPaused() {
        require(!paused, "DRM: contract is paused");
        _;
    }

    // ── Constructor ────────────────────────────────────────────────────
    constructor() {
        admin = msg.sender;
    }

    // ── Admin ──────────────────────────────────────────────────────────
    function pause() external onlyAdmin {
        paused = true;
        emit Paused(msg.sender);
    }

    function unpause() external onlyAdmin {
        paused = false;
        emit Unpaused(msg.sender);
    }

    function transferAdmin(address _newAdmin) external onlyAdmin {
        require(_newAdmin != address(0), "DRM: zero address");
        emit AdminTransferred(admin, _newAdmin);
        admin = _newAdmin;
    }

    // ── Core ───────────────────────────────────────────────────────────
    /**
     * @notice Register a DRM-protected asset.
     * @param _cid           IPFS Content Identifier of the watermarked image
     * @param _watermarkHash SHA-256 hash derived from ResNet features
     * @param _timestamp     Unix timestamp of registration
     */
    function registerAsset(
        string calldata _cid,
        string calldata _watermarkHash,
        uint256 _timestamp
    ) external whenNotPaused {
        require(bytes(_cid).length > 0, "DRM: empty CID");
        require(bytes(_watermarkHash).length > 0, "DRM: empty hash");
        require(!_assetByCid[_cid].exists, "DRM: CID already registered");

        Asset memory a = Asset({
            owner:         msg.sender,
            cid:           _cid,
            watermarkHash: _watermarkHash,
            timestamp:     _timestamp,
            exists:        true
        });

        _assetByCid[_cid] = a;
        _ownerCids[msg.sender].push(_cid);
        _allCids.push(_cid);

        emit AssetRegistered(msg.sender, _cid, _watermarkHash, _timestamp);
    }

    /**
     * @notice Verify all assets owned by an address.
     */
    function verifyRights(address _address)
        external
        view
        returns (Asset[] memory)
    {
        string[] memory cids = _ownerCids[_address];
        Asset[] memory assets = new Asset[](cids.length);
        for (uint256 i = 0; i < cids.length; i++) {
            assets[i] = _assetByCid[cids[i]];
        }
        return assets;
    }

    /**
     * @notice Look up a single asset by its CID.
     */
    function getAssetByCid(string calldata _cid)
        external
        view
        returns (Asset memory)
    {
        return _assetByCid[_cid];
    }

    /**
     * @notice Total number of registered assets.
     */
    function totalAssets() external view returns (uint256) {
        return _allCids.length;
    }
}
