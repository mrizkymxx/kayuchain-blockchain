"""Slide presentasi KayuChain (10 slide). Angka dibaca dari results/experiments.json."""
import json
import os

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG = os.path.join(ROOT, "figures")
OUT = os.path.join(ROOT, "slides", "Slide_KayuChain_Teknologi_Blockchain.pptx")
LOGO = r"C:\Users\M RIZKY\Documents\logo_unisnu_resmi.jpg"
X = json.load(open(os.path.join(ROOT, "results", "experiments.json"), encoding="utf-8"))
E1, E2, E3 = X["e1"], X["e2"], X["e3"]
R = E2["results"]

GREEN = RGBColor(0x1B, 0x5E, 0x3B)
DARK = RGBColor(0x1F, 0x29, 0x33)
GREY = RGBColor(0x5F, 0x6B, 0x76)
LIGHT = RGBColor(0xF1, 0xF5, 0xF2)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
RED = RGBColor(0xB4, 0x2A, 0x2A)
FONT = "Calibri"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
W, H = 13.333, 7.5


def tb(slide, x, y, w, h, paras, size=18, color=DARK, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, spacing=1.0, after=6):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.05)
    tf.margin_top = tf.margin_bottom = Inches(0.03)
    first = True
    for item in paras:
        if isinstance(item, str):
            item = {"t": item}
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.alignment = item.get("align", align)
        p.line_spacing = spacing
        p.space_after = Pt(item.get("after", after))
        runs = item["t"] if isinstance(item["t"], list) else [(item["t"], item.get("bold", bold))]
        bullet = item.get("bullet")
        if bullet:
            runs = [("•  ", False)] + list(runs)
        for text, b in runs:
            r = p.add_run()
            r.text = text
            r.font.name = FONT
            r.font.size = Pt(item.get("size", size))
            r.font.bold = b
            r.font.color.rgb = item.get("color", color)
    return box


def rect(slide, x, y, w, h, fill, line=None, shape=MSO_SHAPE.RECTANGLE):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(0.75)
    s.shadow.inherit = False
    return s


def pic(slide, path, x, y, w, h, align="c"):
    """Letakkan gambar dengan rasio asli di dalam kotak (x, y, w, h)."""
    iw, ih = Image.open(path).size
    sc = min(w / iw, h / ih)
    pw, ph = iw * sc, ih * sc
    px = x + (w - pw) / 2 if align == "c" else x
    py = y + (h - ph) / 2 if align == "c" else y
    return slide.shapes.add_picture(path, Inches(px), Inches(py), Inches(pw), Inches(ph))


def base(title, n, subtitle=None):
    s = prs.slides.add_slide(BLANK)
    rect(s, 0, 0, W, 0.12, GREEN)
    tb(s, 0.6, 0.35, 12.1, 0.8, [title], size=30, bold=True, color=GREEN, anchor=MSO_ANCHOR.MIDDLE)
    if subtitle:
        tb(s, 0.6, 1.05, 12.1, 0.45, [subtitle], size=15, color=GREY)
    tb(s, 0.6, 7.05, 9, 0.3, ["KayuChain  |  Teknologi Blockchain  |  UNISNU Jepara"], size=10, color=GREY)
    tb(s, 11.9, 7.05, 0.85, 0.3, [str(n)], size=10, color=GREY, align=PP_ALIGN.RIGHT)
    return s


def card(slide, x, y, w, h, head, lines, size=15, headsize=16, fill=LIGHT, headcolor=GREEN):
    rect(slide, x, y, w, h, fill)
    rect(slide, x, y, 0.07, h, headcolor)
    paras = [{"t": head, "bold": True, "size": headsize, "color": headcolor, "after": 6}]
    paras += [{"t": l, "size": size, "after": 4} for l in lines]
    tb(slide, x + 0.2, y + 0.1, w - 0.35, h - 0.2, paras, size=size)


def notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


