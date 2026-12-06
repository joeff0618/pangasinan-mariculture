import argparse
import difflib
import json
from pathlib import Path

from analyser.dictionary import PangasinanDictionary
from analyser.en_to_pag import EnglishToPangasinanTranslator
from analyser.pag_to_en import PangasinanToEnglishTranslator
from analyser.rule_engine import MorphologyRuleEngine


LEXICON_PATH = Path("data/lexicon.json")
AFFIX_PATH = Path("data/affixes.json")
BENCHMARK_PATH = Path("data/benchmark_corpus.json")


def build_translators(lexicon_path=LEXICON_PATH, affix_path=AFFIX_PATH):
    with Path(lexicon_path).open("r", encoding="utf-8") as file:
        lexicon = json.load(file)

    dictionary = PangasinanDictionary(lexicon)
    morphology = MorphologyRuleEngine(str(affix_path), dictionary=dictionary)
    pag_to_en = PangasinanToEnglishTranslator(dictionary, morphology)
    en_to_pag = EnglishToPangasinanTranslator(dictionary, morphology)
    return dictionary, morphology, pag_to_en, en_to_pag


def run_benchmark(pag_to_en, en_to_pag, benchmark_path=BENCHMARK_PATH):
    with Path(benchmark_path).open("r", encoding="utf-8") as file:
        data = json.load(file)

    pairs = data.get("pairs", [])
    pag_en_scores = []
    en_pag_scores = []

    for pair in pairs:
        pag = pair["pangasinan"]
        eng = pair["english"]

        pred_en = pag_to_en.translate(pag)
        pred_pag = en_to_pag.translate(eng)

        pag_en_scores.append(
            difflib.SequenceMatcher(None, pred_en.lower(), eng.lower()).ratio()
        )
        en_pag_scores.append(
            difflib.SequenceMatcher(None, pred_pag.lower(), pag.lower()).ratio()
        )

    avg_pag_en = (sum(pag_en_scores) / len(pag_en_scores) * 100) if pag_en_scores else 0.0
    avg_en_pag = (sum(en_pag_scores) / len(en_pag_scores) * 100) if en_pag_scores else 0.0

    print(f"Benchmark pairs evaluated: {len(pairs)}")
    print(f"  PAG -> EN avg similarity: {avg_pag_en:.2f}%")
    print(f"  EN -> PAG avg similarity: {avg_en_pag:.2f}%")


def print_result(result, verbose=False):
    print(result["translation"])
    if verbose:
        print(f"  [rule] {result['rule_applied']}")
        if result.get("aspect") == "progressive":
            print("  [aspect] progressive")
        if result.get("needs_native_verification"):
            print("  [verify] Marked for native-speaker verification")
        for note in result.get("notes", []):
            print(f"  [note] {note}")


def interactive_loop(mode, pag_to_en, en_to_pag, verbose=False):
    print("\nBidirectional Pangasinan <-> English Translator")
    print("-----------------------------------------------")
    print("Commands: '/en-pag', '/pag-en', '/verbose', 'exit'\n")

    current_mode = mode
    while True:
        prompt = "English > " if current_mode == "en-pag" else "Pangasinan > "
        try:
            user_input = input(prompt).strip()
        except EOFError:
            break

        if not user_input:
            continue
        if user_input.casefold() == "exit":
            print("Exiting translator.")
            break
        if user_input.casefold() == "/en-pag":
            current_mode = "en-pag"
            print("Switched to English -> Pangasinan mode.")
            continue
        if user_input.casefold() == "/pag-en":
            current_mode = "pag-en"
            print("Switched to Pangasinan -> English mode.")
            continue
        if user_input.casefold() == "/verbose":
            verbose = not verbose
            print(f"Verbose mode: {'ON' if verbose else 'OFF'}")
            continue

        translator = en_to_pag if current_mode == "en-pag" else pag_to_en
        result = translator.translate_detailed(user_input)
        print_result(result, verbose=verbose)


def main():
    argp = argparse.ArgumentParser(
        description="Context-aware Pangasinan <-> English rule-based translator."
    )
    argp.add_argument(
        "--mode",
        choices=("en-pag", "pag-en"),
        default="en-pag",
        help="Translation direction (default: en-pag)",
    )
    argp.add_argument(
        "--text",
        type=str,
        default=None,
        help="Translate a single input string and exit.",
    )
    argp.add_argument(
        "--verbose",
        action="store_true",
        help="Show applied grammar rule and verification notes.",
    )
    argp.add_argument(
        "--benchmark",
        action="store_true",
        help="Evaluate both directions on data/benchmark_corpus.json.",
    )
    args = argp.parse_args()

    _, _, pag_to_en, en_to_pag = build_translators()

    if args.benchmark:
        run_benchmark(pag_to_en, en_to_pag)
        return

    if args.text is not None:
        translator = en_to_pag if args.mode == "en-pag" else pag_to_en
        result = translator.translate_detailed(args.text)
        print_result(result, verbose=args.verbose)
        return

    interactive_loop(args.mode, pag_to_en, en_to_pag, verbose=args.verbose)


if __name__ == "__main__":
    main()
