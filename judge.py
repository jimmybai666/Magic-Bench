"""Run the pinned Pilot judge after the sandbox has exited."""

import argparse
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

from scripts.gateway import put
from scripts.state import load, lock, manifest
from scripts.tasks import source
from summarize import summarize


def grade(root, retry=False):
    plan = manifest(root)
    if plan["mode"] != "live":
        raise ValueError("Only grade live runs")
    base = urlsplit(os.environ["MB_JUDGE_BASE"])
    if (
        base.scheme != "https"
        or not base.hostname
        or base.username
        or base.password
        or base.query
        or base.fragment
    ):
        raise ValueError("Use trusted HTTPS Judge base")
    env = {
        k: os.environ[k] for k in ("MB_JUDGE_BASE", "MB_JUDGE_KEY", "MB_JUDGE_MODEL")
    }
    if not all(env.values()):
        raise ValueError("Judge configuration missing")
    failed = []
    try:
        for number in plan["tasks"]:
            d = root / "results" / number
            if not (d / "completed.json").is_file():
                continue
            if load(d / "input.json").get("mode") != "live":
                raise ValueError("Expected live results")
            tests = source(number) / "tests"
            out = d / "judge"
            if (out / "reward.json").exists():
                continue
            if out.exists():
                if not retry:
                    failed.append(number)
                    continue
                out.rename(d / f"judge-failed-{time.time_ns()}")
            out.mkdir()
            code = (tests / "run_judge.py").read_text()
            # Preserve the original rubric and parsing; redirect only the two container paths.
            for old, new in [
                ("/logs/verifier", out),
                ("/app/output/answer.json", d / "answer.json"),
            ]:
                needle = repr(old)
                if code.count(needle) != 1:
                    raise ValueError("unexpected Pilot version")
                code = code.replace(needle, repr(str(new)))
            with tempfile.TemporaryDirectory() as tmp:
                p = Path(tmp) / "judge.py"
                for f in ("quality.toml", "ground_truth.json"):
                    (p.parent / f).write_bytes((tests / f).read_bytes())
                p.write_text(
                    """import urllib.request
class Direct(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args): return None
urllib.request.install_opener(urllib.request.build_opener(Direct,urllib.request.ProxyHandler({})))
"""
                    + code
                )
                try:
                    subprocess.run(
                        [sys.executable, "-I", "-B", str(p)],
                        env=env,
                        timeout=600,
                        check=True,
                    )
                except (subprocess.SubprocessError, OSError) as exc:
                    if not (out / "details.json").exists():
                        put(
                            out / "details.json",
                            dict(
                                status="judge_error",
                                note=type(exc).__name__,
                                needs_review=True,
                            ),
                        )
                    failed.append(number)
    finally:
        summarize(root)
    if failed:
        print("Judge incomplete, review before --retry-errors:", *failed)
    return int(bool(failed))


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("run", type=Path)
    cli.add_argument("--retry-errors", action="store_true")
    cli.add_argument("--confirm-paid", action="store_true", required=True)
    args = cli.parse_args()
    root = args.run.resolve()
    with lock(root):
        sys.exit(grade(root, args.retry_errors))
