from analyser.rule_engine import MorphologyRuleEngine
from analyser.dictionary import PangasinanDictionary
from analyser.pos_tagger import PangasinanPOSTagger

import json
from pathlib import Path


# ==========================================
# CONFIGURATION
# ==========================================

LEXICON_PATH = Path("data/lexicon.json")
AFFIX_PATH = Path("data/affixes.json")


# ==========================================
# LOAD LEXICON
# ==========================================

with LEXICON_PATH.open("r", encoding="utf-8") as file:
    lexicon = json.load(file)

print(f"Lexicon loaded: {len(lexicon)} entries")


# ==========================================
# INITIALIZE COMPONENTS
# ==========================================

dictionary = PangasinanDictionary(lexicon)
tagger = PangasinanPOSTagger(dictionary)
morphology = MorphologyRuleEngine(str(AFFIX_PATH))


# ==========================================
# PREPARE ROOTS AND POS LOOKUP
# ==========================================

roots = dictionary.get_roots()

root_pos_lookup = {
    root: dictionary.get_root_pos(root)
    for root in roots
}

print(f"Roots loaded: {len(roots)}")


# ==========================================
# ANALYZE INPUT
# ==========================================

def analyze_input(text):

    # Tokenize the input into words and punctuation
    tokens = tagger.tokenize(text)

    print("\n" + "=" * 80)
    print("INPUT:", text)
    print("=" * 80)

    for index, token in enumerate(tokens):

        # Skip morphological analysis for punctuation
        if not any(char.isalnum() for char in token):
            print(f"\n[{index + 1}] {token}")
            print("   POS: PUNCT")
            print("   English:", token)
            continue

        print(f"\n[{index + 1}] WORD: {token}")
        print("-" * 50)

        # ------------------------------------------
        # DICTIONARY LOOKUP
        # ------------------------------------------

        dict_res = dictionary.lookup(token)

        if dict_res:
            print("Dictionary:")
            for entry in dict_res:
                print(f"   POS: {entry.get('pos', 'UNKNOWN')}")
                print(f"   English: {entry.get('english', [])}")
                if entry.get("form"):
                    print(f"   Form: {entry['form']}")
        else:
            print("Dictionary: No direct match")

        # ------------------------------------------
        # MORPHOLOGICAL ANALYSIS
        # ------------------------------------------

        morph_result = morphology.analyze(
            surface=token
        )

        if morph_result:
            print("\nMorphological Analysis:")

            for analysis_number, analysis in enumerate(
                morph_result, start=1
            ):
                print(f"\n   Analysis {analysis_number}:")

                for key, value in analysis.items():
                    print(f"      {key}: {value}")

        else:
            print("\nMorphological Analysis: No result")

    print("\n" + "=" * 80)


# ==========================================
# INTERACTIVE LOOP
# ==========================================

def main():

    print("\nPangasinan Morphological Analyzer")
    print("--------------------------------")
    print("Enter a word, phrase, or sentence.")
    print("Type 'exit' to quit.\n")

    while True:

        user_input = input("Pangasinan > ").strip()

        if not user_input:
            continue

        if user_input.casefold() == "exit":
            print("Exiting analyzer.")
            break

        analyze_input(user_input)


# ==========================================
# RUN PROGRAM
# ==========================================

if __name__ == "__main__":
    main()