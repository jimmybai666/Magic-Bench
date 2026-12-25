"""Cross-check image delivery, without using the trace for scoring."""


def inspect_trace(rows, steps, events):
    observations = {
        o.get("source_call_id")
        for step in steps
        for o in (step.get("observation") or {}).get("results", [])
    }
    results = {
        e.get("callId"): e.get("status")
        for e in events
        if e.get("type") == "tool_result"
    }
    evidence = []
    for i, row in enumerate(rows):
        for call in row["response"].get("tool_calls", []):
            if call["function"]["name"] != "read_image":
                continue
            cid = call["id"]
            subsequent = rows[i + 1]["images"] if i + 1 < len(rows) else []
            files = sorted(
                {
                    pic["file"]
                    for pic in subsequent
                    if cid in pic.get("preceding_tool_ids", [])
                }
            )
            evidence.append(
                dict(
                    id=cid,
                    observed=cid in observations,
                    status=results.get(cid),
                    files=files,
                )
            )
    return dict(
        read_calls=len(evidence),
        no_read_image=not evidence,
        read_evidence=evidence,
        unverified_reads=sum(
            not (e["files"] and e["observed"] and e["status"] == "completed")
            for e in evidence
        ),
    )
