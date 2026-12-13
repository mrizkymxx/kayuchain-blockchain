"""Penelusuran (traceability): dari produk jadi ke asal-usul kayu, serta verifikasi dokumen off-chain."""
from __future__ import annotations

from typing import Any

from .crypto import sha256_hex
from .state import State


def trace(state: State, lot_id: str, now: int) -> dict[str, Any]:
    """Pohon asal-usul (provenance) sebuah lot beserta hasil pemeriksaan legalitas."""
    if lot_id not in state.lots:
        raise KeyError(lot_id)

    def node(lid: str) -> dict[str, Any]:
        l = state.lots[lid]
        return {
            "lot_id": lid, "kind": l["kind"], "name": l["name"], "volume_m3": l["volume_m3"], "units": l["units"],
            "owner": state.name_of(l["owner"]), "status": l["status"], "origin": l["origin"],
            "verified": ({"by": state.name_of(l["verified"]["by"]), "doc_type": l["verified"]["doc_type"],
                          "valid_until": l["verified"]["valid_until"], "valid_now": state.verification_valid(l, now)}
                         if l["verified"] else None),
            "flagged": l["flagged"]["reason"] if l["flagged"] else None,
            "history": [{"type": h["type"], "by": state.name_of(h["by"]), "ts": h["ts"], "height": h["height"], "note": h["note"]}
                        for h in l["history"]],
            "parents": [node(p) for p in l["parents"]],
        }

    tree = node(lot_id)
    anc = state.ancestors(lot_id)
    roots = [state.lots[r] for r in state.lots[lot_id]["roots"]]
    checks = {
        "semua_bahan_baku_terverifikasi": all(state.verification_valid(r, now) for r in roots),
        "tidak_ada_lot_ditandai": not any(state.lots[a]["flagged"] for a in anc),
        "jumlah_lot_leluhur": len(anc),
        "asal": sorted({f"{r['origin']['desa']}, {r['origin']['kecamatan']}" for r in roots if r["origin"]}),
    }
    checks["lolos"] = checks["semua_bahan_baku_terverifikasi"] and checks["tidak_ada_lot_ditandai"]
    return {"tree": tree, "checks": checks}


def verify_document(state: State, lot_id: str, content: bytes) -> dict[str, Any]:
    """Bandingkan hash berkas (off-chain) dengan hash yang tercatat di ledger untuk lot tersebut."""
    h = sha256_hex(content)
    docs = state.lots[lot_id]["docs"]
    match = [d for d in docs if d["hash"] == h]
    return {"hash": h, "cocok": bool(match), "dokumen": match[0]["type"] if match else None}
