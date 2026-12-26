// Harness around Rayls' own functions (rayls_extracted.go). Reads one JSON request on stdin.
package main

import (
	"encoding/json"
	"math/big"
	"os"

	"github.com/raylsnetwork/rayls-sovereign-relayer/cryptography"
	"github.com/raylsnetwork/rayls-sovereign-relayer/types"
)

type EnygmaProofService struct{}
type ProofType int

const (
	ProofTypeTransfer ProofType = iota
	ProofTypeDeposit
	ProofTypeWithdraw
)

type req struct {
	Op                                 string
	Sender, Block, SenderAmount        string
	ChainIDs, Secrets, Amounts, Values []string
}

func n(s string) *big.Int {
	v, ok := new(big.Int).SetString(s, 10)
	if !ok {
		panic("bad number " + s)
	}
	return v
}
func ns(a []string) (o []*big.Int) {
	for _, s := range a {
		o = append(o, n(s))
	}
	return
}
func pair(x, y *big.Int) []string { return []string{x.String(), y.String()} }
func must(v *big.Int, err error) *big.Int {
	if err != nil {
		panic(err)
	}
	return v
}

func main() {
	var q req
	if err := json.NewDecoder(os.Stdin).Decode(&q); err != nil {
		panic(err)
	}
	s := &EnygmaProofService{}
	var out any
	switch q.Op {
	case "transfer":
		r := s.genRandomFactors(n(q.Sender), n(q.Block), ns(q.ChainIDs), ns(q.Secrets))
		c := s.genCommitments(n(q.Sender), n(q.SenderAmount), ns(q.ChainIDs), ns(q.Amounts), r, ProofTypeTransfer)
		var rs []string
		var cs [][]string
		for i := range r {
			rs = append(rs, r[i].String())
			cs = append(cs, pair(c[i].X, c[i].Y))
		}
		out = map[string]any{"r": rs, "c": cs}
	case "nullifier": // same two calls as the relayer: hash of the self secret, then Poseidon(that, block)
		sec := n(q.Secrets[0])
		h := must(cryptography.GetPoseidonHashModNumber([]*big.Int{sec, sec}, cryptography.JubJubPrimeSubGroup))
		out = must(cryptography.GetPoseidonHashModNumber([]*big.Int{h, n(q.Block)}, cryptography.JubJubPrimeGroup)).String()
	case "commit": // commitments to each of Values with the single blinding factor Secrets[0]
		var cs [][]string
		for _, v := range ns(q.Values) {
			p := cryptography.PedersenCommitmentEnygma(new(big.Int).Mod(v, cryptography.JubJubPrimeSubGroup), n(q.Secrets[0]))
			cs = append(cs, pair(p.X, p.Y))
		}
		out = cs
	}
	_ = types.Point{}
	json.NewEncoder(os.Stdout).Encode(out)
}
