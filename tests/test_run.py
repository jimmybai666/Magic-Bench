"""Exercise the launcher without Docker, API calls, or real clips."""

import contextlib
import io
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import run
from scripts.tasks import source, stage


class LauncherTest(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(TemporaryDirectory())
        self.root = Path(tmp)
        self.folder = self.root / "export with spaces"
        self.clip = self.root / "clip.mp4"
        self.enterContext(patch.object(run, "ROOT", self.root))
        self.enterContext(patch.object(run, "video_for", return_value=(self.clip, "")))
        self.launch = self.enterContext(patch("run.subprocess.run"))
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        self.err = self.enterContext(contextlib.redirect_stderr(io.StringIO()))
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def export(self, number="001", live=True):
        task = self.folder / f"magic-task-{number}"
        stage(task, source(number), self.clip, judge_host="judge.example.org" if live else None)
        return task

    def credentials(self):
        os.environ.update(DEEPSEEK_API_KEY="agent-secret", MB_JUDGE_KEY="judge-secret",
                          MB_JUDGE_MODEL="test", MB_JUDGE_BASE="https://judge.example.org/v1")

    def reject(self, *args):
        with self.assertRaises(SystemExit) as exit_info:
            run.main([str(self.folder), *args])
        self.assertEqual(exit_info.exception.code, 2)
        self.launch.assert_not_called()

    def test_oracle_needs_no_keys_and_propagates_failure(self):
        self.export(live=False)
        self.reject("--live")
        self.reject("-n", "0")
        self.launch.return_value.returncode = 7
        self.assertEqual(run.main([str(self.folder)]), 7)
        cmd = self.launch.call_args.args[0]
        self.assertEqual(cmd[cmd.index("-a")+1], "oracle")
        self.assertEqual(cmd[cmd.index("-n")+1], "1")
        self.assertNotIn("--plugin", cmd)

    def test_live_uses_fixed_flags_and_requires_a_trace_per_task(self):
        self.credentials()
        task = self.export()

        def simulate(cmd, cwd):
            self.assertEqual(cwd, self.root)
            self.assertEqual(cmd[1:4], ["-m", "harbor.cli.main", "run"])
            flags = {"-a": "deepseek-harness", "-m": "deepseek/deepseek-flash",
                     "-p": str(self.folder.resolve()), "--allow-agent-host": "api.deepseek.com",
                     "-n": "2", "-o": str(self.root.resolve()), "--atif-version": "1",
                     "--plugin": "scripts.save_traces:SaveTraces"}
            for flag, value in flags.items():
                self.assertEqual(cmd[cmd.index(flag, 4) + 1], value)
            self.assertEqual([cmd[i+1] for i, v in enumerate(cmd) if v == "--ak"],
                             ["enable_vision=true", "disable_web_search=true", "skip_install=true"])
            self.assertNotIn("secret", " ".join(cmd))
            name = cmd[cmd.index("--job-name")+1]
            trace = cwd / "trajectories" / name / (task.name + "__abc") / "trajectory.json"
            trace.parent.mkdir(parents=True)
            trace.write_text("{}")
            return subprocess.CompletedProcess(cmd, 0)

        self.launch.side_effect = simulate
        args = [str(self.folder), "--live", "-n", "2", "-o", str(self.root)]
        self.assertEqual(run.main(args), 0)
        self.export("013")
        self.assertEqual(run.main(args), 1)
        self.assertIn("magic-task-013", self.err.getvalue())

    def test_reject_before_launch(self):
        self.reject()
        task = self.export()
        self.reject()
        self.reject("--live")  # no credentials
        self.credentials()
        self.reject("--li")  # require the complete opt-in flag
        os.environ["MB_JUDGE_BASE"] = "https://different.example.org"
        self.reject("--live")
        self.credentials()
        config = task / "task.toml"
        config.write_text(config.read_text(encoding="utf-8").replace("allowlist", "public"),
                          encoding="utf-8")
        self.reject("--live")
        self.export("013", live=False)
        self.reject("--live")
        self.reject()
