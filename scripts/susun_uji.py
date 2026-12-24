#!/usr/bin/env python3
"""Turn `bagian<TAB>kalimat` lines into the corpus file the runner reads (config/uji/korpus.jsonl).

    python scripts/susun_uji.py config/uji/kalimat.tsv config/uji/korpus.jsonl
"""
import hashlib
import json
import sys
from pathlib import Path

masuk, keluar = map(Path, sys.argv[1:3])
baris = []
for nomor, isi in enumerate(masuk.read_text(encoding="utf-8").splitlines(), 1):
    if not isi.strip():
        continue
    bagian, teks = isi.split("\t")
    if bagian not in ("latih", "validasi", "uji", "sulit"):
        raise SystemExit(f"{masuk}:{nomor}: bagian tidak dikenal: {bagian}")
    baris.append({"id": "t_" + hashlib.sha1(teks.encode()).hexdigest()[:16], "text": teks, "split": bagian,
                  "source": "ditulis untuk tiny-voca-id", "license": "CC-BY-4.0"})
if len({b["id"] for b in baris}) != len(baris):
    raise SystemExit("ada kalimat kembar")
keluar.write_text("".join(json.dumps(b, ensure_ascii=False) + "\n" for b in baris), encoding="utf-8")
print(len(baris), "kalimat, sha256", hashlib.sha256(keluar.read_bytes()).hexdigest())
