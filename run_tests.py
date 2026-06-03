"""NitoChain reference-node tests — everything verified by deterministic replay."""
import os
import tempfile

from nito import Nitos, NitoError
from nitochain import NitoChain

COUNTER = """chain Counter:
    state:
        n = 0
    block tick():
        n = n + 1
"""


def test_native_token_mint_and_transfer():
    c = NitoChain()
    c.mint("alice", 100 * 1)           # 100 Nitters... use Nitos for clarity below
    c.mint("alice", Nitos(10000))      # +100 Nito
    c.transfer("alice", "bob", Nitos(2500))   # 25 Nito
    assert c.balance("bob").nitters == 2500
    assert c.balance("alice").nitters == 100 + 10000 - 2500
    print("ok 1 native Nito token: mint + transfer")


def test_transfer_insufficient_is_rejected_and_atomic():
    c = NitoChain()
    c.mint("alice", Nitos(1000))
    before = c.root
    log_len = len(c.log)
    try:
        c.transfer("alice", "bob", Nitos(5000))
        assert False, "should reject overdraft"
    except NitoError:
        pass
    assert c.root == before and len(c.log) == log_len, "rejected tx must not touch the ledger"
    print("ok 2 overdraft rejected; ledger unchanged (atomic)")


def test_deploy_and_call_contract():
    c = NitoChain()
    addr = c.deploy("Counter", COUNTER)
    c.call(addr, "tick")
    c.call(addr, "tick")
    assert c.contract_state(addr)["n"] == 2
    print("ok 3 deploy NitoContract + call transitions")


def test_verify_by_replay_and_tamper():
    c = NitoChain()
    c.mint("alice", Nitos(10000))
    addr = c.deploy("Counter", COUNTER)
    c.call(addr, "tick")
    c.transfer("alice", "bob", Nitos(3000))
    assert c.verify() is True
    # Tamper a logged amount but keep the stored head root -> replay diverges.
    c.log[0]["amount"] = 999999
    assert c.verify() is False
    print("ok 4 verify-by-replay holds; tampering the log is detected")


def test_persistence_roundtrip():
    c = NitoChain()
    c.mint("alice", Nitos(5000))
    addr = c.deploy("Counter", COUNTER)
    c.call(addr, "tick"); c.call(addr, "tick"); c.call(addr, "tick")
    root = c.root
    fd, path = tempfile.mkstemp(suffix=".nitochain.json")
    os.close(fd)
    try:
        c.save(path)
        loaded = NitoChain.load(path)          # state recomputed by replay
        assert loaded.root == root
        assert loaded.verify() is True
        assert loaded.contract_state(addr)["n"] == 3
        assert loaded.balance("alice").nitters == 5000
    finally:
        os.remove(path)
    print("ok 5 persistence round-trip (state recomputed from the tx log)")


if __name__ == "__main__":
    test_native_token_mint_and_transfer()
    test_transfer_insufficient_is_rejected_and_atomic()
    test_deploy_and_call_contract()
    test_verify_by_replay_and_tamper()
    test_persistence_roundtrip()
    import test_earn
    test_earn.run()
    print("\nAll NitoChain tests passed.")
