import re
import unicodedata


_DEFINITION_PREFIXES = (
    "marker ",
    "particle ",
    "topic marking ",
    "personal non-topic ",
    "interjection denoting",
    "being in existence",
    "see ",
    "cf. ",
    "also functions as ",
    "a kind of ",
    "a variety of ",
    "a type of ",
)


def normalize_word(word):
    word = word.strip().casefold()
    normalized = unicodedata.normalize("NFD", word)

    return "".join(
        char for char in normalized
        if unicodedata.category(char) != "Mn"
    )


def normalize_orthography(word):
    """
    Normalize Pangasinan spelling variants across corpora and dictionaries:
    - strips diacritics (also maps ñ -> n via NFD)
    - folds o -> u and e -> i (e.g. danom/danum, unla/onla, lamesaan/lamisaan)
    """
    base = normalize_word(word)
    return base.replace("o", "u").replace("e", "i")


def is_definition_sentence(gloss):
    """Return True if a lexicon English gloss is a linguistic explanation rather than a translation."""
    if not gloss:
        return True
    low = gloss.strip().casefold()
    if low.startswith(_DEFINITION_PREFIXES):
        return True
    # Very long prose definitions are unsuitable as direct lexical replacements
    if len(low.split()) > 6:
        return True
    return False


def clean_english_gloss(gloss, strip_infinitive=True):
    """
    Normalize a raw dictionary gloss into a clean short translation string.
    Returns an empty string if the gloss is purely a linguistic definition note.
    """
    if not isinstance(gloss, str):
        return ""

    text = gloss.strip()
    if not text or is_definition_sentence(text):
        return ""

    # Remove parenthetical notes such as "(= saman)" or "(subject/topic pronoun)"
    text = re.sub(r"\([^)]*\)", "", text).strip()

    # Strip wrapping quotes and trailing punctuation
    text = text.strip(" '\"?!.")

    if strip_infinitive and text.casefold().startswith("to "):
        text = text[3:].strip()

    # Collapse internal whitespace
    text = re.sub(r"\s+", " ", text).strip()

    if not text or is_definition_sentence(text):
        return ""

    return text
