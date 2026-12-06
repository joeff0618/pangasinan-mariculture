import json
import unittest
from pathlib import Path

from analyser.dictionary import PangasinanDictionary
from analyser.en_to_pag import EnglishToPangasinanTranslator
from analyser.pag_to_en import PangasinanToEnglishTranslator
from analyser.pos_tagger import PangasinanPOSTagger
from analyser.rule_engine import MorphologyRuleEngine


class TranslatorWSDTestSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with Path("data/lexicon.json").open("r", encoding="utf-8") as file:
            cls.lexicon = json.load(file)
        cls.dictionary = PangasinanDictionary(cls.lexicon)
        cls.morphology = MorphologyRuleEngine("data/affixes.json", dictionary=cls.dictionary)
        cls.tagger = PangasinanPOSTagger(cls.dictionary)
        cls.pag_to_en = PangasinanToEnglishTranslator(cls.dictionary, cls.morphology)
        cls.en_to_pag = EnglishToPangasinanTranslator(cls.dictionary, cls.morphology)

    # --------------------------------------------------
    # 1. EN -> PAG: 'there' WSD & core constructions
    # --------------------------------------------------

    def test_there_existential_vs_locative(self):
        existential = self.en_to_pag.translate_detailed("There are people here.")
        self.assertEqual(existential["rule_applied"], "existential_there_to_walay")
        self.assertTrue(existential["translation"].startswith("Walay "))
        self.assertNotIn("diman", existential["translation"].lower())
        self.assertIn("diá", existential["translation"].lower())

        locative = self.en_to_pag.translate_detailed("Over there.")
        self.assertEqual(locative["translation"], "Dimán.")

        corpus_exist = self.en_to_pag.translate("There is a lift net at sea.")
        self.assertEqual(corpus_exist, "Walay salambáw ed dáyat.")

        neg_exist = self.en_to_pag.translate("There is no fish.")
        self.assertTrue(neg_exist.lower().startswith("anggapoy "))

    def test_en_to_pag_translates_full_sentence_not_just_first_word(self):
        out = self.en_to_pag.translate("There is a fishpond beside the sea.")
        self.assertEqual(out, "Walay pokókan ed abay na dáyat.")
        self.assertGreaterEqual(len(out.split()), 4)

    def test_en_to_pag_copula_and_auxiliaries(self):
        self.assertEqual(
            self.en_to_pag.translate("The oyster is in the water."),
            "Say talabá et walad danúm.",
        )
        self.assertEqual(
            self.en_to_pag.translate("The water is cold."),
            "Ambetél so danúm.",
        )
        self.assertEqual(
            self.en_to_pag.translate("I am hungry."),
            "Narasán ak.",
        )
        # Auxiliary 'did' must NOT translate to 'gawa'
        did_neg = self.en_to_pag.translate("I did not pay.")
        self.assertEqual(did_neg, "Ag ak nanbayar.")
        self.assertNotIn("gawa", did_neg.lower())

        did_q = self.en_to_pag.translate_detailed("Did they catch fish?")
        self.assertNotIn("gawa", did_q["translation"].lower())
        self.assertTrue(did_q["needs_native_verification"])

    def test_en_to_pag_modal_can_not_tin_can(self):
        res = self.en_to_pag.translate_detailed("I can eat fish.")
        self.assertIn("nayári", res["translation"].lower())
        self.assertNotIn("láta", res["translation"].lower())
        self.assertIn("mangan", res["translation"].lower())
        self.assertTrue(res["needs_native_verification"])

        # Noun lookup still resolves tin can properly
        noun_hits = self.dictionary.lookup_english("can", pos="noun", exact_pos=True)
        self.assertEqual(noun_hits[0]["pangasinan"], "láta")

    def test_en_to_pag_possessive_and_phrases(self):
        poss = self.en_to_pag.translate_detailed("I have a dog.")
        self.assertEqual(poss["translation"], "Walay asok.")
        self.assertTrue(poss["needs_native_verification"])

        self.assertEqual(self.en_to_pag.translate("Clean water"), "Malínis ya danúm")
        self.assertEqual(self.en_to_pag.translate("my dog"), "Asó ko")
        self.assertEqual(self.en_to_pag.translate("fish"), "Sirá")

    # --------------------------------------------------
    # 2. PAG -> EN: Context-aware 'ed' and topic marker 'may'/'so'
    # --------------------------------------------------

    def test_pag_to_en_ed_contextual_prepositions(self):
        self.assertEqual(self.pag_to_en.translate("Nanlapo ak ed baybay"), "I came from the beach")
        self.assertEqual(self.pag_to_en.translate("Naplag may baso ed lamesaan"), "The cup fell from the table")
        self.assertEqual(self.pag_to_en.translate("Unla kami ed sinian"), "We go to the cinema")
        self.assertEqual(self.pag_to_en.translate("Atalo ed lomba"), "Lost in the race")
        self.assertEqual(self.pag_to_en.translate("Antakot ed bilonget"), "Afraid of the dark")
        self.assertEqual(self.pag_to_en.translate("Manaayam ak ed"), "I live in")
        self.assertEqual(
            self.pag_to_en.translate("Mahalaga so malinis a danum para ed sira."),
            "The clean water is important for fish.",
        )

        # Ensure raw dictionary definition sentence never leaks
        for sample in ("Nanlapo ak ed baybay", "Atalo ed lomba", "Antakot ed bilonget"):
            self.assertNotIn("marker for unfocused", self.pag_to_en.translate(sample).lower())

    def test_pag_to_en_may_and_so_topic_markers(self):
        self.assertEqual(self.pag_to_en.translate("Maplag may baso"), "The cup fell")
        self.assertEqual(self.pag_to_en.translate("Naksit may iknol"), "The egg was broken")
        self.assertEqual(self.pag_to_en.translate("Inekal da may tontonan"), "They removed the bridge")
        self.assertEqual(self.pag_to_en.translate("Apoter may taker"), "The rope was cut")
        self.assertEqual(self.pag_to_en.translate("Amesan mo may asom"), "You bathe your dog")
        self.assertEqual(self.pag_to_en.translate("Marakep 'may talabá."), "The oyster is nice.")
        self.assertEqual(self.pag_to_en.translate("Ambetel so danom"), "The water is cold")
        self.assertEqual(self.pag_to_en.translate("Say talabá et walad danum."), "The oyster is in the water.")

        # Ensure literal definition for 'may' never leaks
        self.assertNotIn("topic marking particle", self.pag_to_en.translate("Maplag may baso").lower())

    def test_pag_to_en_morphology_and_ergative_pronouns(self):
        self.assertEqual(self.pag_to_en.translate("Nantanem ak"), "I planted")
        self.assertEqual(self.pag_to_en.translate("Inasinan da so sira."), "They salted the fish.")
        self.assertEqual(self.pag_to_en.translate("Inter ko la ed sika"), "I gave already to you")
        self.assertEqual(self.pag_to_en.translate("Walay salambáw ed dayat."), "There is a lift net at sea.")

    # --------------------------------------------------
    # 3. Morphology engine & existing analyzer compatibility
    # --------------------------------------------------

    def test_morphology_engine_analysis_and_synthesis(self):
        # Fast indexed analysis preserves existing API schema
        mangan = self.morphology.analyze("mangan")
        self.assertTrue(any(a["root"] == "kan" and a["affix"] == "maN-" for a in mangan))

        # Nominal clitic preserves noun POS instead of verbifying
        asom = self.morphology.analyze_detailed("asom")
        self.assertEqual(asom[0]["root"], "aso")
        self.assertEqual(asom[0]["clitic_underlying"], "mo")
        self.assertEqual(asom[0]["final_pos"], "noun")

        # Synthesis reuses affix rules + lexicon 'form'
        self.assertEqual(self.morphology.synthesize_verb("kan", "non-past"), "mangan")
        self.assertEqual(self.morphology.synthesize_verb("kan", "past"), "angan")
        self.assertEqual(self.morphology.synthesize_verb("kalap", "past"), "nankalap")
        self.assertEqual(self.morphology.attach_clitic("walá", "-y"), ("walay", True))

        # Existing POS tagger remains backwards-compatible
        tagged = self.tagger.tag("Walay sira ed danum.")
        self.assertTrue(len(tagged) >= 4)

    def test_morphology_reduplication_partial_and_full(self):
        # Partial CV reduplication with prefixes / suffixes / clitics
        mansasalambaw = self.morphology.analyze("Mansasalambáw")
        self.assertEqual(mansasalambaw[0]["root"], "salambaw")
        self.assertEqual(mansasalambaw[0]["affix"], "man-")
        self.assertEqual(mansasalambaw[0]["reduplication"], "partial_cv")
        self.assertEqual(mansasalambaw[0]["reduplicant"], "sa")

        unpapaway = self.morphology.analyze("Unpapaway")
        self.assertEqual(unpapaway[0]["root"], "paway")
        self.assertEqual(unpapaway[0]["affix"], "on-")
        self.assertEqual(unpapaway[0]["reduplication"], "partial_cv")

        manbabasay = self.morphology.analyze("Manbabasay")
        self.assertEqual(manbabasay[0]["root"], "basa + na")
        self.assertEqual(manbabasay[0]["affix"], "man- + -y")
        self.assertEqual(manbabasay[0]["reduplication"], "partial_cv")

        mansusutilan = self.morphology.analyze("Mansusutilan")
        self.assertEqual(mansusutilan[0]["root"], "sutil")
        self.assertEqual(mansusutilan[0]["affix"], "man- + -an")
        self.assertEqual(mansusutilan[0]["reduplication"], "partial_cv")

        # Partial V reduplication for vowel-initial roots
        oneelek = self.morphology.analyze("Oneelek")
        self.assertEqual(oneelek[0]["root"], "elek")
        self.assertEqual(oneelek[0]["affix"], "on-")
        self.assertEqual(oneelek[0]["reduplication"], "partial_v")

        # Suffix + partial CV reduplication
        didiwiten = self.morphology.analyze("Didiwiten")
        self.assertEqual(didiwiten[0]["root"], "diwit")
        self.assertEqual(didiwiten[0]["affix"], "-en")
        self.assertEqual(didiwiten[0]["reduplication"], "partial_cv")

        # Bare partial CV and full reduplication
        totoo = self.morphology.analyze("Totoo")
        self.assertEqual(totoo[0]["root"], "too")
        self.assertEqual(totoo[0]["reduplication"], "partial_cv")

        agawagew = self.morphology.analyze("Agawagew")
        self.assertEqual(agawagew[0]["root"], "agew")
        self.assertEqual(agawagew[0]["reduplication"], "full")

        balibali = self.morphology.analyze("Balibali")
        self.assertEqual(balibali[0]["root"], "bali")
        self.assertEqual(balibali[0]["reduplication"], "full")

        # Forward reduplication helper
        self.assertEqual(self.morphology.apply_reduplication("salambaw", "partial_cv"), "sasalambaw")
        self.assertEqual(self.morphology.apply_reduplication("elek", "partial_v"), "eelek")

        # PAG -> EN progressive rendering via reduplication
        self.assertEqual(self.pag_to_en.translate("Manbabasay libro"), "Reading book")
        self.assertEqual(self.pag_to_en.translate("Oneelek ak"), "I laughing")

    def test_en_to_pag_progressive_aspect_and_reduplication_synthesis(self):
        # Direct MorphologyRuleEngine.synthesize_verb() tests
        self.assertEqual(self.morphology.synthesize_verb("basa", tense="non-past", aspect="simple"), "manbasa")
        self.assertEqual(self.morphology.synthesize_verb("basa", tense="non-past", aspect="progressive"), "manbabasa")
        self.assertEqual(self.morphology.synthesize_verb("elek", tense="non-past", aspect="progressive"), "oneelek")
        self.assertEqual(self.morphology.synthesize_verb("paway", tense="non-past", aspect="progressive"), "onpapaway")
        self.assertEqual(self.morphology.synthesize_verb("sutil", tense="non-past", aspect="progressive"), "mansusutil")
        self.assertEqual(
            self.morphology.synthesize_verb("akár", tense="non-past", preferred_form="man-, on-", aspect="progressive"),
            "manaakar",
        )

        # Plain non-past guardrails (short root, nasal-replacement, corpus-plain roots, past tense)
        self.assertEqual(self.morphology.synthesize_verb("la", tense="non-past", aspect="progressive"), "onla")
        self.assertEqual(self.morphology.synthesize_verb("kan", tense="non-past", aspect="progressive"), "mangan")
        self.assertEqual(self.morphology.synthesize_verb("sakay", tense="non-past", aspect="progressive"), "mansakay")
        self.assertEqual(self.morphology.synthesize_verb("kalap", tense="non-past", aspect="progressive"), "mankalap")
        self.assertEqual(self.morphology.synthesize_verb("basa", tense="past", aspect="progressive"), "nanbasa")

        # End-to-end EN -> PAG progressive synthesis
        read_prog = self.en_to_pag.translate_detailed("I am reading a book.")
        self.assertEqual(read_prog["translation"], "Manbabasa ak na líbro.")
        self.assertEqual(read_prog["aspect"], "progressive")

        read_simple = self.en_to_pag.translate_detailed("I read a book.")
        self.assertEqual(read_simple["translation"], "Manbasa ak na líbro.")
        self.assertEqual(read_simple["aspect"], "simple")

        laugh_prog = self.en_to_pag.translate_detailed("I am laughing.")
        self.assertEqual(laugh_prog["translation"], "Oneelek ak.")
        self.assertEqual(laugh_prog["aspect"], "progressive")

        # Corpus-attested plain non-past & nasal-replacement verbs stay plain
        self.assertEqual(self.en_to_pag.translate("We are riding in the boat."), "Mansakay kamí ed bangka.")
        self.assertEqual(self.en_to_pag.translate("I am eating fish."), "Mangan ak na sirá.")

        # Bare progressive phrase
        bare_prog = self.en_to_pag.translate_detailed("Reading a book")
        self.assertEqual(bare_prog["translation"], "Manbabasa na líbro")
        self.assertEqual(bare_prog["aspect"], "progressive")
        self.assertEqual(bare_prog["rule_applied"], "progressive_verb_phrase")

        # Round-trip verification through morphology analyzer and PAG -> EN
        self.assertEqual(self.morphology.analyze("manbabasa")[0]["reduplication"], "partial_cv")
        self.assertEqual(self.pag_to_en.translate("Oneelek ak."), "I laughing.")


if __name__ == "__main__":
    unittest.main()
