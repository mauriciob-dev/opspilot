import json
from datetime import datetime
from typing import Any

from .models import Incident


class UnrecognizedMessage(ValueError):
    """Body we don't understand: leave it in the queue so it ends up in the DLQ."""


def parse_message(body: str) -> Incident | None:
    """Returns an Incident, or None for known-but-ignorable messages."""
    try:
        payload: dict[str, Any] = json.loads(body)
    except json.JSONDecodeError as e:
        raise UnrecognizedMessage(f"not JSON: {e}") from e

    if "AlarmName" in payload and "NewStateValue" in payload:
        return _from_alarm(payload)
    if payload.get("source") == "aws.ecs" and payload.get("detail-type") == "ECS Task State Change":
        return _from_task_stopped(payload)
    raise UnrecognizedMessage(f"unknown shape, keys={sorted(payload)[:10]}")


def _from_alarm(p: dict[str, Any]) -> Incident | None:
    state = p["NewStateValue"]
    if state not in ("ALARM", "OK"):
        return None  # INSUFFICIENT_DATA is not an incident

    trigger = p.get("Trigger", {})
    dims = {d["name"]: str(d["value"]) for d in trigger.get("Dimensions", [])}
    # CloudWatch format: 2026-12-10T15:37:23.123+0000
    changed_at = datetime.strptime(p["StateChangeTime"], "%Y-%m-%dT%H:%M:%S.%f%z")

    return Incident(
        dedupe_key=f"alarm:{p['AlarmName']}:{p['StateChangeTime']}",
        source="cloudwatch_alarm",
        title=p["AlarmName"],
        status="firing" if state == "ALARM" else "resolved",
        occurred_at=changed_at,
        summary=p.get("NewStateReason", ""),
        resource={"metric": f"{trigger.get('Namespace')}/{trigger.get('MetricName')}", **dims},
        raw=p,
    )


def _from_task_stopped(p: dict[str, Any]) -> Incident:
    d = p["detail"]
    containers = d.get("containers") or [{}]
    failed = next((c for c in containers if c.get("exitCode") not in (None, 0)), containers[0])
    reason = failed.get("reason") or d.get("stoppedReason", "")

    return Incident(
        dedupe_key=f"task:{d['taskArn']}",
        source="ecs_task_stopped",
        title=f"Task stopped: {d.get('group', 'unknown')}",
        status="firing",
        occurred_at=datetime.fromisoformat(p["time"]),
        summary=f"exitCode={failed.get('exitCode')} reason={reason}",
        resource={
            "cluster": d["clusterArn"].split("/")[-1],
            "task": d["taskArn"].split("/")[-1],
            "group": d.get("group", ""),
        },
        raw=p,
    )