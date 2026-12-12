import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from api._service import get_service, send_json  # noqa: E402


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        service = get_service()
        send_json(self, service.get_sample_words())
