# KayuChain

Prototipe blockchain permissioned untuk ketelusuran dan integritas data kayu dan mebel Jepara
(rantai pasok kayu → mebel ekspor, verifikasi legalitas SVLK). Proyek akhir mata kuliah Teknologi Blockchain,
S1 Sistem Informasi UNISNU Jepara. Seluruh data adalah simulasi.

Penyusun: Muhammad Rizky (NIM 231250000522). Dosen: Dr. Joko Minardi, S.Kom., M.Kom.

## Isi

- `kayuchain/` : implementasi (SHA-256, Ed25519, Merkle tree, transaksi, aturan bisnis, blok, konsensus PoA dan PoW, jaringan 4 node, penelusuran, server web)
- `web/index.html` : block explorer dan Security Lab
- `tests/` : unit test
- `experiments/` : eksperimen (pelanggaran aturan, deteksi pengubahan data, kinerja, penelusuran) dan pembuat diagram
- `results/` : keluaran eksperimen (`experiments.json`, log)
- `figures/` : diagram dan tangkapan layar yang dipakai di laporan
- `report/` : laporan akademik (PDF, DOCX) dan skrip pembuatnya
- `slides/` : slide presentasi dan skrip pembuatnya

## Menjalankan

Python 3.11 atau lebih baru.

```bash
pip install -r requirements.txt
python -m kayuchain demo          # skenario utama + 16 uji pelanggaran aturan
python -m kayuchain tamper        # ubah data di satu node, deteksi, pulihkan
python -m kayuchain serve --seed  # block explorer di http://127.0.0.1:8765
python -m unittest discover -s tests
python experiments/run_experiments.py   # membuat ulang results/experiments.json
```

Server hanya mendengarkan 127.0.0.1. Kunci partisipan pada mode demo disimpan di server dan diturunkan dari seed tetap; jangan dipakai di luar demo.

## Batasan

Prototipe tidak terhubung ke SILK/V-Legal resmi. Blockchain menjamin catatan tidak diubah, bukan bahwa isinya benar;
verifikasi fisik tetap diperlukan. Rincian ada di Bab V laporan.
