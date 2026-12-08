import json
from pathlib import Path

import pytest

from eval.metrics import (expected_calibration_error, hot_recall_interval, summarise, wilson_interval)

EVAL_DIR = Path(__file__).resolve().parent.parent / "eval"


def _texts(case):
    return [v.lower() for v in (case.get("spec") or {}).values() if isinstance(v, str) and len(v) > 15]


def rec(expected, got, confidence=0.9, route="book_meeting"):
    return {"id": "x", "category": "c", "labels": {"band": expected, "routes": [route]},
            "result": {"band": got, "confidence": confidence, "route": route, "latency_ms": 1.0,
                       "input_tokens": 0, "output_tokens": 0, "extraction": None}}


def test_wilson_matches_known_values():
    low, high = wilson_interval(8, 10)
    assert low == pytest.approx(0.490, abs=0.002) and high == pytest.approx(0.943, abs=0.002)


def test_wilson_all_correct_still_leaves_room_below_one():
    low, high = wilson_interval(20, 20)
    assert high == 1.0 and 0.80 < low < 0.85


def test_wilson_handles_zero_total_and_zero_hits():
    assert wilson_interval(0, 0) == (0.0, 1.0)
    low, high = wilson_interval(0, 10)
    assert low == 0.0 and 0.25 < high < 0.31


def test_smaller_samples_give_wider_intervals():
    small = wilson_interval(9, 10)
    large = wilson_interval(90, 100)
    assert small[1] - small[0] > large[1] - large[0]


def test_ece_is_zero_when_confidence_equals_accuracy():
    records = [rec("hot", "hot", 1.0)] * 3 + [rec("hot", "warm", 0.0)] * 2
    assert expected_calibration_error(records) == 0.0


def test_ece_penalises_overconfidence():
    records = [rec("hot", "hot", 0.95)] * 5 + [rec("hot", "warm", 0.95)] * 5
    assert expected_calibration_error(records) == pytest.approx(0.45, abs=0.01)


def test_ece_is_none_without_labelled_confident_records():
    assert expected_calibration_error([]) is None


def test_hot_recall_interval_counts_only_true_hot_leads():
    records = [rec("hot", "hot")] * 9 + [rec("hot", "warm")] + [rec("cold", "cold")] * 30
    low, high = hot_recall_interval(records)
    assert (low, high) == wilson_interval(9, 10)


def test_summary_exposes_intervals_and_ece():
    records = [rec("hot", "hot")] * 4 + [rec("warm", "warm", 0.6, "warm_follow_up")] * 4
    s = summarise(records, None)
    assert set(s["band_accuracy_ci"]) == {"low", "high"}
    assert s["hot_recall_ci"]["low"] < 1.0
    assert s["ece"] is not None


def test_independent_batch_is_well_formed_and_disjoint_from_the_tuning_set():
    from eval.run import VALID_BANDS, VALID_ROUTES
    batch = json.loads((EVAL_DIR / "independent_batch.json").read_text(encoding="utf-8"))
    main = json.loads((EVAL_DIR / "dataset.json").read_text(encoding="utf-8"))
    ids = [c["id"] for c in batch["cases"]]
    assert len(ids) == len(set(ids)) and not set(ids) & {c["id"] for c in main["cases"]}
    assert {c["split"] for c in batch["cases"]} == {"independent"}
    texts_main = {t for c in main["cases"] for t in _texts(c)}
    for case in batch["cases"]:
        labels = case["labels"]
        assert labels.get("band") in VALID_BANDS or labels.get("band") is None
        assert set(labels.get("routes", [])) <= VALID_ROUTES
        assert not set(_texts(case)) & texts_main


def test_multilingual_batch_is_well_formed_and_disjoint_from_the_other_datasets():
    from eval.run import VALID_BANDS, VALID_ROUTES
    batch = json.loads((EVAL_DIR / "multilingual_batch.json").read_text(encoding="utf-8"))
    others = [json.loads((EVAL_DIR / name).read_text(encoding="utf-8")) for name in ("dataset.json", "independent_batch.json")]
    ids = [c["id"] for c in batch["cases"]]
    taken_ids = {c["id"] for o in others for c in o["cases"]}
    taken_texts = {t for o in others for c in o["cases"] for t in _texts(c)}
    assert len(ids) == len(set(ids)) and not set(ids) & taken_ids
    assert {c["split"] for c in batch["cases"]} == {"extra"}
    for case in batch["cases"]:
        assert case["labels"]["band"] in VALID_BANDS
        assert set(case["labels"]["routes"]) <= VALID_ROUTES
        assert not set(_texts(case)) & taken_texts
