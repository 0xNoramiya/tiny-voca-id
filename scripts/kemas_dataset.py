#!/usr/bin/env python3
"""Pack the accepted clips into Parquet files for Hugging Face: FLAC audio, both texts, phones, source and licence on every row.

    python scripts/kemas_dataset.py --state /state/id --keluar rilis/dataset        (needs pyarrow and soundfile)

Only clips that passed Whisper and the aligner go in, exactly the ones the model learned from or was tested on. Each file is written
under another name and renamed, so a second start continues where the first one stopped.
"""
import argparse
import io
import json
import sys
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import soundfile as sf

AKAR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AKAR / "frontend" / "python"))
from tiny_voca_id import Frontend  # noqa: E402

LAJU = 24000
KOLOM = {"id": "string", "audio": {"_type": "Audio", "sampling_rate": LAJU}, "voice": "string", "text": "string", "normalized_text": "string",
         "phones": "string", "duration": "float32", "source": "string", "source_url": "string", "author": "string", "text_license": "string",
         "synthetic": "bool", "whisper_cer": "float32"}
FITUR = {k: v if isinstance(v, dict) else {"dtype": v, "_type": "Value"} for k, v in KOLOM.items()}
SKEMA = pa.schema([(k, pa.struct([("bytes", pa.binary()), ("path", pa.string())]) if isinstance(v, dict) else getattr(pa, v.replace("bool", "bool_"))())
                   for k, v in KOLOM.items()], metadata={"huggingface": json.dumps({"info": {"features": FITUR}})})


def jsonl(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def baris(klip, anotasi, asal, depan, folder):
    y, laju = sf.read(folder / klip["audio"], dtype="int16")
    if laju != LAJU:
        raise SystemExit(f"{klip['id']}: {laju} Hz")
    flac = io.BytesIO()
    sf.write(flac, y, laju, format="FLAC", subtype="PCM_16")
    tatoeba = asal.get("tatoeba_id")
    return {"id": klip["id"], "audio": {"bytes": flac.getvalue(), "path": f"{klip['id']}.flac"}, "voice": klip["voice_id"], "text": klip["text"],
            "normalized_text": depan.normalkan(klip["text"]),
            "phones": " ".join(("ˈ" if t else "") + s for s, t in zip(anotasi["symbols"].split(" "), anotasi["stress"]) if s not in ("<bos>", "<eos>")),
            "duration": len(y) / laju, "source": asal["source"], "source_url": f"https://tatoeba.org/sentences/show/{tatoeba}" if tatoeba else "",
            "author": asal.get("author") or "", "text_license": asal["license"], "synthetic": True, "whisper_cer": klip["whisper_cer"]}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--state", type=Path, required=True)
    p.add_argument("--keluar", type=Path, required=True)
    p.add_argument("--per-berkas", type=int, default=4000)
    a = p.parse_args()
    depan = Frontend()
    korpus = {b["id"]: b for b in jsonl(AKAR / "korpus" / "korpus.jsonl")}
    folder = a.state / "dataset" / "trim"
    (a.keluar / "data").mkdir(parents=True, exist_ok=True)
    for bagian in ("train", "validation", "test"):
        anotasi = {b["id"]: b for b in jsonl(a.state / "align" / "annotations" / f"{bagian}.jsonl")}
        klip = sorted((b for b in jsonl(folder / f"{bagian}.jsonl") if b["id"] in anotasi), key=lambda b: (b["text_id"], b["voice_id"]))
        jumlah = max(1, -(-len(klip) // a.per_berkas))
        detik = {}
        for n in range(jumlah):
            path = a.keluar / "data" / f"{bagian}-{n:05d}-of-{jumlah:05d}.parquet"
            if not path.exists():
                isi = [baris(b, anotasi[b["id"]], korpus[b["text_id"]], depan, folder) for b in klip[n::jumlah]]
                pq.write_table(pa.Table.from_pylist(isi, schema=SKEMA), path.with_suffix(".tmp"), row_group_size=200, compression="none")
                path.with_suffix(".tmp").rename(path)
        for b in klip:
            detik[b["voice_id"]] = detik.get(b["voice_id"], 0) + anotasi[b["id"]]["frames"] * 256 / LAJU
        print(f"{bagian}: {len(klip)} klip, " + ", ".join(f"{s} {d / 3600:.2f} jam" for s, d in sorted(detik.items())))


if __name__ == "__main__":
    main()
