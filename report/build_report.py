"""Membangun laporan akademik KayuChain (DOCX). PDF dibuat oleh topdf.ps1 (Word COM: persamaan, TOC, nomor halaman).

Semua angka hasil uji dibaca dari results/experiments.json (dibuat oleh experiments/run_experiments.py).
"""
import json
import os
import re
import subprocess
import sys

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG = os.path.join(ROOT, "figures")
OUT = os.path.join(ROOT, "report", "Laporan_KayuChain_Teknologi_Blockchain.docx")
LOGO = r"C:\Users\M RIZKY\Documents\logo_unisnu_resmi.jpg"
FONT = "Times New Roman"

X = json.load(open(os.path.join(ROOT, "results", "experiments.json"), encoding="utf-8"))
E1, E2, E3, E4 = X["e1"], X["e2"], X["e3"], X["e4"]
MEMBERS = [("Muhammad Rizky", "231250000522")]
DOSEN = "Dr. Joko Minardi, S.Kom., M.Kom."


def num(x, k=2):
    return f"{x:,.{k}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def pct(a, b):
    return f"{100 * a / b:.0f}%"


# ---------- hasil uji otomatis (dijalankan saat membangun laporan) ----------
def run_unit_tests():
    r = subprocess.run([sys.executable, "-W", "ignore", "-m", "unittest", "discover", "-s", os.path.join(ROOT, "tests")],
                       capture_output=True, text=True, cwd=ROOT)
    m = re.search(r"Ran (\d+) tests", r.stderr)
    return int(m.group(1)), r.returncode == 0


N_TEST, TEST_OK = run_unit_tests()
assert TEST_OK, "unit test gagal; perbaiki sebelum membangun laporan"


def loc():
    rows = []
    for name, desc in [("crypto.py", "SHA-256, serialisasi kanonik, tanda tangan Ed25519"), ("merkle.py", "Merkle tree dan bukti keanggotaan"),
                       ("tx.py", "Transaksi bertanda tangan, ID transaksi"), ("state.py", "World state dan 7 aturan transaksi"),
                       ("block.py", "Blok, hash blok, penambangan PoW"), ("chain.py", "Ledger, validasi blok, verifikasi ulang rantai"),
                       ("network.py", "Node, mempool, siaran, sinkronisasi"), ("trace.py", "Penelusuran asal-usul dan cek dokumen"),
                       ("scenario.py", "Skenario studi kasus dan 16 uji pelanggaran"), ("server.py", "REST API dan block explorer web")]:
        with open(os.path.join(ROOT, "kayuchain", name), encoding="utf-8") as f:
            n = sum(1 for l in f if l.strip() and not l.strip().startswith("#"))
        rows.append([name, desc, str(n)])
    return rows


# ---------- dokumen ----------
doc = Document()
sec0 = doc.sections[0]
sec0.page_width, sec0.page_height = Cm(21), Cm(29.7)
sec0.left_margin, sec0.right_margin, sec0.top_margin, sec0.bottom_margin = Cm(3), Cm(2.5), Cm(2.5), Cm(2.5)
st = doc.styles["Normal"]
st.font.name = FONT
st.font.size = Pt(12)
st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
st.paragraph_format.line_spacing = 1.15
st.paragraph_format.space_after = Pt(4)
st.paragraph_format.widow_control = True
for name, size, align in (("Heading 1", 13, WD_ALIGN_PARAGRAPH.CENTER), ("Heading 2", 12, WD_ALIGN_PARAGRAPH.LEFT), ("Heading 3", 12, WD_ALIGN_PARAGRAPH.LEFT)):
    h = doc.styles[name]
    h.font.name = FONT
    h.font.size = Pt(size)
    h.font.bold = True
    h.font.italic = name == "Heading 3"
    h.font.color.rgb = RGBColor(0, 0, 0)
    for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        h.element.rPr.rFonts.set(qn(a), FONT)
    for a in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        if h.element.rPr.rFonts.get(qn(a)) is not None:
            del h.element.rPr.rFonts.attrib[qn(a)]
    h.paragraph_format.alignment = align
    h.paragraph_format.space_before = Pt(14 if name == "Heading 1" else 9)
    h.paragraph_format.space_after = Pt(6 if name == "Heading 1" else 4)
    h.paragraph_format.keep_with_next = True
    h.paragraph_format.line_spacing = 1.1
cap = doc.styles["Caption"]
cap.font.name = FONT
cap.font.size = Pt(10.5)
cap.font.bold = False
cap.font.italic = False
cap.font.color.rgb = RGBColor(0, 0, 0)
cap.paragraph_format.space_before = Pt(6)
cap.paragraph_format.space_after = Pt(4)
cap.paragraph_format.line_spacing = 1.0


def fld(run, instr, cached):
    for t, txt in (("begin", None), ("instr", instr), ("separate", None), ("text", cached), ("end", None)):
        if t == "instr":
            e = OxmlElement("w:instrText")
            e.set(qn("xml:space"), "preserve")
            e.text = txt
        elif t == "text":
            e = OxmlElement("w:t")
            e.text = txt
        else:
            e = OxmlElement("w:fldChar")
            e.set(qn("w:fldCharType"), t)
        run._r.append(e)


def P(parts, align="j", indent=1.0, after=None, keep=False, size=None, style=None, before=None, bold=False):
    if isinstance(parts, str):
        parts = [(parts, "b" if bold else "")]
    p = doc.add_paragraph(style=style)
    for t, f in parts:
        r = p.add_run(t)
        r.bold = "b" in f
        r.italic = "i" in f
        r.font.subscript = "s" in f or None
        r.font.superscript = "u" in f or None
        if "m" in f:
            r.font.name = "Courier New"
            r.font.size = Pt(10)
            r._r.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Courier New")
        if size:
            r.font.size = Pt(size)
    p.alignment = {"j": WD_ALIGN_PARAGRAPH.JUSTIFY, "c": WD_ALIGN_PARAGRAPH.CENTER, "l": WD_ALIGN_PARAGRAPH.LEFT}[align]
    if indent and align == "j":
        p.paragraph_format.first_line_indent = Cm(indent)
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    if before is not None:
        p.paragraph_format.space_before = Pt(before)
    if keep:
        p.paragraph_format.keep_with_next = True
    return p


def bullets(items, size=None, after=2):
    for it in items:
        parts = it if isinstance(it, list) else [(it, "")]
        p = P(parts, align="j", indent=0, after=after, size=size)
        p.style = doc.styles["List Bullet"]
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.left_indent = Cm(1.1)
        p.paragraph_format.first_line_indent = Cm(-0.5)


EQN = {"n": 0}
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"


def _m(tag, *kids, **attrs):
    e = OxmlElement("m:" + tag)
    for k, v in attrs.items():
        e.set(qn("m:" + k), v)
    for c in kids:
        e.append(c)
    return e


def mr(text, plain=False):
    r = _m("r")
    if plain:
        r.append(_m("rPr", _m("sty", val="p")))
    w = OxmlElement("w:rPr")
    f = OxmlElement("w:rFonts")
    for a in ("w:ascii", "w:hAnsi", "w:cs"):
        f.set(qn(a), "Cambria Math")
    w.append(f)
    r.append(w)
    t = _m("t")
    t.text = text
    t.set(qn("xml:space"), "preserve")
    r.append(t)
    return r


def msub(base, sub):
    return _m("sSub", _m("e", *base), _m("sub", *sub))


def mdelim(*inner):
    return _m("d", _m("e", *inner))


def msum(lo, hi, body):
    pr = _m("naryPr", _m("chr", val="∑"), _m("limLoc", val="undOvr"))
    return _m("nary", pr, _m("sub", *lo), _m("sup", *hi), _m("e", *body))


def mmin(sub_):
    return _m("limLow", _m("e", mr("min", plain=True)), _m("lim", *sub_))


def EQ(*parts):
    EQN["n"] += 1
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_together = True
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.first_line_indent = Cm(0)
    num_ = [mr("#", plain=True), mr("(" + str(EQN["n"]) + ")", plain=True)]
    arr = _m("eqArr", _m("eqArrPr", _m("maxDist", val="1")), _m("e", *parts, *num_))
    p._p.append(_m("oMathPara", _m("oMath", arr)))


def V(base, sub_):
    return msub([mr(base)], [mr(sub_)])


CNT = {"Gambar": 0, "Tabel": 0}
FIG_KEYS = ["erd", "swimlane", "siklus", "arsitektur", "blok", "alur", "ui_trace", "deteksi", "ui_tamper", "kinerja"]
TAB_KEYS = ["masalah", "aktor", "kebutuhan", "kelayakan", "blokspec", "txspec", "aturan", "komponen", "konsensus", "modul", "s1s16", "deteksi", "banding"]
GN = {k: i + 1 for i, k in enumerate(FIG_KEYS)}
TN = {k: i + 1 for i, k in enumerate(TAB_KEYS)}


def next_no(kind, key):
    CNT[kind] += 1
    expect = (GN if kind == "Gambar" else TN)[key]
    assert CNT[kind] == expect, f"{kind} '{key}' muncul sebagai #{CNT[kind]}, rencana #{expect}"
    return CNT[kind]


def caption(kind, key, text, keep=True, center=False):
    n = next_no(kind, key)
    p = doc.add_paragraph(style="Caption")
    p.paragraph_format.keep_with_next = keep
    if center:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(f"{kind} ")
    r.bold = True
    r2 = p.add_run()
    r2.bold = True
    fld(r2, f" SEQ {kind} \\* ARABIC ", str(n))
    p.add_run(". ").bold = True
    p.add_run(text).italic = True


def FIG_(path, key, text, width, crop=None):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(0)
    p.add_run().add_picture(os.path.join(FIG, path), width=Cm(width))
    caption("Gambar", key, text, keep=False, center=True)


def border(cell, **kw):
    tcPr = cell._tc.get_or_add_tcPr()
    b = tcPr.find(qn("w:tcBorders"))
    if b is None:
        b = OxmlElement("w:tcBorders")
        tcPr.append(b)
    for edge, val in kw.items():
        e = OxmlElement(f"w:{edge}")
        e.set(qn("w:val"), "single")
        e.set(qn("w:sz"), str(val))
        e.set(qn("w:color"), "000000")
        b.append(e)


def shade(cell, hexcolor):
    tcPr = cell._tc.get_or_add_tcPr()
    s = OxmlElement("w:shd")
    s.set(qn("w:val"), "clear")
    s.set(qn("w:color"), "auto")
    s.set(qn("w:fill"), hexcolor)
    tcPr.append(s)


def TAB(key, title, header, rows, widths, size=9, center=(), left=None, note=None, shade_fn=None, keep=True, mono=()):
    caption("Tabel", key, title)
    left = set(range(len(header))) - set(center) if left is None else set(left)
    t = doc.add_table(rows=1, cols=len(header))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    hdr = t.rows[0]
    e = OxmlElement("w:tblHeader")
    e.set(qn("w:val"), "true")
    hdr._tr.get_or_add_trPr().append(e)
    for i, h in enumerate(header):
        c = hdr.cells[i]
        c.text = ""
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT if i in left else WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(h)
        r.bold = True
        r.font.size = Pt(size)
        border(c, top=12, bottom=6)
        shade(c, "F2F2F2")
        c.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    for ri, row in enumerate(rows):
        rr = t.add_row()
        e = OxmlElement("w:cantSplit")
        e.set(qn("w:val"), "true")
        rr._tr.get_or_add_trPr().append(e)
        for i, v in enumerate(row):
            c = rr.cells[i]
            c.text = ""
            p = c.paragraphs[0]
            p.paragraph_format.line_spacing = 1.0
            p.paragraph_format.space_after = Pt(1.5)
            p.paragraph_format.space_before = Pt(1.5)
            if keep and len(rows) <= 18 and ri < len(rows) - 1:
                p.paragraph_format.keep_with_next = True
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if i in center else WD_ALIGN_PARAGRAPH.LEFT
            r = p.add_run(str(v))
            r.font.size = Pt(size)
            if i in mono:
                r.font.name = "Courier New"
                r.font.size = Pt(size - 0.5)
            c.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            if shade_fn:
                col = shade_fn(ri, i)
                if col:
                    shade(c, col)
            if ri == len(rows) - 1:
                border(c, bottom=12)
    for row in t.rows:
        for i, w in enumerate(widths):
            row.cells[i].width = Cm(w)
    if note:
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.line_spacing = 1.0
        r = p.add_run("Catatan. ")
        r.italic = True
        r.font.size = Pt(9)
        r2 = p.add_run(note)
        r2.font.size = Pt(9)
    else:
        sp = doc.add_paragraph()
        sp.paragraph_format.space_after = Pt(0)
        sp.paragraph_format.line_spacing = 0.6


def H1(text):
    return doc.add_heading(text, level=1)


def H2(text):
    return doc.add_heading(text, level=2)


def H3(text):
    return doc.add_heading(text, level=3)


def pagenum_footer(section, fmt, start=1):
    section.footer.is_linked_to_previous = False
    fp = section.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for r in list(fp.runs):
        r._r.getparent().remove(r._r)
    run = fp.add_run()
    run.font.size = Pt(10)
    fld(run, " PAGE ", "1")
    sp = section._sectPr
    for old in sp.findall(qn("w:pgNumType")):
        sp.remove(old)
    pg = OxmlElement("w:pgNumType")
    pg.set(qn("w:fmt"), fmt)
    pg.set(qn("w:start"), str(start))
    cols = sp.find(qn("w:cols"))
    if cols is not None:
        cols.addprevious(pg)
    else:
        sp.append(pg)


# ============================================================ COVER
for _ in range(1):
    P("", align="c", after=0)
pl = doc.add_paragraph()
pl.alignment = WD_ALIGN_PARAGRAPH.CENTER
pl.add_run().add_picture(LOGO, width=Cm(3.6))
P([("LAPORAN PROYEK AKHIR (PjBL SUMATIF)", "b")], align="c", after=0, before=8, size=13)
P([("Mata Kuliah Teknologi Blockchain", "")], align="c", after=26, size=12)
P([("KAYUCHAIN: RANCANG BANGUN PROTOTIPE BLOCKCHAIN UNTUK KETELUSURAN DAN INTEGRITAS DATA KAYU DAN MEBEL JEPARA", "b")], align="c", after=8, size=16)
P([("Studi kasus: rantai pasok kayu hingga mebel ekspor dan verifikasi legalitas (SVLK)", "i")], align="c", after=36, size=12)
P([("Disusun oleh:", "")], align="c", after=4, size=12)
for nm, nim in MEMBERS:
    P([(nm, "b"), (f"  (NIM {nim})", "")], align="c", after=2, size=12)
P([("Dosen pengampu:", "")], align="c", after=2, before=22, size=12)
P([(DOSEN, "b")], align="c", after=40, size=12)
P([("PROGRAM STUDI S1 SISTEM INFORMASI", "b")], align="c", after=0, size=12)
P([("FAKULTAS SAINS DAN TEKNOLOGI", "b")], align="c", after=0, size=12)
P([("UNIVERSITAS ISLAM NAHDLATUL ULAMA (UNISNU) JEPARA", "b")], align="c", after=0, size=12)
P([("2026", "b")], align="c", after=0, size=12)

# ============================================================ FRONT MATTER (romawi)
sec1 = doc.add_section(WD_SECTION.NEW_PAGE)
sec0.footer.is_linked_to_previous = False
pagenum_footer(sec1, "lowerRoman", 1)


def front_title(t):
    p = P([(t, "b")], align="c", after=8, before=0, size=13)
    p.paragraph_format.keep_with_next = True


def toc(instr):
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.1
    p.paragraph_format.space_after = Pt(0)
    fld(p.add_run(), instr, "Klik kanan lalu pilih Update Field untuk menampilkan daftar.")


front_title("DAFTAR ISI")
toc(' TOC \\o "1-2" \\h \\z \\u ')
P("", align="c", after=4)
front_title("DAFTAR GAMBAR")
toc(' TOC \\h \\z \\c "Gambar" ')
P("", align="c", after=4)
front_title("DAFTAR TABEL")
toc(' TOC \\h \\z \\c "Tabel" ')

# ============================================================ BODY (arab)
sec2 = doc.add_section(WD_SECTION.NEW_PAGE)
pagenum_footer(sec2, "decimal", 1)

