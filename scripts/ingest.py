"""Validate a statistics payload and store it as data/<project>.json."""

import json
import math
import re
import sys
from collections.abc import Set as AbstractSet
from pathlib import Path
from typing import TypedDict, cast

ROOT = Path(__file__).resolve().parent.parent
NAME = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
COMMIT = re.compile(r"^[0-9a-f]{40}$")
TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
KINDS = ("percent", "tests", "loc", "count")
MAX_METRICS = 50
MAX_LABEL = 60
MAX_PERCENT = 100
PAYLOAD_ARG_COUNT = 2


class Metric(TypedDict):
    id: str
    label: str
    value: int | float | None
    kind: str
    badge: bool


class Payload(TypedDict):
    project: str
    commit: str
    timestamp: str
    metrics: list[Metric]


def validate_metric(raw_metric: object) -> str:
    invalid_fields = "a metric needs exactly the fields id, label, value, kind and badge"
    if not isinstance(raw_metric, dict):
        raise ValueError(invalid_fields)
    metric = cast("dict[object, object]", raw_metric)
    if set(metric) != {"id", "label", "value", "kind", "badge"}:
        raise ValueError(invalid_fields)
    metric_id = metric["id"]
    if not isinstance(metric_id, str) or not NAME.match(metric_id):
        raise ValueError(f"invalid metric id: {metric_id!r}")
    label = metric["label"]
    if not isinstance(label, str) or not 0 < len(label) <= MAX_LABEL or not label.isprintable():
        raise ValueError(f"invalid label for {metric_id}")
    if not isinstance(metric["badge"], bool):
        raise ValueError(f"badge must be true or false for {metric_id}")
    if metric["kind"] not in KINDS:
        raise ValueError(f"invalid kind for {metric_id}")
    value = metric["value"]
    if value is not None and (
        not isinstance(value, (int, float))
        or isinstance(value, bool)
        or not math.isfinite(value)
        or value < 0
        or (metric["kind"] == "percent" and value > MAX_PERCENT)
    ):
        raise ValueError(f"invalid value for {metric_id}")
    return metric_id


def validate(raw_payload: object, projects: AbstractSet[str]) -> None:
    invalid_fields = "the payload needs exactly the fields project, commit, timestamp and metrics"
    if not isinstance(raw_payload, dict):
        raise ValueError(invalid_fields)
    payload = cast("dict[object, object]", raw_payload)
    if set(payload) != {"project", "commit", "timestamp", "metrics"}:
        raise ValueError(invalid_fields)
    project = payload["project"]
    if project not in projects:
        raise ValueError(f"unknown project: {project!r}")
    commit = payload["commit"]
    if not isinstance(commit, str) or not COMMIT.match(commit):
        raise ValueError("commit must be a full lowercase SHA")
    timestamp = payload["timestamp"]
    if not isinstance(timestamp, str) or not TIMESTAMP.match(timestamp):
        raise ValueError("timestamp must look like 2026-01-31T12:00:00Z")
    invalid_metrics = f"metrics must hold 1 to {MAX_METRICS} entries"
    raw_metrics = payload["metrics"]
    if not isinstance(raw_metrics, list):
        raise ValueError(invalid_metrics)
    metrics = cast("list[object]", raw_metrics)
    if not 0 < len(metrics) <= MAX_METRICS:
        raise ValueError(invalid_metrics)
    ids = [validate_metric(metric) for metric in metrics]
    if len(set(ids)) != len(ids):
        raise ValueError("metric ids must be unique")


def read_projects() -> set[str]:
    lines = (ROOT / "projects.txt").read_text(encoding="utf-8").splitlines()
    return {line.strip() for line in lines if line.strip()}


def main(argv: list[str]) -> int:
    if len(argv) != PAYLOAD_ARG_COUNT:
        print("usage: ingest.py <payload.json>", file=sys.stderr)
        return 2
    try:
        raw_payload = cast("object", json.loads(Path(argv[1]).read_text(encoding="utf-8")))
        validate(raw_payload, read_projects())
    except (OSError, ValueError) as error:
        print(f"invalid payload: {error}", file=sys.stderr)
        return 1
    payload = cast("Payload", raw_payload)
    target = ROOT / "data" / f"{payload['project']}.json"
    target.parent.mkdir(exist_ok=True)
    _ = target.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(payload["project"])
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except Exception as error:
        print(f"error: {error}", file=sys.stderr)
        sys.exit(2)
