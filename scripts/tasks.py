"""Validate pilot task sources and videos, and stage local Harbor tasks."""

import hashlib
import json
import os
import re
import shutil
import tomllib
from pathlib import Path as P
from urllib.parse import urlsplit

ROOT = P(__file__).resolve().parents[1]
HASHES = json.loads((ROOT / "scripts/sha256.json").read_text(encoding="utf-8"))
IMAGE = "magicbench/base:latest"
AGENT_HOST = "api.deepseek.com"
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


def judge_api_host(base):
    """Accept one HTTPS API origin, never a wildcard, IP range, or embedded credentials."""
    try:
        url = urlsplit(base)
        host = url.hostname or ""
        if (
            url.scheme == "https"
            and url.netloc.lower() in {host, host + ":443"}
            and len(host) <= 253
            and re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", host)
            and not host.endswith(".localhost")
            and not re.search(r"[\x00-\x20\x7f?#\\]", base)
        ):
            return host
    except ValueError:
        pass
    raise ValueError("Set MB_JUDGE_BASE to the judge's HTTPS API base, e.g. https://judge.example.org/v1")


def stage(t, base, video, *, judge_host):
    """Export a local task. None selects the offline oracle self-test."""
    (t / "environment").mkdir(parents=True)
    shutil.copyfile(base / "instruction.md", t / "instruction.md")
    shutil.copytree(base / "solution", t / "solution")
    (t / "solution/solve.sh").chmod(0o755)
    (t / "tests").mkdir()
    for f in ("quality.toml", "ground_truth.json", "run_judge.py"):
        shutil.copyfile(base / "tests" / f, t / "tests" / f)
    cfg = (base / "task.toml").read_text(encoding="utf-8")
    cfg = cfg.replace("[agent]", "[agent]\nuser = 'agent'")
    if judge_host is None:
        shutil.copyfile(ROOT / "harbor/mock_judge.py", t / "tests/mock.py")
        write(t / "tests/original.sh", (base / "tests/test.sh").read_text(encoding="utf-8"), 0o755)
        write(t / "tests/test.sh", "#!/bin/bash\nexec python3 /tests/mock.py\n", 0o755)
        cfg = cfg[: cfg.index("[verifier.env]")] + cfg[cfg.index("[environment]") :]
    else:
        shutil.copyfile(base / "tests/test.sh", t / "tests/test.sh")
        (t / "tests/test.sh").chmod(0o755)
    resources = cfg.split("[environment]\n", 1)[1]
    cfg += f'docker_image = "{IMAGE}"\n'
    if judge_host is not None:
        # Each sandbox keeps one allowlist for its lifetime. No policy handoff.
        # Omit the verifier image override so Harbor uploads tests only to the verifier.
        cfg += network_policy(AGENT_HOST)
        cfg += "\n[verifier.environment]\n" + resources + network_policy(judge_host)
    write(t / "task.toml", cfg)
    write(t / "environment/docker-compose.yaml", compose_text(video, offline=judge_host is None))


def network_policy(host):
    return f'network_mode = "allowlist"\nallowed_hosts = {json.dumps([host])}\n'


def compose_text(video, *, offline):
    """Mount the one verified local clip. Compose interprets a single $ as interpolation."""
    main = dict(
        image=IMAGE,
        pull_policy="never",
        command=["sleep", "infinity"],
        volumes=[dict(type="bind", source=video.as_posix().replace("$", "$$"),
                      bind={"create_host_path": False},
                      target="/app/data/video.mp4", read_only=True)],
    )
    if offline:
        main["network_mode"] = "none"
    return json.dumps({"services": {"main": main}}, indent=2) + "\n"


if __name__ == "__main__":
    for i in IDS:
        print(source(i).name, "OK")
