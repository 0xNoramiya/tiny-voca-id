# Ikut membantu

Bantuan yang paling berguna adalah telinga penutur asli. Kamu tidak perlu bisa memprogram. [English below](#english).

## Melaporkan kata yang salah baca

Di halaman demo, pilih katanya, tulis cara baca yang benar, lalu tekan **Laporkan pengucapan**. Tanpa demo, buka [laporan baru](https://github.com/0xNoramiya/tiny-voca-id/issues/new/choose). Laporan itu publik, jadi jangan sertakan data pribadi.

## Memperbaikinya sendiri

1. Buka `lexicon/kata.tsv` (atau `nama.tsv` untuk nama, `serapan.tsv` untuk kata Inggris).
2. Tambahkan satu baris: kata, TAB, cara baca. Tulis `é` untuk e pada *enak* dan `ê` untuk e pada *besar*. Cukup kata dasarnya, imbuhan dikenali otomatis. Tanda lain ada di [docs/bunyi.md](docs/bunyi.md).
3. Kirim pull request. Kalimat contoh dan daerah asal pengucapannya membantu kalau ada beberapa cara baca yang lazim.

Tes berjalan otomatis dan menunjuk baris yang keliru. Untuk mencobanya di komputermu:

```bash
python scripts/bangun.py
uv run --no-project --with pytest python -m pytest tests
```

Angka, uang, jam, dan tanggal: tambahkan contoh beserta bacaan yang benar di `tests/data/normalisasi.tsv`. Contoh saja sudah cukup, aturannya bisa menyusul.

Perbaikan leksikon langsung terasa tanpa melatih ulang model, karena pengolah teks terpisah dari model.

## Menyumbang kalimat

Pakai formulir [Kalimat baru](https://github.com/0xNoramiya/tiny-voca-id/issues/new/choose). Tulis sendiri, jangan salin dari buku, berita, atau lirik lagu. Kalimat masuk ke pelatihan pada versi berikutnya, bukan seketika.

## Menambah suara

Kami hanya memakai suara rekaan. Jangan kirim rekaman orang, termasuk rekaman suaramu sendiri. Suara baru dibuat dari deskripsi (misalnya "perempuan tua, tenang"), didengarkan, lalu dilatih bersama suara yang ada. Langkahnya ada di [docs/runpod.md](docs/runpod.md).

## Bahasa daerah

Pengolah teks ini bisa menjadi dasar untuk bahasa Banjar, Jawa, Sunda, atau bahasa lain. Kami ingin pekerjaan itu dipimpin penuturnya sendiri: mereka yang menentukan ejaan, bunyi, tingkat tutur, dan apakah suaranya layak dirilis. Yang diperlukan pertama kali adalah daftar bunyi, sekitar 500 kata dengan cara bacanya, dan kalimat berlisensi terbuka. Kalau kamu tertarik memimpin salah satunya, buka laporan baru. Kami tidak menjanjikan tanggal.

## English

You do not need to code. Report a mispronounced word from the demo page (choose the word, write the right reading, press **Laporkan pengucapan**) or [open an issue](https://github.com/0xNoramiya/tiny-voca-id/issues/new/choose). Reports are public, so leave personal data out.

To fix a word yourself, add one line to `lexicon/kata.tsv`: the word, a TAB, its reading, with `é` for the e in *enak* and `ê` for the e in *besar*. Tests run on every pull request. Lexicon fixes work at once, without retraining.

Contributed sentences must be your own and go in under CC0. All voices are invented, so please do not send recordings of anyone, yourself included. Work on regional languages such as Banjar, Javanese or Sundanese should be led by their own speakers. We promise no dates.
