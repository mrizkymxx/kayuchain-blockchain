"""World state + aturan validasi bisnis (setara 'smart contract' pada jaringan permissioned).

State adalah tampilan termaterialisasi dari ledger: dapat dibangun ulang dari blok genesis dengan
memutar ulang seluruh transaksi. Setiap transaksi bersifat atomik (journal + rollback).
"""
from __future__ import annotations

import copy
import re
from decimal import Decimal, InvalidOperation
from typing import Any

from . import tx as T
from .tx import Transaction

ROLES = ("REGULATOR", "SUPPLIER", "MANUFACTURER", "AUDITOR", "BUYER")
TRANSFER_ROUTES = {
    "SUPPLIER": {"MANUFACTURER", "BUYER"},
    "MANUFACTURER": {"MANUFACTURER", "BUYER"},
    "BUYER": {"BUYER"},
}
Q3 = Decimal("0.001")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
MAX_VOLUME = Decimal("100000")


class TxError(Exception):
    def __init__(self, code: str, msg: str):
        self.code = code
        self.msg = msg
        super().__init__(f"[{code}] {msg}")


def _dec(value: Any, field: str) -> Decimal:
    try:
        d = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise TxError("BAD_VALUE", f"{field}: bukan angka desimal")
    if not d.is_finite() or d != d.quantize(Q3) or d <= 0 or d > MAX_VOLUME:
        raise TxError("BAD_VALUE", f"{field}: harus > 0, maksimum 3 desimal, dan <= {MAX_VOLUME}")
    return d.quantize(Q3)


def _str(value: Any, field: str, lo: int = 1, hi: int = 80) -> str:
    if not isinstance(value, str) or not (lo <= len(value.strip()) <= hi):
        raise TxError("BAD_VALUE", f"{field}: teks {lo}-{hi} karakter")
    return value.strip()


def _hex64(value: Any, field: str) -> str:
    if not isinstance(value, str) or not HEX64.match(value):
        raise TxError("BAD_VALUE", f"{field}: harus hash SHA-256 heksadesimal (64 karakter)")
    return value


