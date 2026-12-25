"""Single-flight loopback endpoint. Only root and the host bridge access the spool."""

import os
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

spool = Path("/run/mb-spool")
limit = 48 * 1024**2


class Relay(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        size = int(self.headers.get("Content-Length", 0))
        if self.path != "/v1/chat/completions" or not 0 < size <= limit:
            return self.send_error(400)
        if (spool / "request").exists():
            return self.send_error(503)
        self.connection.settimeout(30)
        data = self.rfile.read(size)
        if len(data) != size:
            return self.send_error(400)
        (spool / "tmp").write_bytes(data)
        (spool / "tmp").rename(spool / "request")
        end = time.monotonic() + 210
        reply = spool / "reply"
        while not reply.exists():
            if time.monotonic() >= end:
                return self.send_error(504)
            time.sleep(0.08)
        buf = reply.read_bytes()
        (spool / "request").unlink()
        reply.unlink()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(buf)))
        self.end_headers()
        self.wfile.write(buf)


if __name__ == "__main__":
    os.umask(0o077)
    spool.mkdir(mode=0o700, exist_ok=True)
    HTTPServer(("127.0.0.1", 18180), Relay).serve_forever()
