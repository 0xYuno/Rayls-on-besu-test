"""k=6 Enygma transfer on Besu: can an on-chain observer spot which of the 6 destinations is real,
purely from the shape of its commitment? Compares Rayls' documented approach (every destination,
real or padding, gets an independent random blinding factor) against a naive one (padding left at
the identity commitment)."""
import json, os, secrets
from pathlib import Path
from web3 import Web3

REPO = Path(os.environ["REPO"])
w3 = Web3(Web3.HTTPProvider("http://127.0.0.1:8545"))
acct = w3.eth.account.from_key(os.environ["PK"])
run = json.load(open(REPO / "broadcast/DeployEnygmaK6.s.sol/2026/run-latest.json"))
addr = next(t["contractAddress"] for t in run["transactions"] if t.get("contractName") == "EnygmaV1")
abi = json.load(open(REPO / "out/EnygmaV1.sol/EnygmaV1.json"))["abi"]
enygma = w3.eth.contract(address=Web3.to_checksum_address(addr), abi=abi)
P = 2736030358979909402780800718157159386076813972158567259200215660948447373041
CHAINS = [10 + i * 10 for i in range(6)]
PKS = [9000 + i for i in range(6)]
REAL_SLOT, AMOUNT = 2, 425  # chain 30 is the real recipient; the other 5 are padding, amount 0

def send(fn):
    tx = fn.build_transaction({"from": acct.address, "gas": 8_000_000, "gasPrice": 0,
                               "nonce": w3.eth.get_transaction_count(acct.address), "chainId": 2026})
    h = w3.eth.send_raw_transaction(acct.sign_transaction(tx).raw_transaction)
    r = w3.eth.wait_for_transaction_receipt(h, timeout=60); assert r.status == 1
    return h

def submit(real_blinding):
    prev, new, nullifier_seed = [], [], secrets.token_bytes(4)
    for i in range(6):
        amt = AMOUNT if i == REAL_SLOT else 0
        r = secrets.randbelow(P) if real_blinding else 0
        prev += list(enygma.functions.pedCom(0, 0).call())
        new += list(enygma.functions.pedCom(amt, r).call())
    signals = [100 + i for i in range(6)] + PKS + prev + new + \
              [int.from_bytes(nullifier_seed + bytes([1 if real_blinding else 0]), "big"), w3.eth.block_number] + CHAINS + [0] * 6
    proof = ([0, 0], [[0, 0], [0, 0]], [0, 0], signals)
    h = send(enygma.functions.transferBatch(proof, [b""] * 6))
    t = w3.eth.get_transaction(h)
    _, args = enygma.decode_function_input(t.input)
    nc = args["proof"]["public_signal"][24:36]  # new commitments, 2 words per chain, in chain order
    return [tuple(nc[i:i + 2]) for i in range(0, 12, 2)]

def guess(commitments):
    identity = tuple(enygma.functions.pedCom(0, 0).call())
    diffs = [i for i, c in enumerate(commitments) if c != identity]
    return diffs[0] if len(diffs) == 1 else None

print("== A. As Rayls' relayer code actually does it: every destination gets a fresh random blinding factor ==")
c = submit(real_blinding=True)
for i, (chain, pt) in enumerate(zip(CHAINS, c)):
    print(f"  chain {chain}: commitment {hex(pt[0])[:14]}...{' <- real recipient' if i == REAL_SLOT else ''}")
print("  slot an observer would guess as real (by spotting a non-identity commitment):", guess(c))
print("  actual real slot:", REAL_SLOT, "-> guess is correct:", guess(c) == REAL_SLOT)

print("\n== B. A naive implementation: padding left at the identity commitment (no blinding) ==")
c = submit(real_blinding=False)
for i, (chain, pt) in enumerate(zip(CHAINS, c)):
    print(f"  chain {chain}: commitment {hex(pt[0])[:14]}...{' <- real recipient' if i == REAL_SLOT else ''}")
print("  slot an observer would guess as real:", guess(c))
print("  actual real slot:", REAL_SLOT, "-> guess is correct:", guess(c) == REAL_SLOT)
