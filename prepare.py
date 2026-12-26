"""Download pinned videos, then export local Harbor tasks.

    python prepare.py --download --tasks 001 013
    python prepare.py --tasks 001 013 --export dataset --judge mock   # oracle self-test
    python prepare.py --export dataset --judge llm                    # API-only evaluation
"""

import argparse
import hashlib
import os
import shutil
import tempfile
import tomllib
from pathlib import Path
from urllib.request import urlopen

from scripts.tasks import IDS, MEDIA, ROOT, judge_api_host, source, stage, video_for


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
    cli.add_argument("--judge", choices=("mock", "llm"),
                     help="required for --export: mock runs offline, llm allows only the API hosts")
    args = cli.parse_args()
    if args.export:
        if not args.judge:
            cli.error("--export requires --judge mock (offline self-test) or --judge llm (API evaluation)")
        try:
            host = judge_api_host(os.getenv("MB_JUDGE_BASE", "")) if args.judge == "llm" else None
        except ValueError as exc:
            cli.error(str(exc))
        args.export.mkdir(parents=True)
    for number in args.tasks:
        base = source(number)
        if args.download:
            download(base)
        video, _ = video_for(number, base)
        if args.export:
            stage(args.export / base.name, base, video, judge_host=host)
        print(number, video.name, "OK", flush=True)