# ------------------------------------------------------------ BAB I
H1("BAB I  PENDAHULUAN")
H2("1.1 Latar Belakang")
P("Jepara dikenal sebagai sentra ukir dan mebel kayu di Indonesia. Industrinya didominasi usaha mikro dan kecil, dengan nilai ekspor sekitar USD 150 juta per tahun "
  "(FAO, 2019). Pasar ekspor mensyaratkan bukti bahwa kayu berasal dari sumber legal. Di Indonesia, bukti itu dikelola melalui Sistem Verifikasi Legalitas dan Kelestarian (SVLK) "
  "yang menghasilkan dokumen V-Legal atau lisensi FLEGT untuk tujuan Uni Eropa; Indonesia menjadi negara pertama yang menerbitkan lisensi FLEGT pada tahun 2016 (FAO, 2019). "
  "Peraturan terbaru mendefinisikan SVLK sebagai sistem untuk memastikan kredibilitas penjaminan legalitas, ketelusuran hasil hutan, dan kelestarian pengelolaan hutan "
  "(Menteri Kehutanan RI, 2025).")
P("Namun penerapannya pada usaha kecil tidak mudah. Dari sekitar 160.000 produsen mebel (BPS, dikutip Dermawan dkk., 2020), hingga November 2020 hanya 3.087 unit usaha, termasuk usaha besar, "
  "yang tercatat memiliki sertifikat SVLK pada sistem informasi legalitas kayu (Dermawan dkk., 2020). Survei CIFOR di Jepara dan Pasuruan menemukan bahwa hanya 11 dari 117 responden di Jepara yang bersertifikat SVLK, "
  "bahwa hampir semua perajin, terutama yang tidak bersertifikat, tidak mencatat atau hanya mencatat minim transaksi usahanya, dan bahwa pencatatan Deklarasi Kesesuaian Pemasok tidak dilakukan tertib (Dermawan dkk., 2020). Ketua HIMKI menilai fragmentasi produksi dan biaya ekosistem sebagai hambatan, serta mendorong "
  "integrasi sistem digital untuk ketelusuran agar UMKM tidak terbebani secara administratif (Kompas, 2026). Di sisi pembeli, regulasi Uni Eropa tentang produk bebas deforestasi juga menuntut "
  "ketelusuran dan bukti legalitas (European Parliament & Council, 2023).")
P("Blockchain adalah buku besar (ledger) bersama yang direplikasi pada banyak node, setiap catatannya terikat secara kriptografis ke catatan sebelumnya sehingga perubahan diam-diam mudah terdeteksi "
  "(Nakamoto, 2008; Zheng dkk., 2018). Sifat ini menarik untuk ketelusuran kayu: Düdder dan Ross (2017) mengusulkan sistem pelacakan kayu yang tahan manipulasi berbasis blockchain, dan tinjauan sistematis "
  "He dan Turner (2022) atas 21 artikel mengelompokkan aplikasi blockchain kehutanan ke dalam tiga domain, yaitu pengelolaan hutan, ketelusuran produk hasil hutan, dan deteksi kebakaran hutan. Laporan ini mendokumentasikan perancangan dan pembuatan prototipe "
  "KayuChain, yaitu blockchain permissioned untuk mencatat kepemilikan, verifikasi legalitas, dan transformasi kayu menjadi mebel secara logis dan transparan.")
H2("1.2 Rumusan Masalah dan Tujuan")
bullets([
    "Bagaimana skema data yang transparan dan konsisten untuk mencatat lot kayu, dokumen legalitas, kepemilikan, dan produk mebel turunannya?",
    "Bagaimana arsitektur dan komponen inti sistem transaksi berbasis blok yang sesuai untuk jaringan beberapa organisasi yang saling mengenal?",
    "Sejauh mana blockchain meningkatkan integritas dan keamanan data dibandingkan basis data terpusat, dan apa batasannya?",
])
P("Tujuannya adalah (1) merancang skema data dan alur transaksi; (2) merancang arsitektur serta mengidentifikasi komponen inti; (3) membangun prototipe yang dapat didemonstrasikan; dan (4) menganalisis "
  "keunggulan serta keterbatasan blockchain berdasarkan pengujian terukur pada prototipe.", indent=0)
H2("1.3 Batasan dan Metode")
P("Batasan: data seluruhnya simulasi (nama organisasi diberi tanda ‘simulasi’); prototipe tidak terhubung ke sistem SILK resmi; kunci pengguna dikelola server pada mode demo; konsensus yang diimplementasikan "
  "Proof of Authority (PoA) dengan Proof of Work (PoW) sebagai pembanding. Metode pengerjaan: studi literatur, analisis kebutuhan, perancangan skema data dan arsitektur, implementasi prototipe "
  "dalam Python, pengujian otomatis dan eksperimen, serta penyusunan dokumentasi. Laporan ini terdiri atas enam bab: pendahuluan, studi kasus dan landasan teori, desain skema data, "
  "arsitektur dan komponen inti, pengujian dan analisis keunggulan, serta kesimpulan dan saran.", indent=1.0)

# ------------------------------------------------------------ BAB II
H1("BAB II  STUDI KASUS DAN LANDASAN TEORI")
H2("2.1 Studi Kasus: Ketelusuran Kayu dan Mebel Jepara")
P("Studi kasus yang dipilih adalah rantai pasok mebel Jepara dalam tiga tahap: pemasok kayu (kelompok tani hutan rakyat atau koperasi), pengrajin atau IKM mebel yang mengolah kayu menjadi produk, dan eksportir atau pembeli. "
  "Dalam SVLK, pemasok kayu membuktikan legalitas melalui sertifikat legalitas atau Deklarasi Kesesuaian Pemasok (DKP/SDoC), dan eksportir memperoleh dokumen V-Legal atau lisensi FLEGT yang berlaku empat bulan sejak diterbitkan (Menteri LHK RI, 2022). "
  "Verifikasi dilakukan oleh lembaga penilai dan verifikasi independen (LPVI; sebelumnya dikenal sebagai LVLK, dan istilah LVLK dipertahankan pada prototipe). "
  "Pencocokan lintas dokumen dari banyak pihak ini yang paling mungkin diuntungkan oleh buku besar bersama. Tabel " + str(TN["masalah"]) + " merangkum masalah pada proses berbasis dokumen terpisah dan kebutuhan yang diturunkannya.", indent=1.0)
TAB("masalah", "Masalah proses saat ini, risikonya, dan kebutuhan sistem",
    ["Masalah", "Risiko", "Kebutuhan sistem"],
    [["Dokumen legalitas tersimpan terpisah di tiap pihak (kertas/berkas)", "Dokumen dapat hilang, diganti, atau dipalsukan tanpa jejak", "Hash dokumen dicatat tak-ubah; berkas dapat diperiksa kembali"],
     ["Catatan stok dan produksi tidak seragam antarpihak", "Volume kayu dapat ‘dicuci’: kayu tak berdokumen masuk ke produk berdokumen", "Aturan konservasi volume pada setiap transformasi"],
     ["Riwayat kepemilikan lot sulit direkonstruksi", "Asal-usul produk tidak dapat dibuktikan ke pembeli/regulator", "Riwayat transaksi bersama, dapat ditelusuri produk → kayu"],
     ["Verifikasi legalitas berbasis berkas dan manual", "Verifikasi kedaluwarsa atau tidak lengkap tetap dipakai", "Status verifikasi dan masa berlaku diperiksa otomatis"],
     ["Tidak ada satu pihak yang dipercaya semua pihak", "Perselisihan data; ketergantungan pada satu basis data", "Replikasi data dan validasi bersama oleh beberapa node"]],
    [4.8, 5.3, 5.4], size=9)
H2("2.2 Pemangku Kepentingan dan Kebutuhan Sistem")
P("Lima peran dimodelkan (Tabel " + str(TN["aktor"]) + "). Setiap partisipan memiliki pasangan kunci digital; identitasnya didaftarkan regulator sehingga jaringan bersifat permissioned. "
  "Kebutuhan fungsional dan non-fungsional diringkas pada Tabel " + str(TN["kebutuhan"]) + ".", indent=1.0, keep=True)
TAB("aktor", "Peran partisipan dan hak transaksinya",
    ["Peran", "Contoh", "Transaksi yang boleh dilakukan"],
    [["REGULATOR", "Dinas Kehutanan", "REGISTER_PARTICIPANT, FLAG_LOT"],
     ["SUPPLIER", "KTH, koperasi kayu", "CREATE_LOT, SPLIT_LOT, TRANSFER (ke pengrajin/pembeli)"],
     ["AUDITOR", "LVLK", "VERIFY_LOT (SVLK lot kayu dan V-Legal produk), FLAG_LOT"],
     ["MANUFACTURER", "IKM mebel Jepara", "TRANSFORM, SPLIT_LOT, TRANSFER (ke pengrajin/pembeli)"],
     ["BUYER", "Eksportir, distributor", "TRANSFER antar-pembeli; membaca dan menelusuri seluruh ledger"]],
    [3.0, 3.6, 8.9], size=9, mono=(0,))
