# Referensi polis asuransi jiwa: Care Jiwa Terpadu

Data polis fiktif dengan 25 klausul dan 20 contoh klaim, untuk dijadikan referensi dan dipasang di Claims copilot. Semua orang, angka, dan produknya karangan. Aktuaris, underwriter, dan penasihat hukum harus menyetujui angka dan bunyi klausul sebelum dipakai sungguhan.

| File | Isi |
|---|---|
| `backend/data/life/policy.json` | Produk, batas, tarif, dokumen wajib, dan 25 klausul (Inggris dan Indonesia) |
| `backend/data/life/sample_claims.json` | 20 klaim: faktanya dan jawaban yang dihitung manual |
| `backend/app/life.py` | Mesin aturan yang membaca data itu |
| `backend/tests/test_life.py` | Memastikan mesin cocok dengan semua jawaban |

Layar aplikasi belum memakai data ini. Lihat [Cara memasangnya](#cara-memasangnya).

## Produk

| Produk | Usia masuk | Dilindungi sampai usia | Nilai tunai | Pinjaman premi otomatis | Manfaat akhir kontrak |
|---|---|---|---|---|---|
| Jiwa Berjangka | 18–60 | 70 | Tidak | Tidak | Tidak |
| Jiwa Seumur Hidup | 0–60 | 99 | Ya | Ya | Tidak |
| Jiwa Dwiguna | 18–55 | 75 | Ya | Ya | Ya |

## Urutan perhitungan

Urutan ini penting. Jika ditukar, hasilnya berbeda.

1. **Polis aktif?** Bayar sampai 45 hari setelah jatuh tempo. Setelah itu, nilai tunai bersih membayar premi selama cukup. Jika tidak cukup, polis berakhir dan manfaatnya nol.
2. **Penyebab dan masa.** Tindak pidana dan perang, lalu bunuh diri (24 bulan), lalu masa tunggu penyakit (90 hari). Pemulihan polis mengulang semua masa ini.
3. **Manfaat dasar.** Sesuaikan salah usia atau status merokok, lalu persentase usia anak, lalu kurangi klaim penyakit kritis yang sudah dibayar.
4. **Rider kecelakaan.** Kalikan dua di angkutan umum, lalu potong pada batas Rp 2 miliar per jiwa. Pengecualian hanya menggugurkan rider, bukan manfaat dasar.
5. **Kewajiban.** Kurangi premi terutang, pinjaman, dan bunga. Tambahkan premi yang dibayar di muka.
6. **Penerima manfaat.** Keluarkan yang sudah wafat atau diduga menyebabkan kematian, bagi sisanya secara proporsional, dan bulatkan ke bawah. Sisa pembulatan masuk ke bagian terbesar.
7. **Pemeriksaan akhir.** Dokumen, batas waktu, indikasi kecurangan, reasuransi, dan jumlah orang yang harus menyetujui.

## Klausul

| Klausul | Judul | Isi |
|---|---|---|
| 10.1 | Polis aktif dan masa leluasa | Manfaat dibayar jika polis aktif pada tanggal kejadian. Pertanggungan tetap berlaku selama 45 hari sejak tanggal premi jatuh tempo yang belum dibayar. |
| 10.2 | Pinjaman premi otomatis | Jika masa leluasa berakhir pada polis yang memiliki nilai tunai, nilai tunai bersih membayar premi yang jatuh tempo selama masih mencukupi. |
| 10.3 | Pemulihan polis | Polis yang berakhir dapat dipulihkan dalam 24 bulan. Masa tunggu, masa uji dan masa pengecualian bunuh diri dihitung ulang sejak tanggal pemulihan. |
| 11.1 | Manfaat meninggal dunia | Uang pertanggungan dibayar jika tertanggung meninggal dunia, dikurangi manfaat penyakit kritis yang sudah dibayar. |
| 11.2 | Meninggal pada usia anak | Kecuali karena kecelakaan, manfaat sebelum usia 1, 2, 3 dan 4 tahun adalah 20%, 40%, 60% dan 80%. |
| 11.3 | Manfaat akhir kontrak | Pada polis dwiguna, uang pertanggungan dibayar kepada pemegang polis pada akhir masa kontrak, dikurangi manfaat penyakit kritis yang sudah dibayar. |
| 12.1 | Masa tunggu penyakit | Meninggal karena penyakit dalam 90 hari pertama hanya mengembalikan premi, tanpa uang pertanggungan. |
| 12.2 | Bunuh diri | Bunuh diri dalam 24 bulan pertama hanya mengembalikan premi. Setelah itu, manfaat meninggal dunia dibayar. |
| 12.3 | Pengecualian umum | Meninggal karena tindak pidana yang dilakukan tertanggung, atau karena perang, hanya membayar nilai tunai bersih. |
| 12.4 | Kematian disebabkan penerima manfaat | Penerima manfaat yang menyebabkan kematian tidak menerima apa pun. Bagiannya dialihkan kepada penerima manfaat lain. |
| 13.1 | Data yang tidak diungkapkan | Fakta kesehatan yang tidak diungkapkan ditinjau jika kejadian dalam 24 bulan pertama. Sistem tidak pernah membatalkan polis. |
| 13.2 | Salah usia atau status merokok | Manfaat disesuaikan menjadi jumlah yang dapat dibeli oleh premi yang dibayar dengan tarif yang benar, dan tidak pernah melebihi uang pertanggungan. |
| 14.1 | Rider kecelakaan | Meninggal karena kecelakaan dalam 90 hari sejak kecelakaan dan sampai usia 65 tahun juga membayar rider. Manfaatnya dua kali lipat di angkutan umum. |
| 14.2 | Pengecualian kecelakaan | Rider tidak dibayar untuk alkohol atau narkotika, balapan, olahraga berbahaya, atau mengemudi tanpa SIM. Manfaat meninggal dunia tetap dibayar. |
| 14.3 | Batas kecelakaan per jiwa | Seluruh rider kecelakaan atas satu orang membayar paling banyak Rp 2.000.000.000. |
| 15.1 | Rider penyakit kritis | Penyakit kritis mayor membayar seluruh rider. Tahap awal membayar 25%, paling banyak Rp 500.000.000. Keduanya mengurangi manfaat meninggal dunia. |
| 15.2 | Masa tunggu dan masa bertahan hidup | Tidak dibayar jika diagnosis dalam 90 hari pertama, atau jika tertanggung meninggal dalam 14 hari sejak diagnosis. |
| 16.1 | Kewajiban pada polis | Premi terutang, pinjaman polis dan bunga 8% per tahun dipotong dari manfaat. |
| 16.2 | Premi dibayar di muka | Premi untuk periode penuh setelah kejadian dikembalikan. |
| 17.1 | Pembagian penerima manfaat | Manfaat dibagi menurut persentase. Bagian penerima manfaat yang sudah meninggal dialihkan kepada yang lain secara proporsional. |
| 17.2 | Penerima manfaat di bawah umur | Bagian penerima manfaat di bawah 18 tahun dibayarkan kepada walinya. |
| 18.1 | Dokumen dan batas waktu | Klaim diajukan dalam 90 hari dengan dokumen lengkap. Klaim yang terlambat ditinjau, tidak langsung ditolak. |
| 18.2 | Reasuransi | Perusahaan menahan risiko Rp 1.000.000.000 per jiwa. Selebihnya ditanggung reasuradur, yang harus diberi tahu terlebih dahulu. |
| 18.3 | Jangka waktu pembayaran | Manfaat dibayar dalam 14 hari sejak jumlahnya disepakati, dan tidak pernah melewati 30 hari menurut peraturan. |
| 19.1 | Indikasi kecurangan | Klaim dalam 24 bulan pertama ditinjau jika pertanggungan melebihi 15 kali penghasilan setahun, atau jika tiga polis atau lebih dibeli dalam 180 hari. |

## Tarif contoh

Premi setahun untuk setiap Rp 1.000.000 uang pertanggungan. Dipakai di klausul 13.2.

| Usia masuk | Tidak merokok | Merokok |
|---|---|---|
| 0–29 | Rp 2.000 | Rp 3.200 |
| 30–34 | Rp 2.400 | Rp 4.000 |
| 35–39 | Rp 3.000 | Rp 5.200 |
| 40–44 | Rp 4.200 | Rp 7.500 |
| 45–49 | Rp 6.300 | Rp 11.400 |
| 50–54 | Rp 9.600 | Rp 17.300 |
| 55–60 | Rp 14.800 | Rp 26.000 |

Contoh LJ-10: polis mencatat usia 39 (Rp 3.000), padahal usia sebenarnya 41 (Rp 4.200). Manfaatnya Rp 420.000.000 × 3.000 ÷ 4.200 = **Rp 300.000.000**.

## Contoh klaim

| Klaim | Yang ditunjukkan | Bagian | Dibayar | Jalur |
|---|---|---|---|---|
| LJ-01 | Klaim bersih, dua penerima manfaat | manfaat meninggal Rp 500.000.000 | **Rp 500.000.000** | Ready |
| LJ-02 | Meninggal dalam masa leluasa, satu premi terutang | manfaat meninggal Rp 300.000.000, premi terutang -Rp 1.200.000 | **Rp 298.800.000** | Ready |
| LJ-03 | Polis berakhir, tanpa nilai tunai | - | **Rp 0** | Check |
| LJ-04 | Pinjaman premi otomatis, pinjaman polis dan bunganya | manfaat meninggal Rp 1.000.000.000, premi terutang -Rp 18.000.000, pinjaman -Rp 20.000.000, bunga pinjaman -Rp 1.600.000 | **Rp 960.400.000** | Ready |
| LJ-05 | Bunuh diri 13 bulan setelah pemulihan polis | premi dikembalikan Rp 7.800.000 | **Rp 7.800.000** | Check |
| LJ-06 | Kecelakaan angkutan umum, batas per jiwa, reasuransi | manfaat meninggal Rp 750.000.000, rider kecelakaan Rp 1.500.000.000 | **Rp 2.250.000.000** | Check (reinsurance) |
| LJ-07 | Mengemudi di bawah pengaruh alkohol: rider gugur, manfaat dasar tetap | manfaat meninggal Rp 600.000.000 | **Rp 600.000.000** | Check |
| LJ-08 | Penyakit tidak diungkapkan, dalam masa uji | manfaat meninggal Rp 800.000.000 | **Rp 800.000.000** | Refer (underwriting) |
| LJ-09 | Penyakit tidak diungkapkan, setelah masa uji | manfaat meninggal Rp 350.000.000 | **Rp 350.000.000** | Ready |
| LJ-10 | Usia di polis dua tahun lebih muda dari usia sebenarnya | manfaat meninggal Rp 300.000.000 | **Rp 300.000.000** | Check |
| LJ-11 | Anak usia 2 tahun: 60% dari uang pertanggungan | manfaat meninggal Rp 120.000.000 | **Rp 120.000.000** | Ready |
| LJ-12 | Penyakit kritis mayor setelah klaim tahap awal | manfaat kritis Rp 375.000.000 | **Rp 375.000.000** | Ready |
| LJ-13 | Meninggal setelah klaim kritis; satu penerima sudah wafat, satu di bawah umur | manfaat meninggal Rp 500.000.000 | **Rp 500.000.000** | Check |
| LJ-14 | Penerima manfaat diduga menyebabkan kematian | manfaat meninggal Rp 250.000.000 | **Rp 250.000.000** | Check (legal) |
| LJ-15 | Penyakit kritis 60 hari setelah polis mulai | - | **Rp 0** | Check |
| LJ-16 | Akhir kontrak dwiguna dengan pinjaman polis | manfaat akhir kontrak Rp 300.000.000, pinjaman -Rp 50.000.000, bunga pinjaman -Rp 2.531.506 | **Rp 247.468.494** | Ready |
| LJ-17 | Indikasi kecurangan, laporan polisi belum ada, terlambat lapor, reasuransi | manfaat meninggal Rp 3.000.000.000 | **Rp 3.000.000.000** | Check (fraud, reinsurance) |
| LJ-18 | Meninggal karena penyakit dalam masa tunggu | premi dikembalikan Rp 500.000 | **Rp 500.000** | Check |
| LJ-19 | Tiga penerima manfaat, sisa pembulatan Rp 1 | manfaat meninggal Rp 100.000.000, premi terutang -Rp 333.333 | **Rp 99.666.667** | Ready |
| LJ-20 | Premi sudah dibayar lima bulan di muka | manfaat meninggal Rp 500.000.000, premi dikembalikan Rp 2.500.000 | **Rp 502.500.000** | Ready |

Jalur mengikuti aplikasi: **Refer** untuk pertanyaan medis, **Check** untuk hal yang harus dilihat orang, dan **Ready** untuk sisanya. Nama dalam kurung adalah ahli yang harus dilibatkan.

## Yang tidak boleh dilakukan sistem

- **Membatalkan polis atau menolak klaim karena data tidak diungkapkan.** Mahkamah Konstitusi menyatakan Pasal 251 KUHD inkonstitusional bersyarat: pembatalan harus berdasarkan kesepakatan penanggung dan tertanggung atau putusan pengadilan. Karena itu klausul 13.1 hanya mengirim klaim ke underwriter, dan jumlahnya tetap ditampilkan.
- **Menyatakan seseorang menyebabkan kematian.** Klausul 12.4 hanya menandai dugaan. Orang yang memutuskan, sebaiknya setelah ada hasil penyidikan.
- **Melewati batas waktu bayar.** Peraturan OJK memakai jangka waktu yang lebih singkat antara polis dan 30 hari sejak jumlah klaim disepakati atau pasti. Polis ini menjanjikan 14 hari, jadi yang berlaku 14 hari.

## Cara memasangnya

| Bagian | Yang perlu ditambah |
|---|---|
| Dokumen | Akta kematian, surat keterangan dokter, laporan polisi, dan kartu keluarga. Sekarang aplikasi hanya membaca struk, faktur, dan resume medis |
| Bidang yang dibaca AI | Nama tertanggung, tanggal lahir, tanggal dan penyebab kematian, nomor akta, nama penerima manfaat |
| Dari sistem polis, bukan dari dokumen | Uang pertanggungan, premi, tanggal bayar, nilai tunai, pinjaman, rider, dan penerima manfaat |
| Database | Jenis klaim (kesehatan atau jiwa), penerima pembayaran, dan persetujuan lebih dari satu orang |
| Layar | Pembagian penerima manfaat, daftar dokumen yang kurang, dan ahli yang harus dilibatkan |

Hasil mesin memakai bentuk yang sama dengan aplikasi untuk pemeriksaan klausul, jalur, dan alasannya, jadi panel yang ada bisa dipakai lagi.

**Belum dihitung oleh mesin, hanya dicatat di data:** usia masuk, usia akhir perlindungan, masa peninjauan polis (14 hari), batas 24 bulan untuk pemulihan, dan batas pinjaman 80% dari nilai tunai. Aturan ini berlaku saat polis dibuat atau diubah, bukan saat klaim.

## Sumber

Angka berpola seperti polis di Indonesia, tetapi berbeda di setiap produk. Dibaca pada 24 Desember 2026.

- [POJK 36/2024, Pasal 40](https://peraturan.go.id/files/peraturan-ojk-no-36-tahun-2024.pdf): jangka waktu pembayaran klaim. Dibaca langsung.
- [Mahkamah Konstitusi, putusan 83/PUU-XXII/2024](https://www.mkri.id/berita/pembatalan-perjanjian-asuransi-dalam-kuhd-inkonstitusional-bersyarat-22015): pembatalan polis. Dibaca dari ringkasan hasil pencarian, bukan naskah lengkap. Dampaknya [masih diperdebatkan](https://finansial.bisnis.com/read/20250203/215/1836163/pengamat-sebut-asuransi-bisa-batalkan-polis-pasca-mk-tetapkan-pasal-251-kuhd-inkonstitusional-bersyarat).
- [Generali, GEN Proteksi Utama](https://generali.co.id/storage/app/media/1.%20Banner/GEN_Proteksi_Utama_20250319.pdf): persentase usia anak 20, 40, 60, dan 80%.
- [Sun Life melalui CIMB Niaga](https://www.cimbniaga.co.id/id/personal/bancassurance/sun-life-sun-proteksi-jiwa/hal-hal-yang-perlu-diperhatikan): pengecualian bunuh diri dua tahun sejak polis berlaku atau dipulihkan.
- [Chubb, My Prime Term Protection](https://www.chubb.com/content/dam/chubb-sites/chubb-com/id-id/lei-new-assets/riplay/pdf/rip-my-prime-term-protection-essential.pdf): pemulihan polis paling lama dua tahun.
- [Allianz, formulir klaim meninggal dunia](https://www.allianz.co.id/content/dam/onemarketing/azli/wwwallianzcoid/layanan/klaim/klaim-asuransi-jiwa/Formulir-Klaim-Meninggal-Dunia-danMeninggal-karena-Kecelakaan-di-isi-olehTermaslahat-atauPenerima-Manfaat.pdf): laporan polisi untuk kecelakaan.

Karangan untuk demo: masa tunggu penyakit, bunga dan aturan pinjaman, tarif, batas kecelakaan, retensi reasuransi, wewenang persetujuan, dan indikasi kecurangan.
