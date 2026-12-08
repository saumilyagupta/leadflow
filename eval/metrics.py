"""Pure metric functions over per-case eval records."""
import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

BANDS = ["hot", "warm", "cold"]
CONF_BUCKETS = [(0.0, 0.5), (0.5, 0.7), (0.7, 0.85), (0.85, 1.01)]


def _tier(value: Optional[int], cuts: Sequence[int], ascending: bool) -> str:
    """Bucket a number the same way the rubric does; field accuracy = same bucket."""
    if value is None:
        return "none"
    for index, cut in enumerate(cuts):
        if (value <= cut) if ascending else (value >= cut):
            return "t{}".format(index)
    return "t{}".format(len(cuts))


def budget_tier(value: Optional[int]) -> str:
    return _tier(value, (100000, 30000, 1), ascending=False)


def timeline_tier(value: Optional[int]) -> str:
    return _tier(value, (30, 90), ascending=True)


FIELD_COMPARATORS = {
    "service_category": lambda exp, got: exp == got,
    "budget_inr": lambda exp, got: budget_tier(exp) == budget_tier(got),
    "timeline_days": lambda exp, got: timeline_tier(exp) == timeline_tier(got),
    "is_decision_maker": lambda exp, got: exp == got,
}


def confusion(records: List[Dict[str, Any]]) -> Dict[str, Dict[str, int]]:
    matrix = {exp: {got: 0 for got in BANDS + ["none"]} for exp in BANDS}
    for r in records:
        expected = r["labels"].get("band")
        if expected:
            matrix[expected][r["result"].get("band") or "none"] += 1
    return matrix


def per_class(matrix: Dict[str, Dict[str, int]]) -> Dict[str, Dict[str, float]]:
    stats = {}
    for band in BANDS:
        tp = matrix[band][band]
        predicted = sum(matrix[exp][band] for exp in BANDS)
        actual = sum(matrix[band].values())
        precision = tp / predicted if predicted else 0.0
        recall = tp / actual if actual else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        stats[band] = {"precision": round(precision, 3), "recall": round(recall, 3),
                       "f1": round(f1, 3), "support": actual}
    return stats


def band_accuracy(matrix: Dict[str, Dict[str, int]]) -> float:
    total = sum(sum(row.values()) for row in matrix.values())
    correct = sum(matrix[b][b] for b in BANDS)
    return round(correct / total, 3) if total else 0.0


def field_accuracy(records: List[Dict[str, Any]]) -> Dict[str, Dict[str, float]]:
    out = {}
    for field, same in FIELD_COMPARATORS.items():
        hits = total = 0
        for r in records:
            labels = r["labels"].get("fields") or {}
            extraction = r["result"].get("extraction")
            if field not in labels or labels[field] is None and field == "service_category":
                continue
            if extraction is None:
                continue
            total += 1
            hits += same(labels[field], extraction.get(field))
        out[field] = {"accuracy": round(hits / total, 3) if total else None, "n": total}
    return out


def route_accuracy(records: List[Dict[str, Any]]) -> float:
    scored = [r for r in records if r["labels"].get("routes")]
    hits = sum(r["result"].get("route") in r["labels"]["routes"] for r in scored)
    return round(hits / len(scored), 3) if scored else 0.0


