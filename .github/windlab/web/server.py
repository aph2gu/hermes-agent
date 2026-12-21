"""Loopback-only fixture server: serves page.html and appends web clicks to FIXTURE_LOG."""

import datetime
import http.server
import os
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        return

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        if u.path == "/log":
            now = datetime.datetime.now(datetime.UTC)
            line = f"{now:%H:%M:%S.%f} web {q.get('src', ['?'])[0]} {q.get('ev', ['?'])[0]}\r\n"
            with open(os.environ["FIXTURE_LOG"], "a", encoding="utf-8") as f:
                f.write(line)
            body = b"ok"
        else:
            with open(os.path.join(HERE, "page.html"), "rb") as f:
                body = f.read()
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    http.server.ThreadingHTTPServer(("127.0.0.1", 8765), H).serve_forever()
