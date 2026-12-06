import json
from pathlib import Path

from analyser.dictionary import PangasinanDictionary
from analyser.en_to_pag import EnglishToPangasinanTranslator
from analyser.pag_to_en import PangasinanToEnglishTranslator
from analyser.rule_engine import MorphologyRuleEngine


LEXICON_PATH = Path("data/lexicon.json")
AFFIX_PATH = Path("data/affixes.json")
CORPUS_PATH = Path("data/Pangasinan Corpus - main.csv")
MARKERS_PATH = Path("data/markers_and_function_words.json")


GLOSSARY_CATEGORIES = [
    {"id": "aquaculture", "label": "Aquaculture"},
    {"id": "fishing-gear", "label": "Fishing Gear"},
    {"id": "marine-species", "label": "Marine Species"},
    {"id": "coastal-environment", "label": "Coastal Environment"},
    {"id": "post-harvest", "label": "Post-Harvest"},
    {"id": "vessels", "label": "Vessels"},
]


# Categorized mariculture glossary:
# - English words have English mariculture descriptions.
# - Pangasinense words have Pangasinense mariculture descriptions.
SAMPLE_MARICULTURE_WORDS = {
    "categories": GLOSSARY_CATEGORIES,
    "english": [
        # Aquaculture
        {
            "word": "Fishpond",
            "category_id": "aquaculture",
            "category": "Aquaculture",
            "description": "A controlled coastal or brackish-water enclosure used to raise and harvest fish such as milkfish and catfish."
        },
        {
            "word": "Milkfish",
            "category_id": "aquaculture",
            "category": "Aquaculture",
            "description": "A widely farmed silvery coastal fish cultivated in brackish-water fishponds and marine cages."
        },
        {
            "word": "Fish corral",
            "category_id": "aquaculture",
            "category": "Aquaculture",
            "description": "A stationary coastal enclosure or barrier built in shallow water to guide and hold fish for harvest."
        },
        # Fishing Gear
        {
            "word": "Lift net",
            "category_id": "fishing-gear",
            "category": "Fishing Gear",
            "description": "A large framed net lowered into coastal water and lifted upward to catch schools of fish swimming above it."
        },
        {
            "word": "Fishhook",
            "category_id": "fishing-gear",
            "category": "Fishing Gear",
            "description": "A curved metal hook attached to a fishing line or rod to catch fish in open water or near coastal reefs."
        },
        {
            "word": "Cast net",
            "category_id": "fishing-gear",
            "category": "Fishing Gear",
            "description": "A circular weighted net thrown by hand over shallow water to surround and trap small schools of fish."
        },
        {
            "word": "Bamboo crab trap",
            "category_id": "fishing-gear",
            "category": "Fishing Gear",
            "description": "A woven bamboo trap placed in coastal or estuarine waters to harvest crabs and small marine catch."
        },
        {
            "word": "Fine filter net",
            "category_id": "fishing-gear",
            "category": "Fishing Gear",
            "description": "A small-mesh net set near river mouths or shallow coastlines to gather small fish."
        },
        # Marine Species
        {
            "word": "Oyster",
            "category_id": "marine-species",
            "category": "Marine Species",
            "description": "A saltwater bivalve shellfish commonly farmed on stakes, ropes, or coastal beds in brackish and marine waters."
        },
        {
            "word": "Shrimp",
            "category_id": "marine-species",
            "category": "Marine Species",
            "description": "A small crustacean cultured in coastal ponds or caught in shallow estuaries and tidal waters."
        },
        {
            "word": "Slipmouth fish",
            "category_id": "marine-species",
            "category": "Marine Species",
            "description": "A small, flat-bodied coastal saltwater fish frequently caught with shallow-water nets."
        },
        {
            "word": "Catfish",
            "category_id": "marine-species",
            "category": "Marine Species",
            "description": "A bottom-dwelling fish species raised in ponds and freshwater-to-brackish inland fisheries."
        },
        {
            "word": "Squid",
            "category_id": "marine-species",
            "category": "Marine Species",
            "description": "A marine cephalopod caught in coastal waters and sold fresh or dried in local fish markets."
        },
        # Coastal Environment
        {
            "word": "Low tide",
            "category_id": "coastal-environment",
            "category": "Coastal Environment",
            "description": "The periodic fall of sea level that exposes shallow flats, oyster beds, and coastal fish traps."
        },
        {
            "word": "Sea wave",
            "category_id": "coastal-environment",
            "category": "Coastal Environment",
            "description": "Surface movement of ocean water driven by wind that affects boat navigation, net casting, and mariculture cages."
        },
        {
            "word": "Water current",
            "category_id": "coastal-environment",
            "category": "Coastal Environment",
            "description": "The directional flow of sea or river water that influences fish movement, net placement, and water quality."
        },
        # Post-Harvest
        {
            "word": "Smoked fish",
            "category_id": "post-harvest",
            "category": "Post-Harvest",
            "description": "Fish preserved by salting and slow smoking to extend shelf life after coastal harvest."
        },
        {
            "word": "Dried salted fish",
            "category_id": "post-harvest",
            "category": "Post-Harvest",
            "description": "Split fish cured with salt and sun-dried as a traditional coastal preservation method."
        },
        {
            "word": "Salt",
            "category_id": "post-harvest",
            "category": "Post-Harvest",
            "description": "Essential coastal mineral harvested from seawater and used to cure and preserve freshly caught fish."
        },
        # Vessels
        {
            "word": "Wooden fishing boat",
            "category_id": "vessels",
            "category": "Vessels",
            "description": "A traditional coastal boat used by fishers to cast nets, check traps, and transport their catch."
        },
        {
            "word": "Long boat oar",
            "category_id": "vessels",
            "category": "Vessels",
            "description": "A long wooden paddle used to row and steer small fishing boats across coastal waters."
        },
        {
            "word": "Raft",
            "category_id": "vessels",
            "category": "Vessels",
            "description": "A simple floating platform used in calm shallow waters to tend nets, traps, and oyster stakes."
        },
    ],
    "pangasinense": [
        # Aquaculture
        {
            "word": "Pokókan",
            "category_id": "aquaculture",
            "category": "Panag-alaga na Sira",
            "description": "Sakey a kulongan ed abay na dayat o ilog ya pangalagaan tan pambalegan na sira a singa bangus tan pantát."
        },
        {
            "word": "Bangus",
            "category_id": "aquaculture",
            "category": "Panag-alaga na Sira",
            "description": "Sira ya mabetbet a aalagaan ed pokókan tan ilalako ed palengke kayari na panag-ani."
        },
        {
            "word": "Penir",
            "category_id": "aquaculture",
            "category": "Panag-alaga na Sira",
            "description": "Kulongan o harang ed mababaw a danum ya uusaren pian natipon tan naala iray sira."
        },
        # Fishing Gear
        {
            "word": "Salambáw",
            "category_id": "fishing-gear",
            "category": "Gamit ed Panagkalap",
            "description": "Baleg a ikét ya ibababa ed danum tan itatagey pian makala na dakel a sira ed dayat o ilog."
        },
        {
            "word": "Banuít",
            "category_id": "fishing-gear",
            "category": "Gamit ed Panagkalap",
            "description": "Gamit ya walaan na kawíl tan pisi para ed panag-ala na sira ed dayat, ilog, o pokókan."
        },
        {
            "word": "Sabukol",
            "category_id": "fishing-gear",
            "category": "Gamit ed Panagkalap",
            "description": "Malimpek a ikét ya ibabantak ed mababaw a danum pian sakuban tan alaen iray sira."
        },
        {
            "word": "Bobo",
            "category_id": "fishing-gear",
            "category": "Gamit ed Panagkalap",
            "description": "Nilalan kawayán ya patibong ed danum ya uusaren ed panag-ani na alamá tan arum a kakanen ed dayat."
        },
        {
            "word": "Puket",
            "category_id": "fishing-gear",
            "category": "Gamit ed Panagkalap",
            "description": "Ikét ya melag so mata to ya uusaren ed abay na sabáñg na ilog pian makala na melag a sira."
        },
        # Marine Species
        {
            "word": "Talabá",
            "category_id": "marine-species",
            "category": "Ayép ed Dayat",
            "description": "Klase na kakanen ed dayat ya walad mabato o mababaw a danum tan aalagaan ed marikultura."
        },
        {
            "word": "Oráng",
            "category_id": "marine-species",
            "category": "Ayép ed Dayat",
            "description": "Melag a ayép ed mababaw a danum o pokókan ya aalagaan tan aalaen na saray mankalap."
        },
        {
            "word": "Sapsáp",
            "category_id": "marine-species",
            "category": "Ayép ed Dayat",
            "description": "Melag tan malapar a sira ed dayat ya mabetbet a nakakalap ed mababaw a danum."
        },
        {
            "word": "Pantát",
            "category_id": "marine-species",
            "category": "Ayép ed Dayat",
            "description": "Sakey a klase na sira ya manaayam ed mapitek o mababaw a danum tan aalagaan ed pokókan."
        },
        {
            "word": "Pusít",
            "category_id": "marine-species",
            "category": "Ayép ed Dayat",
            "description": "Ayép ed dayat ya nakakalap ed maunor a danum tan mabetbet a ilalako ya sariwa o daíñg."
        },
        # Coastal Environment
        {
            "word": "Aláal",
            "category_id": "coastal-environment",
            "category": "Kalikasan ed Dayat",
            "description": "Panaon ya ababa so danum ed dayat tan ompapaway so mababaw a gilig tan panag-alaan na talabá."
        },
        {
            "word": "Dalóyon",
            "category_id": "coastal-environment",
            "category": "Kalikasan ed Dayat",
            "description": "Baleg tan mabiskeg a agos na danum ed dayat ya kailangan ya obserbaan no mankalap."
        },
        {
            "word": "Ágos",
            "category_id": "coastal-environment",
            "category": "Kalikasan ed Dayat",
            "description": "Pankikimey o pampapaway na danum ed dayat tan ilog ya makaapekto ed ikét tan baloto."
        },
        # Post-Harvest
        {
            "word": "Tinapá",
            "category_id": "post-harvest",
            "category": "Panag-preserba",
            "description": "Sira ya inasinan tan pinasokan pian ag-nabulok tan mabayag a nakan kayari na panagkalap."
        },
        {
            "word": "Dáiñg",
            "category_id": "post-harvest",
            "category": "Panag-preserba",
            "description": "Sira ya inasinan tan pinindar ed agew pian napreserba kayari na panag-ani."
        },
        {
            "word": "Asín",
            "category_id": "post-harvest",
            "category": "Panag-preserba",
            "description": "Produkto manlapud danum na dayat ya uusaren ed panag-preserba na sira a singa daíñg tan tinapá."
        },
        # Vessels
        {
            "word": "Baloto",
            "category_id": "vessels",
            "category": "Lugan ed Dayat",
            "description": "Bangka a kiew ya uusaren na saray mankalap pian onla ed dayat tan mangawit na sira."
        },
        {
            "word": "Begsay",
            "category_id": "vessels",
            "category": "Lugan ed Dayat",
            "description": "Andukey a kiew ya pangsagwan pian makagalaw so baloto ed dayat o ilog."
        },
        {
            "word": "Lamos",
            "category_id": "vessels",
            "category": "Lugan ed Dayat",
            "description": "Balsa a kawayán ya uusaren ed mababaw tan mareen a danum no mankalap o manasikaso na talabá."
        },
    ],
}


