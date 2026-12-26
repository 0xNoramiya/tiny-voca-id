# tiny-voca-id

Suara Indonesia yang kecil dan terbuka, untuk semua orang. [English](README.en.md)

tiny-voca-id mengubah tulisan menjadi suara di perangkatmu sendiri, tanpa internet dan tanpa kartu grafis. Modelnya sekitar 4,5 juta parameter dengan empat suara: perempuan, laki-laki, anak perempuan, dan anak laki-laki. Semua suaranya rekaan, tidak meniru orang asli. Model, data latih, aturan pengucapan, dan cara melatihnya terbuka.

**Status: pratinjau.** Kewajaran suaranya belum dinilai penutur asli. [Ikut menilai](https://kudaliar-tiny-voca-id.static.hf.space/dengar/), sekitar lima menit, tanpa daftar.

- [Coba di peramban](https://kudaliar-tiny-voca-id.static.hf.space/)
- [Model](https://huggingface.co/kudaliar/tiny-voca-id)
- [Dataset](https://huggingface.co/datasets/kudaliar/tiny-voca-id)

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

Pemakaian pertama mengunduh model (14,6 MB) dan memeriksa sidik SHA-256-nya. Setelah itu tidak perlu internet. Paket ini juga mematikan laporan penggunaan yang dikirim ONNX Runtime ke Microsoft. Kalau programmu mengimpor `onnxruntime` lebih dulu, setel sendiri `ORT_DISABLE_TELEMETRY=1`. Pilihan `oleh`: `perempuan`, `laki-laki`, `anak perempuan`, `anak laki-laki`. `kecepatan=1.2` mempercepat. `suara.ucap(...)` memberi larik numpy. `Suara(ringan=True)` memakai versi yang lebih kecil dan lebih cepat.

## Ada kata yang salah baca?

Pilih katanya di halaman demo, lalu tekan **Laporkan pengucapan**. Kalau mau memperbaiki sendiri, tambahkan satu baris di `lexicon/kata.tsv`. Lihat [KONTRIBUSI.md](KONTRIBUSI.md).

Untuk pemakaianmu sendiri, cukup ajari langsung:

```python
suara.depan.ajari("Wereng", "wéréng")     # é seperti pada enak, ê seperti pada besar
```

## Cara kerjanya

1. **Pengolah teks** mengubah `Rp12.500` menjadi "dua belas ribu lima ratus rupiah", lalu setiap kata menjadi bunyi. Aturannya berupa berkas data yang sama untuk Python dan JavaScript. Lihat [docs/bunyi.md](docs/bunyi.md).
2. **Model** mengubah deretan bunyi menjadi panjang tiap bunyi, nada, lalu suara 24 kHz. Arsitekturnya [tiny-voca](https://github.com/n4ze3m/tiny-voca), dilatih dari nol.
3. **Data latih** dibuat komputer: 19.463 klip (17,3 jam) yang dibacakan model guru VoxCPM2 dengan suara rekaan, lalu disaring dengan Whisper dan penyelaras fonem.

Melatih ulang di RunPod memakan sekitar $24. Langkahnya ada di [docs/runpod.md](docs/runpod.md).

## Hasil pengukuran

Diukur 26 Desember 2026. "Vokoder" adalah versi standar, "bawaan" versi ringan yang memakai pembangkit suara asli tiny-voca.

| | Guru | Vokoder | Bawaan |
|---|---|---|---|
| Huruf yang salah didengar Whisper, 480 klip uji | 0,27% | 0,28% | 0,29% |
| Kata yang salah didengar Whisper, klip yang sama | 1,8% | 2,0% | 2,0% |
| Huruf yang salah pada kalimat sulit, 800 klip | lihat catatan | 0,7% | 0,7% |
| Ukuran berkas 16 bit | | 14,6 MB | 9,8 MB |
| Kecepatan di laptop (Ryzen 5 6600H) | | 33 kali waktu nyata | 72 kali |
| Kecepatan di peramban, laptop yang sama | | 5 kali | 12 kali |
| Memori di laptop | | 150 MB | 125 MB |

Kalimat sulit berisi angka, uang, jam, singkatan, nama, kata dengan e, dan campuran bahasa Inggris. Guru membaca tulisan mentahnya, sedangkan model kami menerima teks yang sudah diolah, jadi nilai guru (6,9%) tidak sebanding. Klip uji guru juga sudah lolos saringan Whisper, sehingga angkanya sedikit terlalu bagus.

Versi bawaan lebih kecil dan lebih cepat, tetapi suara laki-lakinya mendapat nilai otomatis yang jauh lebih rendah (UTMOS 2,5 berbanding 3,4). Untuk tiga suara lain, keduanya hampir sama. UTMOS tidak dibuat untuk bahasa Indonesia, jadi kami memakainya hanya untuk membandingkan versi sendiri.

Berkas int8 (9,2 MB) juga tersedia. Satu pendengar tidak mendengar bedanya pada 8 kalimat, tetapi versi bawaan hampir sama kecilnya dan lebih cepat.

**Belum diukur:** penilaian kewajaran oleh penutur asli, kecepatan di ponsel, dan Safari. Satu pendengar, pemilik proyek ini, membandingkan 30 kalimat tanpa tahu mana yang guru, dan tidak mendengar perbedaan yang jelas.

## Keterbatasan

- Kata yang tidak ada di leksikon ditebak. Dari 3.023 kata yang sengaja disembunyikan, 76% terbaca benar seluruhnya. Nama orang, nama tempat, dan kata asing paling sering keliru.
- Bunyi e (é atau ê) pada 500 kata tersering sudah diperiksa satu penutur. Bacaan kata lain sebagian besar ditulis dengan bantuan AI, lalu dicocokkan dengan audio guru.
- Homograf seperti *apel* ditebak dari tiga kata di sekitarnya, jadi bisa keliru.
- Logat dan irama mengikuti model guru. Belum ada logat daerah, dan emosi tidak bisa diatur.
- Nada suara anak laki-laki sedikit lebih tinggi daripada anak perempuan.

## Pakai dengan bertanggung jawab

- Sebutkan bahwa suaranya buatan komputer saat kamu membagikannya.
- Jangan jadikan satu-satunya cara menyampaikan dosis obat atau petunjuk darurat. Angka dan nama obat bisa salah baca.
- Jangan pakai untuk menipu atau berpura-pura menjadi orang lain.

## Terima kasih

Proyek ini berdiri di atas [tiny-voca](https://github.com/n4ze3m/tiny-voca) karya Muhammed Nazeem (arsitektur), [tiny-voca-any-language](https://github.com/go-wombat/tiny-voca-any-language) dari go-wombat (resep), [tiny-voca-it](https://github.com/carbogninalberto/tiny-voca-it) karya carbogninalberto (mesin pelatihan), [VoxCPM2](https://huggingface.co/openbmb/VoxCPM2) dari OpenBMB (suara guru), [Vocos](https://github.com/gemelo-ai/vocos), Whisper, serta para penyumbang kalimat di [Common Voice](https://commonvoice.mozilla.org/id) dan [Tatoeba](https://tatoeba.org). Daftar lengkap ada di [docs/licences.md](docs/licences.md).

## Lisensi

Kode, leksikon, dan bobot model: Apache-2.0. Dataset: CC BY 4.0, dan teks setiap baris mengikuti lisensi sumbernya (CC0, CC BY 2.0 FR, atau CC BY 4.0).
