import json
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from translator import TranslatorService


BASE_DIR = Path(__file__).resolve().parent
WEB_DIR = BASE_DIR / "public"
HOST = "127.0.0.1"
PORT = 8000


def create_handler(service: TranslatorService):
    class TranslatorHTTPHandler(BaseHTTPRequestHandler):
        def _send_json(self, payload, status=HTTPStatus.OK):
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _send_file(self, file_path: Path):
            if not file_path.exists() or not file_path.is_file():
                self.send_error(HTTPStatus.NOT_FOUND, "File not found")
                return

            content_type, _ = mimetypes.guess_type(str(file_path))
            if not content_type:
                content_type = "application/octet-stream"
            if content_type.startswith("text/") or content_type == "application/javascript":
                content_type = f"{content_type}; charset=utf-8"

            data = file_path.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            parsed = urlparse(self.path)
            path = parsed.path

            if path == "/api/samples":
                self._send_json(service.get_sample_words())
                return

            if path == "/" or path == "/index.html":
                self._send_file(WEB_DIR / "index.html")
                return

            # Serve only direct files inside web/
            rel = path.lstrip("/")
            candidate = (WEB_DIR / rel).resolve()
            if WEB_DIR.resolve() in candidate.parents:
                self._send_file(candidate)
            else:
                self.send_error(HTTPStatus.NOT_FOUND, "Not found")

        def do_POST(self):
            parsed = urlparse(self.path)
            if parsed.path != "/api/translate":
                self.send_error(HTTPStatus.NOT_FOUND, "Not found")
                return

            try:
                content_length = int(self.headers.get("Content-Length", "0"))
                raw_body = self.rfile.read(content_length)
                data = json.loads(raw_body.decode("utf-8"))
            except (ValueError, json.JSONDecodeError):
                self._send_json({"error": "Invalid JSON body"}, status=HTTPStatus.BAD_REQUEST)
                return

            text = str(data.get("text", ""))
            source = str(data.get("source", "en"))
            target = str(data.get("target", "pag"))

            try:
                result = service.translate(text=text, source=source, target=target)
                self._send_json(result)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)

    return TranslatorHTTPHandler


def main():
    print("Loading lexicon, affixes, and mariculture corpus...")
    service = TranslatorService(
        lexicon_path=BASE_DIR / "data" / "lexicon.json",
        affix_path=BASE_DIR / "data" / "affixes.json",
        corpus_path=BASE_DIR / "data" / "Pangasinan Corpus - main.csv",
    )
    print(f"Loaded {len(service.raw_lexicon)} lexicon entries and {len(service.dictionary.markers)} grammatical markers.")

    server = ThreadingHTTPServer((HOST, PORT), create_handler(service))
    print(f"Prototype server running at http://{HOST}:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping server.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
