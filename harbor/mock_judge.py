import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        assert self.path == "/v1/chat/completions"
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert body["model"] == "local-exact"
        data = json.loads(body["messages"][1]["content"])
        assert set(data) == {"question", "reference", "submission"}
        ref = data["reference"]
        assert set(ref) == set(data["submission"]) and sorted(ref) in [
            ["answer"],
            ["answer", "mechanism"],
        ]
        scores = {k: int(str(v) == data["submission"][k]) for k, v in ref.items()}
        print("local exact comparison", scores, flush=True)
        scores["note"] = "Local exact-match smoke test"
        response = json.dumps(
            {"choices": [{"message": {"content": json.dumps(scores)}}]}
        ).encode()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(response)


with HTTPServer(("127.0.0.1", 0), Handler) as server:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    os.environ.update(
        MB_JUDGE_BASE="http://127.0.0.1:%d/v1" % server.server_port,
        MB_JUDGE_MODEL="local-exact",
        MB_JUDGE_KEY="unused",
        no_proxy="127.0.0.1",
    )
    sys.exit(subprocess.call(["bash", "/tests/original.sh"]))
