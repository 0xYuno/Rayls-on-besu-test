#!/usr/bin/env bash
# Linux x86_64. Run from the root of the unzipped repo after run.sh has filled ./tools.
# Needs Go 1.26.4+, git, and: pip install web3
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd); T=$(cd "$H/../tools" && pwd)
[ -d "$T/relayer" ] || git clone -q https://github.com/raylsnetwork/rayls-sovereign-relayer.git "$T/relayer"
git -C "$T/relayer" checkout -q b01b427
"$H/extract.sh" "$T/relayer"
(cd "$H/harness" && GOFLAGS=-mod=mod GOPROXY=direct GOSUMDB=off go build -o ../harness.bin .)
export REPO=$T/contracts PATH=$T:$PATH PK=$(python3 -c "import secrets;print('0x'+secrets.token_hex(32))")
mkdir -p "$REPO/src/test/scratch"; cp "$H/DeployEnygmaK6.s.sol" "$REPO/src/test/scratch/"
N=$(mktemp -d); B=$T/besu-26.11.3/bin/besu; cd "$N"
echo '{"genesis":{"config":{"chainId":2026,"berlinBlock":0,"qbft":{"blockperiodseconds":1,"epochlength":30000,"requesttimeoutseconds":4}},"gasLimit":"0x1fffffffffffff","difficulty":"0x1","mixHash":"0x63746963616c2062797a616e74696e65206661756c7420746f6c6572616e6365","alloc":{}},"blockchain":{"nodes":{"generate":true,"count":1}}}' > qbft.json
"$B" operator generate-blockchain-config --config-file=qbft.json --to=gen --private-key-file-name=key >/dev/null
"$B" --data-path=data --genesis-file=gen/genesis.json --node-private-key-file="$(echo gen/keys/*/key)" --discovery-enabled=false --min-gas-price=0 --rpc-http-enabled --rpc-http-api=ETH,NET,WEB3 > besu.log 2>&1 &
trap "kill $!" EXIT; sleep 12
python3 "$H/observe_b2.py" | tee "$H/results_b2.txt"
