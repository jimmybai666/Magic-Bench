import json
import sys
from pathlib import Path

job = Path(sys.argv[1])


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


def lines(p):
    return [
        json.loads(x)
        for x in p.read_text(encoding="utf8").splitlines()
        if x.startswith("{")
    ]


report = []
for t in sorted(job.glob("magic-task-*__*")):
    a = t / "agent"
    r = read(t / "result.json")
    tr = read(a / "trajectory.json")
    ev = lines(a / "dsh-events.jsonl")
    calls = [c for s in tr["steps"] for c in (s.get("tool_calls") or [])]
    obs = [
        o for s in tr["steps"] for o in (s.get("observation") or {}).get("results", [])
    ]
    seq = [c["function_name"] for c in calls]
    answer = read(t / "artifacts/app/output/answer.json")
    v = t / "verifier"
    details = read(v / "details.json") if (v / "details.json").exists() else {}
    reward = read(v / "reward.json") if (v / "reward.json").exists() else None
    data = dict(
        task=t.name,
        started=r["started_at"],
        finished=r["finished_at"],
        metrics=tr["final_metrics"],
        tools=seq,
        reads=seq.count("read_image"),
        stop=[e["reason"]["kind"] for e in ev if e["type"] == "final"],
        status=details.get("status"),
        reward=reward,
        exception=bool(r.get("exception_info")),
    )
    assert (a / "wire.jsonl").exists()
    wire = lines(a / "wire.jsonl")
    assert wire[0]["net"] == ["lo"] and wire[0]["video_mount"][0].startswith("ro,")
    assert not any("web" in k for k in wire[0]["tools"])
    assert (
        len(wire) == 8
        and wire[4]["images"]
        and wire[6]["images"][-1]["size"] == [960, 540]
    )
    assert seq == ["bash", "bash", "read_image", "bash", "read_image", "bash"]
    assert all(x["status"] == "completed" for x in ev if x["type"] == "tool_result")
    assert [c["tool_call_id"] for c in calls] == [o["source_call_id"] for o in obs]
    assert "isolated" in obs[0]["content"]
    assert (
        set(answer) == {"answer", "coarse", "reasoning", "key_moments", "mechanism"}
        and answer["answer"] == "PROTOCOL_B_MOCK_NOT_A_PREDICTION"
    )
    assert details["status"] == "graded" and reward == (
        {"answer": 0, "main": 0}
        if int(t.name.split("__")[0][-3:]) <= 10
        else {"answer": 0, "mechanism": 0, "main": 0}
    )
    assert not data["exception"] and data["stop"] == ["completed"]
    data.update(requests=7, images=[wire[k]["images"][-1] for k in (4, 6)], mock=True)
    report.append(data)
assert report
print(json.dumps(report, indent=2))
(job / "audit.json").write_text(json.dumps(report, indent=2), encoding="utf8")
