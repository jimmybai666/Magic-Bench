import base64
import hashlib
import http.client
import json
import os
import re
import struct
import time

model = "deepseek-flash"
cap = 300000000  # 1e-8 CNY
reserve = 1048576 * 200 + 8192 * 800
spent = 0


def check(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def put(f, v):
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(v, ensure_ascii=False, indent=2))
    tmp.replace(f)


def dims(b):
    if b.startswith(b"\x89PNG"):
        return struct.unpack(">II", b[16:24])
    if b.startswith(b"\xff\xd8"):
        i = 2
        while i + 8 < len(b):
            if b[i + 1] in (192, 193, 194):
                return struct.unpack(">HH", b[i + 5 : i + 9])[::-1]
            i += 2 + int.from_bytes(b[i + 2 : i + 4], "big")
    return ["unknown"] * 2


def cost(u):
    a, b = u["prompt_tokens"], u["completion_tokens"]
    h = u.get("prompt_cache_hit_tokens", 0)
    check(
        all(type(x) is int for x in (a, b, h, u["total_tokens"]))
        and 0 <= h <= a <= 1048576
        and 0 <= b <= 8192
        and a + b == u["total_tokens"],
        "usage",
    )
    return h * 4 + (a - h) * 200 + b * 800


def allow(n, s):
    return n <= 50 and s + reserve <= cap


allowed = "bash read read_image glob grep write edit apply_patch todo_write job_kill job_output job_list".split()


def exchange(bus, out, n, key, end):
    global spent
    check(model == "deepseek-flash", "unpriced model")
    check(allow(n, spent), "budget/request limit")
    with os.fdopen(
        os.open(bus / "request", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb"
    ) as f:
        d = json.loads(f.read(48 * 1024**2))
    (bus / "request").unlink()
    tools = [
        t
        for t in d["tools"]
        if t["type"] == "function" and t["function"]["name"] in allowed
    ]
    check(
        {"read_image", "bash"} <= {t["function"]["name"] for t in tools},
        "vision unavailable",
    )
    q = dict(
        messages=d["messages"],
        tools=tools,
        model=model,
        thinking={"type": "disabled"},
        max_tokens=8192,
        stream=False,
    )
    raw = json.dumps(q, ensure_ascii=False, separators=(",", ":")).encode()
    check(len(raw) <= 48 * 1024**2, "payload limit")
    row = dict(
        n=n,
        started=time.time(),
        images=[],
        body_sha256=hashlib.sha256(raw).hexdigest(),
        reserved=reserve / 1e8,
        charged_units=reserve,
        tools=[t["function"]["name"] for t in tools],
    )
    recent = []
    for m in q["messages"]:
        if m.get("role") == "assistant":
            recent = []
        if m.get("role") == "tool" and m.get("tool_call_id"):
            recent.append(m["tool_call_id"])
        if isinstance(m.get("content"), list):
            for p in m["content"]:
                if p["type"] == "text":
                    continue
                check(p["type"] == "image_url", "unsupported data")
                url = p["image_url"]["url"]
                check(
                    re.match("data:image/(jpeg|png|webp|jpg);base64,", url),
                    "image type",
                )
                b = base64.b64decode(url.split(",", 1)[1], validate=True)
                name = (
                    hashlib.sha256(b).hexdigest()
                    + "."
                    + url.split("/")[1].split(";")[0]
                )
                path = out / "images" / name
                if not path.exists():
                    path.write_bytes(b)
                row["images"].append(
                    dict(
                        file=name,
                        preceding_tool_ids=list(recent),
                        size=len(b),
                        resolution=dims(b),
                        time_sec="unknown",
                        crop="unknown",
                    )
                )
    check(time.monotonic() < end, "timeout")
    file = out / f"request-{n:02}.json"
    put(file, row)
    spent += reserve
    try:
        conn = http.client.HTTPSConnection(
            "api.deepseek.com", timeout=min(150, end - time.monotonic())
        )
        conn.request(
            "POST",
            "/chat/completions",
            raw,
            {"Authorization": "Bearer " + key, "Content-Type": "application/json"},
        )
        res = conn.getresponse()
        row["status"] = res.status
        check(res.status == 200, "HTTP " + str(res.status))
        ans = json.loads(res.read())
        conn.close()
        choice = ans["choices"][0]
        check(ans["model"] in {model, "deepseek-v4.1-flash-1214"}, "unexpected model")
        price = cost(ans["usage"])
        spent += price - reserve
        row.update(
            usage=ans["usage"],
            charged_units=price,
            model=ans["model"],
            id=ans["id"],
            stop=choice["finish_reason"],
            upper_yuan=price / 1e8,
            cumulative_upper=spent / 1e8,
            fingerprint=ans.get("system_fingerprint"),
        )
        msg = choice["message"]
        delta = dict(role="assistant", content=msg.get("content") or "")
        if msg.get("tool_calls"):
            delta["tool_calls"] = [
                dict(c, index=i) for i, c in enumerate(msg["tool_calls"])
            ]
        row["response"] = delta
        check(
            all(t["function"]["name"] in allowed for t in delta.get("tool_calls", [])),
            "blocked tool",
        )
        s = ""
        for part, reason in [(delta, None), ({}, choice["finish_reason"])]:
            ev = dict(
                id=ans["id"],
                created=ans["created"],
                model=ans["model"],
                object="chat.completion.chunk",
                choices=[dict(index=0, delta=part, finish_reason=reason)],
            )
            if reason:
                ev["usage"] = ans["usage"]
            s += "data: " + json.dumps(ev) + "\n\n"
        with (bus / "response.tmp").open("x") as f:
            f.write(s + "data: [DONE]\n\n")
        (bus / "response.tmp").rename(bus / "reply")
    except Exception as e:
        row["error"] = type(e).__name__
        raise
    finally:
        row["finished"] = time.time()
        put(file, row)