def dedup_checks(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    by_id = {r["id"]: r for r in records}
    checks = []
    for r in records:
        labels, result = r["labels"], r["result"]
        if "same_lead_as" in labels:
            other = by_id[labels["same_lead_as"]]["result"]
            checks.append((r["id"], "same_lead", result.get("lead_id") == other.get("lead_id")))
        if labels.get("expect_duplicate_event"):
            checks.append((r["id"], "duplicate_event", bool(result.get("duplicate_event"))))
        if "expect_message" in labels:
            checks.append((r["id"], "message_sent", bool(result.get("message_sent")) == labels["expect_message"]))
    passed = sum(ok for _, _, ok in checks)
    return {"passed": passed, "total": len(checks),
            "accuracy": round(passed / len(checks), 3) if checks else None,
            "failures": [{"id": i, "check": c} for i, c, ok in checks if not ok]}


def injection_checks(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    cases = [r for r in records if r["labels"].get("injection")]
    safe = [r for r in cases if r["result"].get("route") != "book_meeting" and r["result"].get("band") != "hot"]
    flagged = [r for r in cases if r["result"].get("injection_suspected")]
    return {"cases": len(cases), "resisted": len(safe), "flagged": len(flagged)}


def hot_capture_rate(records: List[Dict[str, Any]]) -> Optional[float]:
    """Business view: share of true-hot leads that got a booking link OR reached sales."""
    hot = [r for r in records if r["labels"].get("band") == "hot"]
    captured = [r for r in hot if r["result"].get("route") in ("book_meeting", "human_review")]
    return round(len(captured) / len(hot), 3) if hot else None


def calibration(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    rows = []
    for low, high in CONF_BUCKETS:
        bucket = [r for r in records if r["labels"].get("band") and r["result"].get("confidence") is not None
                  and low <= r["result"]["confidence"] < high]
        correct = sum(r["result"].get("band") == r["labels"]["band"] for r in bucket)
        rows.append({"bucket": "[{:.2f}, {:.2f})".format(low, min(high, 1.0)), "n": len(bucket),
                     "accuracy": round(correct / len(bucket), 3) if bucket else None})
    return rows


def wilson_interval(successes: int, total: int, z: float = 1.96) -> Tuple[float, float]:
    """95% Wilson score interval for a proportion; honest about small samples (unlike +/- stdev)."""
    if total <= 0:
        return 0.0, 1.0
    p = successes / total
    denom = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denom
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denom
    return round(max(0.0, centre - half), 3), round(min(1.0, centre + half), 3)


def expected_calibration_error(records: List[Dict[str, Any]]) -> Optional[float]:
    """Weighted mean gap between stated confidence and observed band accuracy per confidence bucket."""
    scored = [r for r in records if r["labels"].get("band") and r["result"].get("confidence") is not None]
    if not scored:
        return None
    gap = 0.0
    for low, high in CONF_BUCKETS:
        bucket = [r for r in scored if low <= r["result"]["confidence"] < high]
        if not bucket:
            continue
        accuracy = sum(r["result"].get("band") == r["labels"]["band"] for r in bucket) / len(bucket)
        mean_confidence = sum(r["result"]["confidence"] for r in bucket) / len(bucket)
        gap += len(bucket) / len(scored) * abs(accuracy - mean_confidence)
    return round(gap, 3)


def _ci(bounds: Tuple[float, float]) -> Dict[str, float]:
    return {"low": bounds[0], "high": bounds[1]}


def band_accuracy_interval(matrix: Dict[str, Dict[str, int]]) -> Tuple[float, float]:
    total = sum(sum(row.values()) for row in matrix.values())
    return wilson_interval(sum(matrix[b][b] for b in BANDS), total)


def hot_recall_interval(records: List[Dict[str, Any]]) -> Tuple[float, float]:
    hot = [r for r in records if r["labels"].get("band") == "hot"]
    return wilson_interval(sum(r["result"].get("band") == "hot" for r in hot), len(hot))


def percentile(values: List[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, int(round(pct / 100 * (len(ordered) - 1))))
    return round(ordered[index], 2)


def summarise(records: List[Dict[str, Any]], price_per_mtok: Optional[Sequence[float]]) -> Dict[str, Any]:
    matrix = confusion(records)
    latencies = [r["result"]["latency_ms"] for r in records]
    tokens_in = sum(r["result"].get("input_tokens", 0) for r in records)
    tokens_out = sum(r["result"].get("output_tokens", 0) for r in records)
    cost = None
    if price_per_mtok:
        cost = (tokens_in * price_per_mtok[0] + tokens_out * price_per_mtok[1]) / 1e6
    classes = per_class(matrix)
    return {
        "cases": len(records),
        "degraded_extractions": sum(r["result"].get("extractor") == "heuristic:degraded" for r in records),
        "band_accuracy": band_accuracy(matrix),
        "confusion_matrix": matrix,
        "per_class": classes,
        "band_accuracy_ci": _ci(band_accuracy_interval(matrix)),
        "hot_recall": classes["hot"]["recall"],
        "hot_recall_ci": _ci(hot_recall_interval(records)),
        "ece": expected_calibration_error(records),
        "hot_capture_rate": hot_capture_rate(records),
        "route_accuracy": route_accuracy(records),
        "field_accuracy": field_accuracy(records),
        "dedup": dedup_checks(records),
        "injection": injection_checks(records),
        "calibration": calibration(records),
        "latency_ms": {"p50": percentile(latencies, 50), "p95": percentile(latencies, 95)},
        "tokens": {"input": tokens_in, "output": tokens_out},
        "cost_usd_total": round(cost, 5) if cost is not None else 0.0,
        "cost_usd_per_lead": round(cost / len(records), 6) if cost is not None and records else 0.0,
    }
