import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler

from api._service import get_service, send_json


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