TAB("kebutuhan", "Kebutuhan fungsional (F) dan non-fungsional (N)",
    ["Kode", "Kebutuhan"],
    [["F1", "Mendaftarkan partisipan beserta perannya (hanya regulator)."],
     ["F2", "Mendaftarkan lot kayu (jenis, volume, asal, hash dokumen SDoC) oleh pemasok."],
     ["F3", "Memverifikasi legalitas lot dan produk oleh auditor, dengan masa berlaku."],
     ["F4", "Memindahkan, memecah, dan mengubah lot menjadi produk dengan aturan konservasi volume."],
     ["F5", "Menelusuri produk hingga lot kayu asal dan memeriksa dokumen terhadap hash pada ledger."],
     ["F6", "Menandai lot bermasalah sehingga seluruh turunannya terblokir."],
     ["N1", "Integritas: perubahan data historis harus terdeteksi. N2: Non-repudiation: setiap transaksi dapat dibuktikan pengirimnya."],
     ["N3", "Transparansi: seluruh partisipan membaca ledger yang sama. N4: Ketahanan: node yang rusak dapat dipulihkan dari peer."],
     ["N5", "Kinerja memadai untuk volume transaksi usaha mebel (puluhan hingga ratusan transaksi per hari)."]],
    [1.6, 13.9], size=9, center=(0,))

H2("2.3 Landasan Teori")
P([("Blockchain dan hash chain. ", "b"), ("Data dikelompokkan dalam blok; header setiap blok memuat hash blok sebelumnya sehingga blok membentuk rantai (Nakamoto, 2008). "
   "Hash blok dihitung dengan fungsi SHA-256 (NIST, 2015) atas header (Persamaan 1). Mengubah satu bit isi blok lama mengubah hash blok itu dan membuat tautan blok berikutnya tidak cocok.", "")], indent=1.0, keep=True)
EQ(V("H", "n"), mr("="), mr("SHA256", plain=True), mdelim(V("i", "n"), mr("‖"), msub([mr("H")], [mr("n−1")]), mr("‖"), V("M", "n"), mr("‖"), V("t", "n"), mr("‖"), V("v", "n"), mr("‖"), mr("nonce", plain=True)))
P([("Merkle tree. ", "b"), ("Seluruh transaksi dalam blok diringkas menjadi satu Merkle root M dengan menghash pasangan daun secara berulang (Merkle, 1988), misalnya untuk empat transaksi pada Persamaan 2. "
   "Keanggotaan satu transaksi dapat dibuktikan dengan log₂ m hash saja.", "")], indent=1.0, keep=True)
EQ(mr("M"), mr("="), mr("H"), mdelim(mr("H"), mdelim(V("H", "1"), mr("‖"), V("H", "2")), mr("‖"), mr("H"), mdelim(V("H", "3"), mr("‖"), V("H", "4"))))
P([("Tanda tangan digital. ", "b"), ("Setiap transaksi dan blok ditandatangani dengan Ed25519 (Bernstein dkk., 2012) sehingga pengirim tidak dapat menyangkal dan isi tidak dapat diubah tanpa terdeteksi. ", ""),
   ("Konsensus. ", "b"), ("Pada Proof of Work, blok sah bila hash header diawali sekurangnya d bit nol sehingga dibutuhkan rata-rata 2", ""), ("d", "u"), (" percobaan hash (Nakamoto, 2008). "
   "Pada Proof of Authority (PoA) blok sah bila ditandatangani validator yang dikenal; PoA cocok bagi jaringan konsorsium dengan identitas peserta yang diketahui (De Angelis dkk., 2018), "
   "sedangkan keluarga BFT seperti PBFT menoleransi validator berbahaya dengan tambahan komunikasi (Castro & Liskov, 1999). ", ""),
   ("Permissioned dan aturan bisnis. ", "b"), ("Pada platform permissioned seperti Hyperledger Fabric, logika bisnis (chaincode) dijalankan dan divalidasi oleh peserta yang teridentifikasi (Androulaki dkk., 2018). "
   "Prototipe ini meniru pola tersebut dengan aturan transaksi deterministik yang dijalankan identik oleh setiap node.", "")], indent=1.0)
H2("2.4 Kelayakan Penggunaan Blockchain")
P("Blockchain tidak selalu tepat. Wüst dan Gervais (2018) mengusulkan serangkaian pertanyaan penentu: perlukah menyimpan state, adakah banyak penulis, perlukah pihak ketiga terpercaya, "
  "apakah penulis dikenal dan saling percaya, dan perlukah verifikasi publik. Tabel " + str(TN["kelayakan"]) + " menerapkannya pada kasus ini dan mengarah pada blockchain permissioned.", indent=1.0, keep=True)
TAB("kelayakan", "Penilaian kelayakan blockchain untuk kasus ketelusuran kayu Jepara",
    ["Pertanyaan penentu", "Jawaban pada kasus ini", "Implikasi"],
    [["Perlu menyimpan state bersama?", "Ya: kepemilikan, status verifikasi, riwayat lot", "Perlu ledger"],
     ["Banyak penulis dari organisasi berbeda?", "Ya: regulator, pemasok, auditor, pengrajin, eksportir", "Basis data tunggal kurang netral"],
     ["Ada pihak ketiga terpercaya yang selalu online?", "Tidak ada yang dipercaya semua pihak untuk menyimpan data", "Mendukung replikasi antar-pihak"],
     ["Penulis dikenal?", "Ya: terdaftar dan berperan jelas (SVLK)", "Permissioned, bukan publik"],
     ["Verifikasi publik diperlukan?", "Tidak; cukup partisipan dan regulator", "PoA/konsorsium, bukan PoW publik"]],
    [4.9, 6.0, 4.6], size=9)

# ------------------------------------------------------------ BAB III
H1("BAB III  DESAIN SKEMA DATA")
H2("3.1 Prinsip Pengelolaan Data Logis")
P("Perancangan mengikuti tiga tingkat pemodelan data (Elmasri & Navathe, 2016): model konseptual (entitas dan relasi, Gambar " + str(GN["erd"]) + "), model logis (struktur record, tipe, kunci, dan aturan integritas, Subbab 3.3–3.4), "
  "dan model fisik (JSON kanonik pada ledger append-only dan world state di memori). Dua prinsip khas blockchain diterapkan. Pertama, data bersifat append-only: operasi yang pada basis data berupa "
  "UPDATE dan DELETE diganti transaksi baru, sehingga riwayat tidak hilang dan state selalu dapat dibangun ulang dari ledger. Kedua, data yang besar atau sensitif disimpan off-chain "
  "dan hanya hash SHA-256-nya dicatat on-chain, sehingga keaslian berkas dapat diuji tanpa membuka isinya. Transparansi dijaga karena seluruh partisipan membaca ledger yang sama.", indent=1.0)
H2("3.2 Skema Data")
FIG_("fig_erd.png", "erd", "Skema data (ERD) KayuChain: entitas ledger dan world state", 15.4)
P("Gambar " + str(GN["erd"]) + " menunjukkan enam entitas. BLOCK menampung banyak TRANSACTION; setiap transaksi dikirim satu PARTICIPANT. LOT adalah state hasil penerapan transaksi dan bersifat rekursif: "
  "atribut parents membentuk relasi banyak-ke-banyak antara lot, sehingga produk jadi dapat ditelusuri ke beberapa lot kayu dan satu lot dapat dipecah. Atribut roots menyimpan lot bahan baku asal "
  "sehingga pemeriksaan legalitas produk tidak perlu menelusuri pohon penuh. Tabel " + str(TN["blokspec"]) + " dan " + str(TN["txspec"]) + " memerinci struktur blok dan transaksi.", indent=1.0)
