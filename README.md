# tiny-voca-id

Suara Indonesia yang kecil dan terbuka, untuk semua orang. [English](README.en.md)

tiny-voca-id akan menjadi model teks ke suara berukuran sekitar 4,5 juta parameter yang berjalan tanpa internet, di laptop maupun di peramban. Datasetnya, aturan pengucapannya, dan cara melatihnya terbuka.

**Status: tahap awal.** Belum ada model yang bisa dipakai. Yang sudah ada adalah korpus teks (10.200 kalimat, di `korpus/`) dan pengolah teks: program yang mengubah tulisan Indonesia menjadi kata yang diucapkan, lalu menjadi bunyi.

## Coba pengolah teks

Perlu Python 3.10 atau lebih baru, tanpa paket tambahan.

```bash
python scripts/bangun.py
cd frontend/python
python -c "from tiny_voca_id import Frontend; print(Frontend().normalkan('Rapat pukul 08.15, biaya Rp12.500'))"
```

Hasilnya: `Rapat pukul delapan lewat lima belas, biaya dua belas ribu lima ratus rupiah`

## Ada kata yang salah baca?

Tambahkan satu baris di `lexicon/kata.tsv`: kata, TAB, cara baca. Tulis é untuk e pada *enak* dan ê untuk e pada *besar*. Lihat [docs/bunyi.md](docs/bunyi.md).

## Tes

```bash
uv run --no-project --with pytest python -m pytest tests
```

Jalankan `bangun.py` lebih dulu. Tes yang membandingkan Python dan JavaScript memerlukan Node, dan tes RunPod memerlukan [resep aslinya](https://github.com/go-wombat/tiny-voca-any-language) di folder yang ditunjuk `RESEP_DIR`.

## Keterbatasan saat ini

- Belum ada audio dan belum ada angka mutu suara.
- Bunyi e pada 500 kata tersering sudah diperiksa satu pengulas: tidak ada yang dikoreksi. Bacaan kata lain sebagian besar ditulis dengan bantuan AI dan belum diperiksa penutur asli.
- Homograf ditebak dari tiga kata di sekitarnya, jadi bisa keliru.
- Kata asing dan nama yang tidak ada di leksikon sering salah.

## Terima kasih

Proyek ini berdiri di atas [tiny-voca](https://github.com/n4ze3m/tiny-voca) (arsitektur), [tiny-voca-any-language](https://github.com/go-wombat/tiny-voca-any-language) (resep), [tiny-voca-it](https://github.com/carbogninalberto/tiny-voca-it) (mesin pelatihan), VoxCPM2 dari OpenBMB, serta para penyumbang kalimat di Common Voice dan Tatoeba. Daftar lengkap ada di [docs/licences.md](docs/licences.md).

## Lisensi

Kode, leksikon, dan bobot: Apache-2.0. Kalimat di `korpus/` mengikuti lisensi sumbernya (CC0, CC BY 2.0 FR, atau CC BY 4.0), tercatat di setiap baris.
