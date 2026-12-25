"""Validate pilot task sources and videos, and stage standalone Harbor tasks."""

import hashlib
import json
import os
import shutil
import tomllib
from pathlib import Path as P

ROOT = P(__file__).resolve().parents[1]
HASHES = json.loads((ROOT / "scripts/sha256.json").read_text(encoding="utf-8"))
IMAGE = "magicbench/base:latest"
MEDIA = json.loads((ROOT / "scripts/videos.json").read_text(encoding="utf-8"))
IDS = [f"{n:03}" for n in range(1, 17)]


def source(number):
    name = "magic-task-" + number
    base = ROOT / "tasks" / name
    hashes = {k: v for k, v in HASHES.items() if k.startswith(name + "/")}
    if len(hashes) != 7:
        raise ValueError("Expected 001..016")
    for rel, digest in hashes.items():
        if hashlib.sha256((base.parent / rel).read_bytes()).hexdigest() != digest:
            raise ValueError("Pilot mismatch: " + rel)
    return base


def video_for(number, base):
    metadata = tomllib.loads((base / "task.toml").read_text(encoding="utf-8"))["metadata"]
    video = (
        P(os.getenv("MB_VIDEOS", ROOT / "videos")) / (metadata["task_id"] + ".mp4")
    ).resolve(strict=True)
    with video.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    if digest != MEDIA["sha256"][metadata["task_id"]]:
        raise ValueError("Pilot video mismatch")
    return video, digest


def write(path, text, mode=None):
    path.write_text(text, encoding="utf-8", newline="\n")
    if mode is not None:
        path.chmod(mode)


def stage(t, base, video, judge="llm", offline=True):
    """Write one standalone Harbor task at t.

    judge="llm": the original verifier, which calls MB_JUDGE_* from the verifier container.
    judge="mock": a local exact-match judge, for oracle self-tests without a paid API.
    offline: the agent container gets no network interface (docker network_mode: none).
    """
    (t / "environment").mkdir(parents=True)
    shutil.copyfile(base / "instruction.md", t / "instruction.md")
    shutil.copytree(base / "solution", t / "solution")
    (t / "solution/solve.sh").chmod(0o755)
    (t / "tests").mkdir()
    for f in ("quality.toml", "ground_truth.json", "run_judge.py"):
        shutil.copyfile(base / "tests" / f, t / "tests" / f)
    cfg = (base / "task.toml").read_text(encoding="utf-8")
    cfg = cfg.replace("[agent]", "[agent]\nuser = 'agent'")
    if judge == "mock":
        shutil.copyfile(ROOT / "harbor/mock_judge.py", t / "tests/mock.py")
        write(t / "tests/original.sh", (base / "tests/test.sh").read_text(encoding="utf-8"), 0o755)
        write(t / "tests/test.sh", "#!/bin/bash\nexec python3 /tests/mock.py\n", 0o755)
        cfg = cfg[: cfg.index("[verifier.env]")] + cfg[cfg.index("[environment]") :]
    else:
        shutil.copyfile(base / "tests/test.sh", t / "tests/test.sh")
        (t / "tests/test.sh").chmod(0o755)
    write(t / "task.toml", cfg + f'docker_image = "{IMAGE}"\n')
    main = dict(
        image=IMAGE,
        pull_policy="never",
        command=["sleep", "infinity"],
        volumes=[dict(type="bind", source=video.as_posix().replace("$", "$$"),
                      target="/app/data/video.mp4", read_only=True)],
    )
    if offline:
        main["network_mode"] = "none"
    write(t / "environment/docker-compose.yaml",
          json.dumps({"services": {"main": main}}, indent=2) + "\n")


if __name__ == "__main__":
    for i in IDS:
        print(source(i).name, "OK")
