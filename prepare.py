"""Download pinned videos, then export standalone Harbor tasks.

    python prepare.py --download --tasks 001 013
    python prepare.py --tasks 001 013 --export dataset --judge mock   # oracle self-test
    python prepare.py --export dataset                                # all 16, LLM judge
"""

import argparse
import hashlib
import os
import shutil
import tempfile
import tomllib
from pathlib import Path
from urllib.request import urlopen

from scripts.tasks import IDS, MEDIA, ROOT, source, stage, video_for


def download(base):
    name = tomllib.loads((base / "task.toml").read_text(encoding="utf-8"))["metadata"]["task_id"]
    folder = Path(os.getenv("MB_VIDEOS", ROOT / "videos"))
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / (name + ".mp4")
    if dest.exists():
        return
    url = f"https://huggingface.co/datasets/baibaidelaobai/MagicBench-toy16/resolve/{MEDIA['revision']}/videos/{dest.name}"
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        path = Path(tmp) / dest.name
        with urlopen(url, timeout=90) as stream, path.open("wb") as target:
            shutil.copyfileobj(stream, target)
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != MEDIA["sha256"][name]:
                raise ValueError(f"HF checksum mismatch: {name}")
        path.replace(dest)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("--tasks", nargs="+", choices=IDS, default=IDS)
    cli.add_argument("--download", action="store_true")
    cli.add_argument("--export", type=Path, help="new directory to write Harbor tasks into")
    cli.add_argument("--judge", choices=("llm", "mock"), default="llm",
                     help="llm: MB_JUDGE_* API (default). mock: local exact match, for oracle")
    cli.add_argument("--net", choices=("offline", "public"), default="offline",
                     help="offline: no network in the agent container (oracle, terminus-2). "
                          "public: for agents installed in the container (claude-code, codex)")
    args = cli.parse_args()
    if args.export:
        args.export.mkdir(parents=True)
    for number in args.tasks:
        base = source(number)
        if args.download:
            download(base)
        video, digest = video_for(number, base)
        if args.export:
            stage(args.export.resolve() / base.name, base, video, args.judge, args.net == "offline")
        print(number, video.name, "OK", flush=True)
