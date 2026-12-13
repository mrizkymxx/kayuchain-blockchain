"""Diagram untuk laporan (matplotlib): swimlane, ERD, struktur blok, arsitektur, alur transaksi, siklus hidup lot."""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle

FIG = Path(__file__).resolve().parents[1] / "figures"
plt.rcParams.update({"font.family": "Times New Roman", "font.size": 10})

GREEN, GREEN_L = "#1f7a45", "#e6f4ea"
BLUE, BLUE_L = "#2f5d9e", "#e8eef8"
ORANGE, ORANGE_L = "#b8620f", "#fff1e0"
RED, RED_L = "#b42318", "#fdecea"
GREY, GREY_L = "#4a5560", "#eef1f4"
PURPLE, PURPLE_L = "#6a4c93", "#f0eaf7"


def canvas(w, h, xlim, ylim):
    fig, ax = plt.subplots(figsize=(w, h))
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.axis("off")
    return fig, ax


def box(ax, xc, yc, w, h, text, fc=GREY_L, ec=GREY, fs=9, bold=False, rounded=True, ls="-", lw=1.1, color="#111", ha="center"):
    x, y = xc - w / 2, yc - h / 2
    p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.12" if rounded else "square,pad=0",
                       fc=fc, ec=ec, lw=lw, ls=ls, mutation_aspect=1)
    ax.add_patch(p)
    tx = xc if ha == "center" else x + 0.08
    ax.text(tx, yc, text, ha=ha, va="center", fontsize=fs, fontweight="bold" if bold else "normal", color=color, linespacing=1.25)


def arrow(ax, p1, p2, text="", color=GREY, lw=1.2, style="-|>", rad=0.0, fs=8, tpos=0.5, toff=(0, 0.12), ls="-", ha="center", bg=True):
    a = FancyArrowPatch(p1, p2, arrowstyle=style, mutation_scale=11, lw=lw, color=color, connectionstyle=f"arc3,rad={rad}", linestyle=ls,
                        shrinkA=0, shrinkB=0)
    ax.add_patch(a)
    if text:
        mx = p1[0] + (p2[0] - p1[0]) * tpos + toff[0]
        my = p1[1] + (p2[1] - p1[1]) * tpos + toff[1]
        ax.text(mx, my, text, ha=ha, va="center", fontsize=fs, color=color,
                bbox=dict(fc="white", ec="none", pad=0.6, alpha=0.9) if bg else None)


# ---------------------------------------------------------------------------- 1. swimlane
def swimlane():
    lanes = ["Regulator\n(Dinas Kehutanan)", "Pemasok kayu\n(KTH / koperasi)", "Auditor\n(LVLK)", "Pengrajin\n(IKM mebel)", "Eksportir /\nPembeli"]
    fig, ax = canvas(11.2, 6.2, (0, 13.4), (-0.45, 5))
    for i, name in enumerate(lanes):
        y = 4 - i
        ax.add_patch(Rectangle((0, y), 13.4, 1, fc="#fafbfc" if i % 2 else "#f2f5f7", ec="#c9d1d8", lw=0.8))
        ax.add_patch(Rectangle((0, y), 1.6, 1, fc=GREEN_L, ec="#c9d1d8", lw=0.8))
        ax.text(0.8, y + 0.5, name, ha="center", va="center", fontsize=9, fontweight="bold", color=GREEN)
    steps = [  # (lane, x, teks, tipe tx)
        (0, 2.6, "Daftarkan\npartisipan", "REGISTER_PARTICIPANT"),
        (1, 4.2, "Daftarkan lot kayu\n+ hash SDoC", "CREATE_LOT"),
        (2, 5.8, "Verifikasi\nlegalitas lot", "VERIFY_LOT"),
        (1, 7.4, "Pecah / pindahkan\nlot ke pengrajin", "SPLIT_LOT / TRANSFER"),
        (3, 8.9, "Produksi mebel\n(kayu → produk)", "TRANSFORM"),
        (2, 10.2, "Terbitkan V-Legal\nproduk", "VERIFY_LOT"),
        (3, 11.5, "Jual ke\neksportir", "TRANSFER"),
        (4, 12.5, "Telusuri\nasal-usul", "query"),
    ]
    pos = []
    for lane, x, t, tx in steps:
        y = 4 - lane + 0.5
        w = 1.42
        box(ax, x, y + 0.06, w, 0.62, t, fc="white", ec=GREEN if tx != "query" else BLUE, fs=7.6)
        ax.text(x, y - 0.36, tx, ha="center", va="center", fontsize=6.4, color=GREY, family="monospace")
        pos.append((x, y + 0.06, w))
    for (x1, y1, w1), (x2, y2, w2) in zip(pos[:-1], pos[1:]):
        if abs(y1 - y2) < 1e-6:
            arrow(ax, (x1 + w1 / 2, y1), (x2 - w2 / 2, y2), color=GREEN)
        else:
            arrow(ax, (x1 + w1 / 2, y1), (x2 - w2 / 2, y2), color=GREEN, rad=0.0)
    # flag
    box(ax, 12.5, 4.5, 1.42, 0.62, "Tandai lot\nbermasalah", fc=RED_L, ec=RED, fs=7.6)
    ax.text(12.5, 4.14, "FLAG_LOT", ha="center", va="center", fontsize=6.4, color=RED, family="monospace")
    ax.text(6.7, -0.22, "Setiap kotak = satu transaksi bertanda tangan yang dicatat pada blok berikutnya", ha="center", va="center", fontsize=8.5, style="italic", color=GREY)
    plt.tight_layout()
    plt.savefig(FIG / "fig_swimlane.png", dpi=220)
    plt.close()


