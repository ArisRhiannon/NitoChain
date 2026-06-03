# NitoChain

<p align="left">
  <img src="https://img.shields.io/badge/Version-0.2.0-blueviolet?style=flat-square" alt="Version">
  <img src="https://img.shields.io/badge/License-MIT-blue?style=flat-square" alt="License">
  <img src="https://img.shields.io/badge/Python-3.8%2B-brightgreen?style=flat-square" alt="Python">
  <img src="https://img.shields.io/badge/PoW-none-success?style=flat-square" alt="No proof of work">
</p>

**A lightweight, proof-of-work-free ledger for [NitoScript](https://github.com/ArisRhiannon/NitoScript).
Contracts are NitoScript chains; the native token is Nito; integrity comes from
deterministic replay, not mining.**

NitoChain is the distribution layer for what NitoScript already is at its core: a
deterministic, hash-linked, replayable state machine. A **NitoContract** is just a
NitoScript `chain`. A single validator can verify the whole ledger by re-running it.

```python
from nito import Nitos
from nitochain import NitoChain

chain = NitoChain()
chain.mint("treasury", Nitos(1_000_00))            # 1,000 Nito  (1 Nito = 100 Nitters)
chain.transfer("treasury", "alice", Nitos(150_00)) # 150 Nito
chain.balance("alice")                             # Ñ150

addr = chain.deploy("Vault", open("vault.nito").read())
chain.call(addr, "deposit",  [Nitos(100_00)])
chain.call(addr, "withdraw", [Nitos(30_00)])
chain.contract_state(addr)                         # {'balance': Ñ70}

chain.verify()                                     # True — re-runs the whole ledger
```

---

## Why it's lightweight & secure

- **No proof-of-work.** Blocks aren't mined. The ledger is an ordered, hash-linked
  log of transactions; integrity is established by **deterministic replay**:
  `root_n = sha256(root_{n-1} :: tx :: state)`. Re-execute the log and the roots must
  match. Cost ≈ one deterministic apply + one hash per transaction — a single server
  validates the entire chain.
- **Deterministic by construction.** NitoScript transitions can't call external
  (FFI) functions, so a contract always produces the same result given the same
  inputs — which is exactly what makes replay sound.
- **State is never trusted, only the log.** Persistence stores *only* the genesis and
  the transaction log; balances, contract state and roots are **recomputed by replay**
  on load. A doctored state file cannot lie about the outcome.

## Model

| Concept | What it is |
| --- | --- |
| **Nito** | The native token. 1 Nito = 100 Nitters. Accounts hold Nitter balances. |
| **NitoContract** | A NitoScript `chain` (state + `block` transitions), deployed by source. Address = `nc1` + `sha256(source)`. |
| **Transaction** | `mint` · `transfer` · `deploy` · `call`. Applied atomically (a failing tx logs nothing) and hash-linked. |
| **Ledger** | The ordered tx log. `verify()` replays it; `save()/load()` persist only the log. |

## Earning Nito — the only mint (v0.2, `earn.py`)

Nito can be **minted only by writing messages**. This rule lives in the protocol, so no
bot operator — not even a fork — can change it. The hard problem ("a fork credits itself
a million Nitters") is solved by **reproduction + corroboration**, not by trusting any
binary:

- The logger is **deterministic**: per `epoch` (a channel + time window) it commits to the
  set of observed `(channel, author, message_id)` leaves as `log_root = sha256(sorted
  leaves)`. Two honest NitoBots in the same channel compute the **same** root and counts.
- Each instance has an **ed25519** identity and signs `{epoch, log_root, counts}`.
- An epoch is **finalized (and minted) only when ≥ QUORUM independent instances agree on
  the same (root, counts)**. A forged log produces a different root/counts → it lands in
  its own group, never reaches quorum, and is **rejected**. A lone instance never
  finalizes — *you earn where there are independent witnesses*. Conflicting quorums →
  the epoch is contested and mints nothing.
- Mint rule: **50 corroborated messages = 1 Nitter** (cumulative, no remainder lost).
- Attestations form a **CRDT** (grow-only set); balances are a pure fold, so NitoBots
  **converge by gossiping/merging — no central server**.

```python
from earn import Instance, EarnLedger, attest
a, b = Instance(), Instance()                 # two independent NitoBots in the channel
recs = [("chan", "alice", f"m{i}") for i in range(100)]
led = EarnLedger().add(attest(a, "chan:e0", recs)).add(attest(b, "chan:e0", recs))
led.balance("alice")                          # Ñ0 + 2 Nitters  (100 // 50)
```

## Honest limits (we don't pretend otherwise)

- **Pure software can't make the logger tamper-proof.** An "encrypted black-box" decrypts
  itself to run, so its key is extractable at runtime (the white-box problem is unsolved).
  Encryption/obfuscation is a *deterrent*, not the root of trust — corroboration is.
- **Sybil/collusion ceiling:** one operator running ≥ QUORUM colluding instances with real
  sybil accounts in a private channel can self-corroborate. It is bounded by Discord's
  rate limits + automod and is auditable, but not eliminated. Raising this needs validator
  **staking/slashing** or **proof-of-personhood** (future), or a hardware TEE — none claimed
  here.
- **Transfers** are instance-authorized (users hold no keys yet); earning is the blindado
  part. User-bound keys via Discord OAuth would make spending theft-proof (future).
- Networking/peer-discovery needs a seed peer list; the *trust* is decentralized
  (signatures + reproduction), the *bootstrap* still needs seeds.

## Run

```bash
pip install -r requirements.txt
python3 demo.py          # end-to-end token + contract demo
python3 run_tests.py     # full suite (12/12: ledger + anti-forge earn protocol)
```

`nito.py` (the NitoScript interpreter, v0.2.1) is vendored here so the node is
self-contained; it tracks the upstream NitoScript repo.

## License

MIT — see [LICENSE](LICENSE). © 2026 ArisRhiannon
