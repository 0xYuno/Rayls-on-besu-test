#!/usr/bin/env bash
# Copies Rayls' own functions, unmodified, out of the relayer source into harness/rayls_extracted.go
# Usage: ./extract.sh RELAYER_DIR
set -euo pipefail
R=$1; H=$(cd "$(dirname "$0")" && pwd)/harness; P=$R/enygma/service/proof.go
mkdir -p "$H/cryptography"
cp "$R/cryptography/poseidon.go" "$R/cryptography/enygma_math.go" "$H/cryptography/"
{
  printf 'package main\n\nimport (\n\t"log/slog"\n\t"math/big"\n\n\t"github.com/iden3/go-iden3-crypto/babyjub"\n\t"github.com/raylsnetwork/rayls-sovereign-relayer/cryptography"\n\t"github.com/raylsnetwork/rayls-sovereign-relayer/types"\n)\n\n'
  grep -E '^const poseidonHashRandomSeed' "$P"
  for f in genRandomFactors genCommitments; do
    echo; awk "/^func \\(s \\*EnygmaProofService\\) $f\\(/,/^}/" "$P"
  done
} > "$H/rayls_extracted.go"