# ---------------------------------------------------------------------------- 2. ERD
def entity(ax, x, y, w, title, attrs, color=GREEN, fill=GREEN_L, row=0.28, fs=8.2):
    h = 0.42 + row * len(attrs)
    ax.add_patch(Rectangle((x, y - h), w, h, fc="white", ec=color, lw=1.3))
    ax.add_patch(Rectangle((x, y - 0.42), w, 0.42, fc=fill, ec=color, lw=1.3))
    ax.text(x + w / 2, y - 0.21, title, ha="center", va="center", fontsize=9.5, fontweight="bold", color=color)
    for i, a in enumerate(attrs):
        key = a.startswith("PK") or a.startswith("FK")
        ax.text(x + 0.1, y - 0.42 - row * (i + 0.5), a, ha="left", va="center", fontsize=fs, family="monospace" if False else None,
                fontweight="bold" if a.startswith("PK") else "normal", color="#222" if not a.startswith("FK") else BLUE)
    return (x, y, w, h)


def erd():
    fig, ax = canvas(11.6, 7.4, (0, 15.4), (0, 9.4))
    P = entity(ax, 0.3, 9.1, 3.9, "PARTICIPANT", ["PK  pub_key (Ed25519)", "    name", "    role  {REGULATOR, SUPPLIER,", "          MANUFACTURER, AUDITOR, BUYER}", "    since_block"], BLUE, BLUE_L)
    B = entity(ax, 11.2, 9.1, 4.0, "BLOCK", ["PK  index", "    hash  = SHA-256(header)", "    prev_hash", "    merkle_root", "    timestamp", "    validator, consensus", "    nonce / difficulty", "    sig  (tanda tangan validator)"], GREY, GREY_L)
    TX = entity(ax, 5.9, 9.1, 4.2, "TRANSACTION", ["PK  tx_id = SHA-256(body)", "FK  sender → PARTICIPANT", "FK  block_index → BLOCK", "    type  {CREATE_LOT, VERIFY_LOT,", "          TRANSFER, SPLIT_LOT, TRANSFORM,", "          FLAG_LOT, REGISTER_PARTICIPANT}", "    nonce, timestamp", "    payload  (JSON)", "    sig  (Ed25519)"], GREEN, GREEN_L)
    L = entity(ax, 5.9, 4.1, 4.4, "LOT  (world state)", ["PK  lot_id", "    kind  {KAYU, PRODUK}", "    name, species[]", "    volume_m3 (3 desimal), units", "FK  owner → PARTICIPANT", "    status {ACTIVE, SPLIT, CONSUMED}", "    origin {desa, kecamatan, lat, lon}", "    verified {by, doc_hash, valid_until}", "    flagged {by, reason}", "    roots[]  (lot bahan baku asal)"], ORANGE, ORANGE_L)
    D = entity(ax, 0.3, 4.1, 3.9, "DOCUMENT (hash on-chain)", ["PK  doc_hash = SHA-256(berkas)", "FK  lot_id → LOT", "FK  issuer → PARTICIPANT", "FK  tx_id → TRANSACTION", "    doc_type (SDoC, S-LK, V-Legal)", "    berkas asli: penyimpanan off-chain"], PURPLE, PURPLE_L)
    E = entity(ax, 11.2, 4.1, 4.0, "LOT_EVENT (riwayat)", ["PK  (lot_id, tx_id)", "FK  lot_id → LOT", "FK  tx_id → TRANSACTION", "    type, by, height", "    note"], GREY, GREY_L)
    # relasi (garis + kardinalitas)
    def rel(p1, p2, l1, l2, rad=0.0):
        a = FancyArrowPatch(p1, p2, arrowstyle="-", lw=1.2, color=GREY, connectionstyle=f"arc3,rad={rad}")
        ax.add_patch(a)
        ax.text(p1[0] + (p2[0] - p1[0]) * 0.12, p1[1] + (p2[1] - p1[1]) * 0.12 + 0.17, l1, fontsize=9, fontweight="bold", color=GREY, ha="center")
        ax.text(p1[0] + (p2[0] - p1[0]) * 0.88, p1[1] + (p2[1] - p1[1]) * 0.88 + 0.17, l2, fontsize=9, fontweight="bold", color=GREY, ha="center")
    rel((4.2, 8.2), (5.9, 8.2), "1", "N")                 # participant -> transaction (sender)
    rel((10.1, 8.2), (11.2, 8.2), "N", "1")               # transaction -> block
    rel((3.0, 9.1 - 2.0 - 0.1), (6.2, 4.1 + 0.0), "1", "N", rad=0.0) if False else None
    rel((2.2, 9.1 - 0.42 - 0.28 * 5), (2.2, 4.1), "1", "N")  # participant -> document (issuer)
    ax.text(2.35, 6.2, "menerbitkan", fontsize=8, color=GREY, style="italic")
    rel((4.2, 3.0), (5.9, 3.0), "N", "1")                 # document -> lot
    rel((8.0, 9.1 - 0.42 - 0.28 * 9), (8.0, 4.1), "1", "N")  # transaction -> lot (membuat/mengubah)
    ax.text(8.15, 5.5, "mengubah state", fontsize=8, color=GREY, style="italic")
    rel((10.3, 3.0), (11.2, 3.0), "1", "N")               # lot -> event
    # relasi diri (parents[])
    ax.add_patch(FancyArrowPatch((6.5, 4.1), (7.5, 4.1), arrowstyle="-|>", mutation_scale=10, lw=1.3, color=ORANGE, connectionstyle="arc3,rad=-1.6"))
    ax.text(6.4, 5.35, "parents[]  (N : M)", fontsize=8, color=ORANGE, ha="center", va="center", fontweight="bold")
    ax.text(6.4, 5.0, "produk berasal dari banyak lot;\nlot dapat dipecah", fontsize=7.4, color=ORANGE, ha="center", va="center")
    ax.text(7.7, 0.35, "Penomoran: PK = primary key, FK = foreign key. Entitas BLOCK, TRANSACTION, DOCUMENT(hash), LOT_EVENT berada di ledger (append-only);\nLOT dan PARTICIPANT adalah world state yang dapat dibangun ulang dari ledger.", ha="center", fontsize=8, style="italic", color=GREY)
    plt.tight_layout()
    plt.savefig(FIG / "fig_erd.png", dpi=220)
    plt.close()


