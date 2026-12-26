"""Offline export checks. No videos, API keys or Docker daemon required."""

import json
import tempfile
import unittest
from pathlib import Path

from harbor.models.task.task import Task
from harbor.models.task.verifier_mode import (
    resolve_task_verifier_mode,
    resolve_verifier_environment_definition,
)
from harbor.models.trial.config import AgentConfig, EnvironmentConfig, VerifierConfig
from harbor.trial.network_policy import resolve_trial_network_plan

from scripts.tasks import IDS, judge_api_host, source, stage


class PrepareTest(unittest.TestCase):
    def test_judge_api_host(self):
        self.assertEqual(judge_api_host("https://Judge.Example.org:443/v1"), "judge.example.org")
        for invalid in ("", "http://example.org", "https://*.test.org", "https://127.0.0.1",
                        "https://[::1]", "https://user:key@judge.org", "https://judge.org:8000",
                        "https://judge.org/?token=secret", "https://judge.org\n.evil.org"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                judge_api_host(invalid)

    def test_exports(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            clip = root / "fixture.mp4"
            clip.write_bytes(b"placeholder for a validated clip")
            for number in IDS:
                for host in (None, "judge.example.org"):
                    with self.subTest(number=number, judge_host=host):
                        base = source(number)
                        stage(root / "export", base, clip, judge_host=host)
                        t = root / f"moved {number} {host}"
                        (root / "export").rename(t)
                        self.check_export(t, base, clip, host)

    def check_export(self, t, base, clip, host):
        task = Task(t)
        verifier = resolve_verifier_environment_definition(task.config, task.paths)
        self.assertIsNotNone(verifier)
        self.assertFalse(verifier.bundled_tests)
        self.assertEqual(verifier.directory, task.paths.environment_dir)
        for name in ("ground_truth.json", "quality.toml", "run_judge.py"):
            self.assertEqual((t / "tests" / name).read_bytes(), (base / "tests" / name).read_bytes())

        env = task.paths.environment_dir
        main = json.loads((env / "docker-compose.yaml").read_text())["services"]["main"]
        mount, = main["volumes"]
        self.assertEqual(mount["source"], clip.as_posix().replace("$", "$$"))
        self.assertEqual(mount["target"], "/app/data/video.mp4")
        self.assertTrue(mount["read_only"])
        self.assertFalse(mount["bind"]["create_host_path"])
        self.assertEqual(list(env.iterdir()), [env / "docker-compose.yaml"])

        if host is None:
            self.assertEqual(main["network_mode"], "none")
            self.assertTrue((t / "tests/mock.py").is_file())
            self.assertNotIn("MB_JUDGE_", (t / "task.toml").read_text())
            return
        self.assertNotIn("network_mode", main)
        self.assertNotIn("networks", main)
        self.assertFalse((t / "tests/mock.py").exists())
        plan = resolve_trial_network_plan(
            task.config, AgentConfig(name="deepseek-harness", extra_allowed_hosts=["api.deepseek.com"]), EnvironmentConfig(type="docker"),
            VerifierConfig(), None, verifier_mode=resolve_task_verifier_mode(task.config),
            env_config=verifier.config,
        )
        self.assertEqual(plan.agent_env_baseline, plan.agent_phase)
        self.assertEqual(plan.verifier_env_baseline, plan.verifier_phase)
        for phase, allowed in ((plan.agent_phase, "api.deepseek.com"), (plan.verifier_phase, host)):
            self.assertEqual(phase.network_mode.value, "allowlist")
            self.assertEqual(phase.allowed_hosts, [allowed])
