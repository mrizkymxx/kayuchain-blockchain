"""Eksperimen untuk laporan: (E1) uji pelanggaran aturan, (E2) deteksi pengubahan data, (E3) kinerja, (E4) penelusuran.

Menjalankan:  python experiments/run_experiments.py   -> results/experiments.json + figures/fig_e*.png
Semua angka pada laporan dibaca dari results/experiments.json (tidak diketik manual).
"""
from __future__ import annotations

import json
import math
import random
import sqlite3
import statistics as st
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from kayuchain import tx as T
from kayuchain.attacks import MUTATIONS, clone_blocks, mutate, rehash_from, remine_from, resign_from
from kayuchain.block import Block, mine
from kayuchain.chain import Blockchain
from kayuchain.crypto import KeyPair, canonical, hash_obj, sha256_hex, verify
from kayuchain.merkle import merkle_proof, merkle_root
from kayuchain.scenario import attack_suite, build_world, expiry_case, run_main_flow
from kayuchain.synthetic import build_synthetic
from kayuchain.trace import trace

RES, FIG = ROOT / "results", ROOT / "figures"
RES.mkdir(exist_ok=True)
FIG.mkdir(exist_ok=True)
plt.rcParams.update({"font.family": "Times New Roman", "font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
OUT: dict = {}
SEED = 2026


def timeit(fn, repeat: int = 1):
    ts = []
    for _ in range(repeat):
        t = time.perf_counter()
        r = fn()
        ts.append(time.perf_counter() - t)
    return r, min(ts)


# ------------------------------------------------------------------ E1
def e1():
    w = build_world()
    ids = run_main_flow(w)
    ref = w.ref.chain
    flow = {"blok": ref.height, "transaksi": sum(len(b.txs) for b in ref.blocks), "lot": len(w.state.lots),
            "node": len(w.net.nodes), "konsisten": len({h["head"] for h in w.net.heads()}) == 1}
    rows = attack_suite(w, ids) + [expiry_case()]
    OUT["e1"] = {
        "rows": rows, "lolos": sum(r["lolos"] for r in rows), "total": len(rows),
        "main_flow": flow,
    }
    print("E1:", OUT["e1"]["lolos"], "/", OUT["e1"]["total"])


# ------------------------------------------------------------------ E2
LEVELS = ["links", "consensus", "full"]
ATTACKS = {
    "A": "Ubah data saja",
    "B": "Ubah + hitung ulang hash",
    "C": "Ubah + hash ulang + tanda tangan penyerang",
    "D": "Ubah + hash ulang + tanda tangan satu validator yang kuncinya bocor",
    "E": "Seperti D, ditambah tanda tangan ulang transaksi dengan kunci pengguna (orang dalam penuh)",
}
E2_MUTATIONS = [m for m in MUTATIONS if m != "ganti_validator"]


def e2(n_blocks=40, cycles=3, reps=12):
    net, keys = build_synthetic(n_blocks, cycles)
    honest = net.nodes[0].chain
    cfg = honest.config
    n_tx = sum(len(b.txs) for b in honest.blocks)
    outsider = KeyPair.from_seed("penyerang-luar")
    keymap = {kp.public_hex: kp for kp in keys.values()}
    honest_digest = hash_obj([b.to_dict() for b in honest.blocks])
    rng = random.Random(SEED)
    results = {a: {"trials": 0, "links": 0, "consensus": 0, "full": 0, "peer": 0, "by_mut": {m: {"n": 0, "full": 0} for m in E2_MUTATIONS}} for a in ATTACKS}
    for a in ATTACKS:
        for m in E2_MUTATIONS:
            done = 0
            guard = 0
            while done < reps and guard < reps * 20:
                guard += 1
                k = rng.randrange(2, honest.height - 1)
                bl = clone_blocks(honest.blocks)
                if not mutate(bl[k], m, rng, outsider.public_hex):
                    continue
                if a == "B":
                    rehash_from(bl, k)
                elif a == "C":
                    resign_from(bl, k, outsider)
                elif a in ("D", "E"):
                    if a == "E":  # orang dalam memegang kunci pengguna: tanda tangan ulang transaksi yang diubah
                        for t in bl[k].txs:
                            if not t.verify_sig() and t.sender in keymap:
                                t.sign(keymap[t.sender])
                    resign_from(bl, k, net.validator_keys[0])
                if hash_obj([b.to_dict() for b in bl]) == honest_digest:
                    continue  # mutasi tidak mengubah apa pun
                r = results[a]
                r["trials"] += 1
                r["by_mut"][m]["n"] += 1
                det = {lv: (not Blockchain.verify_chain(bl, cfg, lv)["ok"]) for lv in LEVELS}
                for lv in LEVELS:
                    r[lv] += det[lv]
                r["by_mut"][m]["full"] += det["full"]
                r["peer"] += (not det["full"]) and bl[-1].hash != honest.head.hash   # lolos verifikasi lokal tetapi head berbeda dari node jujur
                done += 1
    for a in ATTACKS:
        r = results[a]
        r["peer"] = r["peer"] + r["full"]  # deteksi gabungan: verifikasi penuh ATAU head berbeda dari mayoritas node jujur
    OUT["e2"] = {"n_blocks": n_blocks, "n_tx": n_tx, "attacks": ATTACKS, "results": results, "reps_per_mutation": reps,
                 "mutations": E2_MUTATIONS}
    for a in ATTACKS:
        r = results[a]
        print("E2", a, r["trials"], [round(100 * r[l] / r["trials"]) for l in LEVELS + ["peer"]])

    # biaya penulisan ulang pada PoW
    pow_cost = []
    for bits in (8, 12, 14, 16):
        netp, _ = build_synthetic(20, 2, consensus="pow", pow_bits=bits)
        chp = netp.nodes[0].chain
        for tail in (1, 5, 10):
            k = chp.height - tail + 1
            bl = clone_blocks(chp.blocks)
            mutate(bl[k], "ubah_penerima", rng, outsider.public_hex)
            t0 = time.perf_counter()
            attempts = remine_from(bl, k, bits)
            dt = time.perf_counter() - t0
            ok = Blockchain.verify_chain(bl, chp.config, "consensus")["ok"]
            pow_cost.append({"bits": bits, "blok_ditulis_ulang": tail, "percobaan_hash": attempts, "detik": dt, "lolos_verifikasi_setelah_remine": ok})
    OUT["e2"]["pow_rewrite"] = pow_cost
    print("E2 pow", [(p["bits"], p["blok_ditulis_ulang"], round(p["detik"], 3)) for p in pow_cost])


# ------------------------------------------------------------------ E3
def e3():
    perf = {}
    # a) throughput vs ukuran blok (PoA, 4 node, end-to-end termasuk validasi di setiap node)
    rows = []
    for cycles in (1, 3, 8, 16, 33):
        n_blocks = max(3, 66 // cycles)
        t0 = time.perf_counter()
        net, _ = build_synthetic(n_blocks, cycles, n_nodes=4)
        dt = time.perf_counter() - t0
        ch = net.nodes[0].chain
        txs = sum(len(b.txs) for b in ch.blocks)
        rows.append({"tx_per_blok": cycles * 6, "blok": n_blocks, "tx": txs, "detik": dt, "tx_per_detik": txs / dt})
    perf["throughput_poa"] = rows
    # b) PoW: waktu tambang vs kesulitan
    rng = random.Random(SEED)
    pw = []
    for bits in (8, 12, 14, 16, 18, 20):
        ts, at = [], []
        for i in range(8 if bits < 18 else 4):
            header = {"index": i, "prev_hash": sha256_hex(str(i).encode()), "merkle_root": sha256_hex(b"m"), "timestamp": 1, "validator": "x",
                      "consensus": "pow", "difficulty": bits, "nonce": 0, "tx_count": 0}
            t0 = time.perf_counter()
            a = mine(header, bits)
            ts.append(time.perf_counter() - t0)
            at.append(a)
        pw.append({"bits": bits, "detik_rerata": st.mean(ts), "percobaan_rerata": st.mean(at), "teori": 2 ** bits})
    perf["pow"] = pw
    # c) waktu verifikasi vs panjang rantai
    net, _ = build_synthetic(200, 3)
    ch = net.nodes[0].chain
    vt = []
    for h in (10, 25, 50, 100, 150, 200):
        sub = ch.blocks[: h + 1]
        _, dt = timeit(lambda: Blockchain.verify_chain(sub, ch.config, "full"), 3)
        _, dl = timeit(lambda: Blockchain.verify_chain(sub, ch.config, "links"), 3)
        vt.append({"blok": h, "tx": sum(len(b.txs) for b in sub), "detik_full": dt, "detik_links": dl})
    perf["verify"] = vt
    # d) ukuran penyimpanan
    tx_sizes = [len(canonical(t.to_dict())) for b in ch.blocks for t in b.txs]
    hdr = [len(canonical(b.header)) + len(b.sig) for b in ch.blocks[1:]]
    perf["storage"] = {"tx_bytes_rerata": st.mean(tx_sizes), "tx_bytes_maks": max(tx_sizes), "header_plus_sig_bytes": st.mean(hdr),
                       "total_bytes": len(canonical(ch.to_dict())), "tx": len(tx_sizes), "blok": ch.height}
    # e) merkle proof
    mp = []
    for n in (1, 4, 16, 64, 256, 1024):
        leaves = [sha256_hex(str(i).encode()) for i in range(n)]
        p = merkle_proof(leaves, n // 2)
        mp.append({"n": n, "langkah": len(p), "bytes": len(p) * 32})
    perf["merkle"] = mp
    # f) mikro-benchmark kripto
    kp = KeyPair.from_seed("bench")
    msg = b"x" * 256
    sig = kp.sign(msg)
    N = 2000
    _, ts_ = timeit(lambda: [kp.sign(msg) for _ in range(N)])
    _, tv_ = timeit(lambda: [verify(kp.public_hex, msg, sig) for _ in range(N)])
    _, th_ = timeit(lambda: [sha256_hex(msg) for _ in range(20000)])
    perf["crypto"] = {"sign_us": ts_ / N * 1e6, "verify_us": tv_ / N * 1e6, "sha256_us": th_ / 20000 * 1e6}
    # g) pembanding: SQLite tanpa jaminan integritas
    con = sqlite3.connect(":memory:")
    con.execute("create table lots(id text primary key, owner text, volume text, doc text)")
    n_rows = sum(len(b.txs) for b in ch.blocks)
    rows_ = [(f"L{i}", "owner", "10.000", sha256_hex(str(i).encode())) for i in range(n_rows)]
    t0 = time.perf_counter()
    con.executemany("insert into lots values (?,?,?,?)", rows_)
    con.commit()
    dt = time.perf_counter() - t0
    perf["sqlite"] = {"baris": n_rows, "detik": dt, "baris_per_detik": n_rows / dt}
    OUT["e3"] = perf
    print("E3 done", perf["crypto"], perf["sqlite"]["baris_per_detik"])


# ------------------------------------------------------------------ E4
def e4():
    rows = []
    for n_blocks in (20, 60, 120):
        net, keys = build_synthetic(n_blocks, 3)
        ch = net.nodes[0].chain
        s = ch.state
        prods = [l for l in s.lots.values() if l["kind"] == "PRODUK"]
        lots = [l for l in s.lots.values() if l["kind"] == "KAYU"]
        ok = 0
        times = []
        now = net.clock
        for p in prods:
            t0 = time.perf_counter()
            r = trace(s, p["lot_id"], now)
            times.append(time.perf_counter() - t0)
            # kebenaran: setiap produk berasal dari tepat satu lot kayu pemasok (siklus sintetis 1:1)
            ok += r["checks"]["lolos"] and len(p["roots"]) == 1 and s.lots[p["roots"][0]]["creator"] == keys["kth"].public_hex
        rows.append({"lot": len(s.lots), "produk": len(prods), "tx": sum(len(b.txs) for b in ch.blocks),
                     "ms_rerata": 1000 * st.mean(times), "ms_maks": 1000 * max(times), "benar": ok})
    OUT["e4"] = rows
    print("E4", rows)


# ------------------------------------------------------------------ gambar
ATTACKS_SHORT = {"A": "ubah data saja", "B": "+ hitung ulang hash", "C": "+ tanda tangan penyerang luar",
                 "D": "+ kunci satu validator bocor", "E": "+ kunci pengguna bocor (orang dalam penuh)"}


def figures():
    e2d = OUT["e2"]["results"]
    labels = ["Basis data\nkonvensional", "Hash chain\n(tautan + Merkle)", "+ Tanda tangan\nvalidator", "+ Tanda tangan tx\n+ aturan bisnis", "+ Perbandingan\nantar-node"]
    fig, ax = plt.subplots(figsize=(9.4, 4.4))
    width = 0.16
    cols = ["#4C78A8", "#F58518", "#54A24B", "#E45756", "#8172B3"]
    for i, a in enumerate(ATTACKS):
        r = e2d[a]
        vals = [0] + [100 * r[k] / r["trials"] for k in ("links", "consensus", "full", "peer")]
        bars = ax.bar([x + (i - 2) * width for x in range(5)], vals, width, label=f"{a}: {ATTACKS_SHORT[a]}", color=cols[i])
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + 1.5, f"{v:.0f}", ha="center", fontsize=8)
    ax.set_xticks(range(5), labels, fontsize=9)
    ax.set_ylabel("Tingkat deteksi (%)")
    ax.set_ylim(0, 135)
    ax.legend(fontsize=8, loc="upper left", ncol=2, frameon=False)
    plt.tight_layout()
    plt.savefig(FIG / "fig_e2_deteksi.png", dpi=220)
    plt.close()

    p = OUT["e3"]
    fig, ax = plt.subplots(2, 2, figsize=(9.6, 6.6))
    a = ax[0, 0]
    a.plot([r["tx_per_blok"] for r in p["throughput_poa"]], [r["tx_per_detik"] for r in p["throughput_poa"]], "o-", color="#4C78A8")
    a.set_xlabel("Transaksi per blok"); a.set_ylabel("Throughput end-to-end (tx/detik)"); a.set_title("(a) Throughput PoA, 4 node", fontsize=10); a.set_ylim(bottom=0)
    a.grid(alpha=0.3)
    a = ax[0, 1]
    a.semilogy([r["bits"] for r in p["pow"]], [r["detik_rerata"] for r in p["pow"]], "o-", color="#E45756")
    a.set_xlabel("Kesulitan (bit nol di depan hash)"); a.set_ylabel("Waktu penambangan per blok (detik)"); a.set_title("(b) Biaya Proof of Work", fontsize=10)
    a.grid(alpha=0.3, which="both")
    a = ax[1, 0]
    a.plot([r["tx"] for r in p["verify"]], [r["detik_full"] for r in p["verify"]], "o-", label="verifikasi penuh", color="#54A24B")
    a.plot([r["tx"] for r in p["verify"]], [r["detik_links"] for r in p["verify"]], "s--", label="hanya tautan hash", color="#F58518")
    a.set_xlabel("Jumlah transaksi di rantai"); a.set_ylabel("Waktu verifikasi (detik)"); a.set_title("(c) Verifikasi ulang seluruh rantai", fontsize=10)
    a.legend(frameon=False, fontsize=9); a.grid(alpha=0.3)
    a = ax[1, 1]
    a.semilogx([r["n"] for r in p["merkle"]], [r["bytes"] for r in p["merkle"]], "o-", color="#72B7B2", label="ukuran bukti Merkle (byte)")
    a.set_xlabel("Transaksi dalam satu blok"); a.set_ylabel("Ukuran bukti (byte)"); a.set_title("(d) Bukti keanggotaan Merkle", fontsize=10)
    a.grid(alpha=0.3, which="both")
    plt.tight_layout()
    plt.savefig(FIG / "fig_e3_kinerja.png", dpi=220)
    plt.close()


if __name__ == "__main__":
    t0 = time.time()
    only = set(sys.argv[1:]) or {"e1", "e2", "e3", "e4"}
    if only != {"e1", "e2", "e3", "e4"} and (RES / "experiments.json").exists():
        OUT.update(json.loads((RES / "experiments.json").read_text(encoding="utf-8")))
    for name, fn in (("e1", e1), ("e2", e2), ("e3", e3), ("e4", e4)):
        if name in only:
            fn()
    figures()
    OUT["meta"] = {"seed": SEED, "python": sys.version.split()[0], "waktu_total_detik": time.time() - t0}
    (RES / "experiments.json").write_text(json.dumps(OUT, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    print("selesai dalam", round(time.time() - t0, 1), "detik")