TAB("blokspec", "Struktur blok (header dan isi)",
    ["Field", "Tipe", "Keterangan"],
    [["index", "integer", "Nomor urut blok (genesis = 0)"], ["prev_hash", "SHA-256 (hex)", "Hash header blok sebelumnya; menautkan rantai"],
     ["merkle_root", "SHA-256 (hex)", "Ringkasan seluruh ID transaksi dalam blok"], ["timestamp", "integer (epoch)", "Waktu blok; tidak boleh mundur dari blok sebelumnya"],
     ["validator, consensus", "kunci publik, teks", "Penanda blok dan jenis konsensus jaringan (poa/pow)"],
     ["nonce, difficulty", "integer", "Dipakai pada PoW; bernilai 0 pada PoA"], ["tx_count", "integer", "Jumlah transaksi; diperiksa terhadap isi blok"],
     ["sig", "Ed25519 (hex)", "Tanda tangan validator atas hash header (PoA)"], ["txs[]", "daftar transaksi", "Isi blok (di luar header, diikat lewat merkle_root)"]],
    [3.6, 3.6, 8.3], size=9, mono=(0,))
TAB("txspec", "Struktur transaksi dan payload menurut jenisnya",
    ["Jenis", "Payload", "Efek pada state"],
    [["Umum", "type, sender, nonce, timestamp, payload, sig", "tx_id = SHA-256(body); nonce harus berurutan per pengirim"],
     ["REGISTER_PARTICIPANT", "pub, name, role", "Menambah partisipan terdaftar"],
     ["CREATE_LOT", "species, volume_m3, origin{desa, kecamatan, kabupaten}, doc_type, doc_hash", "Lot KAYU baru milik pemasok; hash SDoC tercatat"],
     ["VERIFY_LOT", "lot_id, doc_type, doc_hash, valid_until", "Lot bertanda terverifikasi sampai valid_until"],
     ["TRANSFER", "lot_id, to", "Pemilik lot berpindah (jalur peran dibatasi)"],
     ["SPLIT_LOT", "lot_id, parts[]", "Lot dipecah; anak mewarisi verifikasi"],
     ["TRANSFORM", "inputs[], product{name, units, wood_volume_m3}", "Lot kayu terpakai; lot PRODUK lahir dengan parents = inputs"],
     ["FLAG_LOT", "lot_id, reason", "Lot dan seluruh turunannya diblokir"]],
    [4.4, 6.0, 5.1], size=8.5, mono=(0,))
H2("3.3 Aturan Integritas Data")
P([("Konsistensi dijaga oleh aturan yang dijalankan identik oleh setiap node. Dua aturan kuantitatif utama adalah konservasi volume pada pemecahan (Persamaan 3) dan batas rendemen pada produksi (Persamaan 4; V", ""), ("masuk", "s"),
   (" adalah jumlah volume lot masukan), serta masa berlaku produk yang tidak boleh melebihi masa berlaku bahan bakunya (Persamaan 5). Parameter α adalah kebijakan jaringan yang ditetapkan pada blok genesis (nilai demonstrasi α", ""), ("min", "s"),
   (" = 0,30 dan α", ""), ("maks", "s"), (" = 1,00; bukan angka industri).", "")], indent=1.0, keep=True)
EQ(msum([mr("i=1")], [mr("k")], [V("v", "i")]), mr("="), V("V", "induk"))
EQ(msub([mr("α")], [mr("min", plain=True)]), mr("·"), V("V", "masuk"), mr("≤"), V("V", "produk"), mr("≤"), msub([mr("α")], [mr("max", plain=True)]), mr("·"), V("V", "masuk"))
EQ(V("T", "produk"), mr("≤"), mmin([mr("r∈R")]), msub([mr("T")], [mr("r")]))
TAB("aturan", "Aturan integritas dan kode penolakan",
    ["Jenis", "Aturan", "Kode penolakan"],
    [["Entitas", "ID blok/transaksi/lot unik; tidak ada transaksi ganda dalam blok", "DUPLICATE, DUP_TX"],
     ["Referensial", "Lot, penerima, dan pengirim harus ada; hash blok sebelumnya cocok", "NO_LOT, UNREGISTERED, BROKEN_LINK"],
     ["Domain", "Volume > 0 dengan 3 desimal; hash 64 heksa; teks dibatasi panjangnya", "BAD_VALUE, MALFORMED"],
     ["Otorisasi", "Tanda tangan sah; peran berhak; hanya pemilik memindahkan lot", "BAD_SIGNATURE, FORBIDDEN, NOT_OWNER"],
     ["Anti-replay", "Nonce pengirim harus sama dengan hitungan berikutnya", "BAD_NONCE"],
     ["Bisnis", "Verifikasi berlaku; konservasi volume; rendemen; jalur transfer; lot ditandai terblokir", "NOT_VERIFIED, VOLUME_MISMATCH, YIELD_*, BAD_ROUTE, TAINTED"]],
    [2.4, 8.2, 4.9], size=9, mono=(2,))
H2("3.4 Alur Transaksi dan Siklus Hidup Lot")
FIG_("fig_swimlane.png", "swimlane", "Alur transaksi rantai pasok pada lima peran (setiap kotak adalah satu transaksi)", 15.4)
P("Alur utama (Gambar " + str(GN["swimlane"]) + ") dimulai dari pendaftaran partisipan oleh regulator, pendaftaran lot kayu oleh pemasok bersama hash dokumen SDoC, verifikasi oleh LVLK, "
  "pemindahan atau pemecahan lot ke pengrajin, produksi mebel, penerbitan V-Legal produk, penjualan ke eksportir, dan penelusuran. Siklus hidup sebuah lot (Gambar " + str(GN["siklus"]) +
  ") menegaskan bahwa lot hanya dapat berpindah bila terverifikasi dan masih berlaku, serta bahwa penandaan oleh regulator memblokir lot beserta turunannya.", indent=1.0, keep=True)
FIG_("fig_siklus_lot.png", "siklus", "Siklus hidup lot kayu dan produk (state machine)", 13.0)

# ------------------------------------------------------------ BAB IV
H1("BAB IV  ARSITEKTUR SISTEM DAN KOMPONEN INTI")
H2("4.1 Arsitektur Sistem")
FIG_("fig_arsitektur.png", "arsitektur", "Arsitektur berlapis KayuChain", 15.4)
P("Arsitektur terdiri atas empat lapisan (Gambar " + str(GN["arsitektur"]) + "). Lapisan pengguna memegang kunci privat dan menandatangani transaksi. Lapisan aplikasi menyediakan block explorer web, REST API, CLI, "
  "serta penelusuran dan verifikasi dokumen. Lapisan node menjalankan seluruh logika blockchain pada setiap node. Lapisan jaringan mereplikasi blok antarnode; pada prototipe terdapat empat node "
  "(tiga validator dan satu full node). Berkas dokumen asli berada di penyimpanan off-chain, hanya hash-nya yang dicatat di ledger.", indent=1.0)
H2("4.2 Komponen Inti")
P("Tabel " + str(TN["komponen"]) + " mengidentifikasi komponen inti blockchain yang digunakan beserta modul implementasinya.", indent=1.0, keep=True)
TAB("komponen", "Komponen inti sistem blockchain pada prototipe",
    ["Komponen", "Fungsi", "Implementasi"],
    [["Transaksi", "Satuan perubahan data; bertanda tangan, bernonce, ber-ID hash", "tx.py"],
     ["Blok dan hash chain", "Mengemas transaksi; menautkan blok dengan hash sebelumnya", "block.py, chain.py"],
     ["Merkle tree", "Meringkas transaksi; bukti keanggotaan log₂ m", "merkle.py"],
     ["Kriptografi", "SHA-256 untuk hash; Ed25519 untuk tanda tangan", "crypto.py"],
     ["Konsensus", "PoA (validator bertanda tangan, bergilir); PoW sebagai pembanding", "chain.py, network.py"],
     ["Aturan bisnis (kontrak)", "Validasi deterministik, atomik per transaksi (journal + rollback)", "state.py"],
     ["World state", "Tampilan lot dan partisipan; dapat dibangun ulang dari ledger", "state.py"],
     ["Jaringan P2P dan mempool", "Siaran transaksi/blok, sinkronisasi, pemulihan node", "network.py"],
     ["Penelusuran dan off-chain", "Pohon asal-usul; cek hash berkas terhadap ledger", "trace.py"]],
    [3.8, 8.4, 3.3], size=9, mono=(2,))
H2("4.3 Struktur Blok dan Rantai Hash")
FIG_("fig_struktur_blok.png", "blok", "Struktur blok, tautan hash, dan Merkle tree pada KayuChain", 15.2)
P("Header setiap blok memuat prev_hash dan merkle_root (Gambar " + str(GN["blok"]) + "). Perubahan satu transaksi merambat: hash daun, Merkle root, hash blok, lalu prev_hash blok berikutnya tidak cocok. "
  "Selain itu header ditandatangani validator sehingga penyerang yang menghitung ulang seluruh hash tetap tidak dapat memalsukan tanda tangan (diuji pada Subbab 5.4).", indent=1.0)
