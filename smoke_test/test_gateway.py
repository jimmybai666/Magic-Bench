"""Local transport replacement. No network, subprocess or credentials."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import base64
import json
import time
from tempfile import TemporaryDirectory
from unittest.mock import patch

import gateway as g


class Reply:
    status = 200

    def read(self):
        return json.dumps(
            dict(
                usage=dict(
                    prompt_tokens=1000,
                    prompt_cache_hit_tokens=500,
                    completion_tokens=10,
                    total_tokens=1010,
                ),
                model="deepseek-flash",
                id="check",
                created=1,
                choices=[dict(message=dict(content="OK"), finish_reason="stop")],
            )
        )


def send(s, n, limit=False):
    g.spent = s
    with (
        TemporaryDirectory() as tmp,
        patch.object(g.http.client, "HTTPSConnection") as c,
    ):
        c.return_value.getresponse.return_value = Reply()
        p = Path(tmp)
        (p / "images").mkdir()
        png = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
        url = "data:image/png;base64," + png
        (p / "request").write_text(
            json.dumps(
                dict(
                    messages=[
                        dict(
                            role="user",
                            content=[dict(type="image_url", image_url=dict(url=url))],
                        )
                    ],
                    tools=[
                        dict(type="function", function=dict(name=x))
                        for x in ["bash", "read_image", "subagent", "web_search"]
                    ],
                )
            )
        )
        try:
            g.exchange(p, p, n, "unused", time.monotonic() + 10)
        except RuntimeError as e:
            assert limit and str(e) == "budget/request limit"
            c.assert_not_called()
        else:
            assert not limit and g.spent == s + 110000
            q = json.loads(c.return_value.request.call_args.args[2])
            assert (
                len(q["tools"]) == 2
                and q["max_tokens"] == 8192
                and q["model"] == "deepseek-flash"
            )
            assert q["messages"][0]["content"][0]["image_url"]["url"] == url
            saved = json.loads((p / f"request-{n:02}.json").read_text())["images"][0]
            assert saved["resolution"] == [1, 1]
            assert (p / "images" / saved["file"]).read_bytes() == base64.b64decode(png)
            assert "unused" not in (p / f"request-{n:02}.json").read_text()


send(g.cap - g.reserve, 50)
send(g.cap - g.reserve + 1, 1, True)
send(0, 51, True)
send(g.reserve, 2, True)
print("gateway boundary tests OK")
