"""A tiny end-to-end NitoChain demo: native Nito token + a NitoContract.

    python3 demo.py
"""
from nito import Nitos
from nitochain import NitoChain

WALLET = """chain Vault:
    state:
        balance = 0 nito
    block deposit(amount):
        balance = balance + amount
    block withdraw(amount):
        if balance >= amount:
            balance = balance - amount
        else:
            fail "Insufficient funds"
"""

chain = NitoChain()

# 1) Native token: mint Nito to accounts and transfer.
chain.mint("treasury", Nitos(1_000_00))          # 1,000 Nito (in Nitters)
chain.transfer("treasury", "alice", Nitos(150_00))   # 150 Nito
print("alice balance:   ", chain.balance("alice"))   # Ñ150
print("treasury balance:", chain.balance("treasury"))

# 2) Deploy a NitoContract and drive it with transactions.
addr = chain.deploy("Vault", WALLET)
print("deployed Vault at:", addr)
chain.call(addr, "deposit", [Nitos(100_00)])     # 100 Nito
chain.call(addr, "withdraw", [Nitos(30_00)])     # 30 Nito
print("vault state:     ", chain.contract_state(addr))   # balance = Ñ70

# 3) The whole ledger validates by replay — no mining, one node.
print("ledger root:     ", chain.root)
print("verify:          ", chain.verify())
print("txs in ledger:   ", len(chain.log))