H2("4.4 Konsensus dan Model Kepercayaan")
P("Peserta KayuChain adalah organisasi teridentifikasi di bawah pengawasan regulator, sehingga PoA dipilih sebagai konsensus utama. Tabel " + str(TN["konsensus"]) + " membandingkan tiga pendekatan; "
  f"pengukuran PoW pada prototipe menunjukkan biaya yang tumbuh eksponensial terhadap kesulitan, dari {num(E3['pow'][0]['detik_rerata'] * 1000, 1)} ms per blok pada 8 bit hingga "
  f"{num(E3['pow'][-1]['detik_rerata'], 1)} detik pada 20 bit (Subbab 5.5), yang tidak diperlukan pada jaringan konsorsium.", indent=1.0, keep=True)
TAB("konsensus", "Perbandingan mekanisme konsensus untuk kasus KayuChain",
    ["Aspek", "Proof of Work", "Proof of Authority", "BFT (mis. PBFT)"],
    [["Asumsi kepercayaan", "Mayoritas daya hitung jujur", "Validator resmi jujur", "Maks. 1/3 validator berbahaya"],
     ["Identitas peserta", "Anonim", "Dikenal (permissioned)", "Dikenal (permissioned)"],
     ["Biaya komputasi/energi", "Tinggi (2^d hash per blok)", "Rendah (satu tanda tangan)", "Rendah–sedang (banyak pesan)"],
     ["Finalitas", "Probabilistik", "Cepat, bergantung validator", "Pasti setelah putaran suara"],
     ["Kesesuaian kasus ini", "Rendah", "Tinggi (dipakai)", "Tinggi (pengembangan lanjutan)"]],
    [3.6, 3.9, 4.0, 4.0], size=9)
H2("4.5 Alur Pemrosesan Transaksi")
FIG_("fig_alur_transaksi.png", "alur", "Diagram urutan pemrosesan satu transaksi hingga tercatat pada ledger", 13.8)
P("Transaksi ditandatangani pengguna, divalidasi dan masuk mempool, lalu validator giliran menerapkannya berurutan pada state dan menolak yang melanggar aturan, menyusun blok, menandatanganinya, "
  "dan menyiarkannya (Gambar " + str(GN["alur"]) + "). Setiap node memverifikasi ulang tautan hash, tanda tangan validator dan transaksi, serta aturan bisnis sebelum menambahkan blok; dengan demikian tidak ada node yang "
  "perlu mempercayai validator secara buta.", indent=1.0)
H2("4.6 Implementasi Prototipe")
P(f"Prototipe ditulis dalam Python 3.11 dengan pustaka cryptography (Ed25519), dan server web memakai pustaka standar. Kode terdiri atas sepuluh modul (Tabel {TN['modul']}) dan {N_TEST} unit test otomatis yang semuanya lulus. "
  "Prototipe dapat dijalankan sebagai simulator CLI (python -m kayuchain demo) atau block explorer web (python -m kayuchain serve --seed). Explorer menampilkan status tiap node, isi blok, "
  "pohon asal-usul, formulir transaksi, dan Security Lab untuk mensimulasikan serangan (Gambar " + str(GN["ui_trace"]) + " dan " + str(GN["ui_tamper"]) + ").", indent=1.0, keep=True)
TAB("modul", "Modul prototipe dan jumlah baris kode (tanpa baris kosong/komentar)",
    ["Modul", "Isi", "Baris"], loc(), [3.0, 10.7, 1.8], size=9, center=(2,), mono=(0,))
FIG_("ui_trace_crop.png", "ui_trace", "Block explorer: penelusuran produk jadi ke lot kayu asal (lolos pemeriksaan, dua asal berbeda)", 13.0)

# ------------------------------------------------------------ BAB V
H1("BAB V  PENGUJIAN DAN ANALISIS KEUNGGULAN BLOCKCHAIN")
H2("5.1 Metode Pengujian")
P("Pengujian dijalankan pada satu komputer (Windows, Python 3.11) dengan data simulasi dan seed acak tetap (2026). Seluruh angka pada bab ini dibaca langsung dari berkas hasil eksperimen. Empat kelompok uji dilakukan: "
  "(1) alur utama, (2) pelanggaran aturan bisnis, (3) pengubahan data historis, dan (4) kinerja serta biaya. Pada uji ke-3 jaringan sintetis berisi "
  f"{E2['n_blocks']} blok dan {E2['n_tx']} transaksi, dan tiap skenario serangan diulang {E2['results']['A']['trials']} kali pada blok dan jenis modifikasi acak.", indent=1.0)
H2("5.2 Hasil Uji Alur Utama dan Pelanggaran Aturan")
mf = E1["main_flow"]
P(f"Alur utama menghasilkan {mf['blok']} blok, {mf['transaksi']} transaksi, dan {mf['lot']} lot; keempat node berakhir pada hash blok terakhir yang sama. Penelusuran produk ‘Kursi Ukir Jati-Mahoni’ "
  "(40 unit, 9,000 m³ kayu) menghasilkan pohon empat lot dengan dua asal berbeda (Sukamaju, Batealit dan Karanganyar, Mayong) serta lolos pemeriksaan legalitas (Gambar " + str(GN["ui_trace"]) + "). "
  f"Dari {E1['total']} skenario pelanggaran (Tabel {TN['s1s16']}), {E1['lolos']} ditolak dengan kode yang diharapkan, dan transaksi yang ditolak tidak mengubah state sedikit pun.", indent=1.0, keep=True)
rows = [[r["no"], r["skenario"], r["hasil"], "Ya" if r["lolos"] else "TIDAK"] for r in E1["rows"]]
TAB("s1s16", "Hasil uji pelanggaran aturan (semua harus ditolak oleh jaringan)", ["No", "Skenario", "Kode penolakan", "Sesuai"],
    rows, [1.0, 9.0, 4.0, 1.5], size=8.5, center=(0, 3), mono=(2,))
H2("5.3 Hasil Uji Pengubahan Data Historis")
P("Pengubahan diuji pada tujuh jenis modifikasi nyata pada blok lama: mengubah volume, mengubah penerima, mengubah hash dokumen, menghapus transaksi, menukar urutan, mengubah waktu blok, dan "
  "mengganti validator. Lima kemampuan penyerang dibandingkan: (A) hanya mengubah data; (B) juga menghitung ulang Merkle root dan hash sesudahnya; (C) juga menandatangani ulang blok dengan kunci penyerang luar; "
  "(D) menandatangani ulang dengan kunci satu validator yang bocor; (E) seperti D dan juga menandatangani ulang transaksi dengan kunci pengguna (orang dalam penuh). Setiap pertahanan ditambahkan berlapis "
  "(Gambar " + str(GN["deteksi"]) + ", Tabel " + str(TN["deteksi"]) + ").", indent=1.0, keep=True)
FIG_("fig_e2_deteksi.png", "deteksi", f"Tingkat deteksi pengubahan data menurut lapisan pertahanan dan kemampuan penyerang (n = {E2['results']['A']['trials']} per skenario)", 13.6)
R = E2["results"]
rows = []
for key, lab in (("links", "Hash chain (tautan + Merkle)"), ("consensus", "+ tanda tangan validator"), ("full", "+ tanda tangan transaksi + aturan bisnis"), ("peer", "+ perbandingan antar-node")):
    rows.append([lab] + [pct(R[a][key], R[a]["trials"]) for a in "ABCDE"])
rows.insert(0, ["Basis data konvensional (tanpa pemeriksaan integritas)*"] + ["0%"] * 5)
TAB("deteksi", "Tingkat deteksi pengubahan data (persen percobaan yang terdeteksi)", ["Pertahanan", "A", "B", "C", "D", "E"], rows,
    [6.6, 1.8, 1.8, 1.8, 1.8, 1.8], size=9, center=(1, 2, 3, 4, 5),
    note="*Asumsi: basis data biasa tidak memiliki verifikasi bawaan atas isi historisnya, sehingga perubahan oleh administrator tidak dapat dibuktikan; ini bukan hasil pengukuran.")
