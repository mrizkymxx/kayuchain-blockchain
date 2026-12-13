"""Merkle tree: ringkasan seluruh transaksi dalam satu blok menjadi satu hash (merkle root)."""
from __future__ import annotations

from .crypto import sha256_hex

EMPTY_ROOT = sha256_hex(b"")


def _pair(a: str, b: str) -> str:
    return sha256_hex(bytes.fromhex(a) + bytes.fromhex(b))


def merkle_root(leaves: list[str]) -> str:
    """Leaf = tx_id (hex). Jumlah ganjil: simpul terakhir diduplikasi."""
    if not leaves:
        return EMPTY_ROOT
    level = list(leaves)
    while len(level) > 1:
        if len(level) % 2:
            level.append(level[-1])
        level = [_pair(level[i], level[i + 1]) for i in range(0, len(level), 2)]
    return level[0]


def merkle_proof(leaves: list[str], index: int) -> list[tuple[str, str]]:
    """Bukti keanggotaan: daftar (hash saudara, posisi 'L'/'R'). Ukuran O(log n)."""
    level = list(leaves)
    proof: list[tuple[str, str]] = []
    while len(level) > 1:
        if len(level) % 2:
            level.append(level[-1])
        sib = index ^ 1
        proof.append((level[sib], "L" if sib < index else "R"))
        level = [_pair(level[i], level[i + 1]) for i in range(0, len(level), 2)]
        index //= 2
    return proof


def verify_proof(leaf: str, proof: list[tuple[str, str]], root: str) -> bool:
    h = leaf
    for sib, side in proof:
        h = _pair(sib, h) if side == "L" else _pair(h, sib)
    return h == root
