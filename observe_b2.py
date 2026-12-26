"""Six-member Enygma transfer on Besu. Blinding factors and commitments come from Rayls' own
genRandomFactors / genCommitments (see extract.sh). Then: what can each kind of viewer learn?"""
import json, os, secrets, subprocess, sys
from pathlib import Path
from web3 import Web3

REPO, HERE = Path(os.environ["REPO"]), Path(__file__).parent
w3 = Web3(Web3.HTTPProvider("http://127.0.0.1:8545"))
acct = w3.eth.account.from_key(os.environ["PK"])
abi = json.load(open(REPO / "out/EnygmaV1.sol/EnygmaV1.json"))["abi"]
ORDER = 2736030358979909402780800718157159386076813972158567259200215660948447373041
CHAINS, PKS = [10, 20, 30, 40, 50, 60], [9000 + i for i in range(6)]
SENDER, REAL = 0, 2  # chain 10 pays chain 30; the other four are decoys
IDENTITY = (0, 1)

def go(op, **kw):
    q = {"op": op, **{k: ([str(x) for x in v] if isinstance(v, list) else str(v)) for k, v in kw.items()}}
    return json.loads(subprocess.run([HERE / "harness.bin"], input=json.dumps(q), capture_output=True, text=True, check=True).stdout)

def add(p, q):  # Baby Jubjub point addition, used only by the observers
    F, a, d = 21888242871839275222246405745257275088548364400416034343698204186575808495617, 168700, 168696
    (x1, y1), (x2, y2) = p, q
    t = d * x1 * x2 * y1 * y2 % F
    return ((x1 * y2 + y1 * x2) * pow(1 + t, -1, F) % F, (y1 * y2 - a * x1 * x2) * pow(1 - t, -1, F) % F)
neg = lambda p: ((-p[0]) % 21888242871839275222246405745257275088548364400416034343698204186575808495617, p[1])
def total(points):
    s = IDENTITY
    for p in points: s = add(s, p)
    return s

VALUES = list(range(-1000, 1001))
def open_slot(point, r):
    for v, c in zip(VALUES, go("commit", secrets=[r], values=VALUES)):
        if (int(c[0]), int(c[1])) == point: return v
    return None

def transfer(address, amount, block, shared):
    """Build with Rayls' functions, submit to the contract, read the commitments back from the chain."""
    e = w3.eth.contract(address=address, abi=abi)
    amounts = [amount if i == REAL else 0 for i in range(6)]
    built = go("transfer", sender=CHAINS[SENDER], block=block, senderamount=amount, chainids=CHAINS, secrets=shared, amounts=amounts)
    nullifier = int(go("nullifier", block=block, secrets=[shared[SENDER]]))
    new = [int(x) for c in built["c"] for x in c]
    prev = [0, 1] * 6
    signals = [100 + i for i in range(6)] + PKS + prev + new + [nullifier, block] + CHAINS + [0] * 6
    proof = ([0, 0], [[0, 0], [0, 0]], [0, 0], signals)  # dummy proof, the verifier is a stub
    tx = e.functions.transferBatch(proof, [b""] * 6).build_transaction({"from": acct.address, "gas": 8_000_000, "gasPrice": 0, "nonce": w3.eth.get_transaction_count(acct.address), "chainId": 2026})
    h = w3.eth.send_raw_transaction(acct.sign_transaction(tx).raw_transaction)
    assert w3.eth.wait_for_transaction_receipt(h, timeout=60).status == 1, "transfer reverted"
    s = e.decode_function_input(w3.eth.get_transaction(h).input)[1]["proof"]["public_signal"][24:36]
    return [(s[i], s[i + 1]) for i in range(0, 12, 2)], [int(x) for x in built["r"]]

def deploy():
    subprocess.run("forge script src/test/scratch/DeployEnygmaK6.s.sol:DeployEnygmaK6 --rpc-url http://127.0.0.1:8545 --broadcast --slow --legacy --with-gas-price 0 --offline", shell=True, cwd=REPO, check=True, capture_output=True)
    run = json.load(open(REPO / "broadcast/DeployEnygmaK6.s.sol/2026/run-latest.json"))
    return Web3.to_checksum_address(next(t["contractAddress"] for t in run["transactions"] if t.get("contractName") == "EnygmaV1"))

# Stand-ins for the secrets the sender's key service would hold (random per run).
shared = [secrets.randbelow(ORDER) for _ in CHAINS]
token = deploy()
block = w3.eth.block_number  # read after deployment: an older proof block reverts
c, r = transfer(token, 425, block, shared)

print("== 1. One transfer, built with Rayls' functions, read back from Besu ==")
for i, p in enumerate(c): print(f"  chain {CHAINS[i]}: {hex(p[0])[:18]}...")
print("  all six different, none is the identity point:", len(set(c)) == 6 and IDENTITY not in c)
print("  sum of the six commitments is the identity point (amounts and blinding cancel):", total(c) == IDENTITY)
print("  outsider, slots that open with blinding 0 and an amount in [-1000, 1000]:", sum(open_slot(p, 0) is not None for p in c))

def decoy_r(i):  # a member can derive its own factor from its own secret alone
    only_mine = [shared[j] if j == i else 0 for j in range(6)]
    return int(go("transfer", sender=CHAINS[SENDER], block=block, senderamount=0, chainids=CHAINS, secrets=only_mine, amounts=[0] * 6)["r"][i])

print("\n== 2. One decoy (chain 20), using only its own secret ==")
print("  its own slot opens to:", open_slot(c[1], decoy_r(1)))
print("  other slots it can open with its factor:", sum(open_slot(c[i], decoy_r(1)) is not None for i in range(6) if i != 1))

print("\n== 3. All four decoys pool what they know ==")
zeros = [CHAINS[i] for i in (1, 3, 4, 5) if open_slot(c[i], decoy_r(i)) == 0]
left = [ch for ch in CHAINS if ch not in zeros]
print("  slots shown to hold 0:", zeros)
print("  slots left (sender and recipient are among these):", left)

print("\n== 4. Holder of every shared secret (assumption: e.g. someone given all of them) ==")
rs = [None if i == SENDER else decoy_r(i) for i in range(6)]
rs[SENDER] = -sum(x for x in rs if x is not None) % ORDER
for i in range(6): print(f"  chain {CHAINS[i]}: amount {open_slot(c[i], rs[i])}")

# ---- private check: not for publication before Rayls has seen it
if os.environ.get("PRIVATE_OUT"):
    def compare(b1, b2, title, out):
        # Same amount both times, so only the proof block can make the commitments differ.
        a, b_ = deploy(), deploy()
        diff = b2 - b1
        now = w3.eth.block_number
        x, _ = transfer(a, 425, now, shared)
        now2 = w3.eth.block_number
        y, _ = transfer(b_, 425, now2 + diff, shared)
        same = [CHAINS[i] for i in range(6) if x[i] == y[i]]
        out.append(f"== {title} ==\n  slots with identical commitments in token A and token B: {same}")
        d = add(x[REAL], neg(y[REAL]))
        found = next((v for v, p in zip(VALUES, go("commit", secrets=[0], values=VALUES)) if (int(p[0]), int(p[1])) == d), None)
        out.append(f"  recipient slot, A minus B, solved without any secret: {found}")
    out, b = [], 0
    compare(0, 0, "two token contracts, same sender, set and amount (425 both times), SAME proof block, different token contract", out)
    compare(0, 1, "control: same as above but B one block later", out)
    Path(os.environ["PRIVATE_OUT"]).write_text("\n".join(out) + "\n")
