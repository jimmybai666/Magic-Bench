"""Verify all task layouts using placeholder videos. Requires Compose, no daemon."""

import json
import subprocess
import tempfile
from pathlib import Path

from harbor.models.task.task import Task

from scripts.tasks import IDS, source, stage

for mode in (False, True, None):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        video = root / "fixture.mp4"
        video.touch()
        targets = []
        for number in IDS:
            base = source(number)
            target = root / base.name
            stage(target, base, video, "test", mode)
            targets.append(str(target))
            cfg = Task(target).config
            assert cfg.agent.user == "agent"
            assert cfg.verifier.environment_mode.value == "separate"
            assert (target / "instruction.md").read_bytes() == (
                base / "instruction.md"
            ).read_bytes()
            assert (target / "tests/ground_truth.json").exists() == (mode is not True)
            assert (target / "solution").exists() == (mode is None)
            svc = json.loads((target / "environment/docker-compose.yaml").read_text())[
                "services"
            ]["main"]
            assert svc["network_mode"] == "none"
            assert all(
                v["read_only"]
                and Path(v["source"]).resolve().is_relative_to(target / "environment")
                for v in svc["volumes"]
            )
        subprocess.run(["harbor", "lint", *targets], check=True)
        print(
            {True: "live", False: "mock", None: "export"}[mode],
            len(targets),
            "OK",
            flush=True,
        )
