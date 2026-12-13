"""Struktur blok, hash blok, dan bukti kerja (PoW) opsional."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .crypto import hash_obj
from .merkle import merkle_root
from .tx import Transaction


@dataclass
class Block:
    header: dict[str, Any]
    txs: list[Transaction]
    sig: str = ""  # tanda tangan validator atas hash blok (konsensus PoA)

    @property
    def hash(self) -> str:
        return hash_obj(self.header)

    @property
    def index(self) -> int:
        return self.header["index"]

    def tx_ids(self) -> list[str]:
        return [t.tx_id for t in self.txs]

    def computed_merkle_root(self) -> str:
        return merkle_root(self.tx_ids())

    def to_dict(self) -> dict[str, Any]:
        return {"header": self.header, "hash": self.hash, "sig": self.sig, "txs": [t.to_dict() for t in self.txs]}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Block":
        return cls(dict(d["header"]), [Transaction.from_dict(t) for t in d["txs"]], d.get("sig", ""))


def meets_difficulty(block_hash: str, bits: int) -> bool:
    """Hash memenuhi target bila `bits` bit paling signifikan bernilai nol."""
    return bits <= 0 or int(block_hash, 16) >> (256 - bits) == 0


def mine(header: dict[str, Any], bits: int) -> int:
    """Cari nonce sehingga hash header memenuhi kesulitan. Mengembalikan jumlah percobaan."""
    n = 0
    while True:
        header["nonce"] = n
        if meets_difficulty(hash_obj(header), bits):
            return n + 1
        n += 1
