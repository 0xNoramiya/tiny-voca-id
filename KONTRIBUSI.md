# Ikut membantu

Yang paling kami perlukan adalah telinga penutur asli. Kamu tidak perlu bisa memprogram. [English below](#english).

## Melaporkan kata yang salah baca

Di [halaman demo](https://kudaliar-tiny-voca-id.static.hf.space/), pilih katanya, tulis cara baca yang benar, lalu tekan **Laporkan pengucapan**. Bisa juga lewat [laporan baru](https://github.com/0xNoramiya/tiny-voca-id/issues/new/choose). Laporan itu publik, jadi jangan sertakan data pribadi.

## Memperbaikinya sendiri

Tambahkan satu baris di `lexicon/kata.tsv`: kata, TAB, cara baca. Lalu kirim pull request. Kalau kata itu dibaca berbeda di daerah lain, ceritakan di sana.

| Tanda | Arti | Contoh |
|---|---|---|
| `é` | e pada *enak* | bebek: `bébék` |
| `ê` | e pada *besar* | kerbau: `kêrbau` |
| `K` | k di akhir kata yang tetap k | politik: `politiK` |
| `'` | hamzah | rakyat: `ra'yat` |
| `.` | dua vokal dibaca terpisah | baik: `ba.ik` |

Cukup kata dasarnya. Dari `mêrdéka`, program tahu cara membaca *kemerdekaan*.

| Berkas di `lexicon/` | Isi |
|---|---|
| `kata.tsv` | Kata dasar yang ejaannya belum cukup |
| `akar.txt` | Kata dasar yang dibaca sesuai ejaan |
| `serapan.tsv`, `nama.tsv` | Kata Inggris yang lazim dipakai, dan nama orang, tempat, atau merek |
| `homograf.tsv` | Kata seperti *apel*, dengan bacaan berbeda menurut kata di sekitarnya |
| `akronim.tsv` | Dieja (BPJS) atau dibaca sebagai kata (ASEAN) |
| `singkatan.tsv`, `gaul.tsv`, `satuan.tsv` | dll., yg, kg |

Untuk angka, uang, jam, dan tanggal, tambahkan contoh beserta bacaannya di `tests/data/normalisasi.tsv`. Contohnya saja sudah membantu, aturannya bisa kami susulkan.

Jangan menyalin bacaan dari KBBI atau Wiktionary. Lisensinya tidak cocok dengan leksikon ini.

## Mencoba di komputermu

```bash
python scripts/bangun.py                             # memeriksa setiap baris leksikon
python scripts/periksa_korpus.py kalimat.txt         # kata mana yang masih ditebak
uv run --no-project --with pytest python -m pytest tests
```

Tes yang sama berjalan di setiap pull request dan menunjuk baris yang keliru.

## Bagaimana bacaan dipilih

Python dan JavaScript membaca data yang sama. Setiap kata melewati urutan ini dan berhenti di langkah pertama yang cocok:

1. Tanda é atau ê yang ditulis di teks.
2. Homograf, dilihat dari tiga kata di kiri dan kanan.
3. Leksikon.
4. Imbuhan di sekitar kata dasar yang dikenal.
5. Aturan huruf. Misalnya, k di akhir kata menjadi hamzah (*tidak*), dan ai, au, oi di akhir kata menjadi satu bunyi (*pulau*, tetapi tidak pada *mau*). Tekanan jatuh pada suku kedua dari belakang, atau suku terakhir kalau suku itu berbunyi ê.

Awalan me-, pe-, ber-, ter-, ke-, dan se- selalu memakai ê. Untuk e lain di kata yang tidak dikenal, program meniru pola dari kata di leksikon. Kira-kira satu dari empat tebakan itu salah, jadi setiap kata baru di leksikon berguna, juga untuk kata lain yang mirip.

Beberapa pilihan memang bisa diperdebatkan. *Tahu* dibaca "tau" kecuali di dekat kata seperti *goreng*, 08.15 dibaca "delapan lewat lima belas", dan *km* tanpa angka dibaca "kamu". Kalau kamu punya alasan untuk pilihan lain, buka laporan.

## Kalimat dan suara baru

Kalimat untuk data latih masuk lewat formulir [Kalimat baru](https://github.com/0xNoramiya/tiny-voca-id/issues/new/choose). Tulis sendiri, jangan salin dari buku, berita, atau lirik lagu. Kalimat itu baru terdengar pengaruhnya pada pelatihan berikutnya.

Kami hanya memakai suara rekaan. Jangan kirim rekaman orang, termasuk rekaman suaramu sendiri.

## Bahasa daerah

Pengolah teks ini bisa menjadi dasar untuk bahasa Banjar, Jawa, Sunda, atau bahasa lain. Pekerjaan itu sebaiknya dipimpin penuturnya sendiri. Merekalah yang menentukan ejaan, bunyi, tingkat tutur, dan apakah suaranya layak dirilis. Untuk mulai, perlu daftar bunyi, sekitar 500 kata dengan cara bacanya, dan kalimat berlisensi terbuka. Kalau kamu mau memimpin salah satunya, buka laporan baru. Kami tidak menjanjikan tanggal.

## English

You do not need to code. On the [demo page](https://kudaliar-tiny-voca-id.static.hf.space/), select the word, write the right reading and press **Laporkan pengucapan**, or [open an issue](https://github.com/0xNoramiya/tiny-voca-id/issues/new/choose). Reports are public, so leave personal data out.

To fix a word yourself, add one line to `lexicon/kata.tsv` with the word, a TAB and its reading. Write `é` for the e in *enak* and `ê` for the e in *besar*. The first table above lists the other marks. The root is enough, because the program knows the affixes. Please do not copy readings from KBBI or Wiktionary, whose licences do not fit this lexicon. Tests run on every pull request.

Sentences must be your own and go in under CC0. All voices are invented, so please do not send recordings of anyone, yourself included. Work on regional languages such as Banjar, Javanese or Sundanese should be led by their own speakers. We promise no dates.
