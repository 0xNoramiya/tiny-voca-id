# --- hooks for the training recipe ------------------------------------------------------------------------------------
# The recipe's `words(text, voice)` only sees pieces that tiny-voca already split at punctuation, which is too late for
# "(021) 555-1234" or "08.15-09.00". So importing this file also puts our normaliser in front of tiny_voca's.
_NORMAL, _UCAP = Normal(DATA), Ucap(DATA)


def normalkan(teks):
    return _NORMAL(teks)


def words(text, voice=None):
    return _UCAP.kata(text)


def teacher_text(piece, voice=None):
    """The piece is already normalised. Defining this makes the recipe store `read` for every sentence, not only for
    those with digits, so the teacher also gets expanded abbreviations."""
    return piece


def _pasang():
    try:
        from tiny_voca import text
    except ImportError:
        return
    if getattr(text.normalize_text, "tiny_voca_id", False):
        return
    asli = text.normalize_text

    def normalize_text(value, profile=None):
        return asli(_NORMAL(value), profile)
    normalize_text.tiny_voca_id = True
    text.normalize_text = normalize_text


_pasang()