class State:
    def __init__(self, config: dict[str, Any]):
        self.params = config["params"]
        self.participants: dict[str, dict[str, Any]] = {
            config["regulator"]: {"name": "Regulator (Dinas Kehutanan, simulasi)", "role": "REGULATOR", "since": 0}
        }
        self.lots: dict[str, dict[str, Any]] = {}
        self.nonces: dict[str, int] = {}
        self._journal: list[tuple[str, str, Any]] = []

    # ---------------- journal / rollback ----------------
    def savepoint(self) -> int:
        return len(self._journal)

    def commit(self) -> None:
        self._journal.clear()

    def rollback(self, sp: int) -> None:
        while len(self._journal) > sp:
            kind, key, old = self._journal.pop()
            target = {"lot": self.lots, "part": self.participants, "nonce": self.nonces}[kind]
            if old is None:
                target.pop(key, None)
            else:
                target[key] = old

    def _touch(self, kind: str, key: str) -> None:
        target = {"lot": self.lots, "part": self.participants, "nonce": self.nonces}[kind]
        self._journal.append((kind, key, copy.deepcopy(target.get(key))))

    # ---------------- query ----------------
    def role_of(self, pub: str) -> str | None:
        p = self.participants.get(pub)
        return p["role"] if p else None

    def name_of(self, pub: str) -> str:
        p = self.participants.get(pub)
        return p["name"] if p else pub[:8] + "…"

    def ancestors(self, lot_id: str) -> set[str]:
        """Himpunan lot leluhur termasuk lot itu sendiri."""
        seen: set[str] = set()
        stack = [lot_id]
        while stack:
            cur = stack.pop()
            if cur in seen or cur not in self.lots:
                continue
            seen.add(cur)
            stack.extend(self.lots[cur]["parents"])
        return seen

    def is_tainted(self, lot_id: str) -> bool:
        return any(self.lots[a]["flagged"] for a in self.ancestors(lot_id))

    @staticmethod
    def verification_valid(lot: dict[str, Any], now: int) -> bool:
        v = lot["verified"]
        return bool(v) and v["valid_until"] > now

    def descendants(self, lot_id: str) -> list[str]:
        return [lid for lid in self.lots if lid != lot_id and lot_id in self.ancestors(lid)]

    # ---------------- apply ----------------
    def apply(self, tx: Transaction, ctx: dict[str, Any]) -> None:
        """Validasi + terapkan satu transaksi. Melempar TxError (state dikembalikan ke kondisi semula)."""
        sp = self.savepoint()
        try:
            self._apply(tx, ctx)
        except TxError:
            self.rollback(sp)
            raise
        except Exception as e:  # payload cacat tak terduga -> tolak, jangan crash node
            self.rollback(sp)
            raise TxError("MALFORMED", f"payload tidak valid: {type(e).__name__}")

    def _apply(self, tx: Transaction, ctx: dict[str, Any]) -> None:
        if tx.type not in T.TX_TYPES:
            raise TxError("UNKNOWN_TYPE", f"tipe transaksi tidak dikenal: {tx.type}")
        if not tx.verify_sig():
            raise TxError("BAD_SIGNATURE", "tanda tangan digital tidak valid")
        if tx.sender not in self.participants:
            raise TxError("UNREGISTERED", "pengirim bukan partisipan terdaftar")
        expected = self.nonces.get(tx.sender, 0)
        if tx.nonce != expected:
            raise TxError("BAD_NONCE", f"nonce {tx.nonce} != {expected} (replay atau urutan salah)")
        if tx.timestamp > ctx["timestamp"]:
            raise TxError("FUTURE_TX", "timestamp transaksi melampaui waktu blok")
        if not isinstance(tx.payload, dict):
            raise TxError("MALFORMED", "payload harus objek")

        handler = {
            T.REGISTER_PARTICIPANT: self._register, T.CREATE_LOT: self._create_lot, T.VERIFY_LOT: self._verify_lot,
            T.TRANSFER: self._transfer, T.SPLIT_LOT: self._split, T.TRANSFORM: self._transform, T.FLAG_LOT: self._flag,
        }[tx.type]
        handler(tx, ctx)
        self._touch("nonce", tx.sender)
        self.nonces[tx.sender] = expected + 1

    def _need_role(self, tx: Transaction, *roles: str) -> None:
        if self.role_of(tx.sender) not in roles:
            raise TxError("FORBIDDEN", f"peran {self.role_of(tx.sender)} tidak berhak melakukan {tx.type}")

    def _lot(self, lot_id: Any) -> dict[str, Any]:
        if not isinstance(lot_id, str) or lot_id not in self.lots:
            raise TxError("NO_LOT", f"lot tidak ditemukan: {lot_id}")
        return self.lots[lot_id]

    def _event(self, lot: dict[str, Any], tx: Transaction, ctx: dict[str, Any], note: str = "") -> None:
        lot["history"].append({"tx_id": tx.tx_id, "type": tx.type, "by": tx.sender, "height": ctx["height"],
                               "ts": tx.timestamp, "note": note})

    # ---- handlers ----
    def _register(self, tx: Transaction, ctx: dict[str, Any]) -> None:
        self._need_role(tx, "REGULATOR")
        p = tx.payload
        pub = _hex64(p.get("pub"), "pub")
        role = p.get("role")
        if role not in ROLES or role == "REGULATOR":
            raise TxError("BAD_VALUE", "peran harus salah satu dari SUPPLIER/MANUFACTURER/AUDITOR/BUYER")
        if pub in self.participants:
            raise TxError("DUPLICATE", "partisipan sudah terdaftar")
        name = _str(p.get("name"), "name")
        self._touch("part", pub)
        self.participants[pub] = {"name": name, "role": role, "since": ctx["height"]}

    def _create_lot(self, tx: Transaction, ctx: dict[str, Any]) -> None:
        self._need_role(tx, "SUPPLIER")
        p = tx.payload
        o = p.get("origin")
        if not isinstance(o, dict):
            raise TxError("BAD_VALUE", "origin harus objek")
        origin = {k: _str(o.get(k), f"origin.{k}") for k in ("desa", "kecamatan", "kabupaten")}
        for k in ("lat", "lon"):
            if k in o:
                origin[k] = float(o[k])
        lot_id = "LOT-" + tx.tx_id[:8].upper()
        if lot_id in self.lots:
            raise TxError("DUPLICATE", "ID lot bentrok")
        vol = _dec(p.get("volume_m3"), "volume_m3")
        species = _str(p.get("species"), "species", 2, 40)
        lot = {
            "lot_id": lot_id, "kind": "KAYU", "name": species, "species": [species],
            "volume_m3": str(vol), "units": None, "owner": tx.sender, "creator": tx.sender, "origin": origin,
            "docs": [{"type": _str(p.get("doc_type"), "doc_type", 2, 40), "hash": _hex64(p.get("doc_hash"), "doc_hash"),
                      "by": tx.sender, "tx_id": tx.tx_id}],
            "verified": None, "status": "ACTIVE", "flagged": None, "parents": [], "roots": [lot_id], "history": [],
        }
        self._touch("lot", lot_id)
        self.lots[lot_id] = lot
        self._event(lot, tx, ctx, "lot kayu didaftarkan")

    def _verify_lot(self, tx: Transaction, ctx: dict[str, Any]) -> None:
        self._need_role(tx, "AUDITOR")
        p = tx.payload
        lot = self._lot(p.get("lot_id"))
        if lot["status"] != "ACTIVE":
            raise TxError("BAD_STATE", f"lot berstatus {lot['status']}")
        if self.is_tainted(lot["lot_id"]):
            raise TxError("TAINTED", "lot atau leluhurnya ditandai bermasalah")
        if self.verification_valid(lot, ctx["timestamp"]):
            raise TxError("ALREADY_VERIFIED", "lot sudah terverifikasi dan masih berlaku")
        valid_until = p.get("valid_until")
        if not isinstance(valid_until, int) or isinstance(valid_until, bool) or valid_until <= ctx["timestamp"]:
            raise TxError("BAD_VALUE", "valid_until harus bilangan bulat (epoch) di masa depan")
        doc_type = _str(p.get("doc_type"), "doc_type", 2, 40)
        doc_hash = _hex64(p.get("doc_hash"), "doc_hash")
        if lot["kind"] == "PRODUK":
            roots = [self.lots[r] for r in lot["roots"]]
            for r in roots:
                if not self.verification_valid(r, ctx["timestamp"]):
                    raise TxError("ROOT_NOT_VERIFIED", f"bahan baku {r['lot_id']} belum/tidak lagi terverifikasi")
            if valid_until > min(r["verified"]["valid_until"] for r in roots):
                raise TxError("VALIDITY_EXCEEDS_ROOT", "masa berlaku produk melebihi masa berlaku bahan baku")
        self._touch("lot", lot["lot_id"])
        lot["verified"] = {"by": tx.sender, "doc_type": doc_type, "doc_hash": doc_hash,
                           "valid_until": valid_until, "tx_id": tx.tx_id}
        lot["docs"].append({"type": doc_type, "hash": doc_hash, "by": tx.sender, "tx_id": tx.tx_id})
        self._event(lot, tx, ctx, "verifikasi legalitas")

    def _check_movable(self, lot: dict[str, Any], tx: Transaction, ctx: dict[str, Any]) -> None:
        if lot["owner"] != tx.sender:
            raise TxError("NOT_OWNER", "pengirim bukan pemilik lot")
        if lot["status"] != "ACTIVE":
            raise TxError("BAD_STATE", f"lot berstatus {lot['status']} (sudah dipakai/dipecah)")
        if self.is_tainted(lot["lot_id"]):
            raise TxError("TAINTED", "lot atau leluhurnya ditandai bermasalah")
        if not self.verification_valid(lot, ctx["timestamp"]):
            raise TxError("NOT_VERIFIED", "lot belum terverifikasi atau verifikasinya kedaluwarsa")

    def _transfer(self, tx: Transaction, ctx: dict[str, Any]) -> None:
        p = tx.payload
        lot = self._lot(p.get("lot_id"))
        to = p.get("to")
        if to not in self.participants:
            raise TxError("UNREGISTERED", "penerima bukan partisipan terdaftar")
        self._check_movable(lot, tx, ctx)
        if to == tx.sender:
            raise TxError("BAD_VALUE", "penerima sama dengan pengirim")
        if self.role_of(to) not in TRANSFER_ROUTES.get(self.role_of(tx.sender), set()):
            raise TxError("BAD_ROUTE", f"{self.role_of(tx.sender)} tidak boleh mengirim ke {self.role_of(to)}")
        self._touch("lot", lot["lot_id"])
        lot["owner"] = to
        self._event(lot, tx, ctx, f"dipindahkan ke {self.name_of(to)}")

    def _split(self, tx: Transaction, ctx: dict[str, Any]) -> None:
        self._need_role(tx, "SUPPLIER", "MANUFACTURER")
        p = tx.payload
        lot = self._lot(p.get("lot_id"))
        if lot["kind"] != "KAYU":
            raise TxError("BAD_STATE", "hanya lot kayu yang dapat dipecah")
        self._check_movable(lot, tx, ctx)
        parts = p.get("parts")
        if not isinstance(parts, list) or not (2 <= len(parts) <= 10):
            raise TxError("BAD_VALUE", "parts harus daftar 2-10 volume")
        vols = [_dec(v, "parts[]") for v in parts]
        if sum(vols) != Decimal(lot["volume_m3"]):
            raise TxError("VOLUME_MISMATCH", f"jumlah pecahan {sum(vols)} != volume lot {lot['volume_m3']}")
        self._touch("lot", lot["lot_id"])
        lot["status"] = "SPLIT"
        self._event(lot, tx, ctx, f"dipecah menjadi {len(vols)} lot")
        for i, v in enumerate(vols, 1):
            cid = f"LOT-{tx.tx_id[:8].upper()}-{i}"
            child = copy.deepcopy(lot)
            child.update({"lot_id": cid, "volume_m3": str(v), "status": "ACTIVE", "parents": [lot["lot_id"]],
                          "history": []})
            self._touch("lot", cid)
            self.lots[cid] = child
            self._event(child, tx, ctx, f"hasil pecahan {lot['lot_id']}")

    def _transform(self, tx: Transaction, ctx: dict[str, Any]) -> None:
        self._need_role(tx, "MANUFACTURER")
        p = tx.payload
        ids = p.get("inputs")
        if not isinstance(ids, list) or not (1 <= len(ids) <= 10) or len(set(map(str, ids))) != len(ids):
            raise TxError("BAD_VALUE", "inputs harus daftar 1-10 ID lot unik")
        inputs = [self._lot(i) for i in ids]
        for lot in inputs:
            if lot["kind"] != "KAYU":
                raise TxError("BAD_STATE", f"{lot['lot_id']} bukan lot kayu")
            self._check_movable(lot, tx, ctx)
        prod = p.get("product")
        if not isinstance(prod, dict):
            raise TxError("BAD_VALUE", "product harus objek")
        units = prod.get("units")
        if not isinstance(units, int) or isinstance(units, bool) or not (1 <= units <= 100000):
            raise TxError("BAD_VALUE", "units harus bilangan bulat 1-100000")
        wood = _dec(prod.get("wood_volume_m3"), "wood_volume_m3")
        name = _str(prod.get("name"), "product.name")
        total = sum(Decimal(l["volume_m3"]) for l in inputs)
        max_y, min_y = Decimal(self.params["max_yield"]), Decimal(self.params["min_yield"])
        if wood > total * max_y:
            raise TxError("YIELD_EXCEEDED", f"volume kayu produk {wood} melebihi bahan baku {total} x {max_y} (inflasi volume)")
        if wood < total * min_y:
            raise TxError("YIELD_TOO_LOW", f"volume kayu produk {wood} < {min_y} x bahan baku {total} (limbah tak wajar)")
        pid = "PRD-" + tx.tx_id[:8].upper()
        if pid in self.lots:
            raise TxError("DUPLICATE", "ID produk bentrok")
        roots = sorted({r for l in inputs for r in l["roots"]})
        species = sorted({s for l in inputs for s in l["species"]})
        product = {
            "lot_id": pid, "kind": "PRODUK", "name": name, "species": species,
            "volume_m3": str(wood), "units": units, "owner": tx.sender, "creator": tx.sender, "origin": None, "docs": [],
            "verified": None, "status": "ACTIVE", "flagged": None, "parents": [l["lot_id"] for l in inputs],
            "roots": roots, "history": [],
        }
        for lot in inputs:
            self._touch("lot", lot["lot_id"])
            lot["status"] = "CONSUMED"
            self._event(lot, tx, ctx, f"dikonsumsi menjadi {pid}")
        self._touch("lot", pid)
        self.lots[pid] = product
        self._event(product, tx, ctx, f"produksi dari {len(inputs)} lot, rendemen {(wood / total).quantize(Decimal('0.01'))}")

    def _flag(self, tx: Transaction, ctx: dict[str, Any]) -> None:
        self._need_role(tx, "REGULATOR", "AUDITOR")
        lot = self._lot(tx.payload.get("lot_id"))
        if lot["flagged"]:
            raise TxError("ALREADY_FLAGGED", "lot sudah ditandai")
        reason = _str(tx.payload.get("reason"), "reason", 3, 200)
        self._touch("lot", lot["lot_id"])
        lot["flagged"] = {"by": tx.sender, "reason": reason, "tx_id": tx.tx_id}
        self._event(lot, tx, ctx, "DITANDAI bermasalah")

    # ---------------- ekspor ----------------
    def snapshot(self) -> dict[str, Any]:
        return {"participants": copy.deepcopy(self.participants), "lots": copy.deepcopy(self.lots), "nonces": dict(self.nonces)}
