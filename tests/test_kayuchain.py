import json
import random
import unittest

from kayuchain import tx as T
from kayuchain.attacks import clone_blocks, mutate, rehash_from, remine_from, resign_from
from kayuchain.block import meets_difficulty
from kayuchain.chain import Blockchain, ChainError
from kayuchain.crypto import KeyPair, canonical, sha256_hex, verify
from kayuchain.merkle import merkle_proof, merkle_root, verify_proof
from kayuchain.scenario import attack_suite, build_world, expiry_case, run_main_flow
from kayuchain.synthetic import build_synthetic
from kayuchain.trace import trace, verify_document


class TestCrypto(unittest.TestCase):
    def test_canonical_order_independent(self):
        self.assertEqual(canonical({"b": 1, "a": [1, 2]}), canonical({"a": [1, 2], "b": 1}))

    def test_signature_roundtrip_and_tamper(self):
        kp = KeyPair.from_seed("x")
        sig = kp.sign(b"pesan")
        self.assertTrue(verify(kp.public_hex, b"pesan", sig))
        self.assertFalse(verify(kp.public_hex, b"pesan!", sig))
        self.assertFalse(verify(KeyPair.from_seed("y").public_hex, b"pesan", sig))
        self.assertFalse(verify(kp.public_hex, b"pesan", "zz"))

    def test_merkle_proofs(self):
        for n in (1, 2, 3, 7, 8, 33):
            leaves = [sha256_hex(str(i).encode()) for i in range(n)]
            root = merkle_root(leaves)
            for i in range(n):
                self.assertTrue(verify_proof(leaves[i], merkle_proof(leaves, i), root))
            self.assertFalse(verify_proof(sha256_hex(b"palsu"), merkle_proof(leaves, 0), root))


class TestMainFlow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = build_world()
        cls.ids = run_main_flow(cls.w)

    def test_all_nodes_agree_and_valid(self):
        heads = self.w.net.heads()
        self.assertEqual(len({h["head"] for h in heads}), 1)
        self.assertTrue(all(h["valid"] for h in heads))

    def test_ownership_and_status(self):
        s = self.w.state
        self.assertEqual(s.lots[self.ids["produk"]]["owner"], self.w.pub("buyer"))
        self.assertEqual(s.lots[self.ids["jati"]]["status"], "CONSUMED")
        self.assertEqual(s.lots[self.ids["mahoni"]]["status"], "SPLIT")

    def test_volume_conservation(self):
        s = self.w.state
        p = s.lots[self.ids["produk"]]
        total = sum(float(s.lots[i]["volume_m3"]) for i in p["parents"])
        self.assertLessEqual(float(p["volume_m3"]), total)

    def test_trace_reaches_both_origins(self):
        r = trace(self.w.state, self.ids["produk"], self.w.net.clock)
        self.assertTrue(r["checks"]["lolos"])
        self.assertEqual(len(r["checks"]["asal"]), 2)

    def test_document_hash_check(self):
        lot = self.ids["jati"]
        doc_hash = self.w.state.lots[lot]["docs"][0]["hash"]
        self.assertTrue(verify_document(self.w.state, lot, self.w.docs[doc_hash])["cocok"])
        self.assertFalse(verify_document(self.w.state, lot, self.w.docs[doc_hash] + b" diubah")["cocok"])

    def test_serialization_roundtrip(self):
        d = json.loads(json.dumps(self.w.ref.chain.to_dict()))
        again = Blockchain.from_dict(d)
        self.assertEqual(again.head.hash, self.w.ref.chain.head.hash)
        self.assertEqual(again.state.snapshot()["lots"], self.w.state.snapshot()["lots"])

    def test_state_equals_replay(self):
        fresh = Blockchain.from_blocks(self.w.ref.chain.config, clone_blocks(self.w.ref.chain.blocks))
        self.assertEqual(fresh.state.snapshot(), self.w.state.snapshot())


class TestAttackSuite(unittest.TestCase):
    def test_every_violation_is_rejected_with_expected_code(self):
        w = build_world()
        ids = run_main_flow(w)
        rows = attack_suite(w, ids) + [expiry_case()]
        self.assertEqual(len(rows), 16)
        bad = [r for r in rows if not r["lolos"]]
        self.assertEqual(bad, [], bad)

    def test_rejected_tx_do_not_change_state(self):
        w = build_world()
        ids = run_main_flow(w)
        before = json.dumps(w.state.snapshot(), sort_keys=True, default=str)
        t = w.tx("kth", T.TRANSFER, {"lot_id": ids["jati"], "to": w.pub("buyer")})
        self.assertIsNotNone(w.probe(t))
        self.assertEqual(before, json.dumps(w.state.snapshot(), sort_keys=True, default=str))


