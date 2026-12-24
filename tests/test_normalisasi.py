"""Every row of tests/data/normalisasi.tsv must match exactly."""
import sys
from pathlib import Path

AKAR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AKAR / "frontend" / "python"))
from tiny_voca_id import Frontend  # noqa: E402


def kasus():
    for no, l in enumerate((AKAR / "tests/data/normalisasi.tsv").read_text(encoding="utf-8").splitlines(), 1):
        if l.strip() and not l.startswith("#"):
            yield (no, *l.split("\t"))


def test_semua_kasus():
    f, salah = Frontend(), []
    for no, jenis, masukan, harapan in kasus():
        hasil = f.normalkan(masukan)
        if hasil != harapan:
            salah.append(f"baris {no} [{jenis}] {masukan!r}\n   harusnya {harapan!r}\n   hasilnya {hasil!r}")
    assert not salah, f"{len(salah)} salah:\n" + "\n".join(salah)


def test_jumlah_minimal():
    assert len(list(kasus())) >= 300


def test_idempoten():
    """The recipe normalises text that was already normalised (read, then Whisper scoring)."""
    f, salah = Frontend(), []
    for no, _, _, harapan in kasus():
        if f.normalkan(harapan) != harapan:
            salah.append(f"baris {no}: {harapan!r} -> {f.normalkan(harapan)!r}")
    assert not salah, "\n".join(salah)
