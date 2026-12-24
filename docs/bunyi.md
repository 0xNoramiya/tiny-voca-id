# Dari tulisan ke bunyi

Dua langkah, tanpa eSpeak dan tanpa internet.

1. **Normalisasi** mengubah tulisan menjadi kata yang diucapkan: `Rp12.500` menjadi "dua belas ribu lima ratus rupiah".
2. **Pengucapan** mengubah setiap kata menjadi deretan fonem dan tekanan.

Aturan dan leksikon berupa berkas data. Python dan JavaScript membaca data yang sama, dan tes memastikan hasilnya sama.

## Menulis cara baca

| Tanda | Arti | Contoh |
|---|---|---|
| `é` | e pada *enak* | bebek: `bébék` |
| `ê` | e pada *besar* | kerbau: `kêrbau` |
| `K` | k di akhir kata yang tetap k | politik: `politiK` |
| `'` | hamzah | rakyat: `ra'yat` |
| `.` | dua vokal dibaca terpisah | baik: `ba.ik` |

Cukup tulis kata dasarnya di `lexicon/kata.tsv`. Imbuhan dikenali otomatis: dari `mêrdéka` program tahu cara membaca *kemerdekaan*.

| Berkas | Isi |
|---|---|
| `kata.tsv` | Kata dasar yang ejaannya belum cukup |
| `akar.txt` | Kata dasar yang dibaca sesuai ejaan |
| `serapan.tsv` | Kata Inggris yang lazim dipakai |
| `nama.tsv` | Orang, tempat, lembaga, merek |
| `homograf.tsv` | Kata berejaan sama dengan bacaan berbeda, beserta kata di sekitarnya |
| `akronim.tsv` | Dieja (BPJS) atau dibaca sebagai kata (ASEAN) |
| `singkatan.tsv`, `gaul.tsv`, `satuan.tsv` | dll., yg, kg |

Setelah mengubah, jalankan `python scripts/bangun.py`.

## Urutan keputusan

1. Tanda é atau ê yang ditulis pengguna di teks.
2. Homograf, dilihat dari tiga kata di kiri dan kanan. Kalau tidak ada petunjuk, dipakai bacaan bawaan di baris terakhir.
3. Leksikon.
4. Imbuhan di sekitar kata dasar yang dikenal.
5. Aturan huruf. Kalau masih ada e yang tidak diketahui, ditebak.

## Aturan huruf

- **k** di akhir suku terakhir menjadi hamzah: *tidak*, *titik*, *anaknya*. Di depan akhiran bervokal tetap k: *masakan*.
- **ai, au, oi** di akhir kata bersuku dua atau lebih menjadi satu bunyi: *pulau*, *pantai*. Pada *mau*, *bau*, dan *menandai* (tanda + i) tetap dua vokal.
- **aa**, dan vokal sesudah ê, diberi hamzah: *maaf*, *keadaan*, *seorang*.
- **n** di depan k dan g menjadi ng: *bank*.
- **Tekanan** jatuh pada suku kedua dari belakang, atau suku terakhir kalau suku itu berbunyi ê.

## Tebakan untuk e

Awalan me-, pe-, ber-, ter-, ke-, se- selalu ê. Untuk e lain, `scripts/bangun.py` belajar dari leksikon: huruf di kiri dan kanan e dibandingkan dengan kata yang sudah ada, dan pola yang paling konsisten menang. Setiap kata yang ditambahkan ke leksikon ikut memperbaiki tebakan untuk kata lain.

Untuk mengukurnya, sepersepuluh kata leksikon disembunyikan bergantian lalu ditebak. Semua e benar pada 76% dari 3.023 kata. Jadi kira-kira satu dari empat kata baru yang memuat e masih salah baca, dan kata seperti itu sebaiknya ditambahkan ke leksikon.

Program menandai setiap tebakan, jadi kata yang perlu masuk leksikon mudah dicari dengan `python scripts/periksa_korpus.py kalimat.txt`.

## Pilihan yang bisa diperdebatkan

- *tahu* dibaca "tau" (mengetahui), kecuali di dekat kata seperti *goreng* atau *tempe*.
- Akhiran *-isme* dibaca dengan ê di akhir.
- Jam dibaca dengan "lewat": 08.15 menjadi "delapan lewat lima belas".
- v punya fonem sendiri, terpisah dari f.
- *km* tanpa angka di depannya dibaca "kamu".

## English summary

Two steps, no eSpeak at runtime. The normaliser turns written text into spoken words; the pronunciation step turns words into phones with stress. All rules and word lists are data files read by both Python and JavaScript. Respellings use `é` (as in *enak*), `ê` (schwa), `K` (a final k that stays k), `'` (glottal stop) and `.` (two separate vowels). Order of decisions: marks in the text, homographs by context, lexicon, affixes around a known root, then letter rules with a documented guess for unknown "e". Every guess is reported.