class TestTamper(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.net, cls.keys = build_synthetic(12, 3)
        cls.chain = cls.net.nodes[0].chain

    def test_clean_chain_valid_at_all_levels(self):
        for lvl in ("links", "consensus", "full"):
            self.assertTrue(Blockchain.verify_chain(self.chain.blocks, self.chain.config, lvl)["ok"])

    def test_naive_edit_detected_by_hash_links(self):
        bl = clone_blocks(self.chain.blocks)
        self.assertTrue(mutate(bl[5], "ubah_volume", random.Random(1), "a" * 64))
        r = Blockchain.verify_chain(bl, self.chain.config, "links")
        self.assertEqual((r["ok"], r["bad_index"]), (False, 5))

    def test_rehash_defeats_links_but_not_signatures(self):
        bl = clone_blocks(self.chain.blocks)
        mutate(bl[5], "ubah_volume", random.Random(1), "a" * 64)
        rehash_from(bl, 5)
        self.assertTrue(Blockchain.verify_chain(bl, self.chain.config, "links")["ok"])
        self.assertEqual(Blockchain.verify_chain(bl, self.chain.config, "consensus")["code"], "BAD_BLOCK_SIG")

    def test_outsider_resign_rejected(self):
        bl = clone_blocks(self.chain.blocks)
        mutate(bl[5], "ubah_penerima", random.Random(1), "a" * 64)
        resign_from(bl, 5, KeyPair.from_seed("penyerang"))
        self.assertEqual(Blockchain.verify_chain(bl, self.chain.config, "consensus")["code"], "BAD_VALIDATOR")

    def test_compromised_validator_passes_consensus_but_not_tx_signatures(self):
        bl = clone_blocks(self.chain.blocks)
        mutate(bl[5], "ubah_penerima", random.Random(1), "a" * 64)
        resign_from(bl, 5, self.net.validator_keys[0])
        self.assertTrue(Blockchain.verify_chain(bl, self.chain.config, "consensus")["ok"])
        self.assertFalse(Blockchain.verify_chain(bl, self.chain.config, "full")["ok"])

    def test_genesis_swap_detected(self):
        bl = clone_blocks(self.chain.blocks)
        bl[0].header["config"]["params"]["max_yield"] = "5.00"
        self.assertEqual(Blockchain.verify_chain(bl, self.chain.config, "links")["code"], "BAD_GENESIS")


class TestNetwork(unittest.TestCase):
    def test_tampered_node_detected_and_healed(self):
        w = build_world()
        run_main_flow(w)
        victim = w.net.nodes[3]
        target = next(b for b in victim.chain.blocks if any(t.type == T.TRANSFER for t in b.txs))
        self.assertTrue(mutate(target, "ubah_penerima", random.Random(0), "b" * 64))
        self.assertFalse(victim.integrity()["ok"])
        honest = {n.chain.head.hash for n in w.net.nodes[:3]}
        self.assertEqual(len(honest), 1)
        self.assertTrue(w.net.sync(victim))
        self.assertTrue(victim.integrity()["ok"])
        self.assertEqual(victim.chain.head.hash, honest.pop())

    def test_block_from_unauthorised_signer_rejected_by_peers(self):
        w = build_world()
        run_main_flow(w)
        node = w.net.nodes[0]
        evil = KeyPair.from_seed("evil")
        block, _ = node.chain.build_block([], evil, w.net.clock + 30)
        with self.assertRaises(ChainError) as cm:
            w.net.nodes[1].chain.append_block(block)
        self.assertEqual(cm.exception.code, "BAD_VALIDATOR")

    def test_offline_validator_skipped(self):
        w = build_world()
        w.net.nodes[1].online = False
        run_main_flow(w)
        self.assertGreater(w.net.nodes[0].chain.height, 5)


class TestPoW(unittest.TestCase):
    def test_pow_chain_and_remine_cost(self):
        net, _ = build_synthetic(6, 2, consensus="pow", pow_bits=10)
        ch = net.nodes[0].chain
        self.assertTrue(ch.verify_self()["ok"])
        self.assertTrue(all(meets_difficulty(b.hash, 10) for b in ch.blocks[1:]))
        bl = clone_blocks(ch.blocks)
        mutate(bl[2], "ubah_penerima", random.Random(0), "a" * 64)
        rehash_from(bl, 2)
        self.assertEqual(Blockchain.verify_chain(bl, ch.config, "consensus")["code"], "BAD_POW")
        attempts = remine_from(bl, 2, 10)
        self.assertGreater(attempts, 0)
        self.assertTrue(Blockchain.verify_chain(bl, ch.config, "consensus")["ok"])


if __name__ == "__main__":
    unittest.main()
