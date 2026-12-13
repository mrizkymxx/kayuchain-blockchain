"""CLI: python -m kayuchain {demo|tamper|serve|test}"""
from __future__ import annotations

import argparse
import json
import random
import sys
import unittest
from pathlib import Path

from . import __version__
from .attacks import mutate
from .scenario import attack_suite, build_world, expiry_case, run_main_flow
from .trace import trace


def _p(s: str = "") -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    print(s)


def tree_lines(n: dict, depth: int = 0) -> list[str]:
    ver = "✓ terverifikasi" if n["verified"] and n["verified"]["valid_now"] else "✗ belum terverifikasi"
    org = f" asal {n['origin']['desa']}, {n['origin']['kecamatan']}" if n["origin"] else ""
    qty = f"{n['units']} unit / {n['volume_m3']} m³" if n["units"] else f"{n['volume_m3']} m³"
    lines = [f"{'   ' * depth}{'└─ ' if depth else ''}{n['lot_id']}  {n['name']}  [{qty}]  {ver}{org}  (pemilik: {n['owner']})"]
    for p in n["parents"]:
        lines += tree_lines(p, depth + 1)
    return lines


def cmd_demo(args) -> int:
    w = build_world(consensus=args.consensus)
    _p(f"KayuChain {__version__}: jaringan {len(w.net.nodes)} node, konsensus {args.consensus.upper()}")
    ids = run_main_flow(w)
    ref = w.ref.chain
    _p(f"\nLedger: {ref.height} blok, {sum(len(b.txs) for b in ref.blocks)} transaksi")
    for b in ref.blocks[1:]:
        _p(f"  #{b.index:<2} {b.hash[:12]}…  prev {b.header['prev_hash'][:8]}…  merkle {b.header['merkle_root'][:8]}…  tx={len(b.txs)}")
        for t in b.txs:
            _p(f"        {t.type:<20} oleh {w.state.name_of(t.sender)}")
    _p("\nKetelusuran produk jadi → asal kayu:")
    r = trace(w.state, ids["produk"], w.net.clock)
    for line in tree_lines(r["tree"]):
        _p("  " + line)
    c = r["checks"]
    _p(f"\nPemeriksaan: bahan baku terverifikasi={c['semua_bahan_baku_terverifikasi']}, tidak ada lot ditandai={c['tidak_ada_lot_ditandai']}, "
       f"asal={'; '.join(c['asal'])}  → {'LOLOS' if c['lolos'] else 'GAGAL'}")
    _p("\nUji pelanggaran aturan (semua harus ditolak):")
    rows = attack_suite(w, ids) + [expiry_case()]
    for r in rows:
        _p(f"  {r['no']:<4} {'✓' if r['lolos'] else '✗'} {r['hasil']:<22} {r['skenario']}")
    ok = all(r["lolos"] for r in rows)
    _p(f"\n{sum(r['lolos'] for r in rows)}/{len(rows)} skenario ditolak sesuai harapan." if ok else "\nADA SKENARIO YANG TIDAK SESUAI HARAPAN.")
    return 0 if ok else 1


def cmd_tamper(args) -> int:
    w = build_world()
    run_main_flow(w)
    victim = w.net.nodes[3]
    _p("Kondisi awal:")
    for h in w.net.heads():
        _p(f"  {h['node']}: tinggi={h['height']} head={h['head'][:10]}… valid={h['valid']}")
    b = next(b for b in victim.chain.blocks if any(t.type == "TRANSFER" for t in b.txs))
    mutate(b, "ubah_penerima", random.Random(1), w.pub("buyer"))
    _p(f"\n[SERANGAN] {victim.name}: penerima transfer pada blok #{b.index} diubah.")
    rep = victim.integrity()
    _p(f"  verifikasi {victim.name}: valid={rep['ok']}  kode={rep['code']}  blok rusak=#{rep['bad_index']}")
    _p(f"  node lain tetap valid: {[n.name for n in w.net.nodes if n.integrity()['ok']]}")
    w.net.sync(victim)
    rep = victim.integrity()
    _p(f"\nSinkronisasi dari peer jujur → {victim.name}: valid={rep['ok']}  head={victim.chain.head.hash[:10]}…")
    return 0 if rep["ok"] else 1


def cmd_serve(args) -> int:
    from .server import serve
    serve(port=args.port, seed=args.seed, consensus=args.consensus)
    return 0


def cmd_test(args) -> int:
    suite = unittest.defaultTestLoader.discover(str(Path(__file__).resolve().parents[1] / "tests"))
    return 0 if unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful() else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="kayuchain", description="Prototipe blockchain ketertelusuran kayu & mebel Jepara")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("demo", help="jalankan skenario utama + uji pelanggaran aturan")
    d.add_argument("--consensus", choices=["poa", "pow"], default="poa")
    d.set_defaults(fn=cmd_demo)
    sub.add_parser("tamper", help="demo pengubahan data di satu node, deteksi, dan pemulihan").set_defaults(fn=cmd_tamper)
    s = sub.add_parser("serve", help="jalankan block explorer web")
    s.add_argument("--port", type=int, default=8765)
    s.add_argument("--seed", action="store_true", help="isi dengan skenario utama")
    s.add_argument("--consensus", choices=["poa", "pow"], default="poa")
    s.set_defaults(fn=cmd_serve)
    sub.add_parser("test", help="jalankan seluruh unit test").set_defaults(fn=cmd_test)
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
