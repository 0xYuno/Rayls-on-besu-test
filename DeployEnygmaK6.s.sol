// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import {Script, console} from "forge-std/Script.sol";
import {EnygmaV1} from "../../rayls-protocol/Enygma/Enygma-Payments/EnygmaV1.sol";
import {EnygmaCreationParams} from "../../rayls-protocol/Enygma/Enygma-Payments/EnygmaCreator.sol";
import {IEnygmaV1} from "../../rayls-protocol/interfaces/IEnygmaV1.sol";
import {ParticipantStructs} from "../../privateHub/ParticipantStorage/libraries/ParticipantStructs.sol";

// Stubs for EnygmaV1's dependencies, modelled on those in Rayls' own EnygmaV1_NullifierReplay.t.sol,
// extended here to a 6-member anonymity set (Rayls' documented maximum).
contract MockParticipantStorage6 {
    function getEnygmaAllParticipantsChainIds() external pure returns (uint256[] memory ids) {
        ids = new uint256[](6);
        for (uint256 i = 0; i < 6; i++) ids[i] = 10 + i * 10;
    }
    function getAllPaymentSpendPublicKeys() external pure returns (ParticipantStructs.PrivacyNodeSpendDataSafeReturn[] memory keys) {
        keys = new ParticipantStructs.PrivacyNodeSpendDataSafeReturn[](6);
        for (uint256 i = 0; i < 6; i++)
            keys[i] = ParticipantStructs.PrivacyNodeSpendDataSafeReturn({paymentSpendPublicKey: 9000 + i, pnAddresses: new address[](0), chainId: 10 + i * 10});
    }
    function checkEnygmaAccountAllowed(address) external pure returns (bool) { return true; }
    function checkEnygmaIssuerAccountAllowed(address, uint256) external pure returns (bool) { return true; }
}
contract MockEndpoint6 {
    function getChainId() external pure returns (uint256) { return 10; }
    function getAddressByResourceId(bytes32) external pure returns (address) { return address(0); }
}
contract MockTokenRegistry6 {
    function isTokenFrozenForParticipant(bytes32, uint256) external pure returns (bool) { return false; }
}
contract MockEnygmaTeleport6 {
    function transfer(bytes32, bytes calldata, uint256, uint256, uint256[] calldata, uint256[] calldata, uint256) external {}
    function enygmaSupplyUpdated(bytes32, uint256, IEnygmaV1.SupplyUpdateTx calldata, uint256) external {}
    function finalizeBalances(bytes32, uint256, uint256, IEnygmaV1.EnygmaPointWithChainId[] calldata) external {}
    function enygmaDvpBalanceUpdated(bytes calldata) external {}
}
// Accepts every proof (k=6): isolates on-chain data shape from circuit soundness, which
// Rayls' own gnark-api circuit tests already cover (see the companion rayls-enygma-test report).
contract MockTransferVerifierK6 {
    function verifyProof(uint256[2] calldata, uint256[2][2] calldata, uint256[2] calldata, uint256[50] calldata) external pure returns (bool) { return true; }
}

contract DeployEnygmaK6 is Script {
    function run() external {
        uint256 pk = vm.envUint("PK");
        vm.startBroadcast(pk);
        MockParticipantStorage6 ps = new MockParticipantStorage6();
        MockEndpoint6 ep = new MockEndpoint6();
        MockTokenRegistry6 tr = new MockTokenRegistry6();
        MockEnygmaTeleport6 teleport = new MockEnygmaTeleport6();
        MockTransferVerifierK6 verifier = new MockTransferVerifierK6();
        EnygmaCreationParams memory params = EnygmaCreationParams({
            name: "HubEnygmaK6", symbol: "HEN6", decimals: 18, resourceId: bytes32(uint256(0xC0FFEE)),
            owner: vm.addr(pk), ownerChainId: 10, participantStorageContract: address(ps),
            endpoint: address(ep), tokenRegistryContract: address(tr), enygmaTeleport: address(teleport),
            factory: vm.addr(pk)
        });
        EnygmaV1 enygma = new EnygmaV1(params);
        enygma.addTransferVerifier(address(verifier), 6);
        console.log("ENYGMA6", address(enygma));
        vm.stopBroadcast();
    }
}
