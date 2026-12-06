import re


_EN_CONTRACTIONS = {
    "there's": ["there", "is"],
    "there're": ["there", "are"],
    "don't": ["do", "not"],
    "doesn't": ["does", "not"],
    "didn't": ["did", "not"],
    "can't": ["can", "not"],
    "cannot": ["can", "not"],
    "couldn't": ["could", "not"],
    "isn't": ["is", "not"],
    "aren't": ["are", "not"],
    "wasn't": ["was", "not"],
    "weren't": ["were", "not"],
    "i'm": ["i", "am"],
    "you're": ["you", "are"],
    "we're": ["we", "are"],
    "they're": ["they", "are"],
    "he's": ["he", "is"],
    "she's": ["she", "is"],
    "it's": ["it", "is"],
    "won't": ["will", "not"],
}

_SUBJECT_PRONOUNS = {"i", "you", "he", "she", "it", "we", "they"}
_POSSESSIVE_DETS = {"my", "your", "his", "her", "our", "their"}
_BE_FORMS = {"am", "is", "are", "was", "were"}
_DO_FORMS = {"do", "does", "did"}
_HAVE_FORMS = {"have", "has", "had"}
_MODAL_FORMS = {"can", "could", "will", "would", "may", "might", "must", "should"}
_PREPOSITIONS = {"in", "on", "at", "to", "for", "from", "beside", "under", "with", "of"}
_LOCATIVE_ADVERBS = {"here", "there"}
_TIME_ADVERBS = {"today", "now", "yesterday", "tomorrow", "later", "already", "always", "again"}

# Multi-word English expressions resolved before single-word translation
_MULTIWORD_EN_TO_PAG = {
    "over there": "dimán",
    "lift net": "salambáw",
    "water current": "ágos na danúm",
    "go home": "sempet",
    "thank you": "salamat",
    "how much": "sampiga",
    "a lot of": "dakel a",
    "in front of": "ed arap na",
    "middle of": "ed pegley na",
    "right now": "nátan",
}

# Irregular English verb forms -> (lemma, tense)
_IRREGULAR_EN_VERBS = {
    "ate": ("eat", "past"),
    "eaten": ("eat", "past"),
    "went": ("go", "past"),
    "gone": ("go", "past"),
    "came": ("come", "past"),
    "got": ("get", "past"),
    "gotten": ("get", "past"),
    "made": ("make", "past"),
    "did": ("do", "past"),
    "done": ("do", "past"),
    "gave": ("give", "past"),
    "given": ("give", "past"),
    "caught": ("catch", "past"),
    "saw": ("see", "past"),
    "seen": ("see", "past"),
    "bought": ("buy", "past"),
    "sold": ("sell", "past"),
    "swam": ("swim", "past"),
    "rode": ("ride", "past"),
    "fell": ("fall", "past"),
    "fallen": ("fall", "past"),
    "paid": ("pay", "past"),
    "knew": ("know", "past"),
    "left": ("leave", "past"),
    "forgot": ("forget", "past"),
    "won": ("win", "past"),
    "lost": ("lose", "past"),
    "ran": ("run", "past"),
    "had": ("have", "past"),
}

_IRREGULAR_EN_PLURALS = {
    "people": "people",
    "men": "man",
    "women": "woman",
    "children": "child",
    "feet": "foot",
    "fish": "fish",
    "shrimp": "shrimp",
}


