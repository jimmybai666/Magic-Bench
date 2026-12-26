"""Exercise Harbor's plugin loader and dsh converter locally, without a provider."""

import asyncio
import contextlib
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from harbor.agents.installed.deepseek_harness import DeepSeekHarness
from harbor.cli.job_plugins import attach_job_plugin, finalize_job_plugins
from harbor.models.trajectories.trajectory import Trajectory


class TraceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.job_dir = Path(tmp.name) / "jobs" / "pilot"
        self.root = Path(tmp.name) / "trajectories"
        self.dest = self.root / "pilot"
        self.stdout = io.StringIO()
        self.stderr = io.StringIO()
        self.enterContext(contextlib.redirect_stdout(self.stdout))
        self.enterContext(contextlib.redirect_stderr(self.stderr))
        self.enterContext(patch.dict(os.environ, dict(DEEPSEEK_API_KEY="example-agent-secret",
                                                     MB_JUDGE_KEY="example-judge-secret")))
        self.plugin = await attach_job_plugin(self, "scripts.save_traces:SaveTraces",
                                              kwargs={"output_dir": str(self.root)})

    def on_trial_started(self, fn):
        self.start = fn

    def on_trial_ended(self, fn):
        self.end = fn

    async def trial(self, name, mode):
        event = SimpleNamespace(trial_name=name, config=SimpleNamespace(trials_dir=self.job_dir))
        await self.start(event)
        agent = self.job_dir / name / "agent"
        agent.mkdir(parents=True)
        events = agent / "dsh-events.jsonl"
        if mode == "missing":
            return event
        lines = [
            dict(type="session", sessionId=name),
            dict(type="tool_call", callId="1", tool="bash", input=dict(command="ffprobe video.mp4")),
            dict(type="tool_result", callId="1", result="25s", status="ok"),
            dict(type="status", phase="step_end"),
            dict(type="tool_call", callId="2", tool="read_image", input=dict(path="frame.jpg")),
            dict(type="tool_result", callId="2", result="example-agent-secret", status="ok"),
            dict(type="status", phase="step_end"),
            dict(type="text", text="完成"),
        ]
        events.write_text("\n".join(json.dumps(v) for v in lines), encoding="utf-8")
        atif = agent / "trajectory.json"
        if mode == "native":
            trace = DeepSeekHarness.convert_events_to_trajectory(events, instruction="任务")
            atif.write_text(trace.model_dump_json(), encoding="utf-8")
            events.unlink()
        elif mode == "broken":
            atif.write_text("{")
        (agent / "config.json").write_text("not part of the trace")
        return event

    async def test_save_before_job_end_and_recover(self):
        trials = [await self.trial(f"magic-task-00{i}__abc", mode)
                  for i, mode in enumerate(["native", "events", "broken"], 1)]
        await asyncio.gather(*(self.end(t) for t in trials))
        for t in trials:
            folder = self.dest / t.trial_name
            path = folder / "trajectory.json"
            self.assertEqual(list(folder.iterdir()), [path])
            raw = path.read_bytes()
            self.assertNotIn(b"example-agent-secret", raw)
            trace = Trajectory.model_validate_json(raw)
            self.assertEqual(trace.session_id, t.trial_name)
            self.assertEqual([c.function_name for s in trace.steps for c in s.tool_calls or []],
                             ["bash", "read_image"])
        self.assertEqual(self.stdout.getvalue().count("已从事件日志恢复"), 2)
        await finalize_job_plugins([self.plugin], None)
        self.assertFalse(self.stderr.getvalue())

    async def test_missing_and_interrupted(self):
        trial = await self.trial("magic-task-013__none", "missing")
        await self.end(trial)
        self.assertIn(trial.trial_name, self.stderr.getvalue())
        self.assertFalse((self.dest / trial.trial_name).exists())
        interrupted = await self.trial("magic-task-014__stopped", "missing")
        await finalize_job_plugins([self.plugin], None)
        self.assertIn(interrupted.trial_name, self.stderr.getvalue())

    async def test_never_overwrite(self):
        t = await self.trial("magic-task-001__retry", "native")
        await self.end(t)
        path = self.dest / t.trial_name / "trajectory.json"
        before = path.read_bytes()
        await self.end(t)
        self.assertIn("FileExistsError", self.stderr.getvalue())
        self.assertEqual(path.read_bytes(), before)
