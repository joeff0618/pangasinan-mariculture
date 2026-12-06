# analyser/rule_engine.py

import json
import unicodedata
from pathlib import Path

from analyser.dictionary import PangasinanDictionary
from analyser.utils import normalize_orthography


VOWELS = set("aeiou")


class MorphologyRuleEngine:

    def __init__(
        self,
        affixes_path="data/affixes.json",
        lexicon_path="data/lexicon.json",
        dictionary=None,
    ):
        self.affixes_path = Path(affixes_path)
        self.lexicon_path = Path(lexicon_path)

        # ----------------------------------------------
        # Load affixes
        # ----------------------------------------------
        with self.affixes_path.open("r", encoding="utf-8") as file:
            affix_data = json.load(file)

        self.affixes = affix_data.get("affixes", affix_data)
        self.source_categories = affix_data.get(
            "source_categories", {}
        )
        self.nasal_replacement_mappings = affix_data.get(
            "nasal_replacement_mappings", {}
        )
        self.pos_change = affix_data.get(
            "pos_change", {}
        )

        # Build reverse nasal mapping: nasal -> list of possible initial consonants
        self._reverse_nasal_mappings = {}
        for cons, nasal in self.nasal_replacement_mappings.items():
            if cons == "'":
                continue
            self._reverse_nasal_mappings.setdefault(nasal, []).append(cons)

        # ----------------------------------------------
        # Load or reuse dictionary / lexicon
        # ----------------------------------------------
        if dictionary is not None:
            self.dictionary = dictionary
        else:
            with self.lexicon_path.open("r", encoding="utf-8") as file:
                lexicon_data = json.load(file)
            self.dictionary = PangasinanDictionary(lexicon_data)

        # Root candidates and fast lookup indices (exact normalized + orthographic)
        self.roots = self.dictionary.get_roots()
        self._root_by_norm = {}
        self._roots_by_ortho = {}
        self._build_root_indices()

        # Map each affix to its compatible lexicon 'form' family (e.g. 'nan-' <-> 'man-')
        self._affix_tense_pairs = self.dictionary.affix_tense_pairs
        self._affix_family = {}
        for base_form, pair in self._affix_tense_pairs.items():
            members = {base_form, pair.get("non-past"), pair.get("past")}
            members.discard(None)
            for member in members:
                self._affix_family.setdefault(member, set()).update(members)

        # Progressive reduplication synthesis rules
        prog_rules = self.dictionary.progressive_rules or {}
        raw_redup_affixes = prog_rules.get(
            "reduplicating_affixes", ["man-", "on-", "na-", "-en"]
        )
        self._progressive_redup_affixes = {
            self.remove_diacritics(a).strip()
            for a in raw_redup_affixes
        }
        raw_plain_roots = prog_rules.get(
            "plain_non_past_roots",
            ["la", "sempet", "pawil", "sakay", "kalap", "erel", "ayam", "usar"],
        )
        self._progressive_plain_roots = {
            normalize_orthography(r)
            for r in raw_plain_roots
        }
        self._progressive_min_root_len = int(prog_rules.get("min_root_length", 3))

    def _build_root_indices(self):
        all_roots = list(self.roots)
        # Also include clean override roots not present in lexicon.json
        for override_root in self.dictionary.clean_gloss_overrides.keys():
            norm = self.normalize_without_diacritics(override_root)
            if norm and norm not in self._root_by_norm:
                all_roots.append(norm)

        for root in all_roots:
            norm = self.normalize_without_diacritics(root)
            if not norm:
                continue
            if norm not in self._root_by_norm:
                self._root_by_norm[norm] = norm
            ortho = normalize_orthography(norm)
            bucket = self._roots_by_ortho.setdefault(ortho, [])
            if norm not in bucket:
                bucket.append(norm)

    # --------------------------------------------------
    # Basic character helpers
    # --------------------------------------------------
    @staticmethod
    def normalize(word):
        word = word.strip().casefold()

        # Remove punctuation and symbols
        word = "".join(
            char for char in word
            if not unicodedata.category(char).startswith(("P", "S"))
        )

        return word

    @staticmethod
    def remove_diacritics(text):
        normalized = unicodedata.normalize("NFD", text)

        return "".join(
            char for char in normalized
            if unicodedata.category(char) != "Mn"
        )

    @classmethod
    def normalize_without_diacritics(cls, text):
        return cls.remove_diacritics(
            cls.normalize(text)
        )

    @staticmethod
    def is_vowel(char):
        if not char:
            return False

        char = MorphologyRuleEngine.remove_diacritics(
            char.casefold()
        )

        return char in VOWELS

    @staticmethod
    def is_consonant(char):
        return (
            char.isalpha()
            and not MorphologyRuleEngine.is_vowel(char)
        )

    @classmethod
    def ends_with_vowel(cls, word):
        if not word:
            return False

        return cls.is_vowel(word[-1])

    # --------------------------------------------------
    # Condition checking
    # --------------------------------------------------

    def check_conditions(
        self,
        root,
        conditions,
        root_pos=None,
        previous_word=None
    ):

        if not conditions:
            return True

        root = self.normalize(root)

        # ----------------------------------------------
        # Dictionary-style conditions
        # ----------------------------------------------

        if isinstance(conditions, dict):

            # Root starts with a consonant
            if conditions.get("root_starts_with_consonant"):
                if not root or not self.is_consonant(root[0]):
                    return False

            # Root starts with a vowel
            if conditions.get("root_starts_with_vowel"):
                if not root or not self.is_vowel(root[0]):
                    return False

            # Root ends with a vowel
            if conditions.get("root_ends_with_vowel"):
                if not root or not self.ends_with_vowel(root):
                    return False

            # Root must exist in the lexicon
            if conditions.get("root_must_exist"):
                if root_pos is None:
                    return False

            # POS compatibility
            required_pos = conditions.get("root_pos")

            if required_pos:
                if root_pos is None:
                    return False

                if isinstance(root_pos, str):
                    root_pos = [root_pos]

                if isinstance(required_pos, str):
                    required_pos = [required_pos]

                if not set(required_pos).intersection(root_pos):
                    return False

            return True

        # ----------------------------------------------
        # List-style conditions
        # ----------------------------------------------

        if isinstance(conditions, list):

            for condition in conditions:

                if not isinstance(condition, dict):
                    continue

                condition_type = condition.get("type")

                if condition_type == "previous_word_ends_with_vowel":
                    if not previous_word or not self.ends_with_vowel(previous_word):
                        return False

                elif condition_type == "previous_word_ends_with_consonant":
                    if not previous_word or not self.is_consonant(previous_word[-1]):
                        return False

                elif condition_type == "root_starts_with_consonant":
                    if not root or not self.is_consonant(root[0]):
                        return False

                elif condition_type == "root_starts_with_vowel":
                    if not root or not self.is_vowel(root[0]):
                        return False

                elif condition_type == "root_ends_with_vowel":
                    if not root or not self.ends_with_vowel(root):
                        return False

                elif condition_type == "root_must_exist":
                    if root_pos is None:
                        return False

                elif condition_type == "root_pos":
                    required_pos = condition.get("value", [])

                    if isinstance(required_pos, str):
                        required_pos = [required_pos]

                    if root_pos is None:
                        return False

                    if isinstance(root_pos, str):
                        root_pos = [root_pos]

                    if not set(required_pos).intersection(root_pos):
                        return False

            return True

        return True

    # --------------------------------------------------
    # Find first consonant / vowel
    # --------------------------------------------------

    @staticmethod
    def first_consonant_index(root):
        for index, char in enumerate(root):
            if MorphologyRuleEngine.is_consonant(char):
                return index
        return None

    @staticmethod
    def first_vowel_index(root):
        for index, char in enumerate(root):
            if MorphologyRuleEngine.is_vowel(char):
                return index
        return None

    # --------------------------------------------------
    # Transformation operations
    # --------------------------------------------------

    def apply_operation(
        self,
        root,
        rule,
        previous_word=None
    ):

        operation = rule.get("operation")
        value = rule.get("value", "")

        # 1. PREPEND
        if operation == "prepend":
            return value + root

        # 2. APPEND
        elif operation == "append":
            return root + value

        # 3. INSERT AFTER FIRST CONSONANT
        elif operation == "insert_after_first_consonant":
            index = self.first_consonant_index(root)
            if index is None:
                return root
            index += 1
            return root[:index] + value + root[index:]

        # 4. INSERT AFTER FIRST VOWEL
        elif operation == "insert_after_first_vowel":
            index = self.first_vowel_index(root)
            if index is None:
                return root
            index += 1
            return root[:index] + value + root[index:]

        # 5. WRAP ROOT WITH PREFIX AND SUFFIX
        elif operation == "wrap":
            prefix = rule.get("prefix", "")
            suffix = rule.get("suffix", "")
            return prefix + root + suffix

        # 6. INFIX + SUFFIX
        elif operation == "infix_and_suffix":
            infix = rule.get("infix", "")
            suffix = rule.get("suffix", "")
            index = self.first_consonant_index(root)
            if index is None:
                return root + suffix
            index += 1
            modified_root = root[:index] + infix + root[index:]
            return modified_root + suffix

        # 7. REPLACE
        elif operation == "replace":
            old = rule.get("old", "")
            new = rule.get("new", value)
            if not old:
                return root
            return root.replace(old, new, 1)

        # 8. DELETE
        elif operation == "delete":
            target = rule.get("target", value)
            count = rule.get("count", 1)
            if not target:
                return root
            return root.replace(target, "", count)

        # 10. NASAL REPLACEMENT
        elif operation == "nasal_replacement":
            return self.apply_nasal_replacement(root, rule)

        else:
            raise ValueError(
                f"Unsupported operation: {operation}"
            )

    # --------------------------------------------------
    # Final POS
    # --------------------------------------------------
    def get_final_pos(self, root_pos, affix=None):
        """
        Applies POS-changing affixes (verbification, etc.)
        and tense/aspect labels.
        Clitics (-m, -k) and linking markers (-y) preserve nominal POS.
        """
        if not root_pos:
            return "unknown"

        if isinstance(root_pos, str):
            pos_list = [
                pos.strip()
                for pos in root_pos.split("/")
                if pos.strip()
            ]
        elif isinstance(root_pos, list):
            pos_list = [
                str(pos).strip()
                for pos in root_pos
                if str(pos).strip()
            ]
        else:
            return str(root_pos)

        if affix is None:
            return " / ".join(pos_list)

        affix_data = self.affixes.get(affix)
        if not affix_data:
            return " / ".join(pos_list)

        # Apply noun -> verb POS change only for verbal affixes, not clitics/linkers
        category = (affix_data.get("category") or "").lower()
        tense_aspect = affix_data.get("tense_aspect")
        is_verbal_affix = bool(tense_aspect) or category in ("active", "passive", "verb")

        if self.pos_change and is_verbal_affix:
            from_pos = self.pos_change.get("from", "").lower()
            to_pos = self.pos_change.get("to", "").lower()

            changed_pos = []
            for pos in pos_list:
                if pos.lower() == from_pos:
                    changed_pos.append(to_pos)
                else:
                    changed_pos.append(pos)

            pos_list = self.deduplicate_pos(changed_pos)

        if not tense_aspect:
            return " / ".join(self.deduplicate_pos(pos_list))

        tense_label = self.source_categories.get(
            tense_aspect,
            tense_aspect
        )

        final_pos = []
        for pos in pos_list:
            if pos.lower() == "verb":
                final_pos.append(f"{tense_label} verb")
            else:
                final_pos.append(pos)

        final_pos = self.deduplicate_pos(final_pos)
        return " / ".join(final_pos)

    def deduplicate_pos(self, pos_list):
        result = []
        seen = set()

        for pos in pos_list:
            normalized = pos.strip().lower()
            if normalized not in seen:
                seen.add(normalized)
                result.append(pos)

        return result

    def get_clitic_pos(self, clitic):
        if not clitic:
            return "unknown"

        entries = self.dictionary.lookup(clitic)
        if not entries:
            pron = self.dictionary.get_pronoun(clitic)
            if pron:
                return "pronoun"
            return "unknown"

        pos_list = list(dict.fromkeys(
            entry["pos"]
            for entry in entries
            if entry.get("pos")
        ))

        if not pos_list:
            return "unknown"

        return " / ".join(pos_list)

    # --------------------------------------------------
    # Form compatibility check (lexicon 'form' attribute)
    # --------------------------------------------------
    def is_form_compatible(self, root, affix):
        """
        Check whether `affix` matches the lexicon's `form` attribute for `root`.
        Returns True if the root explicitly declares this affix (or its tense pair),
        or if the root has 'base' / no restricting form.
        """
        forms = self.dictionary.get_root_forms(root)
        if not forms:
            return True

        affix_data = self.affixes.get(affix, {})
        category = (affix_data.get("category") or "").lower()
        # Clitics and linking markers attach productively regardless of verb form
        if category in ("clitic", "linking_marker"):
            return True

        affix_norm = self.remove_diacritics(affix).casefold()
        family = {
            self.remove_diacritics(m).casefold()
            for m in self._affix_family.get(affix, {affix})
        }

        explicit_affixes = [f for f in forms if f.casefold() != "base"]
        if not explicit_affixes:
            return True

        for f in explicit_affixes:
            f_norm = self.remove_diacritics(f).casefold()
            if f_norm == affix_norm or f_norm in family:
                return True

        # Passive/referential/benefactive affixes are productive on transitive verbs
        if affix_data.get("voice") == "passive":
            return True

        return False

    # --------------------------------------------------
    # Nasal replacement
    # --------------------------------------------------

    def apply_nasal_replacement(self, root, rule):
        prefix = rule.get("prefix", "maN")

        if not root:
            return prefix.replace(
                "N",
                rule.get("default_nasal", "n")
            )

        first_char = root[0].casefold()
        normalized_char = self.remove_diacritics(first_char)
        is_vowel_initial = normalized_char in VOWELS

        if is_vowel_initial:
            nasal = self.nasal_replacement_mappings.get(
                "'",
                rule.get("vowel_initial_nasal", "ng")
            )
            prefix = prefix.replace("N", nasal)
            return prefix + root

        nasal = self.nasal_replacement_mappings.get(first_char)
        if nasal is not None:
            prefix = prefix.replace("N", nasal)
            modified_root = root[1:]
            return prefix + modified_root

        if rule.get("assimilate", False):
            assimilation_mappings = rule.get("assimilation_mappings", {})
            nasal = assimilation_mappings.get(
                first_char,
                rule.get("default_nasal", "n")
            )
            prefix = prefix.replace("N", nasal)
        else:
            prefix = prefix.replace(
                "N",
                rule.get("default_nasal", "n")
            )

        return prefix + root

    # --------------------------------------------------
    # Apply one affix to one root
    # --------------------------------------------------
    def apply_affix(self, root, affix, root_pos=None):
        if affix not in self.affixes:
            raise KeyError(f"Unknown affix: {affix}")

        affix_data = self.affixes[affix]
        results = []

        for rule in affix_data.get("rules", []):
            conditions = rule.get("conditions", [])

            if not self.check_conditions(root, conditions, root_pos):
                continue

            surface = self.apply_operation(root, rule)

            root_meanings = self.dictionary.lookup(root)
            meanings_list = []

            for meaning in root_meanings:
                eng = meaning.get("english", "")
                if isinstance(eng, list):
                    meanings_list.extend(eng)
                elif eng:
                    meanings_list.append(str(eng))

            if not meanings_list:
                clean_entry = self.dictionary.get_clean_gloss(root)
                if clean_entry:
                    meanings_list.extend(clean_entry.get("english", []))

            root_meaning = ", ".join(meanings_list)

            entry = {
                "root": root,
                "root_meaning": root_meaning,
                "affix": affix,
                "rule_id": rule.get("rule_id"),
                "operation": rule.get("operation"),
                "surface": surface,
                "category": affix_data.get("category"),
                "function": affix_data.get("function"),
                "tense_aspect": affix_data.get("tense_aspect"),
                "voice": affix_data.get("voice"),
                "pos": root_pos,
                "final_pos": self.get_final_pos(
                    root_pos=root_pos,
                    affix=affix
                ),
                "form_compatible": self.is_form_compatible(root, affix),
            }

            clitic_surface = rule.get("surface_form", None)
            clitic_underlying = rule.get("underlying", None)
            if clitic_surface and clitic_underlying:
                res = self.apply_clitic(
                    surface,
                    clitic_surface,
                    clitic_underlying
                )

                if res != surface:
                    clitic_pos = self.get_clitic_pos(clitic_underlying)
                    underlying_meanings = self.dictionary.lookup(clitic_underlying)
                    u_list = []

                    for meaning in underlying_meanings:
                        eng = meaning.get("english", "")
                        if isinstance(eng, list):
                            u_list.extend(eng)
                        elif eng:
                            u_list.append(str(eng))

                    underlying_meaning = ", ".join(u_list)

                    entry["clitic_surface"] = clitic_surface
                    entry["clitic_underlying"] = clitic_underlying
                    entry["clitic_underlying_meaning"] = underlying_meaning
                    entry["separated"] = res
                    entry["clitic_pos"] = clitic_pos

            results.append(entry)

        return results

    def apply_clitic(self, surface, clitic_surface, underlying):
        if not underlying:
            return surface

        if clitic_surface and surface.endswith(clitic_surface):
            surface = surface[:-len(clitic_surface)]

        return surface + " " + underlying

    def format_analysis(self, candidate, verbose=False):
        if verbose:
            return {
                "root": candidate["root"],
                "root_meaning": candidate["root_meaning"],
                "affix": candidate["affix"],
                "pos": candidate["final_pos"]
            }

        root = candidate["root"]
        pos = candidate["final_pos"]

        if candidate.get("clitic_underlying"):
            clitic = candidate["clitic_underlying"]
            clitic_pos = candidate.get("clitic_pos", "")

            root = f"{root} + {clitic}"
            if clitic_pos:
                pos = f"{pos} + {clitic_pos}"

        formatted = {
            "root": root,
            "root_meaning": candidate["root_meaning"],
            "affix": candidate["affix"],
            "pos": pos
        }
        if candidate.get("reduplication"):
            formatted["reduplication"] = candidate["reduplication"]
            if candidate.get("reduplicant"):
                formatted["reduplicant"] = candidate["reduplicant"]
        return formatted

    # --------------------------------------------------
    # Reduplication helpers (CV, V, CVC, and full stem)
    # --------------------------------------------------

    @classmethod
    def strip_reduplication(cls, stem, orthographic=False):
        """
        Detect partial (CV, ngV, V, CVC) and full stem reduplication on `stem`.
        Returns a list of (candidate_root, reduplication_type, reduplicant) tuples.
        """
        s = cls.normalize_without_diacritics(stem)
        if len(s) < 3:
            return []

        def eq(a, b):
            if orthographic:
                return normalize_orthography(a) == normalize_orthography(b)
            return a == b

        results = []
        seen = set()

        def add(cand_root, rtype, redup):
            key = (cand_root, rtype)
            if cand_root and len(cand_root) >= 2 and key not in seen:
                seen.add(key)
                results.append((cand_root, rtype, redup))

        # 1. Partial ngV reduplication (Pangasinan digraph `ng` + vowel)
        if len(s) >= 6 and s.startswith("ng") and cls.is_vowel(s[2]) and eq(s[:3], s[3:6]):
            add(s[3:], "partial_cv", s[:3])

        # 2. Partial CV reduplication (e.g. sasalambaw -> salambaw, papaway -> paway, babasa -> basa)
        if (
            len(s) >= 4
            and cls.is_consonant(s[0])
            and cls.is_vowel(s[1])
            and eq(s[:2], s[2:4])
        ):
            add(s[2:], "partial_cv", s[:2])

        # 3. Partial V reduplication for vowel-initial roots (e.g. eelek -> elek)
        if len(s) >= 3 and cls.is_vowel(s[0]) and eq(s[0], s[1]):
            add(s[1:], "partial_v", s[0])

        # 4. Partial CVC reduplication (e.g. kalkalap -> kalap)
        if (
            len(s) >= 6
            and cls.is_consonant(s[0])
            and cls.is_vowel(s[1])
            and cls.is_consonant(s[2])
            and eq(s[:3], s[3:6])
        ):
            add(s[3:], "partial_cvc", s[:3])

        # 5. Full stem reduplication (e.g. balibali -> bali, agawagew -> agew)
        if len(s) >= 4 and len(s) % 2 == 0:
            half = len(s) // 2
            left, right = s[:half], s[half:]
            if eq(left, right):
                add(right, "full", left)
            elif half >= 3:
                # Allow single-vowel alternation across identical consonant frame (e.g. agaw + agew)
                vowel_diffs = 0
                cons_match = True
                for ch_l, ch_r in zip(left, right):
                    if ch_l == ch_r:
                        continue
                    if cls.is_vowel(ch_l) and cls.is_vowel(ch_r):
                        vowel_diffs += 1
                    else:
                        cons_match = False
                        break
                if cons_match and vowel_diffs == 1:
                    add(right, "full", left)

        return results

    @classmethod
    def apply_reduplication(cls, root, redup_type="partial_cv"):
        """Generate a reduplicated stem from `root`."""
        r = cls.normalize_without_diacritics(root)
        if not r:
            return r

        if redup_type == "partial_cv":
            if r.startswith("ng") and len(r) >= 3 and cls.is_vowel(r[2]):
                return r[:3] + r
            if len(r) >= 2 and cls.is_consonant(r[0]) and cls.is_vowel(r[1]):
                return r[:2] + r
            if cls.is_vowel(r[0]):
                return r[0] + r
        elif redup_type == "partial_v":
            if cls.is_vowel(r[0]):
                return r[0] + r
        elif redup_type == "partial_cvc" and len(r) >= 3:
            return r[:3] + r
        elif redup_type == "full":
            return r + r

        return r

    def _lookup_root_meaning(self, root):
        root_meanings = self.dictionary.lookup(root)
        meanings_list = []
        for meaning in root_meanings:
            eng = meaning.get("english", "")
            if isinstance(eng, list):
                meanings_list.extend(eng)
            elif eng:
                meanings_list.append(str(eng))
        if not meanings_list:
            clean_entry = self.dictionary.get_clean_gloss(root)
            if clean_entry:
                meanings_list.extend(clean_entry.get("english", []))
        return ", ".join(meanings_list)

    def _lookup_root_pos_list(self, root):
        root_pos = self.dictionary.get_root_pos(root)
        if not root_pos:
            clean = self.dictionary.get_clean_gloss(root)
            if clean and clean.get("pos"):
                root_pos = [clean["pos"]]
        return root_pos

    def _build_reduplicated_entry(
        self,
        root,
        affix,
        rule,
        redup_type,
        reduplicant,
        surface_norm,
        surface_ortho,
        orthographic,
    ):
        root_pos = self._lookup_root_pos_list(root)
        redup_stem = reduplicant + root

        if affix is not None:
            affix_data = self.affixes[affix]
            conditions = rule.get("conditions", [])
            if not self.check_conditions(root, conditions, root_pos):
                return None

            generated_surface = self.apply_operation(redup_stem, rule)
            gen_norm = self.normalize_without_diacritics(generated_surface)
            exact_match = gen_norm == surface_norm
            ortho_match = (
                orthographic
                and normalize_orthography(gen_norm) == surface_ortho
            )
            if not (exact_match or ortho_match):
                return None

            final_pos = self.get_final_pos(root_pos=root_pos, affix=affix)
            if redup_type.startswith("partial_") and "verb" in final_pos.lower():
                final_pos = f"progressive {final_pos}"

            return {
                "root": root,
                "root_meaning": self._lookup_root_meaning(root),
                "affix": affix,
                "rule_id": rule.get("rule_id"),
                "operation": rule.get("operation"),
                "surface": generated_surface,
                "category": affix_data.get("category"),
                "function": affix_data.get("function"),
                "tense_aspect": affix_data.get("tense_aspect"),
                "voice": affix_data.get("voice"),
                "pos": root_pos,
                "final_pos": final_pos,
                "form_compatible": self.is_form_compatible(root, affix),
                "orthographic_match": not exact_match,
                "reduplication": redup_type,
                "reduplicant": reduplicant,
                "aspect": "progressive" if redup_type.startswith("partial_") else "intensive",
            }

        # Bare reduplication without outer affix (e.g. totoo, balibali, agawagew)
        gen_norm = self.normalize_without_diacritics(redup_stem)
        exact_match = gen_norm == surface_norm
        ortho_match = orthographic and normalize_orthography(gen_norm) == surface_ortho
        if not (exact_match or ortho_match):
            return None

        base_pos = " / ".join(root_pos) if root_pos else "unknown"
        aspect_label = "plural / intensive" if redup_type == "partial_cv" else "distributive / intensive"
        return {
            "root": root,
            "root_meaning": self._lookup_root_meaning(root),
            "affix": f"REDUP({redup_type})",
            "rule_id": f"redup_{redup_type}",
            "operation": "reduplication",
            "surface": redup_stem,
            "category": "reduplication",
            "function": aspect_label,
            "tense_aspect": None,
            "voice": None,
            "pos": root_pos,
            "final_pos": f"{aspect_label} {base_pos}",
            "form_compatible": True,
            "orthographic_match": not exact_match,
            "reduplication": redup_type,
            "reduplicant": reduplicant,
            "aspect": "plural" if redup_type == "partial_cv" else "intensive",
        }

    # --------------------------------------------------
    # Fast inverse candidate extraction
    # --------------------------------------------------

    def _extract_candidate_stems(self, surface, rule, orthographic=False):
        """
        Given a normalized surface string and a single affix rule, return
        candidate stem strings that could have produced `surface`.
        """
        op = rule.get("operation")
        stems = set()

        def norm_fn(text):
            base = self.normalize_without_diacritics(text)
            return normalize_orthography(base) if orthographic else base

        s = norm_fn(surface)
        if not s:
            return stems

        if op == "prepend":
            val = norm_fn(rule.get("value", ""))
            if val and s.startswith(val) and len(s) > len(val):
                stems.add(s[len(val):])

        elif op == "append":
            val = norm_fn(rule.get("value", ""))
            if val and s.endswith(val) and len(s) > len(val):
                stems.add(s[:-len(val)])

        elif op == "wrap":
            pre = norm_fn(rule.get("prefix", ""))
            suf = norm_fn(rule.get("suffix", ""))
            if (
                s.startswith(pre)
                and s.endswith(suf)
                and len(s) > len(pre) + len(suf)
            ):
                end = len(s) - len(suf) if suf else len(s)
                stems.add(s[len(pre):end])

        elif op == "insert_after_first_consonant":
            val = norm_fn(rule.get("value", ""))
            if val and len(s) > len(val) + 1:
                idx = self.first_consonant_index(s)
                if idx is not None and s[idx + 1:idx + 1 + len(val)] == val:
                    stems.add(s[:idx + 1] + s[idx + 1 + len(val):])

        elif op == "insert_after_first_vowel":
            val = norm_fn(rule.get("value", ""))
            if val and len(s) > len(val) + 1:
                idx = self.first_vowel_index(s)
                if idx is not None and s[idx + 1:idx + 1 + len(val)] == val:
                    stems.add(s[:idx + 1] + s[idx + 1 + len(val):])

        elif op == "infix_and_suffix":
            inf = norm_fn(rule.get("infix", ""))
            suf = norm_fn(rule.get("suffix", ""))
            if suf and s.endswith(suf) and len(s) > len(suf) + len(inf) + 1:
                trimmed = s[:-len(suf)]
                idx = self.first_consonant_index(trimmed)
                if idx is not None and trimmed[idx + 1:idx + 1 + len(inf)] == inf:
                    stems.add(trimmed[:idx + 1] + trimmed[idx + 1 + len(inf):])

        elif op == "nasal_replacement":
            prefix_template = rule.get("prefix", "maN")
            head = norm_fn(prefix_template.split("N")[0])
            if not s.startswith(head):
                return stems
            rest = s[len(head):]

            # Try all possible nasals ('ng', 'm', 'n')
            nasals = ["ng", "m", "n"]
            for nasal in nasals:
                if not rest.startswith(nasal) or len(rest) <= len(nasal):
                    continue
                tail = rest[len(nasal):]
                # 1. Non-replaced or vowel-initial stem (e.g. mang + ala -> mangala)
                stems.add(tail)
                # 2. Restored initial consonant (e.g. mang + an -> kan; man + aliw -> saliw; mam + iso -> piso)
                for cons in self._reverse_nasal_mappings.get(nasal, []):
                    stems.add(cons + tail)

        return stems

    def _resolve_root_candidates(self, stem, orthographic=False):
        if not orthographic:
            match = self._root_by_norm.get(stem)
            return [match] if match else []
        return list(self._roots_by_ortho.get(stem, []))

    def analyze_detailed(self, surface, _allow_compound_peel=True):
        """
        Fast indexed morphological analysis returning full candidate dictionaries,
        ranked by exact surface match first, non-reduplicated before reduplicated,
        and lexicon `form` compatibility.

        Supports:
          - Standard affixes (exact and orthographic o<->u / e<->i fallback)
          - Partial (CV, ngV, V, CVC) and full stem reduplication (affixed & bare)
          - Outer clitic (-y/-m/-k) and -an suffix over prefixed/reduplicated verbs
        """
        surface_norm = self.normalize_without_diacritics(surface)
        surface_ortho = normalize_orthography(surface_norm)
        if not surface_norm:
            return []

        detailed = []
        seen = set()

        # Pass 1: Standard (non-reduplicated) affix analysis
        for orthographic in (False, True):
            for affix, affix_data in self.affixes.items():
                for rule in affix_data.get("rules", []):
                    candidate_stems = self._extract_candidate_stems(
                        surface_norm, rule, orthographic=orthographic
                    )
                    for stem in candidate_stems:
                        for root in self._resolve_root_candidates(
                            stem, orthographic=orthographic
                        ):
                            key = (root, affix, None)
                            if key in seen:
                                continue

                            root_pos = self._lookup_root_pos_list(root)
                            candidates = self.apply_affix(
                                root=root,
                                affix=affix,
                                root_pos=root_pos,
                            )

                            for cand in candidates:
                                cand_norm = self.normalize_without_diacritics(
                                    cand["surface"]
                                )
                                exact_match = cand_norm == surface_norm
                                ortho_match = (
                                    orthographic
                                    and normalize_orthography(cand_norm) == surface_ortho
                                )
                                if exact_match or ortho_match:
                                    seen.add(key)
                                    cand["orthographic_match"] = not exact_match
                                    detailed.append(cand)

            if not orthographic and detailed:
                break

        # Pass 2: Reduplication analysis (affixed + bare reduplication)
        if not detailed:
            for orthographic in (False, True):
                # 2a. Affixed reduplication (e.g. mansasalambaw, unpapaway, oneelek, didiwiten)
                for affix, affix_data in self.affixes.items():
                    for rule in affix_data.get("rules", []):
                        candidate_stems = self._extract_candidate_stems(
                            surface_norm, rule, orthographic=orthographic
                        )
                        for stem in candidate_stems:
                            for cand_root, rtype, redup in self.strip_reduplication(
                                stem, orthographic=orthographic
                            ):
                                for root in self._resolve_root_candidates(
                                    cand_root, orthographic=orthographic
                                ):
                                    key = (root, affix, rtype)
                                    if key in seen:
                                        continue
                                    entry = self._build_reduplicated_entry(
                                        root=root,
                                        affix=affix,
                                        rule=rule,
                                        redup_type=rtype,
                                        reduplicant=redup,
                                        surface_norm=surface_norm,
                                        surface_ortho=surface_ortho,
                                        orthographic=orthographic,
                                    )
                                    if entry:
                                        seen.add(key)
                                        detailed.append(entry)

                # 2b. Bare reduplication (e.g. totoo, balibali, agawagew)
                for cand_root, rtype, redup in self.strip_reduplication(
                    surface_norm, orthographic=orthographic
                ):
                    for root in self._resolve_root_candidates(
                        cand_root, orthographic=orthographic
                    ):
                        key = (root, None, rtype)
                        if key in seen:
                            continue
                        entry = self._build_reduplicated_entry(
                            root=root,
                            affix=None,
                            rule=None,
                            redup_type=rtype,
                            reduplicant=redup,
                            surface_norm=surface_norm,
                            surface_ortho=surface_ortho,
                            orthographic=orthographic,
                        )
                        if entry:
                            seen.add(key)
                            detailed.append(entry)

                if not orthographic and detailed:
                    break

        # Pass 3: Compound peeling — outer clitic (-y/-m/-k) or -an over prefixed/reduplicated stem
        # Handles forms like `manbabasay` (man- + ba- + basa + -y) and `mansusutilan` (man- + su- + sutil + -an)
        if not detailed and _allow_compound_peel and len(surface_norm) > 4:
            clitic_map = {"y": ("-y", "na"), "m": ("-m", "mo"), "k": ("-k", "ko")}
            last_ch = surface_norm[-1]
            if last_ch in clitic_map and self.is_vowel(surface_norm[-2]):
                clitic_affix, underlying = clitic_map[last_ch]
                inner = self.analyze_detailed(
                    surface_norm[:-1], _allow_compound_peel=False
                )
                for cand in inner:
                    copy_cand = dict(cand)
                    copy_cand["affix"] = f"{cand['affix']} + {clitic_affix}"
                    copy_cand["surface"] = surface_norm
                    copy_cand["clitic_surface"] = last_ch
                    copy_cand["clitic_underlying"] = underlying
                    copy_cand["clitic_pos"] = self.get_clitic_pos(underlying)
                    detailed.append(copy_cand)

            if not detailed and surface_norm.endswith("an") and len(surface_norm) > 5:
                inner = self.analyze_detailed(
                    surface_norm[:-2], _allow_compound_peel=False
                )
                for cand in inner:
                    copy_cand = dict(cand)
                    copy_cand["affix"] = f"{cand['affix']} + -an"
                    copy_cand["surface"] = surface_norm
                    detailed.append(copy_cand)

        # Rank: exact match before orthographic, form-compatible first, verbal/longer roots first
        detailed.sort(
            key=lambda c: (
                c.get("orthographic_match", False),
                not c.get("form_compatible", True),
                c.get("reduplication") == "full",
                len(c.get("root", "")) < 2,
            )
        )
        return detailed

    # --------------------------------------------------
    # Public analyze API (backwards-compatible)
    # --------------------------------------------------
    def analyze(self, surface, verbose=False):
        detailed = self.analyze_detailed(surface)
        return [
            self.format_analysis(candidate, verbose=verbose)
            for candidate in detailed
        ]

    # --------------------------------------------------
    # Morphological synthesis helpers (EN -> PAG)
    # --------------------------------------------------
    def should_reduplicate_progressive(
        self,
        root_clean,
        target_affix,
        tense="non-past",
        aspect="simple",
    ):
        """
        Decide when progressive EN -> PAG synthesis should apply partial reduplication
        instead of plain non-past affixation.
        """
        if aspect != "progressive" or tense != "non-past":
            return False
        if not root_clean or len(root_clean) < self._progressive_min_root_len:
            return False
        if not target_affix:
            return False

        # Preserve case on 'N' so nasal-replacement 'maN-' is not confused with 'man-'
        affix_norm = self.remove_diacritics(target_affix).strip()
        if affix_norm not in self._progressive_redup_affixes:
            return False

        if normalize_orthography(root_clean) in self._progressive_plain_roots:
            return False

        return True

    def synthesize_verb(
        self,
        root,
        tense="non-past",
        preferred_form=None,
        aspect="simple",
        force_reduplication=False,
    ):
        """
        Synthesize an inflected Pangasinan verb form from a root, tense
        ('non-past' or 'past'), and aspect ('simple' or 'progressive') using
        the root's lexicon `form` attribute and `affixes.json` rules.
        """
        if not root:
            return root

        root_clean = self.remove_diacritics(root.strip().casefold())
        form = preferred_form

        if form and "," in str(form):
            candidates = [
                part.strip()
                for part in str(form).split(",")
                if part.strip() and part.strip().casefold() != "base"
            ]
            form = candidates[0] if candidates else None

        if not form or form in ("base", "unknown"):
            forms = [
                f for f in self.dictionary.get_root_forms(root)
                if f.casefold() != "base"
            ]
            form = forms[0] if forms else "man-"

        # Normalize form lookup in affix_tense_pairs
        pair = self._affix_tense_pairs.get(form)
        if pair is None:
            form_norm = self.remove_diacritics(form).casefold()
            for k, v in self._affix_tense_pairs.items():
                if self.remove_diacritics(k).casefold() == form_norm:
                    pair = v
                    break

        target_affix = pair.get(tense) if pair else ("nan-" if tense == "past" else "man-")

        use_redup = force_reduplication or self.should_reduplicate_progressive(
            root_clean,
            target_affix,
            tense=tense,
            aspect=aspect,
        )
        if use_redup:
            redup_type = "partial_v" if self.is_vowel(root_clean[0]) else "partial_cv"
            stem = self.apply_reduplication(root_clean, redup_type)
        else:
            stem = root_clean

        if target_affix and target_affix in self.affixes:
            generated = self.apply_affix(
                root=stem,
                affix=target_affix,
                root_pos=["verb"],
            )
            if generated:
                return generated[0]["surface"]

        return stem

    def attach_clitic(self, stem, clitic_affix):
        """
        Attach a vowel-final clitic/linker ('-y', '-m', '-k') using `affixes.json`.
        Returns (surface_string, attached_bool).
        """
        if not stem or clitic_affix not in self.affixes:
            return stem, False

        stem_clean = self.remove_diacritics(stem.strip().casefold())
        generated = self.apply_affix(
            root=stem_clean,
            affix=clitic_affix,
            root_pos=self.dictionary.get_root_pos(stem_clean) or ["noun"],
        )
        if generated:
            return generated[0]["surface"], True
        return stem, False
