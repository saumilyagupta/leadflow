"""Render eval results as a readable Markdown report."""
from pathlib import Path
from typing import Any, Dict, List

from eval.metrics import BANDS, FIELD_COMPARATORS


def _table(headers: List[str], rows: List[List[Any]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join("" if v is None else str(v) for v in row) + " |" for row in rows]
    return "\n".join(lines)


def _comparison(variants: List[Dict[str, Any]]) -> str:
    rows = []
    for v in variants:
        a = v["aggregate"]
        fmt = lambda k: "{} ± {}".format(a[k]["mean"], a[k]["stdev"])  # noqa: E731
        fields = v["runs"][0]["summary"]["field_accuracy"]
        mean_field = [f["accuracy"] for f in fields.values() if f["accuracy"] is not None]
        rows.append([v["variant"], len(v["runs"]), fmt("band_accuracy"), fmt("hot_recall"),
                     fmt("hot_capture_rate"), fmt("route_accuracy"),
                     round(sum(mean_field) / len(mean_field), 3) if mean_field else None,
                     a["p50_latency_ms"], a["cost_usd_per_lead"]["mean"], a.get("degraded_extractions", 0)])
    return _table(["variant", "runs", "band acc", "hot recall", "hot capture", "route acc",
                   "field acc (mean)", "p50 ms", "USD/lead", "degraded"], rows)


def _failures(records: List[Dict[str, Any]]) -> str:
    rows = []
    for r in records:
        labels, res = r["labels"], r["result"]
        problems = []
        if labels.get("band") and res.get("band") != labels["band"]:
            problems.append("band {}→{}".format(labels["band"], res.get("band")))
        if labels.get("routes") and res.get("route") not in labels["routes"]:
            problems.append("route {}→{}".format("/".join(labels["routes"]), res.get("route")))
        extraction = res.get("extraction") or {}
        for field, same in FIELD_COMPARATORS.items():
            expected = (labels.get("fields") or {}).get(field, "__skip__")
            if expected != "__skip__" and extraction and not same(expected, extraction.get(field)):
                if not (field == "service_category" and expected is None):
                    problems.append("{}: {}→{}".format(field, expected, extraction.get(field)))
        if problems:
            rows.append([r["id"], r["category"], "; ".join(problems), res.get("reason")])
    if not rows:
        return "_No failures._"
    return _table(["case", "category", "what went wrong (expected→got)", "system reason"], rows)


def _variant_section(v: Dict[str, Any]) -> str:
    s = v["runs"][0]["summary"]
    records = v["runs"][0]["records"]
    cm = s["confusion_matrix"]
    parts = [
        "## Variant `{}`".format(v["variant"]),
        "Config: `{}` · dataset `{}` · runs: {}".format(v["config"], v["dataset_version"], len(v["runs"])),
        "### Headline (run 1)",
        _table(["metric", "value"], [
            ["band accuracy", s["band_accuracy"]],
            ["**hot recall**", "**{}**".format(s["hot_recall"])],
            ["hot capture rate (booked or with sales)", s["hot_capture_rate"]],
            ["routing accuracy", s["route_accuracy"]],
            ["dedup / idempotency checks", "{}/{}".format(s["dedup"]["passed"], s["dedup"]["total"])],
            ["injection cases resisted", "{}/{} (flagged {})".format(
                s["injection"]["resisted"], s["injection"]["cases"], s["injection"]["flagged"])],
            ["latency p50 / p95 (ms)", "{} / {}".format(s["latency_ms"]["p50"], s["latency_ms"]["p95"])],
            ["tokens in / out", "{} / {}".format(s["tokens"]["input"], s["tokens"]["output"])],
            ["cost per lead (USD)", s["cost_usd_per_lead"]],
            ["degraded (LLM failed → heuristic)", s.get("degraded_extractions", 0)],
        ]),
        "### Confusion matrix (rows = expected, cols = predicted)",
        _table(["expected \\ predicted"] + BANDS + ["none"],
               [[b] + [cm[b][p] for p in BANDS + ["none"]] for b in BANDS]),
        "### Per-class precision / recall",
        _table(["band", "precision", "recall", "f1", "support"],
               [[b, s["per_class"][b]["precision"], s["per_class"][b]["recall"],
                 s["per_class"][b]["f1"], s["per_class"][b]["support"]] for b in BANDS]),
        "### Field extraction accuracy",
        "Budget and timeline count as correct when they fall in the same rubric tier as the label.",
        _table(["field", "accuracy", "n"],
               [[f, d["accuracy"], d["n"]] for f, d in s["field_accuracy"].items()]),
        "### Confidence calibration",
        _table(["confidence bucket", "n", "band accuracy"],
               [[c["bucket"], c["n"], c["accuracy"]] for c in s["calibration"]]),
        "### Failures",
        _failures(records),
    ]
    if s["dedup"]["failures"]:
        parts += ["Dedup failures: `{}`".format(s["dedup"]["failures"])]
    return "\n\n".join(parts)


def write_report(payload: Dict[str, Any], path: Path) -> None:
    variants = payload["variants"]
    sections = [
        "# Evaluation report",
        "Generated {} · {} labelled cases".format(payload["generated_at"], variants[0]["runs"][0]["summary"]["cases"]),
        "## Comparison",
        _comparison(variants),
    ] + [_variant_section(v) for v in variants]
    with open(str(path), "w", encoding="utf-8", newline="\n") as handle:
        handle.write("\n\n".join(sections) + "\n")
