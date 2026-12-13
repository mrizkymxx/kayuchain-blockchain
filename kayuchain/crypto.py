"""Primitif kriptografi: hash SHA-256, serialisasi kanonik, dan tanda tangan digital Ed25519."""
from __future__ import annotations

import hashlib
import json
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey


def canonical(obj: Any) -> bytes:
    """JSON kanonik (kunci terurut, tanpa spasi) agar hash identik di semua node."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def hash_obj(obj: Any) -> str:
    return sha256_hex(canonical(obj))


class KeyPair:
    """Pasangan kunci Ed25519. `from_seed` memberi kunci deterministik untuk simulasi/demo."""

    def __init__(self, private: Ed25519PrivateKey):
        self._private = private
        self.public_hex = private.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        ).hex()

    @classmethod
    def generate(cls) -> "KeyPair":
        return cls(Ed25519PrivateKey.generate())

    @classmethod
    def from_seed(cls, seed: str) -> "KeyPair":
        return cls(Ed25519PrivateKey.from_private_bytes(hashlib.sha256(seed.encode("utf-8")).digest()))

    def sign(self, message: bytes) -> str:
        return self._private.sign(message).hex()


def verify(public_hex: str, message: bytes, signature_hex: str) -> bool:
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_hex)).verify(bytes.fromhex(signature_hex), message)
        return True
    except (InvalidSignature, ValueError):
        return False


def short(h: str, n: int = 8) -> str:
    return h[:n] + "…" if len(h) > n else h
