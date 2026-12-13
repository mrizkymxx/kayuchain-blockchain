"""Ledger (rantai blok): validasi blok, pembentukan blok, dan verifikasi ulang seluruh rantai."""
from __future__ import annotations

import copy
from typing import Any

from .block import Block, meets_difficulty, mine
from .crypto import KeyPair, verify
from .merkle import EMPTY_ROOT
from .state import State, TxError
from .tx import Transaction

ZERO_HASH = "0" * 64
DEFAULT_PARAMS = {"min_yield": "0.30", "max_yield": "1.00", "max_block_txs": 500}


class ChainError(Exception):
    def __init__(self, code: str, msg: str, index: int | None = None):
        self.code, self.msg, self.index = code, msg, index
        super().__init__(f"[{code}] blok #{index}: {msg}" if index is not None else f"[{code}] {msg}")


def make_config(validators: list[str], regulator: str, consensus: str = "poa", pow_bits: int = 16,
                genesis_time: int = 1_767_225_600, network: str = "KayuChain-Jepara", params: dict | None = None) -> dict[str, Any]:
    return {"network": network, "consensus": consensus, "pow_bits": pow_bits, "validators": list(validators),
            "regulator": regulator, "params": {**DEFAULT_PARAMS, **(params or {})}, "genesis_time": genesis_time}


def make_genesis(config: dict[str, Any]) -> Block:
    header = {"index": 0, "prev_hash": ZERO_HASH, "merkle_root": EMPTY_ROOT, "timestamp": config["genesis_time"],
              "validator": "genesis", "consensus": "genesis", "difficulty": 0, "nonce": 0, "tx_count": 0, "config": config}
    return Block(header, [])


