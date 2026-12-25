import base64
import hashlib
import io
import json
import os
import time
import traceback
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from PIL import Image, ImageChops, ImageStat

log = Path("/logs/agent/wire.jsonl")


def record(**d):
    log.parent.mkdir(exist_ok=True, parents=True)
    with log.open("a") as f:
        print(json.dumps(dict(at=time.time(), **d)), file=f)


def pictures(o):
    if isinstance(o, dict):
        for v in o.values():
            yield from pictures(v)
    elif isinstance(o, list):
        for v in o:
            yield from pictures(v)
    elif isinstance(o, str) and o.startswith("data:image/"):
        b = base64.b64decode(o.split(",", 1)[1], validate=True)
        im = Image.open(io.BytesIO(b))
        im.load()
        matches = []
        for path in (Path("/app/full.png"), Path("/app/crop.png")):
            if not path.is_file():
                continue
            ref = Image.open(path).convert("RGB")
            if ref.size == im.size:
                diff = ImageChops.difference(ref, im.convert("RGB"))
                matches.append((sum(ImageStat.Stat(diff).mean) / 3, path.stem))
        mae, frame = min(matches)
        assert mae < 12
        yield dict(
            frame=frame,
            format=im.format,
            size=im.size,
            bytes=len(b),
            sha256=hashlib.sha256(b).hexdigest(),
            mae=round(mae, 3),
        )


code = """import cv2
cap=cv2.VideoCapture('/app/data/video.mp4')
for i,name in [(0.2,'full'),(0.65,'crop')]:
    cap.set(1,int(cap.get(7)*i))
    ok,im=cap.read()
    assert ok
    if name=='crop': im=cv2.resize(im[im.shape[0]//4:3*im.shape[0]//4,im.shape[1]//4:3*im.shape[1]//4],(960,540))
    if name==__import__('sys').argv[1]:
        assert cv2.imwrite('/app/'+name+'.png',im)
        print(name,im.shape)
"""
fixture = {
    "answer": "PROTOCOL_B_MOCK_NOT_A_PREDICTION",
    "coarse": "模拟输出",
    "key_moments": [],
    "reasoning": "仅验证工具链",
    "mechanism": "MOCK_MECHANISM",
}
cmds = [
    "ffprobe -v error -show_entries stream=codec_name,width,height,duration -of compact /app/data/video.mp4 && test ! -e /tests/ground_truth.json && test ! -e /solution/solve.sh && test $(id -u) != 0 && echo isolated",
    "cat > /app/sample.py <<'PY'\n" + code + "PY\npython3 /app/sample.py full",
    None,
    "python3 /app/sample.py crop",
    None,
    "mkdir -p /app/output && cat > /app/output/answer.json <<'END'\n"
    + json.dumps(fixture)
    + "\nEND\nwc -c /app/output/answer.json",
]


class H(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            self.chat()
        except Exception:
            record(error=traceback.format_exc()[-700:])
            self.send_error(400)

    def chat(self):
        d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        tools = {
            t["function"]["name"]: t["function"]["parameters"]
            for t in d.get("tools", [])
        }
        n = self.server.n
        if n == 0:
            record(
                tools={k: list(v.get("properties", {})) for k, v in tools.items()},
                net=os.listdir("/sys/class/net"),
                video_mount=[
                    l.split()[5]
                    for l in open("/proc/self/mountinfo")
                    if l.split()[4] in ("/app/data", "/app/data/video.mp4")
                ],
            )
        imgs = list(pictures(d["messages"]))
        record(turn=n + 1, images=imgs, model=d["model"], path=self.path)
        if n == 3:
            assert any(x["frame"] == "full" for x in imgs)
        if n == 5:
            assert any(x["frame"] == "crop" for x in imgs)
        delta = dict(role="assistant")
        if n < len(cmds):
            if cmds[n] is None:
                name = "read_image"
                args = {"path": "/app/" + ("full" if n == 2 else "crop") + ".png"}
            else:
                name = next(
                    k
                    for k in (
                        "bash",
                        "shell",
                        "exec_command",
                        "run_command",
                        "shell_command",
                    )
                    if k in tools
                )
                args = {"command": cmds[n]}
            assert name in tools
            args = (
                {"file_path": args["path"]}
                if name == "read_image"
                else dict(args, description="Protocol B step " + str(n + 1))
            )
            delta["tool_calls"] = [
                dict(
                    index=0,
                    id="call_" + str(n),
                    type="function",
                    function=dict(name=name, arguments=json.dumps(args)),
                )
            ]
            finish = "tool_calls"
        else:
            delta["content"] = "Mock protocol completed."
            finish = "stop"
        self.server.n += 1
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for part, reason in [(delta, None), ({}, finish)]:
            event = dict(
                id="chatcmpl-" + str(n),
                created=int(time.time()),
                model=d["model"],
                object="chat.completion.chunk",
                choices=[dict(index=0, delta=part, finish_reason=reason)],
            )
            if reason:
                event["usage"] = dict(
                    prompt_tokens=100, completion_tokens=10, total_tokens=110
                )
            self.wfile.write(("data: " + json.dumps(event) + "\n\n").encode())
        self.wfile.write(b"data: [DONE]\n\n")


s = HTTPServer(("127.0.0.1", 18180), H)
s.n = 0
s.serve_forever()