# ---------------------------------------------------------------------------- 3. struktur blok
def struktur_blok():
    fig, ax = canvas(11.2, 6.2, (0, 14.4), (0, 8))
    xs = [1.9, 6.4, 10.9]
    names = ["Blok  #n−1", "Blok  #n", "Blok  #n+1"]
    for i, (x, nm) in enumerate(zip(xs, names)):
        ax.add_patch(Rectangle((x - 1.9, 4.2), 3.8, 3.4, fc="white", ec=GREEN, lw=1.4))
        ax.add_patch(Rectangle((x - 1.9, 7.1), 3.8, 0.5, fc=GREEN_L, ec=GREEN, lw=1.4))
        ax.text(x, 7.35, nm, ha="center", va="center", fontsize=10, fontweight="bold", color=GREEN)
        fields = [("prev_hash", f"H(blok #{['n−2', 'n−1', 'n'][i]})"), ("merkle_root", f"MR{['₁', '₂', '₃'][i]}"), ("timestamp", "t"),
                  ("validator", "pk"), ("tanda tangan", "σ")]
        for j, (k, v) in enumerate(fields):
            ax.text(x - 1.75, 6.75 - j * 0.45, k, fontsize=8.6, ha="left", va="center", family="monospace", color="#222")
            ax.text(x + 1.75, 6.75 - j * 0.45, v, fontsize=8.6, ha="right", va="center", color=BLUE)
        ax.plot([x - 1.9, x + 1.9], [4.62, 4.62], color="#c9d1d8", lw=0.8)
        ax.text(x, 4.4, "daftar transaksi (tx₁ … txₘ)", ha="center", va="center", fontsize=8.4, style="italic", color=GREY)
    for a, b in ((0, 1), (1, 2)):
        arrow(ax, (xs[b] - 1.9, 6.75), (xs[a] + 1.9, 6.75), "", color=RED, lw=1.5, rad=0.0)
    ax.text(4.15, 7.0, "tautan hash", fontsize=8, color=RED, ha="center", va="bottom")
    ax.text(8.65, 7.0, "tautan hash", fontsize=8, color=RED, ha="center", va="bottom")
    # merkle tree under block n
    cx = 6.4
    leaves = [cx - 2.25, cx - 0.75, cx + 0.75, cx + 2.25]
    for i, x in enumerate(leaves):
        box(ax, x, 0.7, 1.15, 0.55, f"H(tx{i + 1})", fc=GREEN_L, ec=GREEN, fs=8.5)
    n12, n34 = cx - 1.5, cx + 1.5
    box(ax, n12, 1.95, 1.5, 0.55, "H(H₁‖H₂)", fc=BLUE_L, ec=BLUE, fs=8.5)
    box(ax, n34, 1.95, 1.5, 0.55, "H(H₃‖H₄)", fc=BLUE_L, ec=BLUE, fs=8.5)
    box(ax, cx, 3.2, 1.9, 0.55, "Merkle root", fc=ORANGE_L, ec=ORANGE, fs=9, bold=True)
    for i, x in enumerate(leaves):
        arrow(ax, (x, 0.98), ((n12 if i < 2 else n34), 1.67), color=GREY, lw=0.9)
    arrow(ax, (n12, 2.23), (cx - 0.3, 2.93), color=GREY, lw=0.9)
    arrow(ax, (n34, 2.23), (cx + 0.3, 2.93), color=GREY, lw=0.9)
    arrow(ax, (cx, 3.48), (cx, 4.2), "tercatat di header", color=ORANGE, lw=1.2, toff=(1.3, 0))
    ax.text(1.8, 2.6, "Mengubah satu transaksi\n⇒ hash daun berubah\n⇒ Merkle root berubah\n⇒ hash blok berubah\n⇒ prev_hash blok berikutnya\n    tidak cocok", ha="left", va="center", fontsize=8.6, color=RED,
            bbox=dict(fc=RED_L, ec=RED, lw=0.8, boxstyle="round,pad=0.4"))
    ax.text(11.9, 2.6, "Bukti keanggotaan transaksi\ncukup log₂(m) hash\n(1024 tx → 10 hash = 320 byte)", ha="left", va="center", fontsize=8.6, color=GREY)
    plt.tight_layout()
    plt.savefig(FIG / "fig_struktur_blok.png", dpi=220)
    plt.close()


