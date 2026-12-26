# What lands on Besu in a Rayls Enygma transfer?

26 December 2026. Rayls' `EnygmaV1` contract (rayls-sovereign-contracts `ed886388`) deployed to a single-validator
Besu 26.11.3 QBFT chain. Blinding factors and commitments in Part B are produced by Rayls' own
`genRandomFactors` / `genCommitments` functions (rayls-sovereign-relayer `b01b427`), copied unmodified out of
`enygma/service/proof.go` by `B-six-party/extract.sh` and run from a small Go harness (`B-six-party/harness/`).
They are not reimplemented from the design doc or from reading the code; the exact functions run.

## 1. A 2-party transfer vs a plain payment
One `transferBatch` call and one plain native payment, read back over Besu's JSON-RPC. `A-two-party/`;
raw output in `results.txt`.

| An observer with RPC access reads | Plain payment | Enygma transfer |
|---|---|---|
| Submitting account | Yes | **Yes** (transaction sender and `TransactionSuccessful` event) |
| Participants | Recipient address | Both chain IDs and public keys |
| Amount | Yes (425) | Not in clear; held as Pedersen commitments |
| Memo / message | Readable text | Bytes stored exactly as submitted |

## 2. A 6-member anonymity set: who can learn what, from the commitments alone?
One sender chain and five decoy chains, one of which is the real recipient. Four viewers, each with a
different amount of key material. `B-six-party/`; raw output in `results_b2.txt`.

| Viewer | What they get |
|---|---|
| Outsider, no secret | None of the 6 commitments distinguishable from random; none opens at blinding 0 |
| One decoy, its own secret only | Learns its own slot is 0 (not the recipient); learns nothing about the other 5 |
| Four decoys, pooling their secrets | Narrow it to 2 of 6 (sender and recipient); cannot tell which of those 2 is which |
| Holder of every chain's secret | Opens every slot: full amounts and which chain received them |

Row 4 is not a flaw: it models whoever is handed every shared secret for a transfer (e.g. a Hub-side service
with that access), not an ordinary participant.

## What is real and what is stubbed
- Real: the `EnygmaV1` contract, its Pedersen commitment function, the relayer's own `genRandomFactors` /
  `genCommitments`, Besu, the mined transactions.
- **Stubbed:** the proof verifier (accepts every proof), participant storage, endpoint, token registry,
  teleport, and the actual proof-generation service's gRPC plumbing (`GenerateEnygmaSharedSecrets` on a real
  key-management service). The shared secrets fed into the harness are random stand-ins, not secrets derived
  through Rayls' real key exchange. Public keys and chain IDs are made up.
- Message bytes in part 1 are placeholders; no relayer or CTS was run, so encryption itself is not tested here.

## Limits
- Not a Rayls Private Network Hub deployment, and not a security test. Proof soundness is not tested.
- Part 2 tests the *shape* of commitments, not timing, batching, gas, or network-level correlation, any of
  which could still narrow down the real recipient in a production deployment.
- Row 3 and row 4 of the Part 2 table assume the stated key material is available to that viewer; this is an
  assumption the test makes to see what that access would reveal, not a claim that any real party holds it.
- An attempt to check whether reusing a proof block across two transfers of the same amount lets an outside
  observer link them (no secrets used) found no match in one run on one local chain. That is too small a test
  to support a claim either way, so it is not reported here as a result; flagging it privately to Rayls instead
  of publishing it, per their security-disclosure process, is the safer next step before drawing a conclusion.
- Whether a submitting account identifies an institution (part 1) depends on how accounts are assigned on a
  real Hub.

## Steps to reproduce
Linux x86_64 with git, curl, python3, Node.js + npm, Java 25, and Go 1.26.4+:

```bash
pip install web3
export JAVA_HOME=/path/to/jdk-25
bash run.sh
```

Replayed once with a fresh clone on the same machine. Keys, hashes and curve points differ on each run.