class Blockchain:
    def __init__(self, config: dict[str, Any]):
        self.config = copy.deepcopy(config)
        self.blocks: list[Block] = [make_genesis(self.config)]
        self.state = State(self.config)

    # ---------------- properti ----------------
    @property
    def height(self) -> int:
        return len(self.blocks) - 1

    @property
    def head(self) -> Block:
        return self.blocks[-1]

    # ---------------- validasi ----------------
    def check_header(self, block: Block, prev: Block, consensus: bool = True) -> None:
        h = block.header
        i = h.get("index")
        if i != prev.index + 1:
            raise ChainError("BAD_INDEX", f"indeks {i} != {prev.index + 1}", i)
        if h.get("prev_hash") != prev.hash:
            raise ChainError("BROKEN_LINK", "prev_hash tidak cocok dengan hash blok sebelumnya", i)
        if h.get("tx_count") != len(block.txs):
            raise ChainError("BAD_TXCOUNT", "tx_count tidak cocok dengan isi blok", i)
        if h.get("merkle_root") != block.computed_merkle_root():
            raise ChainError("BAD_MERKLE", "merkle root tidak cocok dengan transaksi di blok", i)
        if h.get("timestamp", 0) < prev.header["timestamp"]:
            raise ChainError("BAD_TIME", "timestamp mundur", i)
        if not consensus:
            return
        cfg = self.config
        if h.get("consensus") != cfg["consensus"]:
            raise ChainError("BAD_CONSENSUS", "jenis konsensus blok tidak sesuai konfigurasi jaringan", i)
        if cfg["consensus"] == "poa":
            if h.get("validator") not in cfg["validators"]:
                raise ChainError("BAD_VALIDATOR", "penandatangan bukan validator resmi", i)
            if not block.sig or not verify(h["validator"], bytes.fromhex(block.hash), block.sig):
                raise ChainError("BAD_BLOCK_SIG", "tanda tangan validator tidak valid", i)
        else:
            if h.get("difficulty") != cfg["pow_bits"] or not meets_difficulty(block.hash, cfg["pow_bits"]):
                raise ChainError("BAD_POW", "bukti kerja tidak memenuhi kesulitan jaringan", i)

    def append_block(self, block: Block) -> None:
        """Validasi penuh lalu tambahkan. Atomik: bila gagal, state tidak berubah."""
        sp = self.state.savepoint()
        try:
            self.check_header(block, self.head)
            if len(block.txs) > self.config["params"]["max_block_txs"]:
                raise ChainError("BLOCK_TOO_BIG", "jumlah transaksi melebihi batas", block.index)
            seen: set[str] = set()
            ctx = {"height": block.index, "timestamp": block.header["timestamp"]}
            for tx in block.txs:
                if tx.tx_id in seen:
                    raise ChainError("DUP_TX", "transaksi ganda dalam satu blok", block.index)
                seen.add(tx.tx_id)
                try:
                    self.state.apply(tx, ctx)
                except TxError as e:
                    raise ChainError("TX_INVALID", f"{tx.type} ditolak: {e}", block.index)
        except ChainError:
            self.state.rollback(sp)
            raise
        self.state.commit()
        self.blocks.append(block)

    # ---------------- pembentukan blok ----------------
    def build_block(self, txs: list[Transaction], kp: KeyPair, timestamp: int) -> tuple[Block, list[tuple[Transaction, str]]]:
        """Pilih transaksi yang valid (berurutan), susun blok, tandatangani (PoA) atau tambang (PoW).
        State tidak diubah; blok harus di-`append_block`. Mengembalikan (blok, daftar transaksi ditolak)."""
        prev = self.head
        ts = max(timestamp, prev.header["timestamp"])
        ctx = {"height": prev.index + 1, "timestamp": ts}
        sp = self.state.savepoint()
        accepted: list[Transaction] = []
        rejected: list[tuple[Transaction, str]] = []
        limit = self.config["params"]["max_block_txs"]
        for tx in txs:
            if len(accepted) >= limit:
                break
            try:
                self.state.apply(tx, ctx)
                accepted.append(tx)
            except TxError as e:
                rejected.append((tx, str(e)))
        self.state.rollback(sp)
        from .merkle import merkle_root
        header = {"index": prev.index + 1, "prev_hash": prev.hash, "merkle_root": merkle_root([t.tx_id for t in accepted]),
                  "timestamp": ts, "validator": kp.public_hex, "consensus": self.config["consensus"],
                  "difficulty": self.config["pow_bits"] if self.config["consensus"] == "pow" else 0, "nonce": 0,
                  "tx_count": len(accepted)}
        block = Block(header, accepted)
        if self.config["consensus"] == "pow":
            mine(header, self.config["pow_bits"])
        else:
            block.sig = kp.sign(bytes.fromhex(block.hash))
        return block, rejected

    # ---------------- verifikasi ulang ----------------
    @staticmethod
    def verify_chain(blocks: list[Block], config: dict[str, Any], level: str = "full") -> dict[str, Any]:
        """Verifikasi rantai dari nol.
        level 'links'     : hanya tautan hash + merkle root
              'consensus' : + tanda tangan validator / bukti kerja
              'full'      : + tanda tangan transaksi + aturan bisnis (replay seluruh state)
        Mengembalikan {'ok', 'bad_index', 'code', 'msg', 'checked'}."""
        fresh = Blockchain(config)
        if not blocks or blocks[0].hash != fresh.blocks[0].hash:
            return {"ok": False, "bad_index": 0, "code": "BAD_GENESIS", "msg": "blok genesis tidak cocok dengan konfigurasi jaringan", "checked": 0}
        prev = blocks[0]
        for b in blocks[1:]:
            try:
                if level == "links":
                    fresh.check_header(b, prev, consensus=False)
                elif level == "consensus":
                    fresh.check_header(b, prev, consensus=True)
                else:
                    fresh.append_block(b)
            except ChainError as e:
                return {"ok": False, "bad_index": e.index, "code": e.code, "msg": e.msg, "checked": b.index}
            prev = b
        return {"ok": True, "bad_index": None, "code": "OK", "msg": "rantai valid", "checked": len(blocks) - 1}

    def verify_self(self, level: str = "full") -> dict[str, Any]:
        return Blockchain.verify_chain(self.blocks, self.config, level)

    # ---------------- serialisasi ----------------
    def to_dict(self) -> dict[str, Any]:
        return {"config": self.config, "blocks": [b.to_dict() for b in self.blocks]}

    @classmethod
    def from_blocks(cls, config: dict[str, Any], blocks: list[Block], replay: bool = True) -> "Blockchain":
        """Bangun ledger dari daftar blok. replay=True memvalidasi dan membangun state (melempar ChainError bila rusak)."""
        bc = cls(config)
        if not blocks or blocks[0].hash != bc.blocks[0].hash:
            raise ChainError("BAD_GENESIS", "blok genesis tidak cocok")
        if replay:
            for b in blocks[1:]:
                bc.append_block(b)
        else:
            bc.blocks = list(blocks)
        return bc

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Blockchain":
        return cls.from_blocks(d["config"], [Block.from_dict(b) for b in d["blocks"]])

    def clone(self) -> "Blockchain":
        return Blockchain.from_blocks(self.config, [Block.from_dict(b.to_dict()) for b in self.blocks], replay=True)
