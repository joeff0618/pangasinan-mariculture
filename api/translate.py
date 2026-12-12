import json
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from api._service import get_service, send_json  # noqa: E402


class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(content_length)
            data = json.loads(raw_body.decode("utf-8"))
        except (ValueError, json.JSONDecodeError):
            send_json(self, {"error": "Invalid JSON body"}, status=HTTPStatus.BAD_REQUEST)
            return

        text = str(data.get("text", ""))
        source = str(data.get("source", "en"))
        target = str(data.get("target", "pag"))

        try:
            service = get_service()
            result = service.translate(text=text, source=source, target=target)
            send_json(self, result)
        except ValueError as exc:
            send_json(self, {"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