# ---------------------------------------------------------------------------- 4. arsitektur
def arsitektur():
    fig, ax = canvas(11.2, 7.4, (0, 14.4), (0, 9.6))
    # lapisan pengguna
    ax.text(0.2, 9.35, "Lapisan pengguna", fontsize=9, fontweight="bold", color=GREY, va="center")
    for i, (t, c) in enumerate([("Regulator", BLUE), ("Pemasok kayu", GREEN), ("Auditor LVLK", ORANGE), ("Pengrajin IKM", GREEN), ("Eksportir/Pembeli", BLUE)]):
        box(ax, 1.35 + i * 2.25, 8.7, 2.05, 0.55, t, fc="white", ec=c, fs=8.4, bold=True, color=c)
    # kunci
    box(ax, 13.1, 8.7, 2.5, 0.8, "Dompet kunci\nEd25519 (privat\ntetap di pengguna)", fc=PURPLE_L, ec=PURPLE, fs=7.6)
    # lapisan aplikasi
    ax.add_patch(Rectangle((0.2, 6.75), 11.6, 1.2, fc=BLUE_L, ec=BLUE, lw=1.2, alpha=0.55))
    ax.text(0.35, 7.7, "Lapisan aplikasi", fontsize=9, fontweight="bold", color=BLUE, va="center")
    for i, t in enumerate(["Block explorer\n(web)", "REST API\n(JSON)", "CLI\n(demo, uji)", "Penelusuran\n(trace) & verifikasi\ndokumen"]):
        box(ax, 2.0 + i * 2.8, 7.15, 2.4, 0.78, t, fc="white", ec=BLUE, fs=8.4)
    # node
    ax.add_patch(Rectangle((0.2, 2.55), 11.6, 3.95, fc=GREEN_L, ec=GREEN, lw=1.2, alpha=0.5))
    ax.text(0.35, 6.25, "Lapisan node blockchain (setiap node menjalankan seluruh komponen ini)", fontsize=9, fontweight="bold", color=GREEN, va="center")
    comps = [
        (2.0, 5.5, "Tx pool\n(mempool)", GREEN), (5.0, 5.5, "Aturan bisnis\n(state machine lot)", ORANGE), (8.0, 5.5, "Konsensus PoA\n(validator bergilir)", RED), (10.6, 5.5, "Pembentuk blok\n+ Merkle tree", GREEN),
        (2.0, 4.0, "Ledger\n(rantai blok,\nappend-only)", GREY), (5.0, 4.0, "World state\n(lot, partisipan,\nnonce)", GREY), (8.0, 4.0, "Kripto: SHA-256,\nEd25519", PURPLE), (10.6, 4.0, "Verifikasi ulang\nrantai & sinkronisasi", BLUE),
    ]
    for x, y, t, c in comps:
        box(ax, x, y, 2.5 if x < 10 else 2.2, 0.95, t, fc="white", ec=c, fs=8.3)
    for x in (2.0, 5.0, 8.0):
        pass
    arrow(ax, (3.25, 5.5), (3.75, 5.5), color=GREY); arrow(ax, (6.25, 5.5), (6.75, 5.5), color=GREY); arrow(ax, (9.25, 5.5), (9.5, 5.5), color=GREY)
    arrow(ax, (10.6, 5.02), (10.6, 4.5), color=GREY)
    arrow(ax, (9.5, 4.0), (9.25, 4.0), color=GREY); arrow(ax, (6.75, 4.0), (6.25, 4.0), color=GREY)
    arrow(ax, (3.75, 4.0), (3.25, 4.0), color=GREY)
    ax.text(6.0, 2.85, "Tx diterima → ditandatangani & dicek → diterapkan ke state (atomik) → dikemas dalam blok → ditandatangani validator → direplikasi", fontsize=8, style="italic", color=GREY, ha="center")
    # jaringan
    ax.add_patch(Rectangle((0.2, 0.3), 11.6, 1.85, fc=GREY_L, ec=GREY, lw=1.2, alpha=0.7))
    ax.text(0.35, 1.9, "Jaringan peer-to-peer (permissioned)", fontsize=9, fontweight="bold", color=GREY, va="center")
    nodes = [(1.9, "Node 1\nvalidator"), (4.8, "Node 2\nvalidator"), (7.7, "Node 3\nvalidator"), (10.4, "Node 4\nfull node")]
    for x, t in nodes:
        box(ax, x, 0.95, 2.1, 0.8, t, fc="white", ec=GREEN, fs=8.5, bold=True, color=GREEN)
    for (x1, _), (x2, _) in zip(nodes[:-1], nodes[1:]):
        arrow(ax, (x1 + 1.05, 0.95), (x2 - 1.05, 0.95), style="<|-|>", color=GREEN)
    arrow(ax, (1.9, 1.35), (4.8, 1.35), style="<|-|>", color=GREEN, rad=-0.25)
    arrow(ax, (7.7, 1.35), (10.4, 1.35), style="<|-|>", color=GREEN, rad=-0.25)
    # off-chain
    box(ax, 13.1, 4.4, 2.5, 3.0, "Penyimpanan\noff-chain\n\nberkas SDoC,\nS-LK, V-Legal\n(PDF)\n\nhanya hash SHA-256\ndisimpan di ledger", fc=ORANGE_L, ec=ORANGE, fs=8)
    arrow(ax, (11.85, 4.4), (11.9, 4.4), "", color=ORANGE)
    arrow(ax, (6.0, 8.4), (6.0, 7.95), "tanda tangan tx", color=PURPLE, toff=(1.2, 0), fs=7.6)
    arrow(ax, (6.0, 6.75), (6.0, 6.5), color=BLUE)
    arrow(ax, (6.0, 2.55), (6.0, 2.15), "replikasi blok", color=GREEN, toff=(1.0, 0), fs=7.6)
    plt.tight_layout()
    plt.savefig(FIG / "fig_arsitektur.png", dpi=220)
    plt.close()


