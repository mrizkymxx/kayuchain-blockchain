"""Simulasi jaringan peer-to-peer: beberapa node, mempool, siaran transaksi/blok, dan sinkronisasi."""
from __future__ import annotations

import copy
from typing import Any

from .block import Block
from .chain import Blockchain, ChainError, make_config
from .crypto import KeyPair
from .tx import Transaction


class Node:
    def __init__(self, name: str, config: dict[str, Any], key: KeyPair | None = None):
        self.name = name
        self.key = key              # hanya node validator yang memegang kunci penandatangan blok
        self.chain = Blockchain(config)
        self.mempool: list[Transaction] = []
        self._seen: set[str] = set()
        self.online = True

    def receive_tx(self, tx: Transaction) -> bool:
        if not self.online or not tx.verify_sig():
            return False
        tid = tx.tx_id
        if tid in self._seen:
            return False
        self._seen.add(tid)
        self.mempool.append(tx)
        return True

    def drop(self, ids: set[str]) -> None:
        self.mempool = [t for t in self.mempool if t.tx_id not in ids]
        self._seen = {t.tx_id for t in self.mempool}

    def integrity(self, level: str = "full") -> dict[str, Any]:
        return self.chain.verify_self(level)


class Network:
    def __init__(self, n_nodes: int = 4, n_validators: int = 3, consensus: str = "poa", pow_bits: int = 16,
                 regulator: KeyPair | None = None, params: dict | None = None):
        self.regulator = regulator or KeyPair.from_seed("kayuchain-regulator")
        self.validator_keys = [KeyPair.from_seed(f"kayuchain-validator-{i}") for i in range(n_validators)]
        self.config = make_config([k.public_hex for k in self.validator_keys], self.regulator.public_hex,
                                  consensus=consensus, pow_bits=pow_bits, params=params)
        self.nodes: list[Node] = []
        for i in range(n_nodes):
            key = self.validator_keys[i] if i < n_validators else None
            self.nodes.append(Node(f"node-{i + 1}", self.config, key))
        self.clock = self.config["genesis_time"] + 60
        self.log: list[str] = []

    # ---------------- util ----------------
    def tick(self, seconds: int = 30) -> int:
        self.clock += seconds
        return self.clock

    @property
    def validators(self) -> list[Node]:
        return [n for n in self.nodes if n.key is not None]

    def node(self, name_or_idx: str | int) -> Node:
        if isinstance(name_or_idx, int):
            return self.nodes[name_or_idx]
        return next(n for n in self.nodes if n.name == name_or_idx)

    # ---------------- transaksi & blok ----------------
    def submit(self, tx: Transaction) -> int:
        """Siarkan transaksi ke seluruh node online. Mengembalikan jumlah node yang menerima."""
        return sum(n.receive_tx(tx) for n in self.nodes)

    def produce_block(self, timestamp: int | None = None) -> tuple[Block | None, list[tuple[Transaction, str]]]:
        """Validator giliran berikutnya (round-robin) membentuk blok dan menyiarkannya."""
        ref = max(self.nodes, key=lambda n: (n.online, n.chain.height))
        height = ref.chain.height
        online_vals = [v for v in self.validators if v.online]
        if not online_vals:
            return None, []
        order = self.validators
        proposer = None
        for k in range(len(order)):
            cand = order[(height + 1 + k) % len(order)]
            if cand.online:
                proposer = cand
                break
        assert proposer is not None
        if proposer.chain.height < height:
            self.sync(proposer)
        ts = timestamp or self.tick(30)
        block, rejected = proposer.chain.build_block(list(proposer.mempool), proposer.key, ts)
        if not block.txs:  # tidak ada transaksi valid: jangan buat blok kosong, cukup buang transaksi yang ditolak
            dropped = {t.tx_id for t, _ in rejected}
            for n in self.nodes:
                n.drop(dropped)
            return None, rejected
        proposer.chain.append_block(block)
        self.log.append(f"{proposer.name} membentuk blok #{block.index} ({len(block.txs)} tx)")
        for n in self.nodes:
            if n is proposer or not n.online:
                continue
            try:
                n.chain.append_block(copy.deepcopy(block))
            except ChainError as e:
                self.log.append(f"{n.name} menolak blok #{block.index}: {e.code}; sinkronisasi")
                self.sync(n)
        included = {t.tx_id for t in block.txs} | {t.tx_id for t, _ in rejected}
        for n in self.nodes:
            n.drop(included)
        return block, rejected

    # ---------------- sinkronisasi / pemulihan ----------------
    def sync(self, node: Node) -> bool:
        """Ganti rantai node dengan rantai valid terpanjang dari peer. True bila rantai node diganti."""
        mine_ok = node.integrity()["ok"]
        best: Node | None = None
        for p in self.nodes:
            if p is node or not p.online or not p.integrity()["ok"]:
                continue
            if best is None or p.chain.height > best.chain.height:
                best = p
        if best is None:
            return False
        if mine_ok and best.chain.height <= node.chain.height:
            return False
        node.chain = best.chain.clone()
        self.log.append(f"{node.name} sinkron dari {best.name} (tinggi {node.chain.height})")
        return True

    def heads(self) -> list[dict[str, Any]]:
        out = []
        for n in self.nodes:
            rep = n.integrity()
            out.append({"node": n.name, "validator": n.key is not None, "online": n.online, "height": n.chain.height,
                        "head": n.chain.head.hash, "valid": rep["ok"], "bad_index": rep["bad_index"], "code": rep["code"],
                        "mempool": len(n.mempool)})
        return out
