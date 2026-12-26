// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import {Script, console} from "forge-std/Script.sol";
import {EnygmaV1} from "../../rayls-protocol/Enygma/Enygma-Payments/EnygmaV1.sol";
import {EnygmaCreationParams} from "../../rayls-protocol/Enygma/Enygma-Payments/EnygmaCreator.sol";
import {IEnygmaV1} from "../../rayls-protocol/interfaces/IEnygmaV1.sol";
import {ParticipantStructs} from "../../privateHub/ParticipantStorage/libraries/ParticipantStructs.sol";

// Stubs for EnygmaV1's dependencies, modelled on those in Rayls' own EnygmaV1_NullifierReplay.t.sol.
contract MockParticipantStorage {
    function getEnygmaAllParticipantsChainIds() external pure returns (uint256[] memory ids) {
        ids = new uint256[](2); ids[0] = 10; ids[1] = 20;
    }
    function getAllPaymentSpendPublicKeys() external pure returns (ParticipantStructs.PrivacyNodeSpendDataSafeReturn[] memory keys) {
        keys = new ParticipantStructs.PrivacyNodeSpendDataSafeReturn[](2);
        keys[0] = ParticipantStructs.PrivacyNodeSpendDataSafeReturn({paymentSpendPublicKey: 5001, pnAddresses: new address[](0), chainId: 10});
        keys[1] = ParticipantStructs.PrivacyNodeSpendDataSafeReturn({paymentSpendPublicKey: 5002, pnAddresses: new address[](0), chainId: 20});
    }
    function checkEnygmaAccountAllowed(address) external pure returns (bool) { return true; }
    function checkEnygmaIssuerAccountAllowed(address, uint256) external pure returns (bool) { return true; }
}

contract MockEndpoint {
    function getChainId() external pure returns (uint256) { return 10; }
    function getAddressByResourceId(bytes32) external pure returns (address) { return address(0); }
}

contract MockTokenRegistry {
    function isTokenFrozenForParticipant(bytes32, uint256) external pure returns (bool) { return false; }
}

contract MockEnygmaTeleport {
    function transfer(bytes32, bytes calldata, uint256, uint256, uint256[] calldata, uint256[] calldata, uint256) external {}
    function enygmaSupplyUpdated(bytes32, uint256, IEnygmaV1.SupplyUpdateTx calldata, uint256) external {}
    function finalizeBalances(bytes32, uint256, uint256, IEnygmaV1.EnygmaPointWithChainId[] calldata) external {}
    function enygmaDvpBalanceUpdated(bytes calldata) external {}
}

/// @notice Accepts every proof. Isolates "what the Hub stores for a settled transfer" from circuit
/// soundness, which Rayls' own gnark-api tests already cover (see the companion rayls-enygma-test report).
contract MockTransferVerifier {
    function verifyProof(uint256[2] calldata, uint256[2][2] calldata, uint256[2] calldata, uint256[18] calldata) external pure returns (bool) { return true; }
}

contract DeployEnygmaToBesu is Script {
    function run() external {
        uint256 pk = vm.envUint("PK");
        vm.startBroadcast(pk);

        MockParticipantStorage ps = new MockParticipantStorage();
        MockEndpoint ep = new MockEndpoint();
        MockTokenRegistry tr = new MockTokenRegistry();
        MockEnygmaTeleport teleport = new MockEnygmaTeleport();
        MockTransferVerifier verifier = new MockTransferVerifier();

        EnygmaCreationParams memory params = EnygmaCreationParams({
            name: "HubEnygma", symbol: "HENY", decimals: 18, resourceId: bytes32(uint256(0xBEEF)),
            owner: vm.addr(pk), ownerChainId: 10, participantStorageContract: address(ps),
            endpoint: address(ep), tokenRegistryContract: address(tr), enygmaTeleport: address(teleport),
            factory: vm.addr(pk)
        });
        EnygmaV1 enygma = new EnygmaV1(params);
        enygma.addTransferVerifier(address(verifier), 2);
        console.log("ENYGMA", address(enygma));

        vm.stopBroadcast();
    }
}
