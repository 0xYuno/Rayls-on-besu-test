package main

import (
	"log/slog"
	"math/big"

	"github.com/iden3/go-iden3-crypto/babyjub"
	"github.com/raylsnetwork/rayls-sovereign-relayer/cryptography"
	"github.com/raylsnetwork/rayls-sovereign-relayer/types"
)

const poseidonHashRandomSeed = 21

func (s *EnygmaProofService) genRandomFactors(
	senderChainID *big.Int,
	blockNumber *big.Int,
	chainIDs []*big.Int,
	secrets []*big.Int,
) []*big.Int {
	rValues := make([]*big.Int, len(chainIDs))
	receiverHashesModP := make([]*big.Int, len(chainIDs))
	sumOfReceiverHashes := big.NewInt(0)

	// Compute HashRandom = Poseidon(21) - RAW, not reduced mod r
	// Circuit uses raw hash as input to next Poseidon, only final result is mod r
	hashRandom, err := cryptography.GetPoseidonHash([]*big.Int{big.NewInt(poseidonHashRandomSeed)})
	if err != nil {
		slog.Error("genRandomFactors: failed to compute hashRandom", slog.Any("error", err))
		hashRandom = big.NewInt(0)
	}

	// First pass: compute all hashes and sum of receiver hashes
	for i, chainID := range chainIDs {
		// RandomFactor = Poseidon(HashRandom, secrets[i], BlockNumber) mod r
		secret := secrets[i]
		if secret == nil {
			slog.Error("genRandomFactors: secret is nil", slog.Int("i", i))
			secret = big.NewInt(0)
		}
		inputs := []*big.Int{hashRandom, secret, blockNumber}
		hash, err := cryptography.GetPoseidonHashModNumber(inputs, cryptography.JubJubPrimeSubGroup)
		if err != nil {
			slog.Error("genRandomFactors: GetPoseidonHashModNumber failed", slog.Any("error", err))
			hash = big.NewInt(0)
		}
		receiverHashesModP[i] = hash

		// Add to sum only if this is a receiver (not sender)
		if chainID.Cmp(senderChainID) != 0 {
			sumOfReceiverHashes = cryptography.AddMod(sumOfReceiverHashes, hash, cryptography.JubJubPrimeSubGroup)
		}
	}

	// Second pass: assign the correct random factors based on role
	for i, chainID := range chainIDs {
		if chainID.Cmp(senderChainID) == 0 {
			// For sender: r_Sender = Sum(receiver hashes) mod p
			rValues[i] = sumOfReceiverHashes
		} else {
			// For receivers: r_Receiver_i = neg(hash_i mod p) = p - hash_i
			rValues[i] = cryptography.SubMod(
				cryptography.JubJubPrimeSubGroup,
				receiverHashesModP[i],
				cryptography.JubJubPrimeSubGroup,
			)
		}
	}

	return rValues
}

func (s *EnygmaProofService) genCommitments(
	senderID *big.Int,
	senderAmount *big.Int,
	destinationChainIDs []*big.Int,
	destinationAmounts []*big.Int,
	randomFactors []*big.Int,
	proofType ProofType,
) []*types.Point {
	// TODO: use Point instead of babyjub.Point
	jubjubCommitments := make([]*babyjub.Point, 0, len(destinationChainIDs))

	for i, chainID := range destinationChainIDs {
		txCommit := cryptography.PedersenCommitmentEnygma(destinationAmounts[i], randomFactors[i])

		if chainID.Cmp(senderID) == 0 {
			if proofType == ProofTypeTransfer || proofType == ProofTypeDeposit {
				txCommit = cryptography.PedersenCommitmentEnygma(
					cryptography.GetNegative(senderAmount),
					randomFactors[i],
				)
			}
			if proofType == ProofTypeWithdraw {
				txCommit = cryptography.PedersenCommitmentEnygma(senderAmount, randomFactors[i])
			}
		}

		jubjubCommitments = append(jubjubCommitments, txCommit)
	}

	commitments := make([]*types.Point, len(destinationChainIDs))
	for i := 0; i < len(destinationChainIDs); i++ {
		commitments[i] = &types.Point{X: jubjubCommitments[i].X, Y: jubjubCommitments[i].Y}
	}

	return commitments
}
