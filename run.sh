#!/bin/bash
# Linux x86_64. Needs git, curl, python3, Node 22 + npm, Java 25 (JAVA_HOME) and: pip install web3
set -e
H=$(cd "$(dirname "$0")" && pwd); T=$H/tools; mkdir -p $T; cd $T
[ -d besu-26.11.3 ] || curl -sSLf https://github.com/hyperledger/besu/releases/download/26.11.3/besu-26.11.3.tar.gz | tar xz
[ -x forge ] || curl -sSLf https://github.com/foundry-rs/foundry/releases/download/v1.11.0/foundry_v1.11.0_linux_amd64.tar.gz | tar xz
mkdir -p ~/.svm/0.8.24; [ -x ~/.svm/0.8.24/solc-0.8.24 ] || { curl -sSLf https://github.com/ethereum/solidity/releases/download/v0.8.24/solc-static-linux -o ~/.svm/0.8.24/solc-0.8.24; chmod +x ~/.svm/0.8.24/solc-0.8.24; }
if [ ! -d contracts ]; then
  git clone -q https://github.com/raylsnetwork/rayls-sovereign-contracts.git contracts
  git -C contracts checkout -q ed8863885c8ed5d5d317d47a34c063907192687a
  (cd contracts && npm ci --ignore-scripts >/dev/null 2>&1 && { [ -d lib/forge-std/src ] || git clone -q --depth 1 https://github.com/foundry-rs/forge-std.git lib/forge-std; })
fi
export REPO=$T/contracts PATH=$T:$PATH PK=0x$(python3 -c "import secrets;print(secrets.token_hex(32))")
mkdir -p $REPO/src/test/scratch; cp $H/A-two-party/DeployEnygmaToBesu.s.sol $REPO/src/test/scratch/
B=$T/besu-26.11.3/bin/besu; rm -rf $T/net; mkdir $T/net; cd $T/net
echo '{"genesis":{"config":{"chainId":2026,"berlinBlock":0,"qbft":{"blockperiodseconds":1,"epochlength":30000,"requesttimeoutseconds":4}},"gasLimit":"0x1fffffffffffff","difficulty":"0x1","mixHash":"0x63746963616c2062797a616e74696e65206661756c7420746f6c6572616e6365","alloc":{}},"blockchain":{"nodes":{"generate":true,"count":1}}}' > qbft.json
$B operator generate-blockchain-config --config-file=qbft.json --to=gen --private-key-file-name=key >/dev/null 2>&1
python3 -c 'import json,os; from eth_account import Account; g=json.load(open("gen/genesis.json")); g["alloc"]={Account.from_key(os.environ["PK"]).address[2:]:{"balance":"0xde0b6b3a7640000"}}; json.dump(g,open("genesis.json","w"))'
$B --data-path=data --genesis-file=genesis.json --node-private-key-file=$(echo gen/keys/*/key) --discovery-enabled=false --min-gas-price=0 --rpc-http-enabled --rpc-http-api=ETH,NET,WEB3 > besu.log 2>&1 &
trap "kill $!" EXIT; sleep 12
(cd $REPO && forge script src/test/scratch/DeployEnygmaToBesu.s.sol:DeployEnygmaToBesu --rpc-url http://127.0.0.1:8545 --broadcast --slow --legacy --with-gas-price 0 --offline > $T/deploy.log 2>&1)
cd $H/A-two-party; python3 observe.py | tee results.txt
mkdir -p $REPO/src/test/scratch; cp $H/B-six-party/DeployEnygmaK6.s.sol $REPO/src/test/scratch/
(cd $REPO && forge script src/test/scratch/DeployEnygmaK6.s.sol:DeployEnygmaK6 --rpc-url http://127.0.0.1:8545 --broadcast --slow --legacy --with-gas-price 0 --offline > $T/deploy6.log 2>&1)
cd $H/B-six-party; python3 observe_k6.py | tee results_k6.txt