P("Temuan pentingnya berlapis. Pertama, hash chain saja mendeteksi 100% penyerang A, tetapi hanya " + pct(R["B"]["links"], R["B"]["trials"]) + " untuk penyerang B yang menghitung ulang hash; sisa deteksi berasal dari modifikasi waktu blok. "
  "Artinya, hash chain tanpa otoritas penandatangan tidak cukup. Kedua, tanda tangan validator menghentikan penyerang B dan C (100%) karena penyerang tidak memegang kunci validator. "
  f"Ketiga, bila satu kunci validator bocor (D), pemeriksaan blok lolos ({pct(R['D']['consensus'], R['D']['trials'])} terdeteksi), tetapi tanda tangan transaksi pengguna dan aturan bisnis tetap menangkap "
  f"{pct(R['D']['full'], R['D']['trials'])}; satu-satunya yang lolos adalah penukaran dua transaksi independen dalam satu blok. Keempat, orang dalam yang memegang kunci validator dan kunci pengguna (E) lolos pada "
  f"{R['E']['trials'] - R['E']['full']} dari {R['E']['trials']} percobaan, seluruhnya perubahan hash dokumen yang tidak melanggar aturan apa pun. Kelima, perbandingan antar-node mendeteksi seluruhnya karena salinan penyerang menyimpang dari mayoritas jujur. "
  "Hasil ini menunjukkan bahwa keamanan datang dari kombinasi hash chain, tanda tangan, aturan bersama, dan replikasi, bukan dari ‘blockchain’ sebagai satu fitur.", indent=1.0)
FIG_("ui_security_crop.png", "ui_tamper", "Security Lab: node-4 dimodifikasi pada blok #4 dan terdeteksi (BAD_MERKLE, tanda tangan transaksi ‘INVALID’), tiga node lain tetap valid", 12.6)
P("Pemulihan diuji pada empat node: setelah blok #4 pada node-4 diubah, verifikasi ulang melaporkan blok #4 rusak dan ketiga node lain tetap valid (Gambar " + str(GN["ui_tamper"]) + "); sinkronisasi dari peer "
  "yang jujur mengembalikan node-4 ke hash blok terakhir yang sama dengan mayoritas.", indent=1.0)
H2("5.4 Kinerja dan Biaya")
tp = E3["throughput_poa"]
vf = E3["verify"][-1]
sq = E3["sqlite"]
cr = E3["crypto"]
stg = E3["storage"]
P(f"Throughput end-to-end PoA pada empat node berkisar {num(min(r['tx_per_detik'] for r in tp), 0)}–{num(max(r['tx_per_detik'] for r in tp), 0)} transaksi per detik untuk blok berisi {tp[0]['tx_per_blok']}–{tp[-1]['tx_per_blok']} transaksi "
  f"(Gambar {GN['kinerja']}a); batasnya adalah verifikasi tanda tangan ({num(cr['verify_us'], 0)} µs per verifikasi dan {num(cr['sign_us'], 0)} µs per penandatanganan Ed25519, SHA-256 {num(cr['sha256_us'], 1)} µs). "
  f"Angka ini jauh melampaui kebutuhan puluhan hingga ratusan transaksi per hari pada kasus mebel. Namun sebagai pembanding, penyisipan baris pada SQLite tanpa jaminan integritas mencapai sekitar "
  f"{num(sq['baris_per_detik'], 0)} baris per detik, kira-kira {num(sq['baris_per_detik'] / (sum(r['tx_per_detik'] for r in tp) / len(tp)), 0)} kali lebih cepat: jaminan integritas dan replikasi memang ada harganya. "
  f"Verifikasi ulang seluruh rantai tumbuh linier, {num(vf['detik_full'], 2)} detik untuk {vf['tx']:,} transaksi (Gambar {GN['kinerja']}c); verifikasi hanya tautan hash {num(vf['detik_links'] * 1000, 0)} ms. "
  f"Satu transaksi rata-rata memakan {num(stg['tx_bytes_rerata'], 0)} byte (JSON) dan satu blok menambah sekitar {num(stg['header_plus_sig_bytes'], 0)} byte header dan tanda tangan. "
  f"Bukti Merkle untuk 1.024 transaksi hanya {E3['merkle'][-1]['langkah']} hash ({E3['merkle'][-1]['bytes']} byte). Pada PoW, waktu tambang naik sekitar dua kali lipat per bit kesulitan "
  f"(Gambar {GN['kinerja']}b): dari {num(E3['pow'][0]['detik_rerata'] * 1000, 1)} ms (8 bit) menjadi {num(E3['pow'][-1]['detik_rerata'], 1)} detik (20 bit); rata-rata percobaan hash mengikuti teori 2^d. "
  "Menulis ulang blok pada PoW memerlukan percobaan hash sebanyak itu per blok, sehingga penyerang harus menandingi daya hitung jaringan jujur.".replace("sebanyak itu per blok", "sebanding dengan jumlah blok yang ditulis ulang"), indent=1.0)
FIG_("fig_e3_kinerja.png", "kinerja", "Hasil pengukuran kinerja: (a) throughput PoA, (b) biaya PoW, (c) waktu verifikasi rantai, (d) ukuran bukti Merkle", 13.2)
H2("5.5 Analisis Keunggulan Blockchain terhadap Integritas dan Keamanan")
P("Berdasarkan hasil di atas, keunggulan KayuChain terhadap basis data terpusat dirangkum pada Tabel " + str(TN["banding"]) + ".", indent=1.0, keep=True)
TAB("banding", "Perbandingan basis data terpusat dan KayuChain pada aspek integritas dan keamanan",
    ["Aspek", "Basis data terpusat", "KayuChain (blockchain permissioned)", "Bukti pada pengujian"],
    [["Deteksi pengubahan histori", "Administrator dapat mengubah tanpa jejak yang tak terbantahkan", "Perubahan merusak hash/Merkle dan tanda tangan", f"A: 100%; B, C: 100% setelah tanda tangan validator (Tabel {TN['deteksi']})"],
     ["Non-repudiation", "Log dapat disunting pemilik sistem", "Tiap transaksi bertanda tangan Ed25519", "S1: tanda tangan palsu ditolak"],
     ["Titik kegagalan tunggal", "Satu server memegang kebenaran", "Replikasi 4 node; node rusak dipulihkan dari peer", "Node-4 rusak terdeteksi dan pulih"],
     ["Aturan bisnis", "Diterapkan oleh aplikasi tunggal; dapat dilewati lewat akses langsung ke basis data", "Diterapkan identik oleh setiap node sebelum blok diterima", f"{E1['lolos']}/{E1['total']} pelanggaran ditolak"],
     ["Ketelusuran lintas organisasi", "Perlu integrasi antar-basis data", "Satu ledger bersama, produk → kayu asal", "Pohon 4 lot, 2 asal, lolos"],
     ["Keaslian dokumen", "Dokumen dan metadata dapat diganti terpisah", "Hash dokumen tercatat tak-ubah", "Berkas yang diubah tidak cocok dengan hash"],
     ["Biaya dan kecepatan", "Sangat cepat dan murah", "Lebih lambat dan lebih boros penyimpanan", f"≈{num(min(r['tx_per_detik'] for r in tp), 0)}–{num(max(r['tx_per_detik'] for r in tp), 0)} tx/dtk vs ≈{num(sq['baris_per_detik'] / 1000, 0)} ribu baris/dtk"]],
    [3.0, 3.8, 4.4, 4.3], size=8.5)
H2("5.6 Keterbatasan dan Risiko")
bullets([
    [("Masalah oracle (garbage in, garbage out). ", "b"), ("Blockchain menjamin catatan tidak diubah, bukan bahwa catatan itu benar. Kayu ilegal yang didaftarkan dengan dokumen palsu tetap tercatat; pengujian orang dalam (E) menunjukkan perubahan hash dokumen yang tidak melanggar aturan lolos pada pemeriksaan lokal. "
      "Diperlukan verifikasi fisik oleh LVLK, penanda fisik pada kayu, dan pemeriksaan berkas terhadap hash. He dan Turner (2022) juga menyimpulkan bahwa blockchain di kehutanan masih belum matang dan kompleks karena memerlukan tenaga ahli.", "")],
    [("Model kepercayaan PoA. ", "b"), ("Keamanan bergantung pada kejujuran sebagian besar validator; PoA tidak toleran terhadap validator berbahaya seperti BFT (Castro & Liskov, 1999). Tata kelola validator oleh regulator dan asosiasi harus ditetapkan.", "")],
    [("Privasi dan kerahasiaan. ", "b"), ("Ledger transparan bagi partisipan; harga dan data komersial sebaiknya tetap off-chain atau dienkripsi. Prototipe belum menerapkannya.", "")],
    [("Adopsi UMKM. ", "b"), ("Biaya sertifikasi dan keterbatasan pemahaman persyaratan menjadi hambatan (FAO, 2019; Kompas, 2026), dan adopsi teknologi rantai pasok berbasis blockchain menghadapi hambatan teknis dan organisasi (Saberi dkk., 2019). Kunci privat memerlukan manajemen yang aman; pada mode demo, kunci disimpan server.", "")],
    [("Skala dan batas pengujian. ", "b"), ("Pengujian memakai data simulasi pada satu mesin; tidak mengukur latensi jaringan nyata. Integrasi dengan SILK/V-Legal resmi belum dilakukan.", "")],
], size=11.5)

