from scripts.trace import inspect_trace

"""Small offline run, recovery, verifier and isolation regressions."""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import judge
import run
from scripts.bridge import Bridge
from scripts.gateway import cap, put, reserve
from scripts.state import balance, load, requests


class Protocol(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        put(self.root / "manifest.json", dict(mode="live", tasks=["001", "013"]))
        env = patch.dict(
            os.environ,
            MB_JUDGE_KEY="dummy",
            MB_JUDGE_BASE="https://example.invalid",
            MB_JUDGE_MODEL="mock",
        )
        env.start()
        self.addCleanup(env.stop)
        self.addCleanup(setattr, run.g, "spent", run.g.spent)

    def complete(self, number):
        d = self.root / "results" / number
        d.mkdir(parents=True)
        put(d / "input.json", dict(mode="live"))
        put(d / "completed.json", dict(requests=1))
        return d

    @patch("run.video_for")
    def test_resume(self, _):
        seen = []

        def attempt(root, number, key, live):
            seen.append(number)
            d = self.complete(number)
            put(d / "request-01.json", dict(charged_units=100))
            if len(seen) == 1:
                (d / "completed.json").unlink()
                raise RuntimeError("simulated interruption")

        with patch("run.run", side_effect=attempt):
            self.assertEqual(run.batch(self.root, "dummy"), 1)
            self.assertEqual(run.batch(self.root, "dummy"), 0)
        self.assertEqual(seen, ["001", "013", "001"])
        self.assertEqual(balance(self.root), 300)
        self.assertEqual(len(requests(self.root, "001")), 2)
        self.assertEqual(load(self.root / "summary.json")["completed"], 2)

    def test_unconfirmed_charge(self):
        d = self.complete("001")
        put(d / "request-01.json", dict(charged_units=reserve))
        with patch("run.run") as launch:
            self.assertEqual(run.batch(self.root, "dummy"), 1)
            launch.assert_not_called()
        self.assertGreater(2 * reserve, cap)

    def test_missing_submission(self):
        for number in ("001", "013"):
            self.complete(number)
        self.assertEqual(judge.grade(self.root), 0)
        summary = load(self.root / "summary.json")
        self.assertEqual(summary["mechanism_l3"], dict(n=1, mean=0))
        self.assertEqual(summary["main"], dict(n=2, mean=0))
        with patch("judge.subprocess.run") as call:
            judge.grade(self.root, True)
            call.assert_not_called()

    def test_judge_error(self):
        self.complete("013")
        with patch(
            "judge.subprocess.run",
            side_effect=subprocess.CalledProcessError(1, "fixture"),
        ) as call:
            self.assertEqual(judge.grade(self.root), 1)
            self.assertEqual(judge.grade(self.root), 1)
            self.assertEqual(call.call_count, 1)
            judge.grade(self.root, True)
            self.assertEqual(call.call_count, 2)
        self.assertEqual(load(self.root / "summary.json")["main"]["n"], 0)

    def test_isolation(self):
        b = Bridge("fixture", {}, 0)

        def result(data):
            return subprocess.CompletedProcess([], 0, stdout=data)

        for mode, rw in [("bridge", False), ("none", True), ("none", False)]:
            mounts = [
                dict(Type="bind", Destination=name, RW=rw)
                for name in ["/opt/service.py", "/app/data/video.mp4"]
            ]
            info = dict(
                HostConfig=dict(NetworkMode=mode, Privileged=False), Mounts=mounts
            )
            with patch.object(
                b,
                "docker",
                side_effect=[result(b"cid"), result(json.dumps([info])), result(b"")],
            ):
                if mode == "none" and not rw:
                    self.assertEqual(b.poll(None, None, 0, None), 0)
                else:
                    with self.assertRaises(RuntimeError):
                        b.poll(None, None, 0, None)

    def test_history_is_not_new_evidence(self):
        rows = [
            dict(
                response=dict(
                    tool_calls=[dict(function=dict(name="read_image"), id=i)]
                ),
                images=[dict(file="same.jpg", preceding_tool_ids=["a"])],
            )
            for i in ("a", "b")
        ]
        rows.append(dict(response={}, images=rows[0]["images"]))
        steps = [
            dict(observation=dict(results=[dict(source_call_id=i) for i in ("a", "b")]))
        ]
        events = [
            dict(type="tool_result", callId=i, status="completed") for i in ("a", "b")
        ]
        trace = inspect_trace(rows, steps, events)
        self.assertEqual(trace["read_calls"], 2)
        self.assertEqual(trace["unverified_reads"], 1)
