import re

class PangasinanPOSTagger:
    def __init__(self, dictionary):
        self.dictionary = dictionary

    def tokenize(self, sentence):
        return re.findall(
            r"\w+(?:['’]\w+)*|[^\w\s]",
            sentence,
            flags=re.UNICODE
        )

    def tag(self, sentence):
        results = []

        for token in self.tokenize(sentence):
            if not any(char.isalnum() for char in token):
                results.append({
                    "word": token,
                    "pos": "PUNCT",
                    "english": [token]
                })
                continue

            entries = self.dictionary.lookup(token)

            if entries:
                pos_tags = list(dict.fromkeys(
                    str(entry["pos"]) for entry in entries
                ))
                meanings = list(dict.fromkeys(
                    meaning
                    for entry in entries
                    for meaning in entry["english"]
                ))
                results.append({
                    "word": token,
                    "pos": " / ".join(pos_tags),
                    "english": meanings
                })
            else:
                results.append({
                    "word": token,
                    "pos": "UNKNOWN",
                    "english": []
                })

        return results