# NitoChain

<p align="left">
  <img src="https://img.shields.io/badge/Version-0.1.0-blueviolet?style=flat-square" alt="Version">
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

## Honest scope (v0.1.0)

**Implemented & tested:** native Nito token (mint/transfer), NitoContract deploy/call
via the NitoScript VM, atomic transactions, hash-linked ledger, verify-by-replay,
JSON persistence with replay-on-load. (`python3 run_tests.py` → 5/5.)

**Designed-for, deferred:**
- **Signatures.** Every tx carries a `signer` slot and authorization flows through a
  single `authorize(tx)` hook, so an ed25519 layer can drop in without changing the
  ledger. ⚠️ Until then, the hash-link makes the log tamper-*evident* (inconsistency is
  caught on replay) but **not rewrite-proof** against someone holding the whole log —
  that property needs signatures.
- Networking, multi-validator agreement, fees/gas, and on-chain maps (multi-account
  balances *inside* a contract) are not implemented.

## Run

```bash
python3 demo.py          # end-to-end token + contract demo
python3 run_tests.py     # test suite (5/5)
```

`nito.py` (the NitoScript interpreter, v0.2.1) is vendored here so the node is
self-contained; it tracks the upstream NitoScript repo.

## License

MIT — see [LICENSE](LICENSE). © 2026 ArisRhiannon
