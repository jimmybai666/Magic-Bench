"""Report every selected task, including ungraded and failed trials."""

import argparse
from pathlib import Path

from scripts.gateway import put
from scripts.state import load, lock, manifest, requests


def summarize(root):
    plan = manifest(root)
    rows = []
    for number in plan["tasks"]:
        d = root / "results" / number
        complete = load(d / "completed.json")
        judge = d / "judge"
        if plan["mode"] == "mock":
            judge = next((root / "jobs" / number).glob("*/*/verifier"), judge)
        traffic = [load(p) for p in requests(root, number)]
        row = dict(
            task=number,
            complete=bool(complete),
            seconds=load(d / "elapsed.json").get("seconds"),
            failure=load(d / "failure.json").get("error"),
            judge_status=load(judge / "details.json").get("status"),
            reward=load(judge / "reward.json") or None,
        )
        row.update(complete)
        if traffic:
            row["requests"] = len(traffic)
            row["model_upper_cny"] = sum(r["charged_units"] for r in traffic) / 1e8
            row["known_usage"] = {
                k: sum(r.get("usage", {}).get(k, 0) for r in traffic)
                for k in (
                    "prompt_tokens",
                    "completion_tokens",
                    "prompt_cache_hit_tokens",
                )
            }
        rows.append(row)
    scored = [
        r["reward"]
        for r in rows
        if r["reward"] and r["complete"] and plan["mode"] == "live"
    ]

    def rate(field):
        values = [s[field] for s in scored if field in s]
        return dict(n=len(values), mean=sum(values) / len(values) if values else None)

    summary = dict(
        mode=plan["mode"],
        selected=len(rows),
        valid_submissions=sum(r.get("valid_submission") is True for r in rows),
        errors=sum(
            bool(r["failure"]) or r["judge_status"] == "judge_error" for r in rows
        ),
        ungraded=sum(r["complete"] and not r["reward"] for r in rows),
        completed=sum(r["complete"] for r in rows),
        model_upper_cny=sum(r.get("model_upper_cny", 0) for r in rows),
        main=rate("main"),
        mechanism_l3=rate("mechanism"),
        tasks=rows,
    )
    put(root / "summary.json", summary)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    root = parser.parse_args().run.resolve()
    with lock(root):
        result = summarize(root)
        print({k: v for k, v in result.items() if k != "tasks"})
        print(root / "summary.json")