# ---------------------------------------------------------------------------- 5. alur transaksi (sequence)
def alur_transaksi():
    fig, ax = canvas(11.2, 6.6, (0, 14.2), (0, 9.4))
    lifelines = [(1.6, "Pengguna\n(dompet kunci)", BLUE), (5.0, "Node penerima\n(API + mempool)", GREEN), (8.6, "Validator giliran\n(proposer)", ORANGE), (12.2, "Node lain\n(validator & full)", GREEN)]
    for x, t, c in lifelines:
        box(ax, x, 8.85, 2.6, 0.9, t, fc="white", ec=c, fs=9, bold=True, color=c)
        ax.plot([x, x], [8.35, 0.5], color=c, lw=1, ls=(0, (4, 3)), alpha=0.6)
    X = {k: v[0] for k, v in zip("PNVO", lifelines)}
    steps = [
        ("P", "N", 7.8, "1. Susun transaksi,\ntandatangani dengan kunci privat", BLUE),
        ("N", "N", 7.0, "2. Cek tanda tangan,\nmasukkan ke mempool", GREEN),
        ("N", "V", 6.2, "3. Siarkan tx ke peer", GREEN),
        ("N", "O", 5.6, "", GREEN),
        ("V", "V", 5.0, "4. Terapkan tx berurutan ke state\n(peran, kepemilikan, aturan volume);\ntolak yang melanggar", ORANGE),
        ("V", "V", 3.9, "5. Susun blok: Merkle root, prev_hash,\ntandatangani hash blok", ORANGE),
        ("V", "O", 3.1, "6. Siarkan blok", ORANGE),
        ("V", "N", 2.8, "", ORANGE),
        ("O", "O", 2.0, "7. Tiap node memverifikasi ulang: tautan hash,\ntanda tangan validator & transaksi,\naturan bisnis → tambahkan ke ledger", GREEN),
        ("N", "P", 0.9, "8. Status final: tx tercatat di blok #n", GREEN),
    ]
    for a, b, y, t, c in steps:
        if a == b:
            x = X[a]
            box(ax, x + 1.6 if a != "O" else x - 1.7, y, 3.0 if a != "O" else 3.1, 0.82 if t.count("\n") < 2 else 1.0, t, fc="white", ec=c, fs=7.8, rounded=True)
        else:
            arrow(ax, (X[a], y), (X[b], y), t if t else "", color=c, lw=1.3, fs=7.8, toff=(0, 0.28))
    plt.tight_layout()
    plt.savefig(FIG / "fig_alur_transaksi.png", dpi=220)
    plt.close()


