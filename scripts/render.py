"""Render the Pages site from data/*.json: an SVG badge per metric that asks for one, plus an index."""

import json
import shutil
import sys
from html import escape
from itertools import pairwise
from pathlib import Path
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from ingest import Metric, Payload

ROOT = Path(__file__).resolve().parent.parent
CHAR_WIDTH = 6
PADDING = 10
UNKNOWN_COLOR = "#9f9f9f"
KIND_COLORS = {"tests": "#00897b", "loc": "#8e44ad", "count": "#546e7a"}
PERCENT_STOPS = ((0, "#e05d44"), (50, "#fe7d37"), (70, "#dfb317"), (85, "#97ca00"), (100, "#44cc11"))
COUNT_ABBREVIATION_THRESHOLD = 1000


def message(metric: "Metric") -> str:
    value = metric["value"]
    if value is None:
        return "n/a"
    if metric["kind"] == "percent":
        return f"{value:.1f}%"
    if value >= COUNT_ABBREVIATION_THRESHOLD:
        return f"{value / COUNT_ABBREVIATION_THRESHOLD:.1f}".rstrip("0").rstrip(".") + "k"
    return str(int(value)) if float(value).is_integer() else f"{value:.2f}"


def blend(value: float) -> str:
    for (low, low_color), (high, high_color) in pairwise(PERCENT_STOPS):
        if value <= high:
            share = (value - low) / (high - low)
            channels = (
                round(int(a, 16) + (int(b, 16) - int(a, 16)) * share)
                for a, b in zip(
                    (low_color[i : i + 2] for i in (1, 3, 5)),
                    (high_color[i : i + 2] for i in (1, 3, 5)),
                    strict=True,
                )
            )
            return "#" + "".join(f"{channel:02x}" for channel in channels)
    return PERCENT_STOPS[-1][1]


def color(metric: "Metric") -> str:
    value = metric["value"]
    if value is None:
        return UNKNOWN_COLOR
    if metric["kind"] == "percent":
        return blend(value)
    return KIND_COLORS[metric["kind"]]


def badge(metric: "Metric") -> str:
    label = metric["label"]
    text = message(metric)
    label_width = len(label) * CHAR_WIDTH + PADDING
    value_width = len(text) * CHAR_WIDTH + PADDING
    width = label_width + value_width
    label_x = label_width / 2
    value_x = label_width + value_width / 2
    title = escape(f"{label}: {text}")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="20" role="img" aria-label="{title}">
  <title>{title}</title>
  <clipPath id="clip"><rect width="{width}" height="20" rx="3" fill="#fff"/></clipPath>
  <g clip-path="url(#clip)">
    <rect width="{label_width}" height="20" fill="#555"/>
    <rect x="{label_width}" width="{value_width}" height="20" fill="{color(metric)}"/>
  </g>
  <g fill="#fff" text-anchor="middle" font-family="Verdana, DejaVu Sans, sans-serif" font-size="11">
    <text x="{label_x}" y="14">{escape(label)}</text>
    <text x="{value_x}" y="14">{escape(text)}</text>
  </g>
</svg>
"""


def index(entries: list[tuple[str, "Payload"]]) -> str:
    rows: list[str] = []
    for project, payload in entries:
        items = "".join(
            f'<li><img src="{escape(project)}/{escape(m["id"])}.svg" alt="{escape(m["label"])}"></li>'
            if m["badge"]
            else f"<li>{escape(m['label'])}: {escape(message(m))}</li>"
            for m in payload["metrics"]
        )
        commit = escape(payload["commit"][:7])
        timestamp = escape(payload["timestamp"])
        rows.append(f"<h2>{escape(project)}</h2><p>Commit {commit}, {timestamp}</p><ul>{items}</ul>")
    head = '<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Statistics</title></head>'
    return f"{head}<body><h1>Statistics</h1>{''.join(rows)}</body></html>\n"


def main() -> int:
    site = ROOT / "site"
    shutil.rmtree(site, ignore_errors=True)
    site.mkdir()
    (site / ".nojekyll").touch()
    entries: list[tuple[str, Payload]] = []
    for path in sorted((ROOT / "data").glob("*.json")):
        payload = cast("Payload", json.loads(path.read_text(encoding="utf-8")))
        project = path.stem
        directory = site / project
        directory.mkdir()
        for metric in (m for m in payload["metrics"] if m["badge"]):
            _ = (directory / f"{metric['id']}.svg").write_text(badge(metric), encoding="utf-8")
        _ = shutil.copyfile(path, directory / "statistics.json")
        entries.append((project, payload))
    _ = (site / "index.html").write_text(index(entries), encoding="utf-8")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        print(f"error: {error}", file=sys.stderr)
        sys.exit(2)
