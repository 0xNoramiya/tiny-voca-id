![Spanduk warung bertuliskan tiny-voca-id. Seekor lele berkata "lélé", seekor bebek berkata "bébék".](.github/banner.jpg)

# tiny-voca-id

[![Tes](https://github.com/0xNoramiya/tiny-voca-id/actions/workflows/tes.yml/badge.svg)](https://github.com/0xNoramiya/tiny-voca-id/actions/workflows/tes.yml)
[![Model](https://img.shields.io/badge/Hugging_Face-model-ffd023)](https://huggingface.co/kudaliar/tiny-voca-id)
[![Dataset](https://img.shields.io/badge/Hugging_Face-dataset-ffd023)](https://huggingface.co/datasets/kudaliar/tiny-voca-id)
[![Lisensi](https://img.shields.io/badge/lisensi-Apache--2.0-0a4bd1)](LICENSE)

[Read this in English](README.en.md)

Suara Indonesia yang kecil dan terbuka. Kamu menulis, lalu laptop atau perambanmu membacakannya, tanpa internet dan tanpa kartu grafis. Modelnya 14,6 MB dengan 4,5 juta parameter. Ada empat suara: perempuan, laki-laki, anak perempuan, dan anak laki-laki. Semuanya rekaan, tidak ada orang asli yang ditiru.

**[Coba di peramban](https://kudaliar-tiny-voca-id.static.hf.space/)**

Ini masih pratinjau. Penutur asli belum menilai seberapa wajar suaranya. Kalau punya lima menit, [bantu kami menilai](https://kudaliar-tiny-voca-id.static.hf.space/dengar/). Tidak perlu daftar.

## Mulai

Perlu Python 3.10 atau lebih baru.

```bash
pip install git+https://github.com/0xNoramiya/tiny-voca-id
```

```python
from tiny_voca_id import Suara

suara = Suara()
suara.simpan("Selamat pagi, apa kabar?", "halo.wav", oleh="perempuan")
```

Pemakaian pertama mengunduh model dan mencocokkan SHA-256-nya. Setelah itu internet tidak diperlukan.

| Untuk | Tulis |
|---|---|
| Suara lain | `oleh="laki-laki"`, `"anak perempuan"`, atau `"anak laki-laki"` |
| Bicara lebih cepat atau lambat | `kecepatan=1.2`, dari 0.5 sampai 2 |
| Larik numpy, bukan berkas | `suara.ucap("Halo")` |
| Model yang lebih kecil dan lebih cepat | `Suara(ringan=True)` |
| Bacaanmu sendiri untuk satu kata | `suara.depan.ajari("Teteh", "tétéh")` |

ONNX Runtime biasanya mengirim laporan penggunaan ke Microsoft. Paket ini mematikannya, kecuali kalau programmu mengimpor `onnxruntime` lebih dulu. Dalam hal itu, setel sendiri `ORT_DISABLE_TELEMETRY=1`.

## Kenapa ada lele dan bebek?

*Pecel lele* ditulis dengan empat huruf e yang sama, padahal dibaca *pêcêl lélé*, dengan dua bunyi berbeda. Ejaan kita tidak membedakannya, jadi harus ada yang mencatat. Leksikon proyek ini berisi 3.946 bacaan, ditambah aturan yang mengubah `Rp12.500` menjadi "dua belas ribu lima ratus rupiah" dan `08.15` menjadi "delapan lewat lima belas".

Ada kata yang salah baca? Pilih katanya di halaman demo, lalu tekan **Laporkan pengucapan**. Memperbaikinya cukup satu baris di `lexicon/kata.tsv`, dan modelnya tidak perlu dilatih ulang. Caranya ada di [KONTRIBUSI.md](KONTRIBUSI.md).

## Model dan data latih

Arsitekturnya [tiny-voca](https://github.com/n4ze3m/tiny-voca), dilatih dari nol dengan 19.463 klip (17,3 jam). Semua klip itu buatan komputer: VoxCPM2 membacakan kalimatnya, lalu Whisper dan penyelaras fonem membuang yang keliru.

Pelatihannya memakan 32,5 jam di satu GPU sewaan, sekitar $24. Skrip dan konfigurasinya tersimpan di [riwayat repositori ini](https://github.com/0xNoramiya/tiny-voca-id/tree/9a87a229115ce13e796abe49d5ce7091a849cda4/runpod).

## Hasil pengukuran

Diukur 26 Desember 2026. "Ringan" adalah versi `Suara(ringan=True)`, "guru" adalah VoxCPM2.

| | Guru | Standar | Ringan |
|---|---|---|---|
| Huruf yang salah didengar Whisper, 480 klip uji | 0,27% | 0,28% | 0,29% |
| Kata yang salah didengar Whisper, klip yang sama | 1,8% | 2,0% | 2,0% |
| Huruf yang salah pada kalimat sulit, 800 klip | | 0,7% | 0,7% |
| Ukuran berkas | | 14,6 MB | 9,8 MB |
| Kecepatan di laptop (Ryzen 5 6600H) | | 33 kali waktu nyata | 72 kali |
| Kecepatan di peramban, laptop yang sama | | 5 kali | 12 kali |
| Memori di laptop | | 150 MB | 125 MB |

Kalimat sulit berisi angka, uang, jam, singkatan, nama, dan campuran bahasa Inggris. Guru tidak diberi nilai di baris itu karena ia membaca tulisan mentah, sedangkan model kami menerima teks yang sudah diolah. Angka guru di dua baris pertama sedikit terlalu bagus, sebab klip ujinya sudah lolos saringan Whisper.

Pada versi ringan, suara laki-laki terdengar lebih buruk menurut penilai otomatis (UTMOS 2,5, versi standar 3,4). Tiga suara lain hampir sama. UTMOS tidak dibuat untuk bahasa Indonesia, jadi angkanya hanya kami pakai untuk membandingkan dua versi ini.

Belum diukur: penilaian penutur asli, kecepatan di ponsel, dan Safari.

## Keterbatasan

- Kata yang tidak ada di leksikon ditebak. Dari 3.023 kata yang sengaja disembunyikan, 76% terbaca benar. Nama orang, nama tempat, dan kata asing paling sering keliru.
- Baru satu penutur yang memeriksa bunyi e, itu pun hanya pada 500 kata tersering. Bacaan lain sebagian besar ditulis dengan bantuan AI, lalu dicocokkan dengan audio guru.
- *Apel* bisa berarti buah atau upacara. Program menebak dari tiga kata di sekitarnya dan kadang salah.
- Logat dan iramanya mengikuti model guru. Logat daerah belum ada, emosi tidak bisa diatur.
- Suara anak laki-laki sedikit lebih tinggi daripada suara anak perempuan.

## Pakai dengan bertanggung jawab

Sebutkan bahwa suaranya buatan komputer saat kamu membagikannya. Jangan memakainya untuk menipu atau berpura-pura menjadi orang lain. Jangan pula menjadikannya satu-satunya cara menyampaikan dosis obat atau petunjuk darurat, karena angka dan nama obat bisa salah baca.

## Terima kasih

Proyek ini berdiri di atas [tiny-voca](https://github.com/n4ze3m/tiny-voca) karya Muhammed Nazeem, [resep pelatihan](https://github.com/go-wombat/tiny-voca-any-language) dari go-wombat, [mesin multibahasa](https://github.com/carbogninalberto/tiny-voca-it) karya carbogninalberto, dan [VoxCPM2](https://huggingface.co/openbmb/VoxCPM2) dari OpenBMB. Kalimatnya disumbangkan orang-orang di [Common Voice](https://commonvoice.mozilla.org/id) dan [Tatoeba](https://tatoeba.org). Daftar lengkapnya ada di [NOTICE](NOTICE).

## Lisensi

Kode, leksikon, dan bobot model memakai Apache-2.0. Dataset memakai CC BY 4.0, dan teks setiap barisnya mengikuti lisensi sumbernya.
