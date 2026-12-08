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
from eval.faults import OutageExtractor  # noqa: E402
from leadflow.extractor import ChainExtractor, HeuristicExtractor, LLMExtractor  # noqa: E402
from leadflow.models import Band, Route  # noqa: E402
from leadflow.factory import make_client  # noqa: E402
from leadflow.jev import QUESTIONS, JevClient, JevExtractor  # noqa: E402
from leadflow.llm import LLMError, LLMFatalError  # noqa: E402
from leadflow.pipeline import Pipeline  # noqa: E402
from leadflow.repository import Repository  # noqa: E402

DATASET = ROOT / "eval" / "dataset.json"
INDEPENDENT = ROOT / "eval" / "independent_batch.json"
PRICING = ROOT / "eval" / "pricing.json"
REPORTS = ROOT / "eval" / "reports"

VARIANTS = {
    "heuristic": {"kind": "heuristic"},
    "openai-v1-4o-mini": {"kind": "llm", "provider": "openai", "prompt": "v1", "model": "gpt-4o-mini"},
    "openai-v2-4o-mini": {"kind": "llm", "provider": "openai", "prompt": "v2", "model": "gpt-4o-mini"},
    "openai-v2-4o": {"kind": "llm", "provider": "openai", "prompt": "v2", "model": "gpt-4o"},
    "openai-v3-4o-mini": {"kind": "llm", "provider": "openai", "prompt": "v3", "model": "gpt-4o-mini"},
    "openai-v3-4o": {"kind": "llm", "provider": "openai", "prompt": "v3", "model": "gpt-4o"},
    "jev-jq1": {"kind": "jev", "provider": "typesafe", "prompt": "jq1", "model": "jev-latest"},
    "jev-jq2": {"kind": "jev", "provider": "typesafe", "prompt": "jq2", "model": "jev-latest"},
    "openai-v3c-4o-mini": {"kind": "llm", "provider": "openai", "prompt": "v3c", "model": "gpt-4o-mini"},
    # Fault injection: primary (Jev) down -> gpt-4o-mini; and both down -> deterministic heuristic.
    "fallback-jev-down": {"kind": "fallback", "provider": "openai", "prompt": "v3c", "model": "gpt-4o-mini",
                          "outage": ["primary"]},
    "fallback-all-down": {"kind": "fallback", "outage": ["primary", "backup"]},
    "anthropic-v1-haiku": {"kind": "llm", "provider": "anthropic", "prompt": "v1", "model": "claude-haiku-4-5-20251001"},
    "anthropic-v2-haiku": {"kind": "llm", "provider": "anthropic", "prompt": "v2", "model": "claude-haiku-4-5-20251001"},
}


def load_dataset(path: Path = DATASET) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def make_extractor(variant: Dict[str, Any], settings: Settings):
    if variant["kind"] == "heuristic":
        return HeuristicExtractor()
    if variant["kind"] == "fallback":
        primary = OutageExtractor("jev")
        if "backup" in variant["outage"]:
            return ChainExtractor([primary, OutageExtractor("openai")])
        client = make_client(variant["provider"], provider_key(variant, settings), variant["model"],
                             settings.llm_timeout_s)
        return ChainExtractor([primary, LLMExtractor([client], prompt_version=variant["prompt"])])
    if variant["kind"] == "jev":
        return JevExtractor(JevClient(provider_key(variant, settings), variant["model"], settings.llm_timeout_s),
                            question_set=variant["prompt"])
    client = make_client(variant["provider"], provider_key(variant, settings), variant["model"],
                         settings.llm_timeout_s)
    return LLMExtractor([client], prompt_version=variant["prompt"])


def needs_key(variant: Dict[str, Any]) -> bool:
    if variant["kind"] == "heuristic":
        return False
    return not (variant["kind"] == "fallback" and "backup" in variant["outage"])


def provider_key(variant: Dict[str, Any], settings: Settings) -> Optional[str]:
    keys = {"openai": settings.openai_api_key, "anthropic": settings.anthropic_api_key,
            "typesafe": settings.typesafe_api_key}
    return keys.get(variant.get("provider", ""))


def run_once(cases: List[Dict[str, Any]], extractor, settings: Settings) -> List[Dict[str, Any]]:
    pipe = Pipeline(Repository(":memory:"), settings, extractor=extractor)
    specs = {c["id"]: c.get("spec") for c in cases}
    records = []
    for case in cases:
        spec = specs[case.get("replay_of")] if case.get("replay_of") else case["spec"]
        results = pipe.process(samples.source_of(spec), samples.build(spec))
        result = results[0].model_dump()
        records.append({"id": case["id"], "category": case["category"], "split": case.get("split", "dev"),
                        "labels": case["labels"],
                        "note": case.get("note"), "result": result})
    return records


def run_variant(name: str, runs: int, settings: Settings, dataset_path: Path = DATASET) -> Dict[str, Any]:
    dataset = load_dataset(dataset_path)
    variant = VARIANTS[name]
    pricing = json.loads(PRICING.read_text(encoding="utf-8")) if PRICING.exists() else {}
    price = pricing.get(variant.get("model", ""), {}).get("usd_per_mtok")
    all_runs = []
    for _ in range(runs):
        records = run_once(dataset["cases"], make_extractor(variant, settings), settings)
        all_runs.append(summarise_run(records, price))
    return finish_variant({"variant": name, "config": variant, "dataset_version": dataset["version"]}, all_runs)


