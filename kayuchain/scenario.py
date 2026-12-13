"""Skenario studi kasus: rantai pasok kayu dan mebel Jepara (data simulasi) + rangkaian uji serangan."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from . import tx as T
from .crypto import KeyPair, sha256_hex
from .network import Network
from .trace import trace
from .tx import Transaction, make_tx

DAY = 86400


def fake_doc(title: str, ref: str) -> bytes:
    """Dokumen simulasi (pengganti PDF S-Legal/DKP/V-Legal). Hanya hash-nya yang masuk ledger."""
    return f"{title}\nNomor: {ref}\n(DOKUMEN SIMULASI UNTUK PROTOTIPE AKADEMIK)\n".encode()


@dataclass
class World:
    net: Network
    actors: dict[str, KeyPair] = field(default_factory=dict)
    docs: dict[str, bytes] = field(default_factory=dict)

    @property
    def ref(self):
        return max(self.net.nodes, key=lambda n: (n.online, n.chain.height))

    @property
    def state(self):
        return self.ref.chain.state

    def pub(self, who: str) -> str:
        return self.actors[who].public_hex

    def next_nonce(self, pub: str) -> int:
        pending = sum(1 for t in self.ref.mempool if t.sender == pub)
        return self.state.nonces.get(pub, 0) + pending

    def tx(self, who: str, kind: str, payload: dict[str, Any], kp: KeyPair | None = None) -> Transaction:
        k = kp or self.actors[who]
        return make_tx(k, kind, self.next_nonce(k.public_hex), payload, self.net.clock)

    def send(self, who: str, kind: str, payload: dict[str, Any]) -> Transaction:
        t = self.tx(who, kind, payload)
        self.net.submit(t)
        return t

    def doc(self, title: str, ref: str) -> str:
        content = fake_doc(title, ref)
        h = sha256_hex(content)
        self.docs[h] = content
        return h

    def block(self):
        return self.net.produce_block()

    def probe(self, t: Transaction) -> str | None:
        """Uji tanpa mengubah ledger: kembalikan None bila akan diterima, atau pesan penolakan."""
        _, rej = self.ref.chain.build_block([t], self.net.validators[0].key, self.net.clock)
        return rej[0][1] if rej else None


ACTORS = [
    ("regulator", None, "Regulator"),
    ("kth", "SUPPLIER", "KTH Mekar Sari (simulasi)"),
    ("koperasi", "SUPPLIER", "Koperasi Kayu Rakyat (simulasi)"),
    ("ikm", "MANUFACTURER", "IKM Mebel Ukir Jepara (simulasi)"),
    ("lvlk", "AUDITOR", "LVLK Mitra Legalitas (simulasi)"),
    ("buyer", "BUYER", "Eksportir Mebel Nusantara (simulasi)"),
]


def build_world(consensus: str = "poa", pow_bits: int = 12, n_nodes: int = 4, n_validators: int = 3) -> World:
    net = Network(n_nodes=n_nodes, n_validators=n_validators, consensus=consensus, pow_bits=pow_bits)
    w = World(net)
    w.actors["regulator"] = net.regulator
    for key, role, name in ACTORS[1:]:
        w.actors[key] = KeyPair.from_seed(f"kayuchain-actor-{key}")
    return w


def run_main_flow(w: World) -> dict[str, Any]:
    """Alur utama: pendaftaran -> lot kayu -> verifikasi -> pemecahan/pemindahan -> produksi -> V-Legal -> penjualan."""
    out: dict[str, Any] = {}
    net = w.net
    for key, role, name in ACTORS[1:]:
        w.send("regulator", T.REGISTER_PARTICIPANT, {"pub": w.pub(key), "role": role, "name": name})
    w.block()

    origin1 = {"desa": "Sukamaju", "kecamatan": "Batealit", "kabupaten": "Jepara", "lat": -6.62, "lon": 110.74}
    origin2 = {"desa": "Karanganyar", "kecamatan": "Mayong", "kabupaten": "Jepara", "lat": -6.68, "lon": 110.77}
    t1 = w.send("kth", T.CREATE_LOT, {"species": "Jati (Tectona grandis)", "volume_m3": "12.500", "origin": origin1,
                                       "doc_type": "SDoC Hutan Hak", "doc_hash": w.doc("Deklarasi Kesesuaian Pemasok (SDoC)", "SDOC-001")})
    t2 = w.send("koperasi", T.CREATE_LOT, {"species": "Mahoni (Swietenia macrophylla)", "volume_m3": "8.000", "origin": origin2,
                                            "doc_type": "SDoC Hutan Hak", "doc_hash": w.doc("Deklarasi Kesesuaian Pemasok (SDoC)", "SDOC-002")})
    w.block()
    jati = "LOT-" + t1.tx_id[:8].upper()
    mahoni = "LOT-" + t2.tx_id[:8].upper()
    out.update(jati=jati, mahoni=mahoni)

    valid_until = net.clock + 180 * DAY
    for lot, ref in ((jati, "SLK-2026-0101"), (mahoni, "SLK-2026-0102")):
        w.send("lvlk", T.VERIFY_LOT, {"lot_id": lot, "doc_type": "S-LK / Verifikasi Legalitas", "valid_until": valid_until,
                                       "doc_hash": w.doc("Sertifikat Legalitas Kayu", ref)})
    w.block()

    w.send("kth", T.TRANSFER, {"lot_id": jati, "to": w.pub("ikm")})
    ts = w.send("koperasi", T.SPLIT_LOT, {"lot_id": mahoni, "parts": ["5.000", "3.000"]})
    w.block()
    m_a, m_b = f"LOT-{ts.tx_id[:8].upper()}-1", f"LOT-{ts.tx_id[:8].upper()}-2"
    w.send("koperasi", T.TRANSFER, {"lot_id": m_a, "to": w.pub("ikm")})
    w.send("koperasi", T.TRANSFER, {"lot_id": m_b, "to": w.pub("buyer")})
    w.block()
    out.update(mahoni_a=m_a, mahoni_b=m_b)

    tp = w.send("ikm", T.TRANSFORM, {"inputs": [jati, m_a], "product": {"name": "Kursi Ukir Jati-Mahoni", "units": 40, "wood_volume_m3": "9.000"}})
    w.block()
    prod = "PRD-" + tp.tx_id[:8].upper()
    out["produk"] = prod

    w.send("lvlk", T.VERIFY_LOT, {"lot_id": prod, "doc_type": "Dokumen V-Legal", "valid_until": valid_until - 30 * DAY,
                                   "doc_hash": w.doc("Dokumen V-Legal", "VL-2026-7781")})
    w.block()
    w.send("ikm", T.TRANSFER, {"lot_id": prod, "to": w.pub("buyer")})
    w.block()
    out["valid_until"] = valid_until
    return out


# ---------------------------------------------------------------------------------------------
# Rangkaian uji serangan / pelanggaran aturan. Setiap baris: (id, deskripsi, kode penolakan yang diharapkan)
# ---------------------------------------------------------------------------------------------
def attack_suite(w: World, ids: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    jati, produk = ids["jati"], ids["produk"]
    m_b = ids["mahoni_b"]

    def add(no: str, desc: str, expect: str, got: str | None) -> None:
        code = got.split("]")[0].lstrip("[") if got and got.startswith("[") else (got or "DITERIMA")
        rows.append({"no": no, "skenario": desc, "harapan": expect, "hasil": code, "lolos": code == expect})

    ikm, kth, buyer, lvlk = w.actors["ikm"], w.actors["kth"], w.actors["buyer"], w.actors["lvlk"]
    attacker = KeyPair.from_seed("penyerang-tak-terdaftar")

    # S1: tanda tangan dipalsukan (isi diubah setelah ditandatangani)
    t = w.tx("buyer", T.TRANSFER, {"lot_id": produk, "to": w.pub("ikm")})
    t.payload["to"] = attacker.public_hex
    add("S1", "Transaksi diubah setelah ditandatangani (tanda tangan palsu)", "BAD_SIGNATURE", w.probe(t))
    # S2: pengirim tidak terdaftar
    t = make_tx(attacker, T.CREATE_LOT, 0, {"species": "Jati", "volume_m3": "1.000", "origin": {"desa": "x", "kecamatan": "y", "kabupaten": "z"},
                                              "doc_type": "SDoC", "doc_hash": sha256_hex(b"x")}, w.net.clock)
    add("S2", "Pengirim tidak terdaftar membuat lot", "UNREGISTERED", w.probe(t))
    # S3: peran tidak berhak
    t = w.tx("ikm", T.CREATE_LOT, {"species": "Jati", "volume_m3": "1.000", "origin": {"desa": "x", "kecamatan": "y", "kabupaten": "z"},
                                    "doc_type": "SDoC", "doc_hash": sha256_hex(b"x")})
    add("S3", "Pengrajin mencoba mendaftarkan lot kayu (bukan peran pemasok)", "FORBIDDEN", w.probe(t))
    # S4: double spend (lot sudah berpindah)
    t = w.tx("kth", T.TRANSFER, {"lot_id": jati, "to": w.pub("buyer")})
    add("S4", "Pemasok memindahkan lot yang sudah dijual (double spend)", "NOT_OWNER", w.probe(t))
    # S5: lot sudah dikonsumsi
    t = w.tx("ikm", T.TRANSFER, {"lot_id": jati, "to": w.pub("buyer")})
    add("S5", "Memindahkan bahan baku yang sudah menjadi produk", "BAD_STATE", w.probe(t))
    # S6: replay transaksi lama
    old = next(tx for b in w.ref.chain.blocks for tx in b.txs if tx.type == T.TRANSFER)
    add("S6", "Replay transaksi lama yang sudah tercatat", "BAD_NONCE", w.probe(old))
    # S7: inflasi volume pada produksi (membuat produk lebih banyak kayu dari bahan baku)
    t0 = make_tx(w.actors["koperasi"], T.CREATE_LOT, w.next_nonce(w.pub("koperasi")),
                 {"species": "Mahoni", "volume_m3": "2.000", "origin": {"desa": "Karanganyar", "kecamatan": "Mayong", "kabupaten": "Jepara"},
                  "doc_type": "SDoC", "doc_hash": sha256_hex(b"sdoc3")}, w.net.clock)
    w.net.submit(t0)
    lot3 = "LOT-" + t0.tx_id[:8].upper()
    w.send("lvlk", T.VERIFY_LOT, {"lot_id": lot3, "doc_type": "S-LK", "valid_until": ids["valid_until"], "doc_hash": sha256_hex(b"slk3")})
    w.block()
    w.send("koperasi", T.TRANSFER, {"lot_id": lot3, "to": w.pub("ikm")})
    w.block()
    t = w.tx("ikm", T.TRANSFORM, {"inputs": [lot3], "product": {"name": "Meja", "units": 5, "wood_volume_m3": "3.500"}})
    add("S7", "Produksi mengklaim volume kayu 3,5 m³ dari bahan baku 2,0 m³ (pencucian volume)", "YIELD_EXCEEDED", w.probe(t))
    # S8: rendemen terlalu rendah
    t = w.tx("ikm", T.TRANSFORM, {"inputs": [lot3], "product": {"name": "Meja", "units": 5, "wood_volume_m3": "0.100"}})
    add("S8", "Rendemen tidak wajar (0,1 m³ dari 2,0 m³; limbah berlebih)", "YIELD_TOO_LOW", w.probe(t))
    # S9: kayu tak terverifikasi dipindahkan / dimasukkan ke produksi
    t3 = w.send("koperasi", T.CREATE_LOT, {"species": "Mahoni", "volume_m3": "1.000", "origin": {"desa": "Karanganyar", "kecamatan": "Mayong", "kabupaten": "Jepara"},
                                            "doc_type": "SDoC", "doc_hash": sha256_hex(b"sdoc4")})
    w.block()
    lot4 = "LOT-" + t3.tx_id[:8].upper()
    t = w.tx("koperasi", T.TRANSFER, {"lot_id": lot4, "to": w.pub("ikm")})
    add("S9", "Kayu belum diverifikasi LVLK diedarkan ke pengrajin", "NOT_VERIFIED", w.probe(t))
    # S10: jalur transfer tidak sah
    t = w.tx("buyer", T.TRANSFER, {"lot_id": produk, "to": w.pub("lvlk")})
    add("S10", "Eksportir mengirim produk ke auditor (jalur tidak sah)", "BAD_ROUTE", w.probe(t))
    # S11: pecahan volume tidak sama dengan induk
    t = w.tx("ikm", T.SPLIT_LOT, {"lot_id": lot3, "parts": ["1.000", "1.500"]})
    add("S11", "Pemecahan lot: jumlah pecahan 2,5 m³ dari lot 2,0 m³", "VOLUME_MISMATCH", w.probe(t))
    # S12: payload cacat
    t = w.tx("ikm", T.TRANSFER, {"lot_id": ["bukan", "string"], "to": 12345})
    add("S12", "Payload cacat (tipe data salah) tidak menjatuhkan node", "NO_LOT", w.probe(t))
    # S13: V-Legal untuk produk melampaui masa berlaku bahan baku (butuh produk baru)
    tp = w.send("ikm", T.TRANSFORM, {"inputs": [lot3], "product": {"name": "Meja Jati", "units": 5, "wood_volume_m3": "1.200"}})
    w.block()
    prod2 = "PRD-" + tp.tx_id[:8].upper()
    t = w.tx("lvlk", T.VERIFY_LOT, {"lot_id": prod2, "doc_type": "Dokumen V-Legal", "valid_until": ids["valid_until"] + 400 * DAY,
                                     "doc_hash": sha256_hex(b"vl2")})
    add("S13", "V-Legal produk berlaku lebih lama daripada verifikasi bahan bakunya", "VALIDITY_EXCEEDS_ROOT", w.probe(t))
    # S14: verifikasi oleh pihak non-auditor
    t = w.tx("ikm", T.VERIFY_LOT, {"lot_id": prod2, "doc_type": "Dokumen V-Legal", "valid_until": ids["valid_until"] - DAY,
                                    "doc_hash": sha256_hex(b"vl3")})
    add("S14", "Pengrajin memverifikasi produknya sendiri", "FORBIDDEN", w.probe(t))
    # S15: penandaan -> produk turunan terkontaminasi
    w.send("lvlk", T.VERIFY_LOT, {"lot_id": prod2, "doc_type": "Dokumen V-Legal", "valid_until": ids["valid_until"] - 60 * DAY,
                                   "doc_hash": sha256_hex(b"vl4")})
    w.block()
    w.send("regulator", T.FLAG_LOT, {"lot_id": lot3, "reason": "Laporan dugaan asal-usul tidak sesuai dokumen"})
    w.block()
    t = w.tx("ikm", T.TRANSFER, {"lot_id": prod2, "to": w.pub("buyer")})
    add("S15", "Lot bahan baku ditandai regulator; produk turunannya dilarang beredar", "TAINTED", w.probe(t))
    return rows


def expiry_case() -> dict[str, Any]:
    """Verifikasi kedaluwarsa: lot tidak boleh beredar setelah masa berlaku habis."""
    w = build_world()
    ids = run_main_flow(w)
    t0 = make_tx(w.actors["koperasi"], T.CREATE_LOT, w.next_nonce(w.pub("koperasi")),
                 {"species": "Mahoni", "volume_m3": "1.000", "origin": {"desa": "K", "kecamatan": "Mayong", "kabupaten": "Jepara"},
                  "doc_type": "SDoC", "doc_hash": sha256_hex(b"e")}, w.net.clock)
    w.net.submit(t0)
    lot = "LOT-" + t0.tx_id[:8].upper()
    w.send("lvlk", T.VERIFY_LOT, {"lot_id": lot, "doc_type": "S-LK", "valid_until": w.net.clock + 10 * DAY, "doc_hash": sha256_hex(b"s")})
    w.block()
    w.net.tick(20 * DAY)
    t = w.tx("koperasi", T.TRANSFER, {"lot_id": lot, "to": w.pub("ikm")})
    msg = w.probe(t)
    code = msg.split("]")[0].lstrip("[") if msg else "DITERIMA"
    return {"no": "S16", "skenario": "Verifikasi kedaluwarsa (20 hari setelah masa berlaku 10 hari)", "harapan": "NOT_VERIFIED",
            "hasil": code, "lolos": code == "NOT_VERIFIED"}


def provenance_summary(w: World, lot_id: str) -> dict[str, Any]:
    return trace(w.state, lot_id, w.net.clock)
