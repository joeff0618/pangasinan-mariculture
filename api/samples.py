from http.server import BaseHTTPRequestHandler

from api._service import get_service, send_json


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        service = get_service()
        send_json(self, service.get_sample_words())