class EnglishToPangasinanTranslator:
    """
    Context-aware rule-based English -> Pangasinan translator combining:
      - Normalized POS-aware reverse lexicon index (stripping 'to ' & parentheticals)
      - Curated EN -> PAG function words (fixing 'there', 'can', 'in', 'that', etc.)
      - Sentence-level construction rules (existential 'there is/are' -> walay,
        locative copula 'Say X et walad Y', adjectival copula drop,
        auxiliary 'do/be/can' handling, and possessive existential)
      - Morphological verb & clitic synthesis via MorphologyRuleEngine
    """

    def __init__(self, dictionary, morphology):
        self.dictionary = dictionary
        self.morphology = morphology

    @staticmethod
    def tokenize(text):
        return re.findall(
            r"[A-Za-z]+(?:['’][A-Za-z]+)*|[0-9]+|[.?!,;:]",
            text,
        )

    def _expand_contractions(self, tokens):
        expanded = []
        for tok in tokens:
            low = tok.replace("’", "'").lower()
            if low in _EN_CONTRACTIONS:
                expanded.extend(_EN_CONTRACTIONS[low])
            else:
                expanded.append(low)
        return expanded

    # --------------------------------------------------
    # Lightweight English lemmatization & lookup
    # --------------------------------------------------

    def _lemmatize_verb(self, word):
        """Return (lemma, tense, aspect) where tense is 'past'|'non-past' and aspect is 'simple'|'progressive'."""
        w = word.lower()
        if w in _IRREGULAR_EN_VERBS:
            lemma, tense = _IRREGULAR_EN_VERBS[w]
            return lemma, tense, "simple"

        # Direct verb match first
        if self.dictionary.lookup_english(w, pos="verb", exact_pos=True):
            return w, "non-past", "simple"

        # Progressive -ing
        if w.endswith("ing") and len(w) > 4:
            base = w[:-3]
            for cand in (base, base + "e", base[:-1] if len(base) > 2 and base[-1] == base[-2] else ""):
                if cand and self.dictionary.lookup_english(cand, pos="verb", exact_pos=True):
                    return cand, "non-past", "progressive"
            return base, "non-past", "progressive"

        # Past -ed
        if w.endswith("ed") and len(w) > 3:
            candidates = []
            if w.endswith("ied"):
                candidates.append(w[:-3] + "y")
            candidates.extend([w[:-2], w[:-1]])
            if len(w) > 4 and w[-3] == w[-4]:
                candidates.append(w[:-3])
            for cand in candidates:
                if cand and self.dictionary.lookup_english(cand, pos="verb", exact_pos=True):
                    return cand, "past", "simple"
            return w[:-2], "past", "simple"

        # 3rd-person singular -s / -es
        if w.endswith("ies") and len(w) > 4:
            cand = w[:-3] + "y"
            if self.dictionary.lookup_english(cand, pos="verb", exact_pos=True):
                return cand, "non-past", "simple"
        if w.endswith("es") and len(w) > 3:
            for cand in (w[:-2], w[:-1]):
                if self.dictionary.lookup_english(cand, pos="verb", exact_pos=True):
                    return cand, "non-past", "simple"
        if w.endswith("s") and len(w) > 3:
            cand = w[:-1]
            if self.dictionary.lookup_english(cand, pos="verb", exact_pos=True):
                return cand, "non-past", "simple"

        return w, "non-past", "simple"

    def _lemmatize_noun(self, word):
        w = word.lower()
        if w in _IRREGULAR_EN_PLURALS:
            return _IRREGULAR_EN_PLURALS[w]
        if self.dictionary.lookup_english(w, pos="noun", exact_pos=True):
            return w
        if w.endswith("ies") and len(w) > 4:
            cand = w[:-3] + "y"
            if self.dictionary.lookup_english(cand, pos="noun", exact_pos=True):
                return cand
        if w.endswith("es") and len(w) > 3:
            for cand in (w[:-2], w[:-1]):
                if self.dictionary.lookup_english(cand, pos="noun", exact_pos=True):
                    return cand
        if w.endswith("s") and len(w) > 3:
            cand = w[:-1]
            if self.dictionary.lookup_english(cand, pos="noun", exact_pos=True):
                return cand
        return w

    def _lookup_word(self, word, pos=None):
        """Return best Pangasinan candidate dict or None."""
        w = word.lower()
        hits = self.dictionary.lookup_english(w, pos=pos)
        if hits:
            return hits[0]
        if pos == "noun":
            lemma = self._lemmatize_noun(w)
            if lemma != w:
                hits = self.dictionary.lookup_english(lemma, pos="noun")
                if hits:
                    return hits[0]
        elif pos == "verb":
            lemma, _, _ = self._lemmatize_verb(w)
            if lemma != w:
                hits = self.dictionary.lookup_english(lemma, pos="verb")
                if hits:
                    return hits[0]
        elif pos is None:
            lemma_n = self._lemmatize_noun(w)
            if lemma_n != w:
                hits = self.dictionary.lookup_english(lemma_n)
                if hits:
                    return hits[0]
        return None

    def _is_adjective(self, word):
        return bool(self.dictionary.lookup_english(word, pos="adjective", exact_pos=True))

    def _is_noun(self, word):
        lemma = self._lemmatize_noun(word)
        return bool(
            self.dictionary.lookup_english(word, pos="noun", exact_pos=True)
            or self.dictionary.lookup_english(lemma, pos="noun", exact_pos=True)
        )

    def _pronoun_form(self, eng_pron, case="nominative"):
        fw = self.dictionary.en_to_pag_function_words.get(eng_pron.lower(), {})
        if case == "ergative":
            return fw.get("ergative") or fw.get("determiner") or fw.get("pronoun", eng_pron)
        if case == "oblique":
            return fw.get("oblique") or fw.get("pronoun", eng_pron)
        return fw.get("pronoun", eng_pron)

    # --------------------------------------------------
    # Phrase translation helpers
    # --------------------------------------------------

    def _consume_multiword(self, tokens, idx):
        """Check longest multi-word English phrase starting at `idx`."""
        for length in (3, 2):
            if idx + length <= len(tokens):
                span = " ".join(tokens[idx:idx + length])
                if span in _MULTIWORD_EN_TO_PAG:
                    return _MULTIWORD_EN_TO_PAG[span], length
        return None, 0

    def _translate_np(self, tokens, drop_articles=True):
        """
        Translate an English noun phrase into Pangasinan:
          - drops English articles when requested
          - handles multi-word NPs (`lift net` -> `salambáw`, `water current` -> `ágos na danúm`)
          - links `Adj + Noun` with `ya` (`clean water` -> `malínis ya danúm`)
          - moves possessives post-nominally (`my dog` -> `asó ko` or clitic `asok`)
        """
        if not tokens:
            return ""

        possessive = None
        demonstrative = None
        cleaned = list(tokens)

        if cleaned and cleaned[0] in ("the", "a", "an") and drop_articles:
            cleaned = cleaned[1:]
        elif cleaned and cleaned[0] in _POSSESSIVE_DETS:
            possessive = self._pronoun_form(cleaned[0], case="ergative")
            cleaned = cleaned[1:]
        elif cleaned and cleaned[0] in ("this", "that"):
            demonstrative = "yay" if cleaned[0] == "this" else "itan"
            cleaned = cleaned[1:]

        if not cleaned:
            return demonstrative or ""

        # Check full NP as multi-word expression first
        joined = " ".join(cleaned)
        if joined in _MULTIWORD_EN_TO_PAG:
            base_np = _MULTIWORD_EN_TO_PAG[joined]
        else:
            out = []
            i = 0
            while i < len(cleaned):
                mw, span_len = self._consume_multiword(cleaned, i)
                if mw:
                    out.append(mw)
                    i += span_len
                    continue

                w = cleaned[i]
                if w in ("the", "a", "an") and drop_articles:
                    i += 1
                    continue

                # Adjective + Noun -> Adj + ya + Noun
                if (
                    i + 1 < len(cleaned)
                    and self._is_adjective(w)
                    and not self._is_adjective(cleaned[i + 1])
                ):
                    adj_hit = self._lookup_word(w, pos="adjective")
                    out.append(adj_hit["pangasinan"] if adj_hit else w)
                    out.append("ya")
                    i += 1
                    continue

                # Noun of Noun -> Noun + na + Noun
                if w == "of":
                    out.append("na")
                    i += 1
                    continue

                hit = self._lookup_word(w, pos="noun") or self._lookup_word(w)
                out.append(hit["pangasinan"] if hit else w)
                i += 1

            base_np = " ".join(out)

        if demonstrative:
            base_np = f"{demonstrative} {base_np}"
        if possessive:
            base_np = f"{base_np} {possessive}"
        return base_np.strip()

    def _translate_pp_or_tail(self, tokens, notes):
        """Translate trailing prepositional phrases and locative/time adverbs."""
        if not tokens:
            return ""

        out = []
        i = 0
        while i < len(tokens):
            mw, span_len = self._consume_multiword(tokens, i)
            if mw:
                out.append(mw)
                i += span_len
                continue

            w = tokens[i]
            if w in _LOCATIVE_ADVERBS:
                hit = self._lookup_word(w, pos="adverb")
                out.append(hit["pangasinan"] if hit else w)
                i += 1
                continue

            if w in _TIME_ADVERBS:
                hit = self._lookup_word(w, pos="adverb")
                out.append(hit["pangasinan"] if hit else w)
                i += 1
                continue

            if w in _PREPOSITIONS:
                prep_hit = self._lookup_word(w, pos="preposition")
                prep_pag = prep_hit["pangasinan"] if prep_hit else "ed"
                if prep_hit and prep_hit.get("needs_native_verification"):
                    notes.append(f"Preposition '{w}' -> '{prep_pag}' needs native-speaker verification.")

                # Collect PP object up to next preposition or time/locative adverb
                j = i + 1
                while j < len(tokens) and tokens[j] not in _PREPOSITIONS and tokens[j] not in _TIME_ADVERBS:
                    j += 1
                obj_pag = self._translate_np(tokens[i + 1:j], drop_articles=True)
                out.append(f"{prep_pag} {obj_pag}".strip())
                i = j
                continue

            hit = self._lookup_word(w)
            out.append(hit["pangasinan"] if hit else w)
            i += 1

        return " ".join(part for part in out if part)

    def _find_first_prep_or_adv(self, tokens, start=0):
        for i in range(start, len(tokens)):
            if tokens[i] in _PREPOSITIONS or tokens[i] in _LOCATIVE_ADVERBS or tokens[i] in _TIME_ADVERBS:
                return i
            if i + 1 < len(tokens) and f"{tokens[i]} {tokens[i + 1]}" in ("over there", "right now"):
                return i
        return len(tokens)

    # --------------------------------------------------
    # Main translation pipeline
    # --------------------------------------------------

    def translate_detailed(self, text):
        raw_tokens = self.tokenize(text)
        if not raw_tokens:
            return {
                "input": text,
                "translation": "",
                "rule_applied": "empty",
                "aspect": "simple",
                "needs_native_verification": False,
                "notes": [],
            }

        trailing_punct = ""
        if raw_tokens and not any(ch.isalnum() for ch in raw_tokens[-1]):
            trailing_punct = raw_tokens[-1]
            raw_tokens = raw_tokens[:-1]

        tokens = self._expand_contractions(raw_tokens)
        notes = []

        translation, rule_name, needs_verification, aspect = self._apply_construction_rules(
            tokens, notes, is_question=(trailing_punct == "?")
        )

        translation = re.sub(r"\s+", " ", translation).strip()
        if translation:
            translation = translation[0].upper() + translation[1:]
        if trailing_punct:
            translation += trailing_punct

        return {
            "input": text,
            "translation": translation,
            "rule_applied": rule_name,
            "aspect": aspect,
            "needs_native_verification": needs_verification or bool(notes),
            "notes": notes,
        }

    def translate(self, text):
        return self.translate_detailed(text)["translation"]

    def _translate_object_and_tail(self, obj_tokens, tail_tokens, verb_lemma, notes):
        """Translate direct object (`so`/`na`) and prepositional/adverbial tail."""
        obj_pag = ""
        if obj_tokens:
            if obj_tokens[0] in ("the", "this", "that"):
                obj_np = self._translate_np(obj_tokens, drop_articles=True)
                obj_pag = f"so {obj_np}"
            else:
                obj_np = self._translate_np(obj_tokens, drop_articles=True)
                obj_pag = f"na {obj_np}"

        # Source verbs (`lapu`/`lapo` = "come from") take `ed` directly instead of repeating `manlapu ed`
        if (
            tail_tokens
            and tail_tokens[0] == "from"
            and verb_lemma == "come"
        ):
            tail_pag = f"ed {self._translate_np(tail_tokens[1:], drop_articles=True)}".strip()
        else:
            tail_pag = self._translate_pp_or_tail(tail_tokens, notes)

        return obj_pag, tail_pag

    def _apply_construction_rules(self, tokens, notes, is_question=False):
        if not tokens:
            return "", "empty", False, "simple"

        # ------------------------------------------------------------------
        # RULE 1: Existential `There is/are [no] NP [PP/Loc]` -> `walay` / `añggapóy`
        # (Fixes the 'there' -> 'diman' contextual WSD failure!)
        # ------------------------------------------------------------------
        if len(tokens) >= 3 and tokens[0] == "there" and tokens[1] in _BE_FORMS:
            idx = 2
            is_neg = False
            if idx < len(tokens) and tokens[idx] in ("no", "not"):
                is_neg = True
                idx += 1
                if idx < len(tokens) and tokens[idx] == "any":
                    idx += 1

            tail_idx = self._find_first_prep_or_adv(tokens, start=idx)
            np_pag = self._translate_np(tokens[idx:tail_idx], drop_articles=True)
            tail_pag = self._translate_pp_or_tail(tokens[tail_idx:], notes)

            if is_neg:
                exist_word, _ = self.morphology.attach_clitic("añggapó", "-y")
            else:
                exist_word, _ = self.morphology.attach_clitic("walá", "-y")

            return f"{exist_word} {np_pag} {tail_pag}".strip(), "existential_there_to_walay", False, "simple"

        # ------------------------------------------------------------------
        # RULE 2: Possessive `Subj have/has [no] NP` -> `Walay NP + possessor`
        # ------------------------------------------------------------------
        if (
            len(tokens) >= 3
            and tokens[0] in _SUBJECT_PRONOUNS
            and tokens[1] in _HAVE_FORMS
        ):
            idx = 2
            is_neg = False
            if idx < len(tokens) and tokens[idx] == "no":
                is_neg = True
                idx += 1

            np_tokens = tokens[idx:]
            np_pag = self._translate_np(np_tokens, drop_articles=True)
            poss_pron = self._pronoun_form(tokens[0], case="ergative")

            # Attach vowel-final clitic (-k for ko, -m for mo) when NP is a single vowel-final word
            np_words = np_pag.split()
            if len(np_words) == 1 and poss_pron in ("ko", "mo"):
                clitic = "-k" if poss_pron == "ko" else "-m"
                attached, ok = self.morphology.attach_clitic(np_words[0], clitic)
                np_with_poss = attached if ok else f"{np_pag} {poss_pron}"
            else:
                np_with_poss = f"{np_pag} {poss_pron}"

            exist_word, _ = self.morphology.attach_clitic("añggapó" if is_neg else "walá", "-y")
            notes.append("Possessive existential construction; verify clitic/possessor placement with a native speaker.")
            return f"{exist_word} {np_with_poss}".strip(), "possessive_have_to_walay", True, "simple"

        # ------------------------------------------------------------------
        # RULE 3 & 4: Copular `Subj + be + ...`
        #   - Progressive `Subj + be + V-ing ...` -> falls through to Rule 5!
        #   - Locative `Subj + be + in/at/on/beside/under/here/there ...` -> `Say X et walad Y`
        #   - Adjectival `Subj + be + [not] Adj [Time/PP]` -> `Adj + so + X` / `Adj + Pron`
        # ------------------------------------------------------------------
        be_idx = next((i for i, t in enumerate(tokens) if t in _BE_FORMS), None)
        if be_idx is not None and be_idx > 0 and be_idx + 1 < len(tokens):
            subj_tokens = tokens[:be_idx]
            rest = tokens[be_idx + 1:]

            # Check if `rest` starts with a progressive verb (`catching`, `riding`, `reading`, `going`)
            is_progressive = False
            if rest and rest[0].endswith("ing") and len(rest[0]) > 4:
                lemma_prog, _, asp_prog = self._lemmatize_verb(rest[0])
                if rest[0] == "going" and len(rest) > 1 and rest[1] == "home":
                    lemma_prog, asp_prog = "go home", "progressive"
                is_progressive = bool(
                    asp_prog == "progressive"
                    and self.dictionary.lookup_english(lemma_prog, pos="verb", exact_pos=True)
                )

            if not is_progressive:
                is_neg = False
                if rest and rest[0] == "not":
                    is_neg = True
                    rest = rest[1:]

                # 3. Locative copula: `The oyster is in the water` -> `Say talabá et walad danúm`
                if rest and (rest[0] in _PREPOSITIONS or rest[0] in _LOCATIVE_ADVERBS):
                    subj_is_pron = len(subj_tokens) == 1 and subj_tokens[0] in _SUBJECT_PRONOUNS
                    if rest[0] in ("in", "on", "at"):
                        loc_pag = self._translate_np(rest[1:], drop_articles=True)
                        pred_pag = f"walad {loc_pag}".strip()
                    elif rest[0] == "beside":
                        loc_pag = self._translate_np(rest[1:], drop_articles=True)
                        pred_pag = f"walad abay na {loc_pag}".strip()
                    elif rest[0] == "under":
                        loc_pag = self._translate_np(rest[1:], drop_articles=True)
                        pred_pag = f"walad silong na {loc_pag}".strip()
                    else:
                        loc_pag = self._translate_pp_or_tail(rest, notes)
                        pred_pag = f"walá {loc_pag}".strip()

                    if subj_is_pron:
                        pron_pag = self._pronoun_form(subj_tokens[0], case="nominative")
                        return f"{pred_pag} {pron_pag}".strip(), "locative_copula_pronoun", False, "simple"

                    subj_pag = self._translate_np(subj_tokens, drop_articles=True)
                    neg_prefix = "ag " if is_neg else ""
                    return f"say {subj_pag} et {neg_prefix}{pred_pag}".strip(), "locative_copula_say_et_walad", False, "simple"

                # 4. Adjectival copula: `The wind is strong today` -> `Mabiskeg so dágem natan`
                if rest and self._is_adjective(rest[0]):
                    adj_hit = self._lookup_word(rest[0], pos="adjective")
                    adj_pag = adj_hit["pangasinan"] if adj_hit else rest[0]
                    tail_pag = self._translate_pp_or_tail(rest[1:], notes)
                    neg_prefix = "aliwan " if is_neg else ""

                    if len(subj_tokens) == 1 and subj_tokens[0] in _SUBJECT_PRONOUNS:
                        pron_pag = self._pronoun_form(subj_tokens[0], case="nominative")
                        return f"{neg_prefix}{adj_pag} {pron_pag} {tail_pag}".strip(), "adjectival_copula_pronoun", False, "simple"

                    subj_pag = self._translate_np(subj_tokens, drop_articles=True)
                    return f"{neg_prefix}{adj_pag} so {subj_pag} {tail_pag}".strip(), "adjectival_copula_drop_be", False, "simple"

        # ------------------------------------------------------------------
        # RULE 5: Verbal Clause (Do-support, Modals like `can`, Progressive `be + V-ing`, Simple Verbs)
        # ------------------------------------------------------------------
        verbal_result = self._try_verbal_clause(tokens, notes, is_question=is_question)
        if verbal_result is not None:
            return verbal_result

        # ------------------------------------------------------------------
        # RULE 5b: Bare Progressive Verb Phrase (`Reading a book`, `Laughing`)
        # ------------------------------------------------------------------
        if tokens[0].endswith("ing") and len(tokens[0]) > 4:
            if tokens[0] == "going" and len(tokens) > 1 and tokens[1] == "home":
                v_lemma, v_aspect, start_idx = "go home", "progressive", 2
            else:
                v_lemma, _, v_aspect = self._lemmatize_verb(tokens[0])
                start_idx = 1

            if v_aspect == "progressive":
                verb_hit = self.dictionary.lookup_english(v_lemma, pos="verb", exact_pos=True)
                if verb_hit:
                    chosen_verb = verb_hit[0]
                    verb_root = chosen_verb["pangasinan"]
                    verb_form = chosen_verb.get("form", "base")
                    if verb_form and verb_form not in ("base", "unknown"):
                        verb_surface = self.morphology.synthesize_verb(
                            root=verb_root,
                            tense="non-past",
                            preferred_form=verb_form,
                            aspect="progressive",
                        )
                    else:
                        verb_surface = verb_root

                    tail_idx = self._find_first_prep_or_adv(tokens, start=start_idx)
                    obj_pag, tail_pag = self._translate_object_and_tail(
                        tokens[start_idx:tail_idx],
                        tokens[tail_idx:],
                        v_lemma,
                        notes,
                    )
                    return (
                        f"{verb_surface} {obj_pag} {tail_pag}".strip(),
                        "progressive_verb_phrase",
                        False,
                        "progressive",
                    )

        # ------------------------------------------------------------------
        # RULE 6: Contextual Phrase / Word-by-Word Fallback (Translates ALL tokens!)
        # ------------------------------------------------------------------
        return self._translate_fallback(tokens, notes), "contextual_phrase_fallback", False, "simple"

    def _try_verbal_clause(self, tokens, notes, is_question=False):
        """
        Parse and translate core English verbal clauses:
          - Questions with do-support: `Did they catch fish?`
          - Negated clauses: `I do not know`, `I did not pay`
          - Modal clauses: `I can eat fish`
          - Progressive clauses: `They are catching fish at sea`, `I am reading a book`
          - Simple clauses: `I planted`, `They salted the fish`, `We go to the cinema`
        """
        idx = 0
        tense = "non-past"
        is_neg = False
        has_be_aux = False
        modal_pag = None

        # Leading auxiliary in yes/no questions (`Did they catch fish?`, `Do you eat fish?`, `Can you ...?`)
        if tokens[0] in _DO_FORMS:
            if tokens[0] == "did":
                tense = "past"
            idx = 1
        elif tokens[0] in _MODAL_FORMS:
            if tokens[0] in ("can", "could"):
                modal_hit = self._lookup_word(tokens[0], pos="modal")
                modal_pag = modal_hit["pangasinan"] if modal_hit else "nayári"
                notes.append(f"Modal '{tokens[0]}' construction needs native-speaker verification.")
            idx = 1

        # Extract subject (pronoun or leading NP up to verb/auxiliary)
        subj_tokens = []
        if idx < len(tokens) and tokens[idx] in _SUBJECT_PRONOUNS:
            subj_tokens = [tokens[idx]]
            idx += 1
        elif idx < len(tokens) and tokens[idx] in ({"the", "a", "an", "this", "that"} | _POSSESSIVE_DETS):
            j = idx + 1
            while j < len(tokens) and tokens[j] not in (_BE_FORMS | _DO_FORMS | _MODAL_FORMS):
                # Stop before a clear main verb
                lemma_v, t_v, _ = self._lemmatize_verb(tokens[j])
                if j > idx + 1 and (t_v == "past" or self.dictionary.lookup_english(lemma_v, pos="verb", exact_pos=True)):
                    break
                j += 1
            if j < len(tokens):
                subj_tokens = tokens[idx:j]
                idx = j

        if not subj_tokens or idx >= len(tokens):
            return None

        # Consume English auxiliaries (`do/does/did`, `am/is/are/was/were`, `can/could/will`, `not`)
        while idx < len(tokens):
            tok = tokens[idx]
            if tok in _DO_FORMS:
                if tok == "did":
                    tense = "past"
                idx += 1
            elif tok in _BE_FORMS:
                has_be_aux = True
                if tok in ("was", "were"):
                    tense = "past"
                idx += 1
            elif tok in _MODAL_FORMS:
                if tok in ("can", "could"):
                    modal_hit = self._lookup_word(tok, pos="modal")
                    modal_pag = modal_hit["pangasinan"] if modal_hit else "nayári"
                    notes.append(f"Modal '{tok}' construction needs native-speaker verification.")
                idx += 1
            elif tok == "not":
                is_neg = True
                idx += 1
            else:
                break

        if idx >= len(tokens):
            return None

        # Check main verb at `idx`
        raw_verb = tokens[idx]
        # Handle 2-word verb like `go home` / `going home`
        if idx + 1 < len(tokens) and f"{raw_verb} {tokens[idx + 1]}" in ("go home", "going home"):
            verb_lemma = "go home"
            v_tense = "non-past"
            v_aspect = "progressive" if raw_verb == "going" else "simple"
            idx += 2
        else:
            verb_lemma, v_tense, v_aspect = self._lemmatize_verb(raw_verb)
            idx += 1

        if v_tense == "past":
            tense = "past"

        aspect = (
            "progressive"
            if (v_aspect == "progressive" and has_be_aux and modal_pag is None)
            else "simple"
        )

        verb_hit = self.dictionary.lookup_english(verb_lemma, pos="verb", exact_pos=True)
        if not verb_hit:
            return None

        chosen_verb = verb_hit[0]
        verb_root = chosen_verb["pangasinan"]
        verb_form = chosen_verb.get("form", "base")

        # Synthesize inflected Pangasinan verb using MorphologyRuleEngine
        # (Skip synthesis for uninflected stative/pseudo-verbs like `labáy`, `antá`, `walá`)
        if verb_form and verb_form not in ("base", "unknown"):
            verb_surface = self.morphology.synthesize_verb(
                root=verb_root,
                tense=tense,
                preferred_form=verb_form,
                aspect=aspect,
            )
        else:
            verb_surface = verb_root

        # Split remaining tokens into direct object NP and PP/adverbial tail
        tail_idx = self._find_first_prep_or_adv(tokens, start=idx)
        obj_pag, tail_pag = self._translate_object_and_tail(
            tokens[idx:tail_idx],
            tokens[tail_idx:],
            verb_lemma,
            notes,
        )

        # Subject placement (predicate-initial Pangasinan order)
        subj_is_pron = len(subj_tokens) == 1 and subj_tokens[0] in _SUBJECT_PRONOUNS
        neg_str = "ag " if is_neg else ""

        if modal_pag:
            if subj_is_pron:
                pron_pag = self._pronoun_form(subj_tokens[0], case="nominative")
                return (
                    f"{neg_str}{modal_pag} {pron_pag} {verb_surface} {obj_pag} {tail_pag}".strip(),
                    "modal_verbal_clause",
                    True,
                    "simple",
                )
            subj_pag = self._translate_np(subj_tokens, drop_articles=True)
            return (
                f"{neg_str}{modal_pag} {verb_surface} {obj_pag} so {subj_pag} {tail_pag}".strip(),
                "modal_verbal_clause",
                True,
                "simple",
            )

        if subj_is_pron:
            pron_pag = self._pronoun_form(subj_tokens[0], case="nominative")
            if is_neg:
                # Negator attracts clitic pronoun: `Ag ak nanbayar`
                return (
                    f"ag {pron_pag} {verb_surface} {obj_pag} {tail_pag}".strip(),
                    "negated_verbal_clause",
                    is_question,
                    aspect,
                )
            return (
                f"{verb_surface} {pron_pag} {obj_pag} {tail_pag}".strip(),
                "verbal_clause_pronoun",
                is_question,
                aspect,
            )

        subj_pag = self._translate_np(subj_tokens, drop_articles=True)
        return (
            f"{neg_str}{verb_surface} {obj_pag} so {subj_pag} {tail_pag}".strip(),
            "verbal_clause_np_subject",
            is_question,
            aspect,
        )

    def _translate_fallback(self, tokens, notes):
        """
        Translate every token/phrase cleanly using multi-word lookup, POS hints,
        linker insertion (`Adj + ya + N`), and possessive reordering.
        """
        out = []
        i = 0
        while i < len(tokens):
            mw, span_len = self._consume_multiword(tokens, i)
            if mw:
                out.append(mw)
                i += span_len
                continue

            w = tokens[i]

            # Possessive determiner + Noun -> Noun + ko/mo/to/mi/da
            if w in _POSSESSIVE_DETS and i + 1 < len(tokens):
                poss = self._pronoun_form(w, case="ergative")
                noun_hit = self._lookup_word(tokens[i + 1], pos="noun") or self._lookup_word(tokens[i + 1])
                noun_pag = noun_hit["pangasinan"] if noun_hit else tokens[i + 1]
                out.append(f"{noun_pag} {poss}")
                i += 2
                continue

            # Preposition + NP
            if w in _PREPOSITIONS:
                prep_hit = self._lookup_word(w, pos="preposition")
                prep_pag = prep_hit["pangasinan"] if prep_hit else "ed"
                if prep_hit and prep_hit.get("needs_native_verification"):
                    notes.append(f"Preposition '{w}' -> '{prep_pag}' needs native-speaker verification.")
                out.append(prep_pag)
                i += 1
                continue

            # Skip bare English copula/auxiliaries in fallback phrases
            if w in _BE_FORMS or (w in _DO_FORMS and i + 1 < len(tokens) and tokens[i + 1] == "not"):
                i += 1
                continue

            # Adj + Noun -> Adj + ya + Noun
            if (
                i + 1 < len(tokens)
                and self._is_adjective(w)
                and not self._is_adjective(tokens[i + 1])
                and tokens[i + 1] not in (_PREPOSITIONS | _BE_FORMS | _TIME_ADVERBS | _LOCATIVE_ADVERBS)
            ):
                adj_hit = self._lookup_word(w, pos="adjective")
                out.append(adj_hit["pangasinan"] if adj_hit else w)
                out.append("ya")
                i += 1
                continue

            # Locative `there` / `here`
            if w in _LOCATIVE_ADVERBS:
                adv_hit = self._lookup_word(w, pos="adverb")
                out.append(adv_hit["pangasinan"] if adv_hit else w)
                i += 1
                continue

            hit = self._lookup_word(w)
            out.append(hit["pangasinan"] if hit else w)
            i += 1

        return " ".join(part for part in out if part)
