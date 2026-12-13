"""Server demo: REST API (stdlib) + block explorer web UI. Jalankan: python -m kayuchain serve --seed"""
from __future__ import annotations

import json
import random
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from . import tx as T
from .attacks import MUTATIONS, mutate
from .chain import Blockchain
from .crypto import sha256_hex
from .scenario import ACTORS, DAY, World, build_world, run_main_flow
from .trace import trace

WEB = Path(__file__).resolve().parents[1] / "web"
LOCK = threading.RLock()


class App:
    def __init__(self, seed: bool = False, consensus: str = "poa"):
        self.consensus = consensus
        self.reset(seed)

    def reset(self, seed: bool = False) -> None:
        self.w: World = build_world(consensus=self.consensus)
        self.ids: dict[str, Any] = {}
        self.rng = random.Random(7)
        self.events: list[str] = []
        if seed:
            self.ids = run_main_flow(self.w)
            self.log("Skenario utama dijalankan: 6 aktor, 8 blok.")
        else:
            for key, role, name in ACTORS[1:]:
                self.w.send("regulator", T.REGISTER_PARTICIPANT, {"pub": self.w.pub(key), "role": role, "name": name})
            self.w.block()
            self.log("Jaringan baru: 4 node (3 validator), 5 partisipan terdaftar.")

    def log(self, msg: str) -> None:
        self.events.append(msg)
        self.events = self.events[-60:]

    # ---------- view helpers ----------
    def actor_name(self, pub: str) -> str:
        return self.w.state.name_of(pub)

    def actor_key(self, pub: str) -> str | None:
        return next((k for k, kp in self.w.actors.items() if kp.public_hex == pub), None)

    def status(self) -> dict[str, Any]:
        w = self.w
        return {
            "network": w.net.config["network"], "consensus": w.net.config["consensus"].upper(),
            "validators": len(w.net.config["validators"]), "clock": w.net.clock,
            "nodes": w.net.heads(),
            "actors": [{"key": k, "name": w.state.name_of(kp.public_hex), "role": w.state.role_of(kp.public_hex) or "-",
                        "pub": kp.public_hex} for k, kp in w.actors.items()],
            "counts": {"lots": len(w.state.lots), "participants": len(w.state.participants),
                       "txs": sum(len(b.txs) for b in w.ref.chain.blocks)},
            "events": self.events[-12:], "mutations": list(MUTATIONS),
            "seeded": bool(self.ids),
        }

    def describe_tx(self, t: T.Transaction) -> str:
        p, s = t.payload, self.w.state
        nm = lambda pub: s.name_of(pub)
        try:
            if t.type == T.REGISTER_PARTICIPANT:
                return f"daftarkan {p['name']} sebagai {p['role']}"
            if t.type == T.CREATE_LOT:
                return f"daftarkan lot {p['species']} {p['volume_m3']} m³ dari {p['origin']['desa']}, {p['origin']['kecamatan']}"
            if t.type == T.VERIFY_LOT:
                return f"verifikasi {p['lot_id']} ({p['doc_type']})"
            if t.type == T.TRANSFER:
                return f"pindahkan {p['lot_id']} → {nm(p['to'])}"
            if t.type == T.SPLIT_LOT:
                return f"pecah {p['lot_id']} → {', '.join(map(str, p['parts']))} m³"
            if t.type == T.TRANSFORM:
                return f"produksi {p['product']['units']}× {p['product']['name']} dari {', '.join(p['inputs'])}"
            if t.type == T.FLAG_LOT:
                return f"tandai {p['lot_id']}: {p['reason']}"
        except Exception:
            pass
        return "(payload tidak dikenal)"

    def blocks(self, node: str) -> dict[str, Any]:
        n = self.w.net.node(node)
        rep = n.integrity()
        out = []
        for b in n.chain.blocks:
            out.append({"index": b.index, "hash": b.hash, "prev": b.header["prev_hash"], "merkle": b.header["merkle_root"],
                        "ts": b.header["timestamp"], "tx_count": len(b.txs),
                        "validator": (self.actor_name(b.header["validator"]) if b.index else "genesis")
                        if b.header["validator"] not in self.w.net.config["validators"]
                        else f"validator-{self.w.net.config['validators'].index(b.header['validator']) + 1}",
                        "bad": rep["bad_index"] is not None and b.index >= rep["bad_index"]})
        return {"node": node, "integrity": rep, "blocks": out}

    def block(self, node: str, idx: int) -> dict[str, Any]:
        b = self.w.net.node(node).chain.blocks[idx]
        d = b.to_dict()
        for t, raw in zip(b.txs, d["txs"]):
            raw["sender_name"] = self.actor_name(t.sender)
            raw["summary"] = self.describe_tx(t)
            raw["sig_ok"] = t.verify_sig()
        return d

    def lots(self) -> list[dict[str, Any]]:
        s = self.w.state
        out = []
        for lid, l in s.lots.items():
            out.append({"lot_id": lid, "kind": l["kind"], "name": l["name"], "volume_m3": l["volume_m3"], "units": l["units"],
                        "owner": s.name_of(l["owner"]), "status": l["status"],
                        "verified": bool(l["verified"]) and s.verification_valid(l, self.w.net.clock),
                        "flagged": bool(l["flagged"]), "tainted": s.is_tainted(lid)})
        return out

    def trace(self, lot_id: str) -> dict[str, Any]:
        r = trace(self.w.state, lot_id, self.w.net.clock)
        r["docs"] = [{"type": d["type"], "hash": d["hash"], "by": self.actor_name(d["by"]), "has_file": d["hash"] in self.w.docs}
                     for d in self.w.state.lots[lot_id]["docs"]]
        return r

    # ---------- actions ----------
    def act(self, d: dict[str, Any]) -> dict[str, Any]:
        w, a = self.w, d.get("action")
        actor = d.get("actor", "")
        if actor not in w.actors:
            return {"accepted": False, "reason": "aktor tidak dikenal"}
        num = lambda k, default="": str(d.get(k, default)).strip()
        if a == "create_lot":
            payload = {"species": num("species"), "volume_m3": num("volume_m3"),
                       "origin": {"desa": num("desa", "Sukamaju"), "kecamatan": num("kecamatan", "Batealit"), "kabupaten": "Jepara"},
                       "doc_type": "SDoC Hutan Hak", "doc_hash": w.doc("Deklarasi Kesesuaian Pemasok (SDoC)", f"SDOC-{len(w.docs) + 1:03d}")}
            kind = T.CREATE_LOT
        elif a == "verify":
            kind = T.VERIFY_LOT
            days = int(num("days", "120") or 120)
            payload = {"lot_id": num("lot_id"), "doc_type": num("doc_type", "S-LK / V-Legal"), "valid_until": w.net.clock + days * DAY,
                       "doc_hash": w.doc("Dokumen Verifikasi Legalitas", f"VER-{len(w.docs) + 1:03d}")}
        elif a == "transfer":
            kind = T.TRANSFER
            to = w.actors.get(num("to"))
            payload = {"lot_id": num("lot_id"), "to": to.public_hex if to else num("to")}
        elif a == "split":
            kind = T.SPLIT_LOT
            payload = {"lot_id": num("lot_id"), "parts": [x.strip() for x in num("parts").split(",") if x.strip()]}
        elif a == "transform":
            kind = T.TRANSFORM
            payload = {"inputs": [x.strip() for x in num("inputs").split(",") if x.strip()],
                       "product": {"name": num("name", "Produk Mebel"), "units": int(num("units", "1") or 1), "wood_volume_m3": num("wood_volume_m3")}}
        elif a == "flag":
            kind = T.FLAG_LOT
            payload = {"lot_id": num("lot_id"), "reason": num("reason", "Dugaan ketidaksesuaian dokumen")}
        else:
            return {"accepted": False, "reason": "aksi tidak dikenal"}
        t = w.tx(actor, kind, payload)
        w.net.submit(t)
        block, rejected = w.block()
        reason = next((msg for tx, msg in rejected if tx.tx_id == t.tx_id), None)
        if reason:
            self.log(f"DITOLAK {kind} oleh {self.actor_name(t.sender)}: {reason}")
            return {"accepted": False, "reason": reason, "tx_id": t.tx_id}
        self.log(f"Blok #{block.index if block else '?'}: {self.describe_tx(t)}")
        return {"accepted": True, "block": block.index if block else None, "tx_id": t.tx_id}

    def attack(self, d: dict[str, Any]) -> dict[str, Any]:
        node = self.w.net.node(d["node"])
        idx = int(d["block"])
        if not (1 <= idx <= node.chain.height):
            return {"applied": False, "reason": "indeks blok tidak valid"}
        ok = mutate(node.chain.blocks[idx], d["mutation"], self.rng, self.w.pub("buyer"))
        if ok:
            self.log(f"[SERANGAN] {d['mutation']} pada {node.name}, blok #{idx}")
        return {"applied": ok, "reason": "" if ok else "blok tidak memiliki target mutasi ini", "integrity": node.integrity()}

    def heal(self, node_name: str) -> dict[str, Any]:
        n = self.w.net.node(node_name)
        changed = self.w.net.sync(n)
        self.log(f"{n.name} {'dipulihkan dari peer' if changed else 'sudah sinkron (tidak ada perubahan)'}")
        return {"healed": changed, "integrity": n.integrity()}


