"""NitoChain — a lightweight, proof-of-work-free ledger for NitoScript.

Design (and honest scope):

- Native token: **Nito** (1 Nito = 100 Nitters). Accounts hold Nitter balances.
- **NitoContracts** are NitoScript `chain` definitions, executed deterministically
  by nito.py's NitoSupremeExecutor.
- The ledger is an ordered, hash-linked log of transactions. Integrity comes from
  *deterministic replay + SHA-256 hash-linking* — NOT proof-of-work — so a single
  validator can verify the entire chain in O(history), at ~one hash per tx.
- Persistence stores only the genesis + transaction log. All balances, contract
  state and roots are RECOMPUTED by replay on load, so a doctored state file
  cannot lie about the outcome.

Deferred (designed-for, not implemented): real signatures (ed25519), networking,
multi-validator agreement, fees/gas. Every tx carries an optional `signer` slot and
authorization flows through a single `authorize()` hook so the crypto can drop in
later without changing the ledger. Note: without signatures, the hash-link makes the
log tamper-*evident* (inconsistency is detected on replay) but not rewrite-proof
against a party who holds the whole log — that property needs the signature layer.
"""
import hashlib
import json
from typing import Any, Dict, List, Optional

from nito import Interpreter, Nitos, NITTERS_PER_NITO, ChainTemplate, NitoError, _canonical

GENESIS = "NITOCHAIN::GENESIS::v1"


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def to_nitters(amount: Any) -> int:
    """Accept a Nitos value or a plain integer count of Nitters."""
    if isinstance(amount, Nitos):
        return amount.nitters
    if isinstance(amount, int):
        return amount
    raise NitoError("amount must be a Nito value (Nitos) or an integer of Nitters.")


def _encode_arg(a: Any) -> Any:
    if isinstance(a, Nitos):
        return {"_nitos": a.nitters}
    if isinstance(a, (int, float, str, bool)):
        return a
    raise NitoError(f"unsupported contract argument: {a!r}")


def _decode_arg(a: Any) -> Any:
    if isinstance(a, dict) and "_nitos" in a:
        return Nitos(int(a["_nitos"]))
    return a


class NitoChain:
    def __init__(self, authorize=None):
        self.accounts: Dict[str, int] = {}          # address -> Nitter balance
        self.contracts: Dict[str, dict] = {}         # address -> {name, source, instance}
        self.log: List[dict] = []                    # ordered, applied transactions
        self.root = _sha(GENESIS)
        # authorize(tx) -> bool. Default: open (signature layer is deferred).
        self.authorize = authorize or (lambda tx: True)

    # ---- ledger mechanics -------------------------------------------------
    def _snapshot(self) -> dict:
        return {
            "accounts": dict(sorted(self.accounts.items())),
            "contracts": {a: c["instance"].root for a, c in sorted(self.contracts.items())},
        }

    def _apply(self, tx: dict) -> None:
        t = tx["type"]
        if t == "mint":
            self.accounts[tx["to"]] = self.accounts.get(tx["to"], 0) + int(tx["amount"])
        elif t == "transfer":
            frm, to, amt = tx["from"], tx["to"], int(tx["amount"])
            if self.accounts.get(frm, 0) < amt:
                raise NitoError(f"account '{frm}' has insufficient Nito.")
            self.accounts[frm] -= amt
            self.accounts[to] = self.accounts.get(to, 0) + amt
        elif t == "deploy":
            interp = Interpreter()
            interp.run(tx["source"])
            tmpl = interp.global_env.get(tx["name"])
            if not isinstance(tmpl, ChainTemplate):
                raise NitoError(f"source does not define a chain named '{tx['name']}'.")
            self.contracts[tx["address"]] = {"name": tx["name"], "source": tx["source"], "instance": tmpl.instantiate()}
        elif t == "call":
            c = self.contracts.get(tx["address"])
            if c is None:
                raise NitoError(f"no contract deployed at '{tx['address']}'.")
            c["instance"].apply_transition(tx["action"], [_decode_arg(a) for a in tx["args"]])
        else:
            raise NitoError(f"unknown transaction type '{t}'.")

    def _commit(self, tx: dict) -> str:
        if not self.authorize(tx):
            raise NitoError("transaction not authorized.")
        self._apply(tx)                       # raises -> nothing is logged (atomic)
        self.root = _sha(self.root + "::" + _canonical(tx) + "::" + _canonical(self._snapshot()))
        self.log.append(tx)
        return self.root

    # ---- public API -------------------------------------------------------
    def mint(self, to: str, amount: Any, signer: Optional[str] = None) -> str:
        return self._commit({"type": "mint", "to": to, "amount": to_nitters(amount), "signer": signer})

    def transfer(self, frm: str, to: str, amount: Any, signer: Optional[str] = None) -> str:
        return self._commit({"type": "transfer", "from": frm, "to": to, "amount": to_nitters(amount), "signer": signer or frm})

    def deploy(self, name: str, source: str, signer: Optional[str] = None) -> str:
        address = "nc1" + _sha(source)[:40]
        self._commit({"type": "deploy", "address": address, "name": name, "source": source, "signer": signer})
        return address

    def call(self, address: str, action: str, args: Optional[list] = None, signer: Optional[str] = None) -> str:
        return self._commit({"type": "call", "address": address, "action": action,
                             "args": [_encode_arg(a) for a in (args or [])], "signer": signer})

    def balance(self, address: str) -> Nitos:
        return Nitos(self.accounts.get(address, 0))

    def contract_state(self, address: str) -> dict:
        return dict(self.contracts[address]["instance"].state)

    # ---- verification & persistence --------------------------------------
    def verify(self) -> bool:
        """Re-execute the whole ledger from genesis and confirm the head root.
        A single validator runs this; cost is one deterministic apply + hash per tx."""
        try:
            return NitoChain.replay(self.log).root == self.root
        except NitoError:
            return False

    @staticmethod
    def replay(log: List[dict]) -> "NitoChain":
        chain = NitoChain()
        for tx in log:
            chain._commit(dict(tx))
        return chain

    def save(self, path: str) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"genesis": GENESIS, "log": self.log}, f, indent=2)

    @staticmethod
    def load(path: str) -> "NitoChain":
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return NitoChain.replay(data["log"])   # state & roots are recomputed, never trusted
