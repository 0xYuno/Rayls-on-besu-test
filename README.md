# What lands on Besu in a Rayls Enygma transfer?

26 December 2026. Rayls' `EnygmaV1` contract (rayls-sovereign-contracts `ed886388`) deployed to a single-validator
Besu 26.11.3 QBFT chain. Two experiments.

## 1. A 2-party transfer vs a plain payment
One `transferBatch` call and one plain native payment, read back over Besu's JSON-RPC.

| An observer with RPC access reads | Plain payment | Enygma transfer |
|---|---|---|
| Submitting account | Yes | **Yes** (transaction sender and `TransactionSuccessful` event) |
| Participants | Recipient address | Both chain IDs and public keys |
| Amount | Yes (425) | Not in clear; held as Pedersen commitments |
| Memo / message | Readable text | Bytes stored exactly as submitted |

With only 2 parties, both are named by design: Rayls documents anonymity sets of up to 6 to hide which one
actually received value. `A-two-party/` holds this part; raw output in `results.txt`.

## 2. Does a 6-member anonymity set actually hide the recipient?
Rayls' own relayer code (`rayls-sovereign-relayer`, function `genRandomFactors` in `enygma/service/proof.go`)
derives a blinding factor for **every** destination in the anonymity set the same way — a Poseidon hash of a
per-chain shared secret — whether or not that destination is the real recipient. Reading that code suggested a
specific, testable question: does this actually stop an observer from telling the real destination apart from the
5 padding ones, just by looking at the on-chain commitments?

I built a 6-destination `transferBatch` two ways and asked, as an observer with only the contract's public state
and the raw transaction: which of the 6 commitments looks different from an untouched identity commitment?

| Approach | Can an observer spot the real recipient from the commitment shape? |
|---|---|
| **A** — every destination gets an independent random blinding factor (what the relayer code does) | No. All 6 commitments are indistinguishable curve points. |
| **B** — padding destinations are left at the identity commitment (0, 1), only the real one is blinded | **Yes.** The one non-identity commitment is the real recipient, every time. |

This doesn't prove the production relayer behaves exactly like case A end to end — the actual proof-generation
service it calls is not in the public repositories, so I could not run it. It does show that the design in the
public relayer code (blinding every slot) is the one that actually needs to hold for the anonymity-set claim to be
true on-chain, and what an implementation bug here would look like if it existed. `B-six-party/` holds this part;
raw output in `results_k6.txt`.

## What is real and what is stubbed
- Real: the `EnygmaV1` contract, its Pedersen commitment function, the blinding-factor construction tested in
  part 2 (re-implemented in Python from the relayer's own logic), Besu, the mined transactions.
- **Stubbed:** the proof verifier (accepts every proof), participant storage, endpoint, token registry, teleport,
  and the actual proof-generation service (not in the public repositories). Public keys and chain IDs are made up.
- Message bytes in part 1 are placeholders; no relayer or CTS was run, so encryption itself is not tested here.

## Limits
- Not a Rayls Private Network Hub deployment, and not a security test. Proof soundness is not tested.
- Part 2 tests the *shape* of commitments, not timing, batching, gas, or network-level correlation, any of which
  could still narrow down the real recipient in a production deployment.
- Whether a submitting account identifies an institution (part 1) depends on how accounts are assigned on a real Hub.

## Steps to reproduce
Linux x86_64 with git, curl, python3, Node.js + npm and Java 25:

```bash
pip install web3
export JAVA_HOME=/path/to/jdk-25
bash run.sh
```

Replayed once with a fresh clone on the same machine. Keys, hashes and curve points differ on each run.