class TranslatorService:
    """Bidirectional English <-> Pangasinense service backed by analyser/ and data/."""

    def __init__(
        self,
        lexicon_path: Path = LEXICON_PATH,
        affix_path: Path = AFFIX_PATH,
        corpus_path: Path = CORPUS_PATH,
        markers_path: Path = None,
    ):
        self.lexicon_path = Path(lexicon_path)
        self.affix_path = Path(affix_path)
        self.corpus_path = Path(corpus_path)
        self.markers_path = (
            Path(markers_path)
            if markers_path is not None
            else self.lexicon_path.parent / "markers_and_function_words.json"
        )

        with self.lexicon_path.open("r", encoding="utf-8") as file:
            self.raw_lexicon = json.load(file)

        self.dictionary = PangasinanDictionary(
            self.raw_lexicon,
            markers_path=self.markers_path,
        )
        self.morphology = MorphologyRuleEngine(
            str(self.affix_path),
            dictionary=self.dictionary,
        )
        self.pag_to_en = PangasinanToEnglishTranslator(
            self.dictionary,
            self.morphology,
        )
        self.en_to_pag = EnglishToPangasinanTranslator(
            self.dictionary,
            self.morphology,
        )
        self.morph_index = {}

    def translate_pag_to_en(self, text: str):
        text = text.strip()
        if not text:
            return {
                "direction": "pag->en",
                "source_text": "",
                "translation": "",
                "method": "empty",
                "tokens": [],
            }

        detailed = self.pag_to_en.translate_detailed(text)
        formatted_tokens = []
        for tok in detailed.get("tokens", []):
            english = tok.get("english", "")
            options = tok.get("english_options") or ([english] if english else [])
            morph = []
            if tok.get("affix") or tok.get("clitic"):
                affix_parts = [p for p in (tok.get("affix"), tok.get("clitic")) if p]
                morph.append({
                    "root": tok.get("root", ""),
                    "affix": " + ".join(affix_parts),
                    "pos": tok.get("pos", "UNKNOWN"),
                    "root_meaning": english,
                })
            formatted_tokens.append({
                "token": tok.get("surface", ""),
                "status": tok.get("role") or ("dictionary" if english else "unknown"),
                "pos": tok.get("pos", "UNKNOWN"),
                "primary_translation": english,
                "meanings": options[:5],
                "morphology": morph,
            })

        return {
            "direction": "pag->en",
            "source_text": text,
            "translation": detailed.get("translation", ""),
            "method": detailed.get("rule_applied", "rule_based"),
            "tokens": formatted_tokens,
        }

    def translate_en_to_pag(self, text: str):
        text = text.strip()
        if not text:
            return {
                "direction": "en->pag",
                "source_text": "",
                "translation": "",
                "method": "empty",
                "tokens": [],
            }

        detailed = self.en_to_pag.translate_detailed(text)
        rule_applied = detailed.get("rule_applied", "rule_based")
        notes = detailed.get("notes", [])
        translation = detailed.get("translation", "")

        formatted_tokens = [
            {
                "token": text,
                "status": rule_applied,
                "pos": "clause",
                "primary_translation": translation,
                "meanings": [translation] if translation else [],
                "morphology": [],
            }
        ]
        for note in notes:
            formatted_tokens.append({
                "token": "note",
                "status": "verification" if detailed.get("needs_native_verification") else "info",
                "pos": "NOTE",
                "primary_translation": note,
                "meanings": [note],
                "morphology": [],
            })

        return {
            "direction": "en->pag",
            "source_text": text,
            "translation": translation,
            "method": rule_applied,
            "needs_native_verification": detailed.get("needs_native_verification", False),
            "notes": notes,
            "tokens": formatted_tokens,
        }

    def translate(self, text: str, source: str = "en", target: str = "pag"):
        source = (source or "en").strip().lower()
        target = (target or "pag").strip().lower()
        if source in ("en", "english") and target in ("pag", "pangasinan", "pangasinense"):
            return self.translate_en_to_pag(text)
        if source in ("pag", "pangasinan", "pangasinense") and target in ("en", "english"):
            return self.translate_pag_to_en(text)
        raise ValueError(f"Unsupported translation direction: {source} -> {target}")

    def get_sample_words(self):
        return SAMPLE_MARICULTURE_WORDS