APP = App()
ROUTES_GET: list[tuple[re.Pattern, Any]] = []


def route(pattern: str):
    def deco(fn):
        ROUTES_GET.append((re.compile("^" + pattern + "$"), fn))
        return fn
    return deco


@route(r"/api/status")
def _status(m, q): return APP.status()
@route(r"/api/blocks/([\w-]+)")
def _blocks(m, q): return APP.blocks(m.group(1))
@route(r"/api/block/([\w-]+)/(\d+)")
def _block(m, q): return APP.block(m.group(1), int(m.group(2)))
@route(r"/api/lots")
def _lots(m, q): return APP.lots()
@route(r"/api/trace/([\w-]+)")
def _trace(m, q): return APP.trace(m.group(1))
@route(r"/api/doc/([0-9a-f]{64})")
def _doc(m, q):
    c = APP.w.docs.get(m.group(1))
    return {"hash": m.group(1), "text": c.decode() if c else None}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):  # senyap
        pass

    def _send(self, code: int, body: bytes, ctype: str = "application/json") -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj: Any, code: int = 200) -> None:
        self._send(code, json.dumps(obj, ensure_ascii=False, default=str).encode())

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            return self._send(200, (WEB / "index.html").read_bytes(), "text/html")
        with LOCK:
            for pat, fn in ROUTES_GET:
                m = pat.match(path)
                if m:
                    try:
                        return self._json(fn(m, {}))
                    except (KeyError, IndexError, StopIteration):
                        return self._json({"error": "tidak ditemukan"}, 404)
        self._json({"error": "rute tidak ada"}, 404)

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        try:
            data = json.loads(self.rfile.read(n) or b"{}")
        except json.JSONDecodeError:
            return self._json({"error": "JSON tidak valid"}, 400)
        path = self.path.split("?")[0]
        with LOCK:
            try:
                if path == "/api/act":
                    return self._json(APP.act(data))
                if path == "/api/attack":
                    return self._json(APP.attack(data))
                if path == "/api/heal":
                    return self._json(APP.heal(data["node"]))
                if path == "/api/reset":
                    APP.reset(bool(data.get("seed")))
                    return self._json({"ok": True})
                if path == "/api/offline":
                    node = APP.w.net.node(data["node"])
                    node.online = bool(data["online"])
                    APP.log(f"{node.name} {'online' if node.online else 'OFFLINE'}")
                    return self._json({"ok": True})
                if path == "/api/tick":
                    APP.w.net.tick(int(data.get("days", 1)) * DAY)
                    APP.log(f"Waktu dimajukan {data.get('days', 1)} hari")
                    return self._json({"ok": True})
                if path == "/api/verify-doc":
                    lot = APP.w.state.lots[data["lot_id"]]
                    h = sha256_hex(str(data.get("text", "")).encode())
                    hit = [d for d in lot["docs"] if d["hash"] == h]
                    return self._json({"hash": h, "match": bool(hit), "doc": hit[0]["type"] if hit else None})
            except (KeyError, ValueError, TypeError) as e:
                return self._json({"error": f"permintaan tidak valid: {e}"}, 400)
        self._json({"error": "rute tidak ada"}, 404)


def serve(port: int = 8765, seed: bool = False, consensus: str = "poa", host: str = "127.0.0.1") -> None:
    global APP
    APP = App(seed=seed, consensus=consensus)
    srv = ThreadingHTTPServer((host, port), Handler)
    print(f"KayuChain explorer: http://{host}:{port}  (Ctrl+C untuk berhenti)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