# ---------------------------------------------------------------- 1 cover
s = prs.slides.add_slide(BLANK)
rect(s, 0, 0, W, H, GREEN)
rect(s, 0, 5.55, W, 1.95, RGBColor(0x14, 0x47, 0x2C))
s.shapes.add_picture(LOGO, Inches(0.7), Inches(0.6), height=Inches(1.25))
tb(s, 2.15, 0.75, 9, 0.5, ["Proyek Akhir PjBL Sumatif  |  Teknologi Blockchain"], size=17, color=RGBColor(0xCF, 0xE5, 0xD6))
tb(s, 0.7, 2.1, 11.9, 1.6, ["KayuChain"], size=64, bold=True, color=WHITE)
tb(s, 0.7, 3.35, 11.5, 1.6, ["Prototipe blockchain untuk ketelusuran dan integritas data kayu dan mebel Jepara"], size=28, color=WHITE)
tb(s, 0.7, 4.7, 11.5, 0.5, ["Studi kasus: rantai pasok kayu hingga mebel ekspor dan verifikasi legalitas (SVLK)"], size=16, color=RGBColor(0xCF, 0xE5, 0xD6))
tb(s, 0.7, 5.8, 8, 1.2, [{"t": "Muhammad Rizky  (NIM 231250000522)", "bold": True, "size": 18, "color": WHITE},
                         {"t": "S1 Sistem Informasi, UNISNU Jepara", "size": 15, "color": RGBColor(0xCF, 0xE5, 0xD6)}])
tb(s, 8.2, 5.8, 4.5, 1.2, [{"t": "Dosen pengampu", "size": 13, "color": RGBColor(0xCF, 0xE5, 0xD6), "align": PP_ALIGN.RIGHT},
                           {"t": "Dr. Joko Minardi, S.Kom., M.Kom.", "bold": True, "size": 16, "color": WHITE, "align": PP_ALIGN.RIGHT}])
notes(s, "Perkenalan: nama, kasus yang dipilih, dan gambaran isi presentasi (masalah, desain, demo, hasil uji, kesimpulan).")

# ---------------------------------------------------------------- 2 masalah
s = base("Masalah: legalitas kayu sulit dibuktikan lintas pihak", 2, "Mebel Jepara: ekspor sekitar USD 150 juta per tahun, didominasi usaha mikro dan kecil")
stats = [("11 dari 117", "responden survei di Jepara yang bersertifikat SVLK (CIFOR, 2020)"),
         ("3.087", "unit usaha mebel tercatat bersertifikat SVLK dari sekitar 160 ribu produsen (hingga Nov. 2020)"),
         ("2016", "Indonesia pertama di dunia yang menerbitkan lisensi FLEGT (FAO, 2019)")]
for i, (big, small) in enumerate(stats):
    x = 0.6 + i * 4.1
    rect(s, x, 1.7, 3.9, 1.85, LIGHT)
    tb(s, x + 0.15, 1.75, 3.6, 0.8, [big], size=34, bold=True, color=GREEN)
    tb(s, x + 0.15, 2.55, 3.6, 1.0, [small], size=14, color=GREY)
tb(s, 0.6, 3.85, 6.0, 0.4, ["Akar masalah: dokumen terpisah"], size=19, bold=True, color=GREEN)
tb(s, 0.6, 4.3, 6.1, 2.6, [{"t": t, "bullet": True, "size": 16, "after": 7} for t in [
    "Dokumen tersimpan terpisah di tiap pihak, bisa hilang atau diganti",
    "Perajin hampir tidak mencatat transaksi; DKP tidak tertib",
    "Kayu tak berdokumen dapat ‘dicuci’ ke produk berdokumen",
    "Tidak ada satu pihak yang dipercaya semua pihak"]])
tb(s, 7.0, 3.85, 5.7, 0.4, ["Pertanyaan yang dijawab proyek ini"], size=19, bold=True, color=GREEN)
tb(s, 7.0, 4.3, 5.7, 2.6, [{"t": t, "bullet": True, "size": 16, "after": 7} for t in [
    "Bagaimana skema data yang transparan dan konsisten?",
    "Bagaimana arsitektur dan komponen inti yang sesuai?",
    "Sejauh mana blockchain meningkatkan integritas dan keamanan, dan apa batasnya?"]])