SPLITS = ("dev", "holdout", "independent")
VALID_BANDS = frozenset(b.value for b in Band)
VALID_ROUTES = frozenset(r.value for r in Route)


def summarise_run(records: List[Dict[str, Any]], price) -> Dict[str, Any]:
    """Summary over all cases plus one per split (holdout is the number to trust)."""
    by_split = {}
    for split in SPLITS:
        subset = [r for r in records if r.get("split", "dev") == split]
        if subset:
            by_split[split] = summarise(subset, price)
    return {"records": records, "summary": summarise(records, price), "by_split": by_split}


def finish_variant(meta: Dict[str, Any], runs: List[Dict[str, Any]]) -> Dict[str, Any]:
    splits = sorted({s for r in runs for s in r["by_split"]})
    return dict(meta, runs=runs, aggregate=aggregate([r["summary"] for r in runs]),
                aggregate_by_split={s: aggregate([r["by_split"][s] for r in runs]) for s in splits})


def aggregate(summaries: List[Dict[str, Any]]) -> Dict[str, Any]:
    keys = ["band_accuracy", "hot_recall", "hot_capture_rate", "route_accuracy", "cost_usd_per_lead"]
    out = {}
    for key in keys:
        values = [s[key] for s in summaries if s[key] is not None]
        digits = 6 if key.startswith("cost") else 3
        out[key] = {"mean": round(statistics.mean(values), digits) if values else None,
                    "stdev": round(statistics.pstdev(values), digits) if len(values) > 1 else 0.0}
    out["degraded_extractions"] = max(s.get("degraded_extractions", 0) for s in summaries)
    out["p50_latency_ms"] = round(statistics.mean(s["latency_ms"]["p50"] for s in summaries), 2)
    return out


def available_variants(settings: Settings) -> List[str]:
    return [n for n, v in VARIANTS.items() if not needs_key(v) or provider_key(v, settings)]


def preflight(names: List[str], settings: Settings) -> List[str]:
    """Drop LLM variants whose key/model is rejected, so they cannot silently fall back to
    the heuristic and masquerade as LLM results."""
    usable = []
    for name in names:
        variant = VARIANTS[name]
        if not needs_key(variant):
            usable.append(name)
            continue
        try:
            if variant["kind"] == "jev":
                JevClient(provider_key(variant, settings), variant["model"]).ask(
                    "ping", {"intent": QUESTIONS["intent"]})
            else:
                client = make_client(variant["provider"], provider_key(variant, settings), variant["model"], 20)
                client.complete('Reply with the JSON object {"ok": true}', [{"role": "user", "content": "ping"}])
        except LLMFatalError as exc:
            print("skipping {}: {}".format(name, exc))
            continue
        except LLMError as exc:
            print("warning {}: preflight failed transiently ({}); running anyway".format(name, exc))
        usable.append(name)
    return usable


def rebuild(results_path: Path, keep: Optional[List[str]]) -> Dict[str, Any]:
    """Re-render a report from saved results (no API calls), optionally dropping variants."""
    payload = json.loads(results_path.read_text(encoding="utf-8"))
    pricing = json.loads(PRICING.read_text(encoding="utf-8")) if PRICING.exists() else {}
    variants = []
    for v in payload["variants"]:
        if keep and v["variant"] not in keep:
            continue
        price = pricing.get(v["config"].get("model", ""), {}).get("usd_per_mtok")
        runs = [summarise_run(r["records"], price) for r in v["runs"]]
        meta = {k: v[k] for k in ("variant", "config", "dataset_version")}
        variants.append(finish_variant(meta, runs))
    return dict(payload, variants=variants)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--variant", default="heuristic", choices=sorted(VARIANTS))
    parser.add_argument("--compare", action="store_true", help="run every available variant")
    parser.add_argument("--runs", type=int, default=1, help="repeat each variant (LLM variance)")
    parser.add_argument("--variants", default=None, help="comma-separated variants to compare")
    parser.add_argument("--dataset", default=str(DATASET), help="labelled cases file (default eval/dataset.json)")
    parser.add_argument("--out", default=None, help="output directory (default eval/reports/<tag>)")
    parser.add_argument("--from-results", default=None, help="re-render an existing results.json (no API calls)")
    args = parser.parse_args(argv)
    selected = [n.strip() for n in args.variants.split(",")] if args.variants else None
    unknown = [n for n in selected or [] if n not in VARIANTS]
    if unknown:
        parser.error("unknown variant(s): " + ", ".join(unknown))

    if args.from_results:
        payload = rebuild(Path(args.from_results), selected)
        out_dir = Path(args.out) if args.out else Path(args.from_results).parent
        results = payload["variants"]
    else:
        settings = Settings.from_env()
        names = selected or (available_variants(settings) if args.compare else [args.variant])
        missing = [n for n in names if needs_key(VARIANTS[n]) and not provider_key(VARIANTS[n], settings)]
        if missing:
            parser.error("no API key for variant(s): " + ", ".join(missing))
        results = [run_variant(n, args.runs, settings, Path(args.dataset)) for n in preflight(names, settings)]
        tag = "compare" if (args.compare or selected) else names[0]
        out_dir = Path(args.out) if args.out else REPORTS / tag
        payload = {"generated_at": datetime.now(timezone.utc).isoformat(), "variants": results}
    out_dir.mkdir(parents=True, exist_ok=True)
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
