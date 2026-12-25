"""Validate Pilot sources, then stage only the current task."""

import hashlib
import json
import os
import shutil
import tomllib
from pathlib import Path as P

ROOT = P(__file__).resolve().parents[1]
HASHES = json.loads((ROOT / "scripts/sha256.json").read_text())
IMAGE = "magicbench/agent:dsh-0.3.0-rc.4"
MEDIA = json.loads((ROOT / "scripts/videos.json").read_text())
IDS = [f"{n:03}" for n in range(1, 17)]


def source(number):
    name = "magic-task-" + number
    base = (ROOT / "tasks") / name
    hashes = {k: v for k, v in HASHES.items() if k.startswith(name + "/")}
    if len(hashes) != 7:
        raise ValueError("Expected 001..016")
    for rel, digest in hashes.items():
        if hashlib.sha256((base.parent / rel).read_bytes()).hexdigest() != digest:
            raise ValueError("Pilot mismatch: " + rel)
    return base


def video_for(number, base):
    metadata = tomllib.loads((base / "task.toml").read_text())["metadata"]
    video = (
        P(os.getenv("MB_VIDEOS", ROOT / "videos")) / (metadata["task_id"] + ".mp4")
    ).resolve(strict=True)
    if not video.is_file():
        raise ValueError("Missing video")
    with video.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    if digest != MEDIA["sha256"][metadata["task_id"]]:
        raise ValueError("Pilot video mismatch")
    return video, digest


def stage(t, base, video, token, live):
    (t / "environment").mkdir(parents=True)
    shutil.copyfile(base / "instruction.md", t / "instruction.md")
    cfg = (base / "task.toml").read_text()
    cfg = cfg.replace("[agent]", "[agent]\nuser = 'agent'")
    cfg = cfg[: cfg.index("[verifier.env]")] + cfg[cfg.index("[environment]") :]
    if live:
        (t / "tests").mkdir()
        (t / "tests/test.sh").write_text("#!/bin/sh\nexit 1\n")
        service = ROOT / "sandbox/relay.py"
    else:
        (t / "tests").mkdir()
        for f in ("quality.toml", "ground_truth.json", "run_judge.py"):
            shutil.copyfile(base / "tests" / f, t / "tests" / f)
        shutil.copyfile(base / "tests/test.sh", t / "tests/original.sh")
        shutil.copyfile(ROOT / "smoke_test/mock_judge.py", t / "tests/mock.py")
        (t / "tests/test.sh").write_text("#!/bin/bash\nexec python3 /tests/mock.py\n")
        service = ROOT / "smoke_test/mock_model.py"
    if live is None:
        shutil.copytree(base / "solution", t / "solution")
        (t / "solution/solve.sh").chmod(0o755)
        service = None
    (t / "tests/test.sh").chmod(0o755)
    (t / "task.toml").write_text(cfg + f'\ndocker_image = "{IMAGE}"\n')
    # Only task-local copies are mounted. Keep the original dataset outside the sandbox.
    mounts = []
    for src, target in [(service, "/opt/service.py"), (video, "/app/data/video.mp4")]:
        if src is None:
            continue
        local = t / "environment" / P(target).name
        shutil.copyfile(src, local)
        local.chmod(0o444)
        mounts.append((local, target, True))
    volumes = [
        dict(type="bind", source=str(p).replace("$", "$$"), target=dest, read_only=ro)
        for p, dest, ro in mounts
    ]
    main = dict(
        image=IMAGE,
        pull_policy="never",
        network_mode="none",
        labels={"org.magicbench.trial": token},
        security_opt=["no-new-privileges:true"],
        command=["python3", "/opt/service.py"] if service else ["sleep", "infinity"],
        volumes=volumes,
    )
    (t / "environment/docker-compose.yaml").write_text(
        json.dumps({"services": {"main": main}}, indent=2)
    )


if __name__ == "__main__":
    for i in range(1, 17):
        print(source(f"{i:03}").name, "OK")
