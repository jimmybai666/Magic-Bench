import argparse
import json
import os
import shutil
import signal
import subprocess as sp
import sys
import tempfile
import time
import uuid
from pathlib import Path as P

from scripts import gateway as g
from scripts.bridge import Bridge
from scripts.gateway import check, put
from scripts.state import balance, lock, manifest, requests
from scripts.tasks import IDS, ROOT, source, stage, video_for
from scripts.trace import inspect_trace
from summarize import summarize


def run(root, task, key, live):
    base = source(task)
    video, digest = video_for(task, base)
    name = base.name
    out = root / "results" / task
    out.mkdir(parents=True)
    (out / "images").mkdir()
    jobs = root / "jobs" / task
    jobs.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=root) as scratch:
        w = P(scratch)
        bus = w / "bus"
        bus.mkdir()
        t = w / name
        token = uuid.uuid4().hex
        stage(t, base, video, token, live)
        shutil.copyfile(t / "instruction.md", out / "instruction.md")
        put(
            out / "input.json",
            dict(video=video.name, sha256=digest, mode="live" if live else "mock"),
        )
        start = time.time()
        cmd = f"harbor run -y -p {name} -a deepseek-harness -m deepseek/{g.model} --base-url http://127.0.0.1:18180/v1 --api-format openai_chat_completions --ak enable_vision=true --ak disable_web_search=true --ak skip_install=true --ek auto_mounting=false --max-retries 0 -n 1 -o jobs".split()
        if live:
            cmd.append("--disable-verification")
        env = {
            k: os.environ[k]
            for k in ("HOME", "PATH", "LANG", "DOCKER_HOST", "XDG_RUNTIME_DIR")
            if k in os.environ
        }
        env.update(
            DEEPSEEK_API_KEY="unused",
            LITELLM_LOCAL_MODEL_COST_MAP="True",
            MB_JUDGE_BASE="http://127.0.0.1",
            MB_JUDGE_KEY="unused",
            MB_JUDGE_MODEL="local-exact",
        )
        n = initial = len(requests(root, task))
        end = time.monotonic() + 1800
        bridge = Bridge(token, env, end)
        with (out / "harbor.log").open("w") as log:
            proc = sp.Popen(
                cmd,
                cwd=w,
                env=env,
                stdout=log,
                stderr=log,
                stdin=sp.DEVNULL,
                start_new_session=True,
            )
            try:
                while proc.poll() is None:
                    check(time.monotonic() < end, "timeout")
                    if live:
                        n = bridge.poll(bus, out, n, key)
                    time.sleep(0.5)
            finally:
                if proc.poll() is None:
                    os.killpg(proc.pid, signal.SIGINT)
                    try:
                        proc.wait(20)
                    except sp.TimeoutExpired:
                        os.killpg(proc.pid, signal.SIGKILL)
                        proc.wait()
                if (w / "jobs").exists():
                    shutil.copytree(w / "jobs", jobs, dirs_exist_ok=True, symlinks=True)
                put(
                    out / "elapsed.json",
                    dict(seconds=time.time() - start, exit=proc.poll(), started=start),
                )
        check(
            proc.returncode == 0
            and (not live or n > initial)
            and not list(jobs.rglob("exception.txt")),
            "Harbor",
        )
        for fn in ["trajectory.json", "answer.json"]:
            paths = list(jobs.rglob(fn))
            if live and fn == "answer.json" and not paths:
                continue
            check(len(paths) == 1 and paths[0].resolve().is_relative_to(jobs), fn)
            shutil.copyfile(paths[0], out / fn)
        tr = json.loads((out / "trajectory.json").read_text())
        calls = [c for st in tr["steps"] for c in (st.get("tool_calls") or [])]
        trials = list(jobs.glob("*/*/result.json"))
        check(
            len(trials) == 1
            and not json.loads(trials[0].read_text()).get("exception_info"),
            "Harbor trial failed",
        )
        if not live:
            trial = next(jobs.rglob("trajectory.json")).parents[1]
            sp.run(
                [sys.executable, str(ROOT / "smoke_test/audit.py"), str(trial.parent)],
                check=True,
            )
            audit = json.loads((trial.parent / "audit.json").read_text())[0]
            put(
                out / "completed.json",
                dict(
                    mock=True,
                    requests=audit["requests"],
                    tools=len(calls),
                    images=len(audit["images"]),
                    upper_yuan=0,
                ),
            )
            return
        rows = [json.loads(f.read_text()) for f in sorted(out.glob("request-*.json"))]
        check(
            rows[-1]["stop"] == "stop"
            and [c["function_name"] for c in calls]
            == [
                c["function"]["name"]
                for r in rows
                for c in r["response"].get("tool_calls", [])
            ],
            "trace/stop",
        )
        check(
            not any(c["function_name"] == "read_image" for c in calls)
            or any(r["images"] for r in rows),
            "no image transmitted",
        )
        try:
            answer = json.loads((out / "answer.json").read_text())
        except (FileNotFoundError, ValueError):
            answer = None
        event_file = next(jobs.rglob("trajectory.json")).with_name("dsh-events.jsonl")
        events = (
            [
                json.loads(line)
                for line in event_file.read_text().splitlines()
                if line.startswith("{")
            ]
            if event_file.exists()
            else []
        )
        trace = inspect_trace(rows, tr["steps"], events)
        put(out / "image-evidence.json", trace)
        fields = ["answer"] + (["mechanism"] if int(task) > 10 else [])
        valid = isinstance(answer, dict) and all(
            isinstance(answer.get(k), str) and answer[k].strip() for k in fields
        )
        put(
            out / "completed.json",
            dict(
                valid_submission=valid,
                read_calls=trace["read_calls"],
                no_read_image=trace["no_read_image"],
                unverified_reads=trace["unverified_reads"],
                requests=n,
                tools=len(calls),
                images=len({i["file"] for r in rows for i in r["images"]}),
                upper_yuan=sum(r["upper_yuan"] for r in rows),
            ),
        )


