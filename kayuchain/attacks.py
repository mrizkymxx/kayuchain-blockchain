"""Serangan terhadap ledger (untuk eksperimen/ujian): pengubahan data, rehash, tanda tangan ulang, penambangan ulang."""
from __future__ import annotations

import copy
import random
from typing import Any

from .block import Block, mine
from .crypto import KeyPair, sha256_hex
from .merkle import merkle_root
from . import tx as T

MUTATIONS = ("ubah_volume", "ubah_penerima", "ubah_hash_dokumen", "hapus_transaksi", "tukar_urutan", "ubah_waktu_blok", "ganti_validator")


def mutate(block: Block, kind: str, rng: random.Random, attacker_pub: str) -> bool:
    """Ubah isi `block` di tempat. True bila mutasi berhasil diterapkan (blok memiliki target yang sesuai)."""
    txs = block.txs
    if kind == "ubah_volume":
        c = [t for t in txs if t.type == T.CREATE_LOT]
        if not c:
            return False
        t = rng.choice(c)
        t.payload["volume_m3"] = "99.000"
    elif kind == "ubah_penerima":
        c = [t for t in txs if t.type == T.TRANSFER]
        if not c:
            return False
        rng.choice(c).payload["to"] = attacker_pub
    elif kind == "ubah_hash_dokumen":
        c = [t for t in txs if "doc_hash" in t.payload]
        if not c:
            return False
        rng.choice(c).payload["doc_hash"] = sha256_hex(b"dokumen-palsu")
    elif kind == "hapus_transaksi":
        if len(txs) < 2:
            return False
        txs.pop(rng.randrange(len(txs)))
    elif kind == "tukar_urutan":
        if len(txs) < 2:
            return False
        i, j = rng.sample(range(len(txs)), 2)
        txs[i], txs[j] = txs[j], txs[i]
    elif kind == "ubah_waktu_blok":
        block.header["timestamp"] += 3600
    elif kind == "ganti_validator":
        block.header["validator"] = attacker_pub
    else:
        raise ValueError(kind)
    return True


def rehash_from(blocks: list[Block], k: int) -> None:
    """Penyerang menghitung ulang merkle root blok k dan semua tautan prev_hash sesudahnya."""
    for i in range(k, len(blocks)):
        b = blocks[i]
        b.header["merkle_root"] = merkle_root(b.tx_ids())
        b.header["tx_count"] = len(b.txs)
        if i > 0:
            b.header["prev_hash"] = blocks[i - 1].hash


def resign_from(blocks: list[Block], k: int, key: KeyPair) -> None:
    """Rehash + tandatangani ulang setiap blok dengan `key` (kunci penyerang atau validator yang dibobol)."""
    for i in range(k, len(blocks)):
        b = blocks[i]
        b.header["merkle_root"] = merkle_root(b.tx_ids())
        b.header["tx_count"] = len(b.txs)
        b.header["prev_hash"] = blocks[i - 1].hash
        b.header["validator"] = key.public_hex
        b.sig = key.sign(bytes.fromhex(b.hash))


def remine_from(blocks: list[Block], k: int, bits: int) -> int:
    """Rehash + tambang ulang bukti kerja untuk blok k..akhir. Mengembalikan total percobaan hash."""
    attempts = 0
    for i in range(k, len(blocks)):
        b = blocks[i]
        b.header["merkle_root"] = merkle_root(b.tx_ids())
        b.header["tx_count"] = len(b.txs)
        b.header["prev_hash"] = blocks[i - 1].hash
        attempts += mine(b.header, bits)
    return attempts


def clone_blocks(blocks: list[Block]) -> list[Block]:
    return [copy.deepcopy(b) for b in blocks]
