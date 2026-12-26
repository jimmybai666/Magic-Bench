"""Launch an exported MagicBench task directory with Harbor 0.31."""

import argparse
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from scripts.tasks import AGENT_HOST, IDS, ROOT, judge_api_host, source, stage, video_for


def check_export(folder, live):
    tasks = sorted(path for path in folder.iterdir() if path.is_dir())
    valid_names = {f"magic-task-{n}" for n in IDS}
    if not tasks or any(t.name not in valid_names for t in tasks):
        raise ValueError("Expected a task directory exported by prepare.py.")
    for task in tasks:
        is_mock = (task / "tests/mock.py").is_file()
        if is_mock and live:
            raise ValueError(f"{task.name} is an offline task. Omit --live or re-export with --judge llm.")
        if not is_mock and not live:
            raise ValueError(f"{task.name}: live task. Add --live to allow API calls or re-export with --judge mock.")

    host = None
    if live:
        for key in ("DEEPSEEK_API_KEY", "MB_JUDGE_BASE", "MB_JUDGE_MODEL", "MB_JUDGE_KEY"):
            if not os.environ.get(key, "").strip():
                raise ValueError(f"Missing {key}")
        host = judge_api_host(os.environ["MB_JUDGE_BASE"])

    # Use the same exporter to validate network policy, mounts and scorer version.
    # Only small task files are staged here. Videos stay in their original location.
    with TemporaryDirectory() as tmp:
        for task in tasks:
            number = task.name.removeprefix("magic-task-")
            base = source(number)
            video, _ = video_for(number, base)
            expected = Path(tmp) / task.name
            stage(expected, base, video, judge_host=host)
            for file in expected.rglob("*"):
                if file.is_file():
                    actual = task / file.relative_to(expected)
                    if not actual.is_file() or actual.read_bytes() != file.read_bytes():
                        raise ValueError(f"Outdated or modified export: {actual}. Re-export with prepare.py.")
    return tasks


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("folder", type=Path, help="directory created with prepare.py --export")
    parser.add_argument("--live", action="store_true", help="run paid DeepSeek and judge APIs (default: offline Oracle)")
    parser.add_argument("-n", "--concurrency", type=int, default=1, help="parallel trials (default: 1)")
    parser.add_argument("-o", "--jobs-dir", type=Path, default=Path("../mb-jobs"))
    args = parser.parse_args(argv)
    if args.concurrency < 1:
        parser.error("-n must be positive")
    folder = args.folder.resolve()
    jobs = args.jobs_dir.resolve()
    try:
        tasks = check_export(folder, args.live)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))

    name = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d__%H-%M-%S-%f")
    cmd = [sys.executable, "-m", "harbor.cli.main", "run", "-y", "-p", str(folder),
           "-n", str(args.concurrency), "-o", str(jobs), "--job-name", name]
    if args.live:
        cmd += ["-a", "deepseek-harness", "-m", "deepseek/deepseek-flash",
                "--allow-agent-host", AGENT_HOST, "--ak", "enable_vision=true",
                "--ak", "disable_web_search=true", "--ak", "skip_install=true",
                "--atif-version", "1", "--plugin", "scripts.save_traces:SaveTraces"]
    else:
        cmd += ["-a", "oracle"]

    print(f"[MagicBench] Tasks {len(tasks)} · {'live API' if args.live else 'offline Oracle'} · {jobs / name}",
          flush=True)
    rc = subprocess.run(cmd, cwd=ROOT).returncode
    if args.live:
        traces = ROOT / "trajectories" / name
        for task in tasks:
            if not any(p.is_file() for p in traces.glob(f"{task.name}__*/trajectory.json")):
                print(f"Missing trajectory for {task.name}. Check {jobs / name}", file=sys.stderr)
                rc = rc or 1
    return rc


if __name__ == "__main__":
    sys.exit(main())
