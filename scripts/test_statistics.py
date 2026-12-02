import unittest

import ingest
import render

PROJECTS = {"pumpbuddy"}


def payload(**changes: object) -> dict[str, object]:
    result: dict[str, object] = {
        "project": "pumpbuddy",
        "commit": "a" * 40,
        "timestamp": "2026-01-31T12:00:00Z",
        "metrics": [{"id": "backend-coverage", "label": "backend coverage", "value": 87.34, "kind": "percent", "badge": True}],
    }
    result.update(changes)
    return result


class IngestTest(unittest.TestCase):
    def test_accepts_a_valid_payload(self) -> None:
        ingest.validate(payload(), PROJECTS)

    def test_accepts_an_unknown_value(self) -> None:
        metrics = [{"id": "tests", "label": "tests", "value": None, "kind": "count", "badge": True}]
        ingest.validate(payload(metrics=metrics), PROJECTS)

    def test_rejects_an_unlisted_project(self) -> None:
        with self.assertRaises(ValueError):
            ingest.validate(payload(project="other"), PROJECTS)

    def test_rejects_a_percentage_above_100(self) -> None:
        metrics = [{"id": "coverage", "label": "coverage", "value": 100.1, "kind": "percent", "badge": True}]
        with self.assertRaises(ValueError):
            ingest.validate(payload(metrics=metrics), PROJECTS)

    def test_rejects_duplicate_metric_ids(self) -> None:
        metric = {"id": "tests", "label": "tests", "value": 1, "kind": "count", "badge": False}
        with self.assertRaises(ValueError):
            ingest.validate(payload(metrics=[metric, metric]), PROJECTS)

    def test_rejects_extra_fields(self) -> None:
        with self.assertRaises(ValueError):
            ingest.validate({**payload(), "extra": 1}, PROJECTS)


def metric(kind: str, value: float | None, label: str = "coverage") -> ingest.Metric:
    return {"id": "metric", "label": label, "kind": kind, "value": value, "badge": True}


class RenderTest(unittest.TestCase):
    def test_blends_percentages_along_the_scale(self) -> None:
        self.assertEqual(render.color(metric("percent", 0)), "#e05d44")
        self.assertEqual(render.color(metric("percent", 85)), "#97ca00")
        self.assertEqual(render.color(metric("percent", 100)), "#44cc11")
        self.assertNotEqual(render.color(metric("percent", 84)), render.color(metric("percent", 86)))

    def test_colors_counts_by_kind(self) -> None:
        self.assertEqual(render.color(metric("tests", 5)), "#00897b")
        self.assertEqual(render.color(metric("loc", 5)), "#8e44ad")
        self.assertEqual(render.color(metric("count", 5)), "#546e7a")

    def test_abbreviates_counts_from_one_thousand(self) -> None:
        self.assertEqual(render.message(metric("loc", 999)), "999")
        self.assertEqual(render.message(metric("loc", 1000)), "1k")
        self.assertEqual(render.message(metric("loc", 18340)), "18.3k")

    def test_shows_unknown_values_as_not_available(self) -> None:
        unknown = metric("percent", None)
        self.assertEqual(render.message(unknown), "n/a")
        self.assertIn("n/a", render.badge(unknown))

    def test_escapes_labels(self) -> None:
        self.assertNotIn("a<b", render.badge(metric("count", 3, label="a<b")))


if __name__ == "__main__":
    _ = unittest.main()