# ------------------------------------------------------------ BAB VI
H1("BAB VI  KESIMPULAN DAN SARAN")
H2("6.1 Kesimpulan")
bullets([
    "Skema data KayuChain (blok, transaksi, lot, dokumen, partisipan) dan tujuh jenis transaksi dengan aturan integritas berhasil dirancang dan diimplementasikan; alur utama menghasilkan "
    f"{mf['blok']} blok yang konsisten pada empat node dan produk dapat ditelusuri ke dua asal kayu.",
    "Komponen inti yang diidentifikasi (transaksi bertanda tangan, hash chain, Merkle tree, kriptografi, konsensus PoA, aturan bisnis deterministik, world state, jaringan P2P) bekerja bersama; "
    f"{N_TEST} unit test otomatis lulus.",
    f"Blockchain meningkatkan integritas dan keamanan: {E1['lolos']} dari {E1['total']} pelanggaran aturan ditolak, dan pengubahan histori terdeteksi 100% oleh kombinasi tanda tangan dan perbandingan antar-node. "
    "Hash chain saja tidak cukup; tanda tangan validator, tanda tangan pengguna, aturan bersama, dan replikasi saling melengkapi.",
    "Keunggulan itu dibayar dengan kinerja dan biaya penyimpanan yang lebih besar daripada basis data biasa, dan blockchain tidak memverifikasi kebenaran data fisik. Hasilnya paling tepat "
    "sebagai lapisan bukti dan koordinasi antarpihak, dilengkapi verifikasi lapangan.",
], after=3)
H2("6.2 Saran")
bullets([
    "Mengintegrasikan KayuChain dengan SILK dan penerbitan V-Legal, serta menambah penanda fisik (kode QR/RFID) dan koordinat lahan untuk memenuhi tuntutan ketelusuran.",
    "Beralih ke konsensus BFT atau platform permissioned matang (mis. Hyperledger Fabric) dengan kanal privat untuk data komersial, serta menyusun tata kelola validator.",
    "Menyediakan dompet kunci yang aman dan antarmuka sederhana bagi UMKM, serta menguji dengan data dan pengguna nyata di sentra mebel Jepara.",
], after=3)

# ------------------------------------------------------------ DAFTAR PUSTAKA
H1("DAFTAR PUSTAKA")
REFS = [
    "Androulaki, E., Barger, A., Bortnikov, V., Cachin, C., Christidis, K., De Caro, A., … Yellick, J. (2018). Hyperledger Fabric: A distributed operating system for permissioned blockchains. Proceedings of the Thirteenth EuroSys Conference, Article 30. ACM. https://doi.org/10.1145/3190508.3190538",
    "Bernstein, D. J., Duif, N., Lange, T., Schwabe, P., & Yang, B.-Y. (2012). High-speed high-security signatures. Journal of Cryptographic Engineering, 2(2), 77–89.",
    "Castro, M., & Liskov, B. (1999). Practical Byzantine fault tolerance. Proceedings of the Third Symposium on Operating Systems Design and Implementation (OSDI ’99), 173–186. USENIX.",
    "De Angelis, S., Aniello, L., Baldoni, R., Lombardi, F., Margheri, A., & Sassone, V. (2018). PBFT vs proof-of-authority: Applying the CAP theorem to permissioned blockchain. Proceedings of the Second Italian Conference on Cyber Security (ITASEC 2018), CEUR Workshop Proceedings, 2058.",
    "Dermawan, A., Purnomo, H., Puspitaloka, D., & Okarda, B. (2020). Akses pasar ekspor bagi industri mebel: Pelajaran dari Jepara dan Pasuruan. Center for International Forestry Research (CIFOR). https://www.cifor.org/publications/pdf_files/flyer/7866-Flyer.pdf",
    "Düdder, B., & Ross, O. (2017). Timber tracking: Reducing complexity of due diligence by using blockchain technology (position paper). Dalam B. Johansson (Ed.), Pre-BIR Forum, BIR Workshops and Doctoral Consortium 2017, CEUR Workshop Proceedings, 1898. CEUR-WS.org.",
    "Elmasri, R., & Navathe, S. B. (2016). Fundamentals of database systems (ed. ke-7). Pearson.",
    "European Parliament & Council of the European Union. (2023). Regulation (EU) 2023/1115 on the making available on the Union market and the export from the Union of certain commodities and products associated with deforestation and forest degradation. Official Journal of the European Union, L 150.",
    "FAO. (2019, 21 Oktober). FAO empowers furniture producers in Jepara and Pasuruan to access global market [Berita]. https://www.fao.org/indonesia/news/detail/FAO-Empowers-furniture-producers-in-Jepara-and-Pasuruan-to-access-Global-Market-/en",
    "He, Z., & Turner, P. (2022). Blockchain applications in forestry: A systematic literature review. Applied Sciences, 12(8), 3723. https://doi.org/10.3390/app12083723",
    "Kompas. (2026, 18 Februari). Industri furnitur terhambat ekosistem usaha. Kompas.id. https://www.kompas.id/artikel/industri-furnitur-terhambat-ekosistem-usaha",
    "Menteri Kehutanan Republik Indonesia. (2025). Peraturan Menteri Kehutanan Nomor 23 Tahun 2025 tentang Perubahan atas Peraturan Menteri Lingkungan Hidup dan Kehutanan Nomor 8 Tahun 2021 tentang Tata Hutan dan Penyusunan Rencana Pengelolaan Hutan, serta Pemanfaatan Hutan di Hutan Lindung dan Hutan Produksi.",
    "Menteri Lingkungan Hidup dan Kehutanan Republik Indonesia. (2022). Keputusan Menteri LHK Nomor SK.9895/MenLHK-PHL/BPPHH/HPL.3/12/2022 tanggal 14 Desember 2022 tentang Standar dan Pedoman Pelaksanaan Sistem Verifikasi Legalitas dan Kelestarian (Lampiran 6: Pedoman penerbitan Dokumen V-Legal/Lisensi FLEGT).",
    "Merkle, R. C. (1988). A digital signature based on a conventional encryption function. Dalam C. Pomerance (Ed.), Advances in Cryptology — CRYPTO ’87 (LNCS 293, hlm. 369–378). Springer.",
    "Nakamoto, S. (2008). Bitcoin: A peer-to-peer electronic cash system. https://bitcoin.org/bitcoin.pdf",
    "National Institute of Standards and Technology. (2015). Secure hash standard (SHS) (FIPS PUB 180-4). https://doi.org/10.6028/NIST.FIPS.180-4",
    "Saberi, S., Kouhizadeh, M., Sarkis, J., & Shen, L. (2019). Blockchain technology and its relationships to sustainable supply chain management. International Journal of Production Research, 57(7), 2117–2135.",
    "Wüst, K., & Gervais, A. (2018). Do you need a blockchain? 2018 Crypto Valley Conference on Blockchain Technology (CVCBT), 45–54. IEEE.",
    "Zheng, Z., Xie, S., Dai, H.-N., Chen, X., & Wang, H. (2018). Blockchain challenges and opportunities: A survey. International Journal of Web and Grid Services, 14(4), 352–375.",
]
for r in REFS:
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(1.0)
    p.paragraph_format.first_line_indent = Cm(-1.0)
    p.paragraph_format.line_spacing = 1.1
    p.paragraph_format.space_after = Pt(3)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.add_run(r).font.size = Pt(10.5)

assert CNT["Gambar"] == len(FIG_KEYS) and CNT["Tabel"] == len(TAB_KEYS), CNT
os.makedirs(os.path.dirname(OUT), exist_ok=True)
doc.save(OUT)
print("saved", OUT, CNT, "persamaan:", EQN["n"])
