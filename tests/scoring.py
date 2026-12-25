import io
import json
import os
import subprocess
import tempfile
from pathlib import Path
from unittest.mock import patch

assert len(list(Path("tasks").glob("magic-task-*"))) == 16, "Expected 16 tasks"
n = 0
for d in sorted(Path("tasks").glob("magic-task-*")):
    p = d / "tests/run_judge.py"
    g = json.loads((p.parent / "ground_truth.json").read_text())
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(
            [
                "bash",
                "-ec",
                (d / "solution/solve.sh").read_text().replace("/app/output", tmp),
            ],
            check=True,
        )
        a = Path(tmp) / "answer.json"
        pred = json.loads(a.read_text())
        assert pred["answer"] == str(g["reference"]["gt_answer"])
        l3 = g["level"] == "L3"
        if l3:
            assert pred["mechanism"] == g["reference"]["mechanism"]
        code = p.read_text().replace("/app/output", tmp).replace("/logs/verifier", tmp)
        for x, y in [(1, 1), (0, 0), (2, 1)] + (
            [(0, 1), (1, 0), (1, None)] if l3 else []
        ):
            a.write_text(
                json.dumps(
                    dict(
                        pred, coarse="IGNORE_ME", reasoning="IGNORE_ME", key_moments=[]
                    )
                )
            )
            r = Path(tmp) / "reward.json"
            r.unlink(missing_ok=True)
            if y is None:
                a.write_text(json.dumps({"answer": pred["answer"]}))

            def fake(req, timeout):
                assert b"IGNORE_ME" not in req.data
                data = json.loads(json.loads(req.data)["messages"][1]["content"])
                assert (
                    set(data["reference"])
                    == ({"answer", "mechanism"} if l3 else {"answer"})
                    == set(data["submission"])
                )
                return io.BytesIO(
                    json.dumps(
                        {
                            "choices": [
                                {
                                    "message": {
                                        "content": json.dumps(
                                            dict(
                                                answer=x,
                                                mechanism=1 if y is None else y,
                                            )
                                        )
                                    }
                                }
                            ]
                        }
                    ).encode()
                )

            with (
                patch.dict(
                    os.environ,
                    MB_JUDGE_BASE="https://example.invalid",
                    MB_JUDGE_KEY="mock",
                    MB_JUDGE_MODEL="mock",
                ),
                patch("urllib.request.urlopen", fake),
            ):
                try:
                    exec(code, {"__file__": str(p)})
                except SystemExit as e:
                    assert e.code == int(x == 2)
            if x == 2:
                assert not r.exists()
            else:
                score = json.loads(r.read_text())
                assert score["main"] == int(bool(x and y)) and score["answer"] == x
                if l3:
                    assert score["mechanism"] == (y or 0)
            n += 1
assert n == 66
print("PASS: 16 tasks, 66 offline checks. Mock judge only.")