notes(s, "Sumber: CIFOR (Dermawan dkk., 2020) untuk angka SVLK dan pencatatan; FAO (2019) untuk nilai ekspor dan lisensi FLEGT 2016.")

# ---------------------------------------------------------------- 3 kelayakan & aktor
s = base("Mengapa blockchain permissioned?", 3, "Penilaian kelayakan (Wüst & Gervais, 2018) dan lima peran pada rantai pasok")
rows = [("Perlu state bersama?", "Ya: kepemilikan, verifikasi, riwayat lot"), ("Banyak penulis berbeda organisasi?", "Ya: regulator, pemasok, auditor, pengrajin, eksportir"),
        ("Ada pihak ketiga tepercaya?", "Tidak ada yang dipercaya semua pihak"), ("Penulis dikenal?", "Ya, terdaftar (SVLK) → permissioned"),
        ("Perlu verifikasi publik?", "Tidak → PoA/konsorsium, bukan PoW publik")]
tb(s, 0.6, 1.65, 6.2, 0.4, ["Uji kelayakan"], size=19, bold=True, color=GREEN)
for i, (q, a) in enumerate(rows):
    y = 2.15 + i * 0.92
    rect(s, 0.6, y, 6.3, 0.82, LIGHT)
    tb(s, 0.75, y + 0.04, 6.0, 0.35, [q], size=14, bold=True, color=GREEN)
    tb(s, 0.75, y + 0.38, 6.0, 0.4, [a], size=14)
tb(s, 7.3, 1.65, 5.5, 0.4, ["Lima peran dan hak transaksinya"], size=19, bold=True, color=GREEN)
roles = [("Regulator", "Dinas Kehutanan", "daftar partisipan, tandai lot"), ("Supplier", "KTH / koperasi kayu", "buat, pecah, pindahkan lot"),
         ("Auditor", "LVLK / LPVI", "verifikasi legalitas, tandai lot"), ("Manufacturer", "IKM mebel Jepara", "produksi, pecah, pindahkan"),
         ("Buyer", "Eksportir", "terima, pindahkan, telusuri")]
for i, (r, ex, tx) in enumerate(roles):
    y = 2.15 + i * 0.92
    rect(s, 7.3, y, 5.45, 0.82, WHITE, line=GREEN)
    tb(s, 7.45, y + 0.04, 1.9, 0.75, [{"t": r, "bold": True, "size": 15, "color": GREEN, "after": 0}, {"t": ex, "size": 11, "color": GREY}], anchor=MSO_ANCHOR.MIDDLE)
    tb(s, 9.4, y + 0.04, 3.3, 0.75, [tx], size=13, anchor=MSO_ANCHOR.MIDDLE)
notes(s, "Hasil penilaian mengarah ke blockchain permissioned dengan Proof of Authority. Peran dan hak transaksi diberlakukan oleh aturan bisnis pada setiap node.")

# ---------------------------------------------------------------- 4 skema data
s = base("Desain skema data", 4, "Ledger append-only: UPDATE dan DELETE diganti transaksi baru; dokumen besar disimpan off-chain, hanya hash dicatat")
pic(s, os.path.join(FIG, "fig_erd.png"), 0.5, 1.6, 8.3, 5.35)
card(s, 9.1, 1.7, 3.7, 2.35, "Tujuh jenis transaksi", ["REGISTER_PARTICIPANT, CREATE_LOT, VERIFY_LOT, TRANSFER, SPLIT_LOT, TRANSFORM, FLAG_LOT"], size=13)
card(s, 9.1, 4.2, 3.7, 2.7, "Aturan integritas", ["Konservasi volume saat memecah lot", "Rendemen produk 0,30 sampai 1,00", "Lot terblokir menurun ke turunannya", "Nonce anti-replay, tanda tangan Ed25519"], size=13)
notes(s, "Entitas: Block, Transaction, Participant, Lot, Document hash. Atribut parents pada Lot membentuk relasi banyak-ke-banyak sehingga produk dapat ditelusuri ke beberapa lot kayu.")

