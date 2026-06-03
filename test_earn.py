"""Tests for the anti-forge earn protocol (NitoChain v0.2)."""
from earn import Instance, EarnLedger, attest, MESSAGES_PER_NITTER, log_root
from nito import NitoError


def msgs(author, n, channel="c1", start=0, prefix="m"):
    return [(channel, author, f"{prefix}{i}") for i in range(start, start + n)]


def test_corroborated_earn_mints():
    a, b = Instance(), Instance()
    recs = msgs("alice", 100)                         # alice really wrote 100 messages
    led = EarnLedger().add(attest(a, "c1:e0", recs)).add(attest(b, "c1:e0", recs))
    assert led.balance("alice").nitters == 2          # 100 // 50 = 2 Nitters
    print("ok E1 corroborated writing mints (100 msgs -> 2 Nitters)")


def test_lone_instance_does_not_finalize():
    a = Instance()
    led = EarnLedger().add(attest(a, "c1:e0", msgs("alice", 100)))
    assert led.balance("alice").nitters == 0          # no independent witness -> no mint
    print("ok E2 a lone instance can't self-mint (no quorum)")


def test_forged_counts_with_fake_log_rejected():
    a, b = Instance(), Instance()
    honest = msgs("alice", 100)
    led = EarnLedger().add(attest(a, "c1:e0", honest)).add(attest(b, "c1:e0", honest))
    # A forker just crafts the payload it wants — a million messages, its own fabricated
    # root — and signs it. Different (root, counts) than the honest pair -> isolated singleton.
    from earn import _payload
    forker = Instance()
    att = {"epoch": "c1:e0", "root": "deadbeef" * 8, "counts": {"mallory": 100_000_000}, "pubkey": forker.pubkey}
    att["sig"] = forker.sign(_payload(att["epoch"], att["root"], att["counts"]))
    led.add(att)
    assert led.balance("alice").nitters == 2          # truth stands
    assert led.balance("mallory").nitters == 0        # fabrication never finalizes
    print("ok E3 fabricated messages (own fake log) are rejected")


def test_forged_counts_reusing_honest_root_rejected():
    a, b = Instance(), Instance()
    honest = msgs("alice", 100)
    root = log_root(honest)
    led = EarnLedger().add(attest(a, "c1:e0", honest)).add(attest(b, "c1:e0", honest))
    # Forker copies the honest root but lies about counts -> different fingerprint -> isolated.
    forker = Instance()
    att = {"epoch": "c1:e0", "root": root, "counts": {"mallory": 1_000_000}, "pubkey": forker.pubkey}
    from earn import _payload
    att["sig"] = forker.sign(_payload(att["epoch"], att["root"], att["counts"]))
    led.add(att)
    assert led.balance("alice").nitters == 2
    assert led.balance("mallory").nitters == 0
    print("ok E4 reusing an honest root with fake counts is rejected")


def test_crdt_merge_converges_order_independent():
    a, b = Instance(), Instance()
    recs = msgs("alice", 150)
    n1 = EarnLedger().add(attest(a, "c1:e0", recs))    # node 1 only has a's view
    n2 = EarnLedger().add(attest(b, "c1:e0", recs))    # node 2 only has b's view
    assert n1.balance("alice").nitters == 0 and n2.balance("alice").nitters == 0  # not yet corroborated
    n1.merge(n2)
    n2.merge(EarnLedger().add(attest(a, "c1:e0", recs)))  # different merge order
    assert n1.balance("alice").nitters == 3 and n2.balance("alice").nitters == 3  # 150//50, both converge
    print("ok E5 gossip/merge converges (no central server), order-independent")


def test_bad_signature_rejected():
    a = Instance()
    att = attest(a, "c1:e0", msgs("alice", 100))
    att["counts"] = {"alice": 999}                     # tamper after signing
    try:
        EarnLedger().add(att); assert False
    except NitoError:
        pass
    print("ok E6 tampered attestation (bad signature) rejected")


def test_cumulative_across_epochs_no_remainder_loss():
    a, b = Instance(), Instance()
    led = EarnLedger()
    led.add(attest(a, "c1:e0", msgs("alice", 30, start=0))).add(attest(b, "c1:e0", msgs("alice", 30, start=0)))
    led.add(attest(a, "c1:e1", msgs("alice", 30, start=30))).add(attest(b, "c1:e1", msgs("alice", 30, start=30)))
    assert led.balance("alice").nitters == 1           # 30 + 30 = 60 -> 1 Nitter (remainder carried, not lost)
    print("ok E7 message counts accumulate across epochs (no remainder loss)")


def run():
    test_corroborated_earn_mints()
    test_lone_instance_does_not_finalize()
    test_forged_counts_with_fake_log_rejected()
    test_forged_counts_reusing_honest_root_rejected()
    test_crdt_merge_converges_order_independent()
    test_bad_signature_rejected()
    test_cumulative_across_epochs_no_remainder_loss()


if __name__ == "__main__":
    run()
    print("\nAll earn-protocol tests passed.")
