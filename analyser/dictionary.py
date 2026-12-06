import json
import re
from pathlib import Path

from analyser.utils import (
    clean_english_gloss,
    is_definition_sentence,
    normalize_orthography,
    normalize_word,
)

DEFAULT_MARKERS_PATH = Path("data/markers_and_function_words.json")


class PangasinanDictionary:
    def __init__(self, lexicon_data, markers_path=None):
        self.lexicon = {}
        self.normalized_lexicon = {}
        self.orthographic_lexicon = {}

        for word, entry in lexicon_data.items():
            if not isinstance(word, str) or not isinstance(entry, dict):
                continue

            original_word = word.strip().casefold()
            normalized = normalize_word(original_word)
            ortho = normalize_orthography(original_word)

            self.lexicon[original_word] = entry
            self.normalized_lexicon.setdefault(
                normalized, []
            ).append((original_word, entry))
            self.orthographic_lexicon.setdefault(
                ortho, []
            ).append((original_word, entry))

        # Load curated markers, pronouns, contractions, and clean gloss overlays
        self.overlay_data = self._load_overlay(markers_path)
        self.markers = self.overlay_data.get("markers", {})
        self.pronouns = self.overlay_data.get("pronouns", {})
        self.contractions = self.overlay_data.get("contractions", {})
        self.function_words_pag = self.overlay_data.get("function_words_pag", {})
        self.clean_gloss_overrides = self.overlay_data.get("clean_gloss_overrides", {})
        self.ed_context_rules = self.overlay_data.get("ed_context_rules", {})
        self.en_to_pag_function_words = self.overlay_data.get(
            "en_to_pag_function_words", {}
        )
        self.affix_tense_pairs = self.overlay_data.get("affix_tense_pairs", {})
        self.progressive_rules = self.overlay_data.get("progressive_rules", {})

        # Normalized lookup tables for overlay entries
        self._clean_overrides_ortho = {
            normalize_orthography(k): (k, v)
            for k, v in self.clean_gloss_overrides.items()
        }
        self._function_words_ortho = {
            normalize_orthography(k): (k, v)
            for k, v in self.function_words_pag.items()
        }

        # Lazily constructed normalized English -> Pangasinan reverse index
        self._reverse_index = None

    @staticmethod
    def _load_overlay(markers_path):
        path = Path(markers_path) if markers_path is not None else DEFAULT_MARKERS_PATH
        if path.exists():
            with path.open("r", encoding="utf-8") as file:
                return json.load(file)
        return {}

    def get_roots(self):
        """Return all dictionary words that can serve as root candidates."""
        return list(self.normalized_lexicon.keys())

    def get_root_pos(self, root):
        """Return all POS tags associated with a dictionary root."""
        entries = self.lookup(root)

        return list(dict.fromkeys(
            entry["pos"]
            for entry in entries
        ))

    def get_root_forms(self, root):
        """Return all lexicon 'form' attributes associated with a root (e.g. 'man-', 'on-', 'base')."""
        entries = self.lookup(root)
        forms = []
        for entry in entries:
            raw_form = entry.get("form", "")
            if not raw_form or raw_form == "unknown":
                continue
            for part in str(raw_form).split(","):
                cleaned = part.strip()
                if cleaned and cleaned not in forms:
                    forms.append(cleaned)
        return forms

    def lookup(self, word):
        word = word.strip().casefold()
        if word in self.lexicon:
            candidates = [(word, self.lexicon[word])]
        else:
            norm = normalize_word(word)
            candidates = self.normalized_lexicon.get(norm, [])
            if not candidates:
                ortho = normalize_orthography(word)
                candidates = self.orthographic_lexicon.get(ortho, [])

        results = []

        for original_word, entry in candidates:
            for translation in entry.get("translations", []):
                if not isinstance(translation, dict):
                    continue

                english = translation.get("english", [])

                if isinstance(english, str):
                    english = [english]

                if not isinstance(english, list):
                    english = []

                results.append({
                    "pangasinan": original_word,
                    "pos": translation.get("pos", "UNKNOWN"),
                    "english": english,
                    "form": translation.get("form", "unknown")
                })

        return results

    # --------------------------------------------------
    # Curated marker / pronoun / contraction helpers
    # --------------------------------------------------

    def get_marker(self, word):
        raw = word.strip().casefold()
        if raw in self.markers:
            return self.markers[raw]
        norm = normalize_word(raw)
        return self.markers.get(norm)

    def get_pronoun(self, word):
        norm = normalize_word(word)
        return self.pronouns.get(norm)

    def get_contraction(self, word):
        raw = word.strip().casefold()
        if raw in self.contractions:
            return list(self.contractions[raw])
        norm = normalize_word(raw)
        if norm in self.contractions:
            return list(self.contractions[norm])
        return None

    def get_function_word_pag(self, word):
        norm = normalize_word(word)
        if norm in self.function_words_pag:
            return self.function_words_pag[norm]
        ortho = normalize_orthography(word)
        if ortho in self._function_words_ortho:
            return self._function_words_ortho[ortho][1]
        return None

    def get_clean_gloss(self, word, preferred_pos=None):
        """
        Return a clean, non-definition English translation entry for a Pangasinan word:
        {pangasinan, pos, english, form, role, source}.
        Prioritizes curated function words and clean gloss overrides over raw Benton definitions.
        """
        norm = normalize_word(word)
        ortho = normalize_orthography(word)

        # 1. Curated Pangasinan function words (excluding markers handled structurally)
        fw = self.function_words_pag.get(norm)
        if fw is not None:
            if not preferred_pos or fw.get("pos") == preferred_pos:
                return {
                    "pangasinan": word,
                    "pos": fw.get("pos", "UNKNOWN"),
                    "english": list(fw.get("english", [])),
                    "form": "base",
                    "role": fw.get("role"),
                    "source": "function_words_pag",
                }

        # 2. Clean everyday content gloss overrides (merged from CFG dict & corpus)
        override = self.clean_gloss_overrides.get(norm)
        if override is None and ortho in self._clean_overrides_ortho:
            override = self._clean_overrides_ortho[ortho][1]
        if override is not None:
            if not preferred_pos or override.get("pos") == preferred_pos:
                return {
                    "pangasinan": word,
                    "pos": override.get("pos", "UNKNOWN"),
                    "english": list(override.get("english", [])),
                    "form": override.get("form", "base"),
                    "role": None,
                    "source": "clean_gloss_overrides",
                }

        # 3. Fallback to lexicon.json with definition-sentence filtering and gloss cleaning
        entries = self.lookup(word)
        if not entries:
            return None

        # Prefer matching POS if requested
        ordered = entries
        if preferred_pos:
            matching = [e for e in entries if e.get("pos", "").lower() == preferred_pos.lower()]
            others = [e for e in entries if e.get("pos", "").lower() != preferred_pos.lower()]
            ordered = matching + others

        for entry in ordered:
            cleaned_glosses = []
            for raw_gloss in entry.get("english", []):
                cleaned = clean_english_gloss(raw_gloss)
                if cleaned and cleaned not in cleaned_glosses:
                    cleaned_glosses.append(cleaned)
            if cleaned_glosses:
                return {
                    "pangasinan": entry["pangasinan"],
                    "pos": entry.get("pos", "UNKNOWN"),
                    "english": cleaned_glosses,
                    "form": entry.get("form", "base"),
                    "role": None,
                    "source": "lexicon_cleaned",
                }

        # Last resort: return first entry even if it only had long definitions
        first = ordered[0]
        return {
            "pangasinan": first["pangasinan"],
            "pos": first.get("pos", "UNKNOWN"),
            "english": list(first.get("english", [])),
            "form": first.get("form", "base"),
            "role": None,
            "source": "lexicon_raw",
        }

    # --------------------------------------------------
    # Normalized English -> Pangasinan reverse index
    # --------------------------------------------------

    def _build_reverse_index(self):
        index = {}

        def add_candidate(eng_key, candidate):
            key = eng_key.strip().casefold()
            if not key:
                return
            bucket = index.setdefault(key, [])
            # Avoid exact duplicates
            for existing in bucket:
                if (
                    existing["pangasinan"] == candidate["pangasinan"]
                    and existing["pos"] == candidate["pos"]
                ):
                    if candidate["priority"] < existing["priority"]:
                        existing["priority"] = candidate["priority"]
                        existing["source"] = candidate["source"]
                        if candidate.get("form") and candidate["form"] != "unknown":
                            existing["form"] = candidate["form"]
                    return
            bucket.append(candidate)

        # Priority 1: Curated EN -> PAG function words (POS-aware)
        for eng_word, pos_map in self.en_to_pag_function_words.items():
            if not isinstance(pos_map, dict):
                continue
            needs_verification = bool(pos_map.get("needs_native_verification", False))
            for pos_key, pag_val in pos_map.items():
                if pos_key in ("needs_native_verification", "ergative", "oblique", "existential"):
                    continue
                if isinstance(pag_val, str):
                    add_candidate(
                        eng_word,
                        {
                            "pangasinan": pag_val,
                            "pos": pos_key,
                            "form": "base",
                            "source": "en_to_pag_function_words",
                            "priority": 1,
                            "needs_native_verification": needs_verification,
                        },
                    )

        # Priority 2: Clean everyday content gloss overrides
        for pag_word, info in self.clean_gloss_overrides.items():
            # Preserve diacritic form from lexicon matching POS if available
            lex_entries = self.lookup(pag_word)
            target_pos = info.get("pos", "UNKNOWN").lower()
            pos_matched = [
                e for e in lex_entries
                if e.get("pos", "").lower() == target_pos
            ]
            chosen_entry = pos_matched[0] if pos_matched else (lex_entries[0] if lex_entries else None)
            display_pag = chosen_entry["pangasinan"] if chosen_entry else pag_word
            form = info.get("form")
            if not form and chosen_entry:
                form = chosen_entry.get("form", "base")
            for idx, eng in enumerate(info.get("english", [])):
                add_candidate(
                    eng,
                    {
                        "pangasinan": display_pag,
                        "pos": info.get("pos", "UNKNOWN"),
                        "form": form or "base",
                        "source": "clean_gloss_overrides",
                        "priority": 2 + idx * 0.1,
                    },
                )

        # Priority 3: Normalized reverse index over all lexicon.json entries
        for pag_word, entry in self.lexicon.items():
            marker_info = self.get_marker(pag_word)
            if marker_info and marker_info.get("suppress_literal"):
                continue

            for tr in entry.get("translations", []):
                if not isinstance(tr, dict):
                    continue
                pos = tr.get("pos", "UNKNOWN")
                form = tr.get("form", "base")
                engs = tr.get("english", [])
                if isinstance(engs, str):
                    engs = [engs]

                for raw_gloss in engs:
                    if not isinstance(raw_gloss, str) or is_definition_sentence(raw_gloss):
                        continue

                    # Split semicolon-separated senses cleanly
                    for piece in re.split(r"[;]", raw_gloss):
                        cleaned = clean_english_gloss(piece, strip_infinitive=True)
                        if not cleaned:
                            continue
                        # Prefer shorter, exact single/two-word glosses
                        word_count = len(cleaned.split())
                        if word_count > 4:
                            continue
                        add_candidate(
                            cleaned,
                            {
                                "pangasinan": pag_word,
                                "pos": pos,
                                "form": form,
                                "source": "lexicon_reverse",
                                "priority": 3 + (word_count - 1) * 0.2,
                            },
                        )

        # Sort every bucket by priority
        for key in index:
            index[key].sort(key=lambda item: (item["priority"], len(item["pangasinan"])))

        self._reverse_index = index

    def lookup_english(self, english_word, pos=None, exact_pos=False):
        """
        Look up an English word or short phrase in the normalized reverse index.
        When `pos` is provided (e.g. 'verb', 'noun', 'modal', 'adverb', 'preposition'),
        matching POS entries are returned first. If `exact_pos=True` (or `pos` is a
        closed-class tag like 'modal'), returns [] when no entry matches that POS.
        """
        if self._reverse_index is None:
            self._build_reverse_index()

        key = english_word.strip().casefold()
        if key.startswith("to ") and len(key) > 3:
            key = key[3:].strip()

        candidates = list(self._reverse_index.get(key, []))
        if not candidates:
            return []

        if pos:
            pos_low = pos.lower()
            exact = [c for c in candidates if c.get("pos", "").lower() == pos_low]
            if exact:
                return exact
            if exact_pos or pos_low in (
                "modal", "auxiliary", "preposition", "determiner", "pronoun", "conjunction"
            ):
                return []

        return candidates