def archive_attempt(root, task):
    dest = root / "attempts" / task / str(time.time_ns())
    for folder in ("results", "jobs"):
        old = root / folder / task
        if old.exists():
            dest.mkdir(parents=True, exist_ok=True)
            old.rename(dest / ("output" if folder == "results" else "jobs"))


def batch(root, key):
    plan = manifest(root)
    live = plan["mode"] == "live"
    g.spent = balance(root)
    put(root / "status.json", dict(state="running", model_upper_cny=g.spent / 1e8))
    failed = []
    try:
        for number in plan["tasks"]:
            out = root / "results" / number
            if (out / "completed.json").exists():
                continue
            if live and not g.allow(len(requests(root, number)) + 1, g.spent):
                failed.append(number)
                print(number, "request or budget limit reached", flush=True)
                continue
            video_for(number, source(number))
            archive_attempt(root, number)
            print(number, "running", flush=True)
            try:
                run(root, number, key, live)
            except Exception as exc:
                failed.append(number)
                out.mkdir(exist_ok=True, parents=True)
                put(out / "failure.json", dict(error=type(exc).__name__))
                print(
                    number,
                    "failed",
                    type(exc).__name__,
                    str(exc) if isinstance(exc, RuntimeError) else "",
                    flush=True,
                )
                if isinstance(exc, (OSError, sp.TimeoutExpired)) or g.spent >= g.cap:
                    raise
            else:
                print(number, "completed", flush=True)
        put(
            root / "status.json",
            dict(
                state="partial" if failed else "completed",
                failed=failed,
                model_upper_cny=g.spent / 1e8,
            ),
        )
    except BaseException as e:
        put(
            root / "status.json",
            dict(
                state="stopped", error=type(e).__name__, model_upper_cny=g.spent / 1e8
            ),
        )
        raise
    finally:
        summarize(root)
    return int(bool(failed))


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(
        description="Protocol B. Default: mock endpoints. Use --live for paid calls."
    )
    select = parser.add_mutually_exclusive_group(required=True)
    select.add_argument("--tasks", nargs="+", choices=IDS)
    select.add_argument("--all", action="store_true")
    select.add_argument("--resume", type=P)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Run without Python optimization")
    mode = "live" if args.live else "mock"
    key = os.environ.pop("DEEPSEEK_API_KEY", "").strip() if args.live else None
    if args.live:
        check(
            key and os.getenv("MB_CONFIRM_PRICING") == "yes",
            "Set DEEPSEEK_API_KEY and confirm pricing",
        )
        check(
            os.getenv("MB_MODEL", g.model) == g.model,
            "only deepseek-flash has a price table",
        )
    if args.resume:
        root = args.resume.resolve()
        check(manifest(root)["mode"] == mode, "resume mode mismatch")
    else:
        tasks = IDS if args.all else args.tasks
        check(len(set(tasks)) == len(tasks), "duplicate task")
        for num in tasks:
            video_for(num, source(num))
        root = ROOT / "runs" / f"{mode}-{time.time_ns()}"
        root.mkdir(parents=True)
        put(
            root / "manifest.json",
            dict(
                mode=mode,
                tasks=tasks,
                model=g.model,
                cap_cny=g.cap / 1e8 if args.live else 0,
            ),
        )
    print(root, flush=True)
    with lock(root):
        return batch(root, key)


if __name__ == "__main__":
    sys.exit(main())
