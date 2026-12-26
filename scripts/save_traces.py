"""Harbor 0.31 job plugin for private, per-trial MagicBench trajectories."""

import asyncio
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from harbor.agents.installed.deepseek_harness import DeepSeekHarness
from harbor.models.trajectories.trajectory import Trajectory


def read_trace(agent: Path):
    """Use Harbor's own ATIF writer or convert real dsh events from this trial."""
    def usable(trace):
        return trace and any(step.source == "agent" and (step.message or step.tool_calls or step.observation)
                             for step in trace.steps)

    path = agent / "trajectory.json"
    if path.is_file() and not path.is_symlink():
        try:
            trace = Trajectory.model_validate_json(path.read_bytes())
            if usable(trace):
                return trace, False
        except ValueError:
            pass
    events = agent / "dsh-events.jsonl"
    if events.is_file() and not events.is_symlink():
        trace = DeepSeekHarness.convert_events_to_trajectory(events)
        if usable(trace):
            return trace, True
    raise ValueError("no usable ATIF or DeepSeek events")


def save_trial(trial: Path, destination: Path):
    agent = trial / "agent"
    if trial.is_symlink() or agent.is_symlink():
        raise ValueError("unexpected log path")
    trace, recovered = read_trace(agent)
    # Harbor scrubs logs before the trial-end hook. Also mask known keys in
    # converted events. Do not duplicate entire log directories or verifier data.
    text = trace.model_dump_json(exclude_none=True, indent=2)
    for name in ("DEEPSEEK_API_KEY", "MB_JUDGE_KEY"):
        key = os.getenv(name, "").strip()
        if key:
            text = text.replace(json.dumps(key, ensure_ascii=False)[1:-1], "[REDACTED]")
    destination.mkdir(mode=0o700, parents=True, exist_ok=True)
    target = destination / trial.name
    with TemporaryDirectory(dir=destination) as tmp:
        folder = Path(tmp) / "trial"
        folder.mkdir(mode=0o700)
        file = folder / "trajectory.json"
        file.write_text(text + "\n", encoding="utf-8")
        Trajectory.model_validate_json(file.read_bytes())
        if target.exists():
            raise FileExistsError(target)
        folder.rename(target)
    return target / "trajectory.json", recovered


class SaveTraces:
    """Save on END, after Harbor has collected and scrubbed the agent logs."""

    def __init__(self, output_dir="trajectories"):
        self.root = Path(output_dir).resolve()
        self.pending = set()

    async def on_job_start(self, job):
        self.dest = self.root / Path(job.job_dir).resolve().name
        self.dest.mkdir(mode=0o700, parents=True, exist_ok=True)
        job.on_trial_started(self.started)
        job.on_trial_ended(self.ended)
        print(f"[MagicBench] 轨迹保存目录 {self.dest}", flush=True)

    async def started(self, event):
        self.pending.add(event.trial_name)

    async def ended(self, event):
        name = event.trial_name
        if not name or name in (".", "..") or Path(name).name != name:
            raise ValueError("invalid trial name")
        self.pending.add(name)
        try:
            trial = Path(event.config.trials_dir) / name
            path, recovered = await asyncio.to_thread(save_trial, trial, self.dest)
        except (OSError, ValueError, RuntimeError) as exc:
            print(f"[MagicBench] 轨迹未保存 {name} ({type(exc).__name__})，请保留原始作业目录。",
                  file=sys.stderr, flush=True)
            return
        self.pending.discard(name)
        action = "已从事件日志恢复" if recovered else "已保存"
        print(f"[MagicBench] 轨迹{action} {path}", flush=True)

    async def on_job_end(self, job_result):
        if self.pending:
            failures = ", ".join(sorted(self.pending))
            print(f"[MagicBench] 轨迹缺失或未完成保存，请检查 {failures}", file=sys.stderr, flush=True)
