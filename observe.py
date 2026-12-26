"""Send one 2-party Enygma transfer and one plain token-free payment to Besu, then read both as an outside observer."""
import json, os, re, secrets
from pathlib import Path
from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware

REPO = Path(os.environ["REPO"])
w3 = Web3(Web3.HTTPProvider("http://127.0.0.1:8545")); w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
acct = w3.eth.account.from_key(os.environ["PK"])
run = json.load(open(REPO / "broadcast/DeployEnygmaToBesu.s.sol/2026/run-latest.json"))
addr = next(t["contractAddress"] for t in run["transactions"] if t.get("contractName") == "EnygmaV1")
abi = json.load(open(REPO / "out/EnygmaV1.sol/EnygmaV1.json"))["abi"]
enygma = w3.eth.contract(address=Web3.to_checksum_address(addr), abi=abi)
P = int(re.search(r"constant P\s*=\s*(\d+)", (REPO / "src/rayls-protocol/Enygma/Enygma-Payments/CurveBabyJubJub.sol").read_text()).group(1))

def send(tx):
    tx.update(nonce=w3.eth.get_transaction_count(acct.address), gasPrice=0, chainId=2026)
    h = w3.eth.send_raw_transaction(acct.sign_transaction(tx).raw_transaction)
    r = w3.eth.wait_for_transaction_receipt(h, timeout=60); assert r.status == 1, "tx failed"
    return h, r

AMOUNT, r = 425, secrets.randbelow(P)
debit = enygma.functions.pedCom(P - AMOUNT, P - r).call()
credit = enygma.functions.pedCom(AMOUNT, r).call()
nullifier = int.from_bytes(secrets.token_bytes(31), "big")
signals = [111, 222, 5001, 5002, 0, 1, 0, 1, *debit, *credit, nullifier, w3.eth.block_number, 10, 20, 0, 0]
proof = ([0, 0], [[0, 0], [0, 0]], [0, 0], signals)   # dummy proof: the verifier here is a stub
notes = [b"opaque-stand-in-1", b"opaque-stand-in-2"]
h, rc = send(enygma.functions.transferBatch(proof, notes).build_transaction({"from": acct.address, "gas": 8_000_000, "gasPrice": 0}))
plain_h, _ = send({"to": Web3.to_checksum_address("0x" + "20" * 20), "value": AMOUNT, "gas": 100000, "data": b"invoice 9001"})

print("== A. Plain payment on Besu, as an observer sees it ==")
t = w3.eth.get_transaction(plain_h)
print("  sender:", t["from"], "\n  recipient:", t.to, "\n  value:", t.value, "\n  memo:", bytes(t.input).decode())

print("\n== B. Enygma transferBatch on the same Besu, as an observer sees it ==")
t = w3.eth.get_transaction(h)
fn, args = enygma.decode_function_input(t.input)
s = args["proof"]["public_signal"]
print("  function:", fn.fn_name, "| submitted by:", t["from"], "| native value:", t.value)
print("  chainIds in clear:", s[14], s[15])
print("  public keys in clear:", s[2], s[3])
print("  nullifier:", hex(s[12])[:20], "... | proof block:", s[13])
print("  commitments (curve points):", [hex(x)[:14] + "..." for x in s[8:12]])
print("  messages stored as submitted:", [bytes(m) for m in args["encryptedMessages"]])
print("  amount 425 appears as a calldata word:", (425).to_bytes(32, "big") in bytes(t.input))
print("  events:", len(rc.logs), "logs")
for name in ["TransactionSuccessful", "NullifierConsumed"]:
    for ev in getattr(enygma.events, name)().process_receipt(rc, errors=__import__("web3").logs.DISCARD):
        print("   ", name, {k: (v if k != "resourceId" else v.hex()[-4:]) for k, v in ev["args"].items()})
stored = enygma.functions.getBalancePending(20).call()
print("  chain 20 pending balance readable by anyone:", [hex(x)[:14] + "..." for x in stored])

print("\n== C. Can the commitment be opened? (credit side) ==")
def find(blind):
    return next((v for v in range(400, 451) if list(enygma.functions.pedCom(v, blind).call()) == [s[10], s[11]]), None)
print("  with the blinding factor r:", find(r))
print("  with a wrong r, amounts 400-450:", find((r + 1) % P))
