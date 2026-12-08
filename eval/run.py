"""Run the whole pipeline over the labelled dataset and write results.json + report.md.

Usage:
  python -m eval.run                         # heuristic extractor (offline, free)
  python -m eval.run --variant openai-v2-4o-mini  # needs OPENAI_API_KEY (.env)
  python -m eval.run --compare --runs 3      # every available variant, side by side
"""
import argparse
import json
import os
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from eval.metrics import summarise  # noqa: E402
from eval.report import write_report  # noqa: E402
from leadflow import samples  # noqa: E402
from leadflow.config import Settings  # noqa: E402
from leadflow.extractor import HeuristicExtractor, LLMExtractor  # noqa: E402
from leadflow.factory import make_client  # noqa: E402
from leadflow.pipeline import Pipeline  # noqa: E402
from leadflow.repository import Repository  # noqa: E402

DATASET = ROOT / "eval" / "dataset.json"
PRICING = ROOT / "eval" / "pricing.json"
REPORTS = ROOT / "eval" / "reports"

VARIANTS = {
    "heuristic": {"kind": "heuristic"},
    "openai-v1-4o-mini": {"kind": "llm", "provider": "openai", "prompt": "v1", "model": "gpt-4o-mini"},
    "openai-v2-4o-mini": {"kind": "llm", "provider": "openai", "prompt": "v2", "model": "gpt-4o-mini"},
    "openai-v2-4o": {"kind": "llm", "provider": "openai", "prompt": "v2", "model": "gpt-4o"},
    "anthropic-v1-haiku": {"kind": "llm", "provider": "anthropic", "prompt": "v1", "model": "claude-haiku-4-5-20251001"},
    "anthropic-v2-haiku": {"kind": "llm", "provider": "anthropic", "prompt": "v2", "model": "claude-haiku-4-5-20251001"},
}


def load_dataset() -> Dict[str, Any]:
    return json.loads(DATASET.read_text(encoding="utf-8"))


def make_extractor(variant: Dict[str, Any], settings: Settings):
    if variant["kind"] == "heuristic":
        return HeuristicExtractor()
    client = make_client(variant["provider"], provider_key(variant, settings), variant["model"],
                         settings.llm_timeout_s)
    return LLMExtractor([client], prompt_version=variant["prompt"])


def provider_key(variant: Dict[str, Any], settings: Settings) -> Optional[str]:
    return {"openai": settings.openai_api_key, "anthropic": settings.anthropic_api_key}.get(
        variant.get("provider", ""))


def run_once(cases: List[Dict[str, Any]], extractor, settings: Settings) -> List[Dict[str, Any]]:
    pipe = Pipeline(Repository(":memory:"), settings, extractor=extractor)
    specs = {c["id"]: c.get("spec") for c in cases}
    records = []
    for case in cases:
        spec = specs[case.get("replay_of")] if case.get("replay_of") else case["spec"]
        results = pipe.process(samples.source_of(spec), samples.build(spec))
        result = results[0].model_dump()
        records.append({"id": case["id"], "category": case["category"], "labels": case["labels"],
                        "note": case.get("note"), "result": result})
    return records


def run_variant(name: str, runs: int, settings: Settings) -> Dict[str, Any]:
    dataset = load_dataset()
    variant = VARIANTS[name]
    pricing = json.loads(PRICING.read_text(encoding="utf-8")) if PRICING.exists() else {}
    price = pricing.get(variant.get("model", ""), {}).get("usd_per_mtok")
    all_runs = []
    for _ in range(runs):
        records = run_once(dataset["cases"], make_extractor(variant, settings), settings)
        all_runs.append({"records": records, "summary": summarise(records, price)})
    return {"variant": name, "config": variant, "dataset_version": dataset["version"],
            "runs": all_runs, "aggregate": aggregate([r["summary"] for r in all_runs])}


def aggregate(summaries: List[Dict[str, Any]]) -> Dict[str, Any]:
    keys = ["band_accuracy", "hot_recall", "hot_capture_rate", "route_accuracy", "cost_usd_per_lead"]
    out = {}
    for key in keys:
        values = [s[key] for s in summaries if s[key] is not None]
        out[key] = {"mean": round(statistics.mean(values), 3) if values else None,
                    "stdev": round(statistics.pstdev(values), 3) if len(values) > 1 else 0.0}
    out["p50_latency_ms"] = round(statistics.mean(s["latency_ms"]["p50"] for s in summaries), 2)
    return out


def available_variants(settings: Settings) -> List[str]:
    return [n for n, v in VARIANTS.items() if v["kind"] == "heuristic" or provider_key(v, settings)]


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--variant", default="heuristic", choices=sorted(VARIANTS))
    parser.add_argument("--compare", action="store_true", help="run every available variant")
    parser.add_argument("--runs", type=int, default=1, help="repeat each variant (LLM variance)")
    parser.add_argument("--out", default=None, help="output directory (default eval/reports/<tag>)")
    args = parser.parse_args(argv)

    settings = Settings.from_env()
    names = available_variants(settings) if args.compare else [args.variant]
    missing = [n for n in names if VARIANTS[n]["kind"] == "llm" and not provider_key(VARIANTS[n], settings)]
    if missing:
        parser.error("no API key for variant(s): " + ", ".join(missing))
    results = [run_variant(n, args.runs, settings) for n in names]

    tag = "compare" if args.compare else names[0]
    out_dir = Path(args.out) if args.out else REPORTS / tag
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = {"generated_at": datetime.now(timezone.utc).isoformat(), "variants": results}
    with open(str(out_dir / "results.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False)
    write_report(payload, out_dir / "report.md")
    for r in results:
        agg = r["aggregate"]
        print("{:<16} band_acc={} hot_recall={} route_acc={}".format(
            r["variant"], agg["band_accuracy"]["mean"], agg["hot_recall"]["mean"], agg["route_accuracy"]["mean"]))
    print("wrote", os.path.relpath(out_dir / "report.md", ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