# ---------------------------------------------------------------- 5 alur transaksi
s = base("Alur transaksi rantai pasok", 5, "Setiap kotak adalah satu transaksi bertanda tangan yang dicatat di blok")
pic(s, os.path.join(FIG, "fig_swimlane.png"), 0.5, 1.6, 12.3, 3.85)
steps = [("1", "Regulator mendaftarkan partisipan"), ("2", "Pemasok membuat lot dan mencatat hash SDoC"), ("3", "LVLK memverifikasi dan menetapkan masa berlaku"),
         ("4", "Lot dipindah atau dipecah ke pengrajin"), ("5", "TRANSFORM: kayu menjadi mebel, volume divalidasi"), ("6", "Penjualan ke eksportir dan penelusuran")]
for i, (n, t) in enumerate(steps):
    x = 0.6 + (i % 3) * 4.1
    y = 5.6 + (i // 3) * 0.72
    c = rect(s, x, y + 0.04, 0.45, 0.45, GREEN, shape=MSO_SHAPE.OVAL)
    tb(s, x, y + 0.04, 0.45, 0.45, [n], size=14, bold=True, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    tb(s, x + 0.55, y, 3.45, 0.62, [t], size=13, anchor=MSO_ANCHOR.MIDDLE)
notes(s, "Lot hanya dapat berpindah bila terverifikasi dan masih berlaku. Penandaan oleh regulator memblokir lot dan seluruh turunannya.")

# ---------------------------------------------------------------- 6 arsitektur
s = base("Arsitektur dan komponen inti", 6, "Empat lapisan; empat node (tiga validator, satu full node)")
pic(s, os.path.join(FIG, "fig_arsitektur.png"), 0.5, 1.6, 7.6, 5.3)
comps = [("Transaksi bertanda tangan", "Ed25519, nonce, ID = hash"), ("Hash chain + Merkle tree", "prev_hash, merkle_root, bukti log₂ m"),
         ("Konsensus PoA", "validator bergilir; PoW sebagai pembanding"), ("Aturan bisnis deterministik", "atomik, rollback bila gagal"),
         ("World state", "dapat dibangun ulang dari genesis"), ("P2P, mempool, sinkronisasi", "pemulihan node dari peer")]
for i, (a, b) in enumerate(comps):
    y = 1.65 + i * 0.88
    rect(s, 8.4, y, 4.4, 0.78, LIGHT)
    rect(s, 8.4, y, 0.07, 0.78, GREEN)
    tb(s, 8.6, y + 0.02, 4.1, 0.76, [{"t": a, "bold": True, "size": 14, "color": GREEN, "after": 0}, {"t": b, "size": 12, "color": GREY}], anchor=MSO_ANCHOR.MIDDLE)
notes(s, "Python 3.11, pustaka cryptography untuk Ed25519, server web dengan pustaka standar. 22 unit test lulus.")

# ---------------------------------------------------------------- 7 demo
s = base("Demo prototipe", 7, "python -m kayuchain serve --seed   →   http://127.0.0.1:8765")
pic(s, os.path.join(FIG, "ui_trace_crop.png"), 0.5, 1.6, 6.15, 3.7)
pic(s, os.path.join(FIG, "ui_security_crop.png"), 6.75, 1.6, 6.15, 3.7)
tb(s, 0.5, 5.25, 6.15, 0.35, ["Penelusuran produk → lot kayu asal (2 asal, lolos)"], size=12, color=GREY, align=PP_ALIGN.CENTER)
tb(s, 6.75, 5.25, 6.15, 0.35, ["Security Lab: node-4 diubah pada blok #4, terdeteksi"], size=12, color=GREY, align=PP_ALIGN.CENTER)
demo = ["1. Lihat ledger 4 node dan isi blok", "2. Telusuri produk jadi hingga lot kayu", "3. Ubah data di node-4 dan lihat deteksi", "4. Pulihkan dari peer"]
for i, t in enumerate(demo):
    rect(s, 0.6 + i * 3.1, 5.8, 2.95, 0.95, LIGHT)
    tb(s, 0.7 + i * 3.1, 5.8, 2.75, 0.95, [t], size=14, anchor=MSO_ANCHOR.MIDDLE)
notes(s, "Urutan demo: tab Ledger (blok #6 TRANSFORM), tab Lots/Trace (PRD-801A7B6D), tab Security Lab (serang node-4 blok 4, ubah_penerima, lalu Heal). Fallback bila demo langsung gagal: python -m kayuchain demo dan python -m kayuchain tamper di terminal.")

# ---------------------------------------------------------------- 8 hasil uji
s = base("Hasil pengujian", 8, "Data simulasi, seed tetap; angka dibaca dari berkas hasil eksperimen")
kp = [(f"{E1['lolos']}/{E1['total']}", "pelanggaran aturan ditolak"), ("0", "perubahan state akibat transaksi ditolak"),
      (f"{int(R['B']['consensus'] / R['B']['trials'] * 100)}%", "pengubahan data historis terdeteksi (penyerang luar, B dan C)"),
      (f"{min(r['tx_per_detik'] for r in E3['throughput_poa']):.0f}–{max(r['tx_per_detik'] for r in E3['throughput_poa']):.0f}", "tx/detik, PoA 4 node")]
for i, (b, t) in enumerate(kp):
    x = 0.6 + i * 3.1
    rect(s, x, 1.65, 2.95, 1.55, LIGHT)
    tb(s, x + 0.1, 1.68, 2.75, 0.75, [b], size=32, bold=True, color=GREEN)
    tb(s, x + 0.1, 2.4, 2.75, 0.8, [t], size=12, color=GREY)
pic(s, os.path.join(FIG, "fig_e2_deteksi.png"), 0.5, 3.35, 7.3, 3.6)
tb(s, 8.1, 3.4, 4.7, 0.4, ["Pertahanan berlapis"], size=18, bold=True, color=GREEN)
tb(s, 8.1, 3.85, 4.7, 3.1, [{"t": t, "bullet": True, "size": 14, "after": 6} for t in [
    "Hash chain saja tidak cukup: penyerang yang menghitung ulang hash lolos pada sebagian besar percobaan",
    "Tanda tangan validator menghentikan penyerang luar",
    "Kunci validator bocor: tanda tangan transaksi dan aturan bisnis tetap menangkap hampir semua",
    "Orang dalam penuh: lolos pada perubahan hash dokumen yang tidak melanggar aturan"]])
notes(s, "Skenario A: hanya ubah data. B: hitung ulang hash. C: tanda tangan ulang kunci luar. D: satu kunci validator bocor. E: kunci validator dan kunci pengguna (orang dalam penuh). Setiap skenario diulang 72 kali pada blok dan jenis modifikasi acak.")

# ---------------------------------------------------------------- 9 keunggulan
s = base("Keunggulan dan keterbatasan", 9, "Perbandingan dengan basis data terpusat pada aspek integritas dan keamanan")
tp = E3["throughput_poa"]
data = [("Aspek", "Basis data terpusat", "KayuChain"),
        ("Deteksi pengubahan histori", "Admin dapat mengubah tanpa jejak yang tak terbantahkan", "Hash, Merkle, tanda tangan, dan perbandingan antar-node"),
        ("Non-repudiation", "Log dapat disunting pemilik sistem", "Setiap transaksi bertanda tangan Ed25519"),
        ("Titik kegagalan tunggal", "Satu server memegang kebenaran", "Replikasi 4 node, pemulihan dari peer"),
        ("Aturan bisnis", "Dapat dilewati lewat akses langsung", "Dijalankan identik oleh setiap node"),
        ("Biaya", "Sangat cepat dan murah", f"≈{min(r['tx_per_detik'] for r in tp):.0f}–{max(r['tx_per_detik'] for r in tp):.0f} tx/dtk; lebih boros penyimpanan")]
tbl = s.shapes.add_table(len(data), 3, Inches(0.6), Inches(1.6), Inches(12.1), Inches(3.6)).table
for ci, w in enumerate([2.9, 4.4, 4.8]):
    tbl.columns[ci].width = Inches(w)
for ri, row in enumerate(data):
    for ci, v in enumerate(row):
        c = tbl.cell(ri, ci)
        c.text = v
        c.fill.solid()
        c.fill.fore_color.rgb = GREEN if ri == 0 else (LIGHT if ri % 2 == 0 else WHITE)
        for p in c.text_frame.paragraphs:
            for r in p.runs:
                r.font.name = FONT
                r.font.size = Pt(16)
                r.font.bold = ri == 0 or ci == 0
                r.font.color.rgb = WHITE if ri == 0 else DARK
        c.vertical_anchor = MSO_ANCHOR.MIDDLE
rect(s, 0.6, 5.35, 12.1, 1.55, RGBColor(0xFB, 0xEE, 0xEE))
rect(s, 0.6, 5.35, 0.07, 1.55, RED)
tb(s, 0.85, 5.4, 11.8, 1.5, [{"t": "Batasan yang jujur", "bold": True, "size": 18, "color": RED, "after": 3},
                              {"t": "Blockchain menjamin catatan tidak diubah, bukan bahwa catatan itu benar (masalah oracle): dokumen palsu yang didaftarkan tetap tercatat, jadi tetap perlu verifikasi fisik LVLK.", "size": 15, "bullet": True, "after": 2},
                              {"t": "PoA bergantung pada kejujuran validator; privasi data komersial dan adopsi UMKM belum ditangani.", "size": 15, "bullet": True, "after": 2}])
notes(s, "Perbandingan basis data konvensional pada laporan adalah asumsi, bukan hasil pengukuran. Kinerja SQLite tanpa jaminan integritas sekitar ratusan kali lebih cepat.")

# ---------------------------------------------------------------- 10 kesimpulan
s = base("Kesimpulan dan saran", 10)
card(s, 0.6, 1.4, 6.0, 5.4, "Kesimpulan", [
    "Skema data, tujuh jenis transaksi, dan aturan integritas berhasil dirancang dan diimplementasikan",
    "Komponen inti bekerja bersama; alur utama konsisten di empat node; produk dapat ditelusuri ke dua asal kayu",
    f"{E1['lolos']} dari {E1['total']} pelanggaran aturan ditolak; pengubahan histori terdeteksi lewat kombinasi tanda tangan dan perbandingan antar-node",
    "Keunggulan dibayar dengan kinerja dan penyimpanan; blockchain tidak memverifikasi kebenaran data fisik"], size=19, headsize=24)
card(s, 6.8, 1.4, 5.95, 5.4, "Saran pengembangan", [
    "Integrasi dengan SILK dan V-Legal, penanda fisik (QR/RFID), koordinat lahan",
    "Konsensus BFT atau platform matang (Hyperledger Fabric) dengan kanal privat untuk data komersial",
    "Dompet kunci aman dan antarmuka sederhana bagi UMKM; uji dengan data dan pengguna nyata di Jepara"], size=19, headsize=24, headcolor=RGBColor(0x2E, 0x6F, 0xA3))
notes(s, "Penutup, lalu sesi tanya jawab. Pertanyaan yang mungkin muncul: mengapa PoA bukan PoW, apa bedanya dengan basis data biasa, bagaimana bila dokumen palsu, bagaimana privasi harga.")

os.makedirs(os.path.dirname(OUT), exist_ok=True)
prs.save(OUT)
print("saved", OUT, len(prs.slides))
