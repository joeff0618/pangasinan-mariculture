from analyser.rule_engine import MorphologyRuleEngine
from analyser.dictionary import PangasinanDictionary
from analyser.pos_tagger import PangasinanPOSTagger

import json
import re
import pandas as pd
from pathlib import Path

# =========================================================
# CONFIGURATION
# =========================================================

LEXICON_PATH = Path("data/lexicon.json")
AFFIX_PATH = Path("data/affixes.json")

INPUT_CSV = Path("data/Pangasinan Corpus - main.csv")
OUTPUT_CSV = Path("Pangasinan_Corpus_Marked.csv")


# =========================================================
# LOAD LEXICON AND NLP COMPONENTS
# =========================================================

with LEXICON_PATH.open("r", encoding="utf-8") as file:
    lexicon = json.load(file)

print("Lexicon loaded:", len(lexicon), "words")

dictionary = PangasinanDictionary(lexicon)
tagger = PangasinanPOSTagger(dictionary)

morphology = MorphologyRuleEngine(str(AFFIX_PATH), dictionary=dictionary)

roots = dictionary.get_roots()

root_pos_lookup = {
    root: dictionary.get_root_pos(root)
    for root in roots
}


# =========================================================
# ANALYZE WORD
# =========================================================

def analyze_word(word):

    word = word.strip()

    if not word:
        return None

    # Dictionary lookup
    dict_res = dictionary.lookup(word=word)

    # Morphological analysis
    morph_res = morphology.analyze(
        surface=word,
    )

    if dict_res:
        return {
            "word": word,
            "status": "dictionary",
            "result": dict_res
        }

    elif morph_res:
        return {
            "word": word,
            "status": "morphology",
            "result": morph_res
        }

    else:
        return {
            "word": word,
            "status": "missing",
            "result": None
        }


# =========================================================
# ANALYZE PHRASE / TEXT
# =========================================================

def analyze_text(text):

    if pd.isna(text):
        return []

    text = str(text).strip()

    if not text:
        return []

    # Extract words while preserving Unicode letters,
    # accents, and hyphenated words
    words = re.findall(
        r"[^\W\d_]+(?:[-'][^\W\d_]+)*",
        text,
        flags=re.UNICODE
    )

    results = []

    for word in words:
        result = analyze_word(word)

        if result:
            results.append(result)

    return results


# =========================================================
# GET UNKNOWN WORDS
# =========================================================

def get_missing_words(text):

    results = analyze_text(text)

    missing_words = [
        result["word"]
        for result in results
        if result["status"] == "missing"
    ]

    # Remove duplicates within an entry
    missing_words = list(dict.fromkeys(missing_words))

    return missing_words


# =========================================================
# LOAD CSV
# =========================================================

# Read without headers because your first row contains
# PANGASINAN / ENGLISH labels rather than actual headers
df = pd.read_csv(
    INPUT_CSV,
    header=None,
    encoding="utf-8"
)

# Assign column names
df.columns = [
    "PHRASES",
    "PHRASE_ENGLISH",
    "EMPTY",
    "WORDS",
    "WORD_ENGLISH"
]

# Remove the first row containing the column labels
df = df.iloc[1:].reset_index(drop=True)


# =========================================================
# PROCESS PHRASES
# =========================================================

df["PHRASE_UNRECOGNIZED"] = df["PHRASES"].apply(
    lambda text: ", ".join(get_missing_words(text))
    if pd.notna(text) else ""
)


# =========================================================
# PROCESS WORDS
# =========================================================

df["WORD_UNRECOGNIZED"] = df["WORDS"].apply(
    lambda text: ", ".join(get_missing_words(text))
    if pd.notna(text) else ""
)

df.to_csv(OUTPUT_CSV, index=False, encoding="utf-8")

# =========================================================
# SUMMARY
# =========================================================

phrase_missing_count = (
    df["PHRASE_UNRECOGNIZED"]
    .astype(str)
    .str.strip()
    .ne("")
    .sum()
)

word_missing_count = (
    df["WORD_UNRECOGNIZED"]
    .astype(str)
    .str.strip()
    .ne("")
    .sum()
)

unique_missing_words = set()

for column in [
    "PHRASE_UNRECOGNIZED",
    "WORD_UNRECOGNIZED"
]:

    for value in df[column]:

        if pd.isna(value) or not value:
            continue

        for word in value.split(","):
            word = word.strip()

            if word:
                unique_missing_words.add(word)


print("\nAnalysis complete!")
print(f"Total rows analyzed: {len(df)}")
print(f"Phrases containing unknown words: {phrase_missing_count}")
print(f"Word entries containing unknown words: {word_missing_count}")
print(f"Unique unknown words: {len(unique_missing_words)}")
print(f"Output saved to: {OUTPUT_CSV.resolve()}")

print("\nUnique unknown words:")
for word in sorted(unique_missing_words):
    print(word)