import re

from analyser.utils import normalize_orthography, normalize_word


_TOPIC_ROLES = {
    "topic_marker",
    "personal_topic_marker",
    "plural_topic_marker",
    "demonstrative_topic_marker",
}

_PAST_IRREGULAR_EN = {
    "come": "came",
    "go": "went",
    "eat": "ate",
    "give": "gave",
    "fall": "fell",
    "see": "saw",
    "get": "got",
    "take": "took",
    "make": "made",
    "do": "did",
    "buy": "bought",
    "sell": "sold",
    "swim": "swam",
    "ride": "rode",
    "catch": "caught",
    "lose": "lost",
    "cut": "cut",
    "put": "put",
    "read": "read",
    "run": "ran",
    "leave": "left",
    "forget": "forgot",
    "win": "won",
}


_ALREADY_PAST_EN = set(_PAST_IRREGULAR_EN.values()) | {
    "went", "sent", "spent", "built", "felt", "kept", "slept", "left", "met",
}


def _to_past_english(verb_phrase):
    """Simple regular/irregular past tense helper for single English verb glosses."""
    if not verb_phrase:
        return verb_phrase
    parts = verb_phrase.split()
    head = parts[0].lower()
    if head in _PAST_IRREGULAR_EN:
        parts[0] = _PAST_IRREGULAR_EN[head]
        return " ".join(parts)
    if head in _ALREADY_PAST_EN or head.endswith("ed"):
        return verb_phrase
    if head.endswith("e"):
        parts[0] = head + "d"
    elif head.endswith("y") and len(head) > 2 and head[-2] not in "aeiou":
        parts[0] = head[:-1] + "ied"
    else:
        parts[0] = head + "ed"
    return " ".join(parts)


def _to_progressive_english(verb_phrase):
    """Simple progressive -ing helper for partial-reduplicated Pangasinan verbs."""
    if not verb_phrase:
        return verb_phrase
    text = verb_phrase.strip()
    if text.lower().startswith("to "):
        text = text[3:].strip()
    parts = text.split()
    if not parts:
        return verb_phrase
    head = parts[0].lower()
    if head.endswith("ing"):
        return text
    if head.endswith("ie"):
        parts[0] = head[:-2] + "ying"
    elif head.endswith("e") and not head.endswith("ee"):
        parts[0] = head[:-1] + "ing"
    else:
        parts[0] = head + "ing"
    return " ".join(parts)


class PangasinanToEnglishTranslator:
    """
    Context-aware rule-based Pangasinan -> English translator combining:
      - Curated grammatical marker roles (may/so/say/si/ed/na/ya/et)
      - MorphologyRuleEngine affix & clitic analysis
      - Context-sensitive preposition selection for `ed`
      - Topic-marker subject fronting & clause reordering
    """

    def __init__(self, dictionary, morphology):
        self.dictionary = dictionary
        self.morphology = morphology
        self.ed_rules = dictionary.ed_context_rules or {}

    @staticmethod
    def tokenize(text):
        # Preserve leading apostrophe tokens like `'may`, hyphenated words, and punctuation
        return re.findall(
            r"['’]?[^\W\d_]+(?:[-'’][^\W\d_]+)*|[.?!,;:]",
            text,
            flags=re.UNICODE,
        )

    def expand_contractions(self, tokens):
        expanded = []
        for tok in tokens:
            if not any(ch.isalnum() for ch in tok):
                expanded.append(tok)
                continue
            parts = self.dictionary.get_contraction(tok)
            if parts:
                expanded.extend(parts)
            else:
                expanded.append(tok)
        return expanded

    def _analyze_token(self, token):
        if not any(ch.isalnum() for ch in token):
            return {
                "surface": token,
                "norm": token,
                "pos": "PUNCT",
                "role": "punct",
                "english": token,
                "root": token,
                "tense": None,
                "voice": None,
                "clitic": None,
                "is_capitalized": False,
            }

        is_cap = token[0].isupper()
        norm = normalize_word(token)

        # 1. Grammatical markers (never print Benton prose definitions)
        marker = self.dictionary.get_marker(token)
        if marker:
            return {
                "surface": token,
                "norm": norm,
                "pos": marker.get("pos", "particle"),
                "role": marker.get("role"),
                "marker": marker,
                "english": marker.get("english_article")
                or marker.get("default_english")
                or "",
                "root": norm,
                "tense": None,
                "voice": None,
                "clitic": None,
                "is_capitalized": is_cap,
            }

        # 2. Pronouns
        pron = self.dictionary.get_pronoun(token)
        if pron:
            return {
                "surface": token,
                "norm": norm,
                "pos": "pronoun",
                "role": "pronoun",
                "pronoun": pron,
                "english": pron.get("english_subject", token),
                "root": norm,
                "tense": None,
                "voice": None,
                "clitic": None,
                "is_capitalized": is_cap,
            }

        # 3. Curated Pangasinan function words (walay, anggapoy, diman, dia, ag, la, etc.)
        fw = self.dictionary.get_function_word_pag(token)
        if fw:
            eng_list = fw.get("english", [])
            return {
                "surface": token,
                "norm": norm,
                "pos": fw.get("pos", "adverb"),
                "role": fw.get("role"),
                "english": eng_list[0] if eng_list else token,
                "english_options": eng_list,
                "root": norm,
                "tense": None,
                "voice": None,
                "clitic": None,
                "is_capitalized": is_cap,
            }

        # 4. Clean gloss override or direct lexicon entry + morphological enrichment
        clean = self.dictionary.get_clean_gloss(token)
        morph_list = self.morphology.analyze_detailed(token)

        # Prefer morphological decomposition if token is NOT directly known,
        # OR if morphology reveals a clitic (-k/-m) or inflected verb not in clean overrides
        top_morph = morph_list[0] if morph_list else None

        if clean and clean["source"] in ("clean_gloss_overrides", "function_words_pag"):
            eng_list = clean.get("english", [])
            tense = None
            voice = None
            root = norm
            if top_morph and top_morph.get("clitic_underlying") is None:
                root = top_morph["root"]
                tense = top_morph.get("tense_aspect")
                voice = top_morph.get("voice")
            return {
                "surface": token,
                "norm": norm,
                "pos": clean.get("pos", "UNKNOWN"),
                "role": None,
                "english": eng_list[0] if eng_list else token,
                "english_options": eng_list,
                "root": root,
                "tense": tense,
                "voice": voice,
                "clitic": None,
                "is_capitalized": is_cap,
            }

        # If morphology finds a valid analysis (e.g. mankalap, inasinan, asom, salik, kwartak)
        if top_morph and (not clean or clean["source"] == "lexicon_raw" or top_morph.get("clitic_underlying") in ("ko", "mo")):
            root = top_morph["root"]
            final_pos = top_morph.get("final_pos", "UNKNOWN")
            pref_pos = "verb" if "verb" in final_pos.lower() else None
            root_clean = self.dictionary.get_clean_gloss(root, preferred_pos=pref_pos)
            eng_list = root_clean["english"] if root_clean else [top_morph.get("root_meaning", root)]
            eng = eng_list[0] if eng_list else root
            tense = top_morph.get("tense_aspect")
            voice = top_morph.get("voice")
            clitic = top_morph.get("clitic_underlying")

            base_pos = "verb" if "verb" in final_pos.lower() else (
                root_clean["pos"] if root_clean else final_pos
            )
            redup = top_morph.get("reduplication")
            if base_pos == "verb" and tense == "p":
                eng = _to_past_english(eng)
            elif (
                redup in ("partial_cv", "partial_v", "partial_cvc")
                and root_clean
                and root_clean.get("pos") == "verb"
                and root_clean.get("source") != "lexicon_raw"
            ):
                eng = _to_progressive_english(eng)

            return {
                "surface": token,
                "norm": norm,
                "pos": base_pos,
                "role": "morpheme_analyzed",
                "english": eng,
                "english_options": eng_list,
                "root": root,
                "affix": top_morph.get("affix"),
                "tense": tense,
                "voice": voice,
                "clitic": clitic,
                "reduplication": redup,
                "is_capitalized": is_cap,
            }

        if clean:
            eng_list = clean.get("english", [])
            return {
                "surface": token,
                "norm": norm,
                "pos": clean.get("pos", "UNKNOWN"),
                "role": None,
                "english": eng_list[0] if eng_list else token,
                "english_options": eng_list,
                "root": norm,
                "tense": None,
                "voice": None,
                "clitic": None,
                "is_capitalized": is_cap,
            }

        # Unknown word (keep surface form, e.g. proper names like Ian, Gav, Christian)
        return {
            "surface": token,
            "norm": norm,
            "pos": "PROPN" if is_cap else "UNKNOWN",
            "role": "unknown",
            "english": token,
            "root": norm,
            "tense": None,
            "voice": None,
            "clitic": None,
            "is_capitalized": is_cap,
        }

    # --------------------------------------------------
    # Context-aware `ed` preposition selection
    # --------------------------------------------------

    def _resolve_ed(self, analyzed, ed_idx):
        """
        Choose the contextually appropriate English preposition for `ed`
        based on surrounding words (governing verb/adjective and following noun).
        Returns (preposition_str, consume_prev_para_bool).
        """
        from_roots = {normalize_orthography(w) for w in self.ed_rules.get("from_roots", [])}
        to_roots = {normalize_orthography(w) for w in self.ed_rules.get("to_roots", [])}
        of_roots = {normalize_orthography(w) for w in self.ed_rules.get("of_roots", [])}
        for_prev = {normalize_orthography(w) for w in self.ed_rules.get("for_prev_words", [])}
        at_nouns = {normalize_orthography(w) for w in self.ed_rules.get("at_nouns", [])}
        on_nouns = {normalize_orthography(w) for w in self.ed_rules.get("on_nouns", [])}
        in_nouns = {normalize_orthography(w) for w in self.ed_rules.get("in_nouns", [])}
        default_prep = self.ed_rules.get("default", "in")

        # 1. `para ed` -> "for"
        if ed_idx > 0 and normalize_orthography(analyzed[ed_idx - 1]["norm"]) in for_prev:
            return "for", True

        # 2. `ed abay na` / `ed silong ya/na` -> compound locative preposition handled by next word
        if ed_idx + 1 < len(analyzed) and analyzed[ed_idx + 1].get("role") == "locative_noun":
            return "", False

        # 3. Inspect governing predicate to the left
        for j in range(ed_idx - 1, -1, -1):
            tok = analyzed[j]
            if tok["pos"] in ("verb", "adjective") or tok.get("role") in ("existential", "existential_phrase"):
                root_ortho = normalize_orthography(tok.get("root", tok["norm"]))
                surf_ortho = normalize_orthography(tok["norm"])
                if root_ortho in from_roots or surf_ortho in from_roots:
                    return "from", False
                if root_ortho in to_roots or surf_ortho in to_roots:
                    return "to", False
                if root_ortho in of_roots or surf_ortho in of_roots:
                    return "of", False
                break

        # 4. Inspect head noun to the right
        for j in range(ed_idx + 1, len(analyzed)):
            tok = analyzed[j]
            if tok.get("role") in ("linker", "indefinite_article") or tok["pos"] in ("adjective", "numeral"):
                continue
            noun_ortho = normalize_orthography(tok.get("root", tok["norm"]))
            if noun_ortho in on_nouns:
                return "on", False
            if noun_ortho in at_nouns:
                return "at", False
            if noun_ortho in in_nouns:
                return "in", False
            if tok["pos"] == "pronoun":
                return "to", False
            break

        return default_prep, False

    # --------------------------------------------------
    # Phrase rendering helpers
    # --------------------------------------------------

    def _render_pronoun(self, tok, slot="subject"):
        pron = tok.get("pronoun", {})
        if slot == "possessive":
            return pron.get("english_possessive", tok["english"])
        if slot == "object":
            return pron.get("english_object", tok["english"])
        return pron.get("english_subject", tok["english"])

    def _render_np(self, tokens, article=""):
        """
        Render a Pangasinan noun phrase to English:
          - strips `ya`/`a` linkers
          - handles clitic possessives (`asom` -> `your dog`, `salik` -> `my feet`)
          - reorders post-nominal possessive pronouns (`abong mo` -> `your house`)
          - translates `na` / `nen` attribution (`agos na danum` -> `current of water`)
        """
        if not tokens:
            return ""

        words = []
        has_determiner = False
        i = 0
        while i < len(tokens):
            tok = tokens[i]
            role = tok.get("role")

            if role in ("linker", "discourse_particle"):
                i += 1
                continue

            if role == "indefinite_article":
                words.append("a")
                has_determiner = True
                i += 1
                continue

            if role == "demonstrative":
                words.append(tok["english"])
                has_determiner = True
                i += 1
                continue

            if role == "attribution_marker":
                words.append("of")
                i += 1
                continue

            if role == "personal_non_topic_marker":
                words.append("of")
                i += 1
                continue

            # Noun followed by possessive pronoun: `abong mo` -> `your house`
            if (
                tok["pos"] in ("noun", "UNKNOWN")
                and i + 1 < len(tokens)
                and tokens[i + 1].get("role") == "pronoun"
                and tokens[i + 1]["pronoun"].get("case") == "ergative"
            ):
                poss = self._render_pronoun(tokens[i + 1], slot="possessive")
                words.append(poss)
                words.append(tok["english"])
                has_determiner = True
                i += 2
                continue

            # Clitic possessive attached to noun (`asom` = `aso` + `-m` -> `your dog`)
            if tok.get("clitic") in ("ko", "mo"):
                poss = "my" if tok["clitic"] == "ko" else "your"
                words.append(poss)
                words.append(tok["english"])
                has_determiner = True
                i += 1
                continue

            if role == "pronoun":
                words.append(self._render_pronoun(tok, slot="object"))
                has_determiner = True
                i += 1
                continue

            words.append(tok["english"])
            i += 1

        # Prepend article ("the" / "this" / "that") if requested and no possessive/determiner already present
        if article and not has_determiner and words:
            if not (len(tokens) == 1 and tokens[0]["pos"] == "PROPN"):
                words.insert(0, article)

        return " ".join(w for w in words if w)

    def _render_tail(self, all_tokens, start_idx, end_idx=None):
        """Render trailing PPs (`ed ...`, `para ed ...`), objects (`na ...`), and adverbs."""
        if end_idx is None:
            end_idx = len(all_tokens)

        out = []
        i = start_idx
        while i < end_idx:
            tok = all_tokens[i]
            role = tok.get("role")

            if role in ("linker", "discourse_particle", "personal_topic_marker"):
                i += 1
                continue

            # Skip `para` when directly followed by `ed` (`_resolve_ed` emits `"for"`)
            if (
                role == "benefactive"
                and i + 1 < end_idx
                and all_tokens[i + 1].get("role") == "oblique_marker"
            ):
                i += 1
                continue

            if role == "oblique_marker":
                prep, _ = self._resolve_ed(all_tokens, i)
                # Gather PP object tokens until next preposition/conjunction/topic marker
                j = i + 1
                if j < end_idx and all_tokens[j].get("role") == "locative_noun":
                    loc_word = all_tokens[j]["english"]
                    j += 1
                    if j < end_idx and all_tokens[j].get("role") in ("attribution_marker", "linker"):
                        j += 1
                    obj_start = j
                    while j < end_idx and all_tokens[j].get("role") not in (
                        "oblique_marker", "conditional", "purpose", "benefactive"
                    ) and all_tokens[j]["pos"] != "PUNCT":
                        j += 1
                    obj_str = self._render_np(all_tokens[obj_start:j], article="the")
                    out.append(f"{loc_word} {obj_str}".strip())
                    i = j
                    continue

                obj_start = j
                while j < end_idx and all_tokens[j].get("role") not in (
                    "oblique_marker", "conditional", "purpose", "benefactive", "time"
                ) and all_tokens[j]["pos"] != "PUNCT":
                    j += 1
                obj_tokens = all_tokens[obj_start:j]
                # Use `"the"` before singular common nouns except bare idioms like `sea`, `fish`
                article = ""
                if obj_tokens and len(obj_tokens) == 1 and obj_tokens[0]["pos"] == "noun":
                    if obj_tokens[0]["english"] not in ("sea", "fish"):
                        article = "the"
                obj_str = self._render_np(obj_tokens, article=article)
                if prep and obj_str:
                    out.append(f"{prep} {obj_str}")
                elif prep:
                    out.append(prep)
                elif obj_str:
                    out.append(obj_str)
                i = j
                continue

            if role == "attribution_marker":
                # After a verb (`mankalap na sira`), `na` marks an indefinite direct object (omit `"of"`)
                prev_is_verb = i > 0 and all_tokens[i - 1]["pos"] == "verb"
                if not prev_is_verb:
                    out.append("of")
                i += 1
                continue

            if role == "pronoun":
                out.append(self._render_pronoun(tok, slot="object"))
                i += 1
                continue

            if tok.get("clitic") in ("ko", "mo"):
                poss = "my" if tok["clitic"] == "ko" else "your"
                out.append(f"{poss} {tok['english']}")
                i += 1
                continue

            out.append(tok["english"])
            i += 1

        return " ".join(w for w in out if w)

    # --------------------------------------------------
    # Main clause-level translation pipeline
    # --------------------------------------------------

    def translate_detailed(self, text):
        raw_tokens = self.tokenize(text)
        if not raw_tokens:
            return {"input": text, "translation": "", "rule_applied": "empty", "tokens": []}

        # Separate trailing sentence punctuation
        trailing_punct = ""
        if raw_tokens and not any(ch.isalnum() for ch in raw_tokens[-1]):
            trailing_punct = raw_tokens[-1]
            raw_tokens = raw_tokens[:-1]

        tokens = self.expand_contractions(raw_tokens)
        analyzed = [self._analyze_token(tok) for tok in tokens]

        translation, rule_name = self._apply_clause_rules(analyzed)
        translation = re.sub(r"\s+", " ", translation).strip()
        if translation:
            translation = translation[0].upper() + translation[1:]
        if trailing_punct:
            translation += trailing_punct

        return {
            "input": text,
            "translation": translation,
            "rule_applied": rule_name,
            "tokens": analyzed,
        }

    def translate(self, text):
        return self.translate_detailed(text)["translation"]

    def _find_first_role(self, analyzed, roles, start=0):
        for i in range(start, len(analyzed)):
            if analyzed[i].get("role") in roles:
                return i
        return None

    def _split_np_and_tail(self, analyzed, start_idx):
        """Split a topic NP starting at `start_idx` from any following PP/adverbial tail."""
        j = start_idx
        while j < len(analyzed):
            role = analyzed[j].get("role")
            if role in (
                "oblique_marker",
                "benefactive",
                "conditional",
                "purpose",
                "time",
                "locative",
                "topic_predicate_linker",
            ):
                break
            j += 1
        return analyzed[start_idx:j], j

    def _apply_clause_rules(self, analyzed):
        if not analyzed:
            return "", "empty"

        # ------------------------------------------------------------------
        # RULE 1: Existential (`Walay NP [PP/Loc]` or `Anggapoy NP [PP/Loc]`)
        # ------------------------------------------------------------------
        first_role = analyzed[0].get("role")
        if first_role in ("existential_phrase", "negative_existential_phrase"):
            is_neg = first_role == "negative_existential_phrase"
            np_tokens, tail_idx = self._split_np_and_tail(analyzed, 1)

            # Possessive existential: `Walay sakit ko` -> `I have ...`
            if (
                not is_neg
                and len(np_tokens) >= 2
                and np_tokens[-1].get("role") == "pronoun"
                and np_tokens[-1]["pronoun"].get("case") == "ergative"
            ):
                subj = self._render_pronoun(np_tokens[-1], slot="subject")
                obj = self._render_np(np_tokens[:-1])
                tail = self._render_tail(analyzed, tail_idx)
                return f"{subj} have {obj} {tail}".strip(), "existential_possessive"

            # Plural vs singular existential (`táo`/`people`, `orang`/`shrimp`)
            is_plural = any(t["english"] in ("people", "shrimp", "fish", "ants") for t in np_tokens)
            if is_neg:
                head = "there is no"
                np_str = self._render_np(np_tokens)
            else:
                head = "there are" if is_plural else "there is"
                article = "" if is_plural else "a"
                np_str = self._render_np(np_tokens, article=article)

            tail = self._render_tail(analyzed, tail_idx)
            return f"{head} {np_str} {tail}".strip(), "existential_walay"

        # ------------------------------------------------------------------
        # RULE 2: Topic-Fronted `Say X et Y` (`Say talabá et walad danum`)
        # ------------------------------------------------------------------
        et_idx = self._find_first_role(analyzed, {"topic_predicate_linker"})
        if et_idx is not None and et_idx > 0:
            subj_start = 1 if analyzed[0].get("role") in _TOPIC_ROLES else 0
            subj_article = analyzed[0]["marker"].get("english_article", "the") if subj_start == 1 else ""
            subj_str = self._render_np(analyzed[subj_start:et_idx], article=subj_article)

            pred_tokens = analyzed[et_idx + 1:]
            # Locative copula: `Say X et walá ed Y` -> `The X is in/beside Y`
            if pred_tokens and pred_tokens[0].get("role") == "existential":
                rest_str = self._render_tail(analyzed, et_idx + 2)
                return f"{subj_str} is {rest_str}".strip(), "topic_fronted_locative_copula"

            rest_str = self._render_tail(analyzed, et_idx + 1)
            return f"{subj_str} is {rest_str}".strip(), "topic_fronted_equational"

        # ------------------------------------------------------------------
        # RULE 3: Predicate-Initial + Topic Marker (`may` / `amay` / `so` / `si` / `yay` / `tay`)
        # ------------------------------------------------------------------
        topic_idx = self._find_first_role(analyzed, _TOPIC_ROLES, start=1)
        if topic_idx is not None and topic_idx + 1 < len(analyzed):
            pred_tokens = analyzed[:topic_idx]
            marker_info = analyzed[topic_idx].get("marker", {})
            topic_article = marker_info.get("english_article", "the")
            is_plural_topic = analyzed[topic_idx].get("role") == "plural_topic_marker"

            topic_np, tail_idx = self._split_np_and_tail(analyzed, topic_idx + 1)
            topic_str = self._render_np(topic_np, article=topic_article)
            tail_str = self._render_tail(analyzed, tail_idx)

            # 3a. Quantifier existential: `Dakel so too` -> `There are many people`
            if len(pred_tokens) == 1 and pred_tokens[0].get("role") == "quantifier":
                bare_topic = self._render_np(topic_np, article="")
                return f"there are {pred_tokens[0]['english']} {bare_topic} {tail_str}".strip(), "quantifier_existential"

            # 3b. Verb + Ergative Actor Pronoun + Topic Marker (`Inekal da may tontonan`, `Inasinan da so sira`)
            if (
                len(pred_tokens) >= 2
                and pred_tokens[0]["pos"] == "verb"
                and pred_tokens[1].get("role") == "pronoun"
            ):
                actor = self._render_pronoun(pred_tokens[1], slot="subject")
                verb = pred_tokens[0]["english"]
                extra_pred = " ".join(
                    t["english"] for t in pred_tokens[2:] if t.get("role") not in ("linker", "attribution_marker")
                )
                return f"{actor} {verb} {extra_pred} {topic_str} {tail_str}".strip(), "object_focus_topic_marker"

            # 3c. Adjective / State Predicate + Topic Marker (`Ambetel so danom`, `Naksit may iknol`, `Marakep 'may talabá`)
            if pred_tokens[0]["pos"] == "adjective" or pred_tokens[0]["norm"] in ("naksit", "apoter", "aputer", "tinapa"):
                is_past_state = (
                    pred_tokens[0].get("tense") == "p"
                    or pred_tokens[0]["norm"] in ("naksit", "apoter", "aputer")
                )
                if is_plural_topic:
                    copula = "were" if is_past_state else "are"
                else:
                    copula = "was" if is_past_state else "is"
                pred_str = " ".join(
                    t["english"] for t in pred_tokens if t.get("role") != "linker"
                )
                return f"{topic_str} {copula} {pred_str} {tail_str}".strip(), "adjective_topic_marker"

            # 3d. Intransitive / Active Verb (+ Object) + Topic Marker (`Maplag may baso`, `Mankalap na sira so lalaki`)
            if pred_tokens[0]["pos"] == "verb":
                pred_str = self._render_tail(analyzed, 0, topic_idx)
                return f"{topic_str} {pred_str} {tail_str}".strip(), "verb_topic_marker"

        # ------------------------------------------------------------------
        # RULE 4: Predicate + Subject Pronoun (`Nanlapo ak ed baybay`, `Mankalap ira ed dayat`, `Inter ko la ed sika`)
        # ------------------------------------------------------------------
        if (
            len(analyzed) >= 2
            and analyzed[0]["pos"] in ("verb", "adjective")
            and analyzed[1].get("role") == "pronoun"
        ):
            subj = self._render_pronoun(analyzed[1], slot="subject")
            pred = analyzed[0]["english"]
            tail = self._render_tail(analyzed, 2)

            if analyzed[0]["pos"] == "adjective":
                copula = "am" if subj == "I" else ("are" if subj in ("you", "we", "they") else "is")
                return f"{subj} {copula} {pred} {tail}".strip(), "adjective_pronoun_clause"

            return f"{subj} {pred} {tail}".strip(), "verb_pronoun_clause"

        # ------------------------------------------------------------------
        # RULE 5: Phrase-level contextual fallback (handles `ed`, linkers, possessives)
        # ------------------------------------------------------------------
        # Handle `Adj + ya/a + N` cleanly (`Masantos ya labi` -> `Good evening`)
        if (
            len(analyzed) == 3
            and analyzed[1].get("role") == "linker"
        ):
            return f"{analyzed[0]['english']} {analyzed[2]['english']}".strip(), "linker_phrase"

        fallback = self._render_tail(analyzed, 0)
        return fallback, "contextual_phrase_fallback"
