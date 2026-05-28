/**
 * Hardhat deployment script for DRMRegistry contract.
 *
 * Usage:
 *   npx hardhat run scripts/deploy.js --network polygon_amoy
 */
const { ethers } = require("hardhat");

async function main() {
    const [deployer] = await ethers.getSigners();
    if (!deployer) {
        throw new Error(
            "No deployer account found. Set PRIVATE_KEY in .env before running Hardhat."
        );
    }

    const deployerAddress = await deployer.getAddress();
    console.log("Deploying with account:", deployerAddress);
    console.log(
        "Balance:",
        (await deployer.provider.getBalance(deployerAddress)).toString()
    );

    const DRMRegistry = await ethers.getContractFactory("DRMRegistry");
    const drm = await DRMRegistry.deploy();
    await drm.waitForDeployment();

    const address = await drm.getAddress();
    console.log("DRMRegistry deployed to:", address);
    console.log("\nAdd this to your .env:");
    console.log(`CONTRACT_ADDRESS=${address}`);
}

main().catch((error) => {
    console.error(error);
    process.exitCode = 1;
});
