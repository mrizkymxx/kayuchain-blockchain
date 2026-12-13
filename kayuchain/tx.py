"""Transaksi: satuan perubahan data pada ledger. Setiap transaksi ditandatangani oleh pengirimnya (Ed25519)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .crypto import KeyPair, hash_obj, verify

REGISTER_PARTICIPANT = "REGISTER_PARTICIPANT"
CREATE_LOT = "CREATE_LOT"
VERIFY_LOT = "VERIFY_LOT"
TRANSFER = "TRANSFER"
SPLIT_LOT = "SPLIT_LOT"
TRANSFORM = "TRANSFORM"
FLAG_LOT = "FLAG_LOT"

TX_TYPES = (REGISTER_PARTICIPANT, CREATE_LOT, VERIFY_LOT, TRANSFER, SPLIT_LOT, TRANSFORM, FLAG_LOT)


@dataclass
class Transaction:
    type: str
    sender: str            # kunci publik pengirim (hex)
    nonce: int             # urutan transaksi per pengirim (anti-replay)
    payload: dict[str, Any]
    timestamp: int
    sig: str = ""

    def body(self) -> dict[str, Any]:
        return {"type": self.type, "sender": self.sender, "nonce": self.nonce,
                "payload": self.payload, "timestamp": self.timestamp}

    @property
    def tx_id(self) -> str:
        # Tidak di-cache: setiap perubahan isi transaksi harus mengubah ID-nya.
        return hash_obj(self.body())

    def sign(self, kp: KeyPair) -> "Transaction":
        self.sig = kp.sign(bytes.fromhex(self.tx_id))
        return self

    def verify_sig(self) -> bool:
        return bool(self.sig) and verify(self.sender, bytes.fromhex(self.tx_id), self.sig)

    def to_dict(self) -> dict[str, Any]:
        d = self.body()
        d["sig"] = self.sig
        d["tx_id"] = self.tx_id
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Transaction":
        return cls(d["type"], d["sender"], d["nonce"], d["payload"], d["timestamp"], d.get("sig", ""))


def make_tx(kp: KeyPair, tx_type: str, nonce: int, payload: dict[str, Any], timestamp: int) -> Transaction:
    return Transaction(tx_type, kp.public_hex, nonce, payload, timestamp).sign(kp)
