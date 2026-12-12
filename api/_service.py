import json
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from translator import TranslatorService  # noqa: E402

_service = None


def get_service() -> TranslatorService:
    global _service
    if _service is None:
        _service = TranslatorService(
            lexicon_path=BASE_DIR / "data" / "lexicon.json",
            affix_path=BASE_DIR / "data" / "affixes.json",
            corpus_path=BASE_DIR / "data" / "Pangasinan Corpus - main.csv",
        )
    return _service


def send_json(handler, payload, status: int = 200) -> None:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)
