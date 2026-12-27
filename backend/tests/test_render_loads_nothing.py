"""Rendering a mail reads no stylesheet a template links to (task-238).

css-inline can fetch every `<link rel="stylesheet">`, from the web and from the
server's own disk. A template is trusted code here, but an adopter's own one
must not make the server call out, or put a local file's content in a mail.
"""
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from app.rendering.service import email_document


def _render(href: str) -> str:
    return email_document([f'<link rel="stylesheet" href="{href}"><p class="probe">Hello</p>'])


def test_a_linked_file_on_the_server_is_not_read(tmp_path):
    sheet = tmp_path / "local.css"
    sheet.write_text(".probe { color: rgb(1, 2, 3) }")
    for href in (str(sheet), sheet.as_uri()):
        assert "1, 2, 3" not in _render(href)


def test_a_linked_address_is_not_called():
    calls = []

    class Answer(BaseHTTPRequestHandler):
        def do_GET(self):
            calls.append(self.path)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b".probe { color: rgb(1, 2, 3) }")

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Answer)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        assert "Hello" in _render(f"http://127.0.0.1:{server.server_port}/sheet.css")
    finally:
        server.shutdown()
        server.server_close()
    assert calls == []


def test_a_link_that_cannot_be_loaded_does_not_stop_the_mail():
    assert "Hello" in _render("/nowhere/sheet.css")