# ---------------------------------------------------------------------------- 6. siklus hidup lot
def siklus_lot():
    fig, ax = canvas(11.4, 6.6, (0, 15.4), (0, 8.4))
    W = 2.8
    S = {
        "baru": (1.7, 6.2, "KAYU terdaftar\n(ACTIVE, belum\nterverifikasi)", GREEN, GREEN_L),
        "ver": (6.4, 6.2, "KAYU terverifikasi\n(ACTIVE, S-LK\nberlaku)", GREEN, GREEN_L),
        "pecah": (10.6, 7.4, "DIPECAH (SPLIT)\nanak ACTIVE mewarisi\nverifikasi", GREY, GREY_L),
        "pakai": (10.6, 5.0, "DIKONSUMSI\n(CONSUMED)", GREY, GREY_L),
        "prod": (10.6, 2.6, "PRODUK terdaftar\n(ACTIVE, belum\nV-Legal)", ORANGE, ORANGE_L),
        "pver": (6.4, 2.6, "PRODUK ber-V-Legal\n(boleh dijual)", ORANGE, ORANGE_L),
        "beredar": (1.7, 2.6, "PRODUK di pembeli\n(ketelusuran penuh)", BLUE, BLUE_L),
        "flag": (13.9, 5.0, "DITANDAI\n(FLAGGED)\nlot dan seluruh\nturunannya\ndiblokir", RED, RED_L),
        "exp": (6.4, 0.65, "Verifikasi kedaluwarsa:\ntidak boleh beredar\nsebelum diverifikasi ulang", RED, RED_L),
    }
    for k, (x, y, t, ec, fc) in S.items():
        box(ax, x, y, W if k != "flag" else 2.6, 1.15 if k != "flag" else 1.6, t, fc=fc, ec=ec, fs=8.2)
    arrow(ax, (3.1, 6.2), (5.0, 6.2), "VERIFY_LOT (auditor)", color=GREEN, toff=(0, 0.3), fs=7.6)
    ax.add_patch(FancyArrowPatch((5.7, 6.8), (7.1, 6.8), arrowstyle="-|>", mutation_scale=11, lw=1.2, color=GREEN, connectionstyle="arc3,rad=-1.5"))
    ax.text(6.4, 8.0, "TRANSFER (ganti pemilik)", fontsize=7.6, color=GREEN, ha="center")
    arrow(ax, (7.8, 6.5), (9.2, 7.2), "SPLIT_LOT", color=GREY, toff=(-0.25, 0.3), fs=7.6)
    arrow(ax, (7.8, 5.9), (9.2, 5.2), "TRANSFORM\n(pengrajin)", color=GREY, toff=(-0.15, -0.5), fs=7.6)
    arrow(ax, (10.6, 4.42), (10.6, 3.18), "lahir produk", color=ORANGE, toff=(0.95, 0), fs=7.6)
    arrow(ax, (9.2, 2.6), (7.8, 2.6), "VERIFY_LOT (V-Legal)", color=ORANGE, toff=(0, 0.3), fs=7.6)
    arrow(ax, (5.0, 2.6), (3.1, 2.6), "TRANSFER", color=BLUE, toff=(0, 0.3), fs=7.6)
    arrow(ax, (13.9, 6.7), (13.9, 5.82), "", color=RED)
    ax.text(13.9, 7.45, "FLAG_LOT (regulator / auditor)\ndari state mana pun", fontsize=7.6, color=RED, ha="center", va="center")
    arrow(ax, (6.4, 2.02), (6.4, 1.23), "masa berlaku habis", color=RED, ls="--", toff=(1.3, 0), fs=7.6)
    plt.tight_layout()
    plt.savefig(FIG / "fig_siklus_lot.png", dpi=220)
    plt.close()


if __name__ == "__main__":
    swimlane()
    erd()
    struktur_blok()
    arsitektur()
    alur_transaksi()
    siklus_lot()
    print("diagram selesai:", sorted(p.name for p in FIG.glob("fig_*.png")))
