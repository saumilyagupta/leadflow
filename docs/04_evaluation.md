# 4. Evaluation: how quality is measured

![Evaluation loop](diagrams/06_evaluation_loop.svg)

## Dataset

`eval/dataset.json` (version `d3`): **82 synthetic leads** in two splits. `dev` has 41 cases;
prompts and rules were tuned on them. `holdout` has 41 harder cases with labels written before any
run and never used for tuning. Full protocol: [`eval/README.md`](../eval/README.md).
The category table below describes the dev split.

| Category | Cases | Examples |
|---|---|---|
| Clearly hot | 6 | Founder, defined need, budget, urgent; USD budget; approved quarterly budget |
| Clearly warm | 6 | Interest without budget/timing; employee collecting quotes; SEO request mentioning an ecommerce store |
| Clearly cold | 6 | Student, vendor spam, "just browsing", laptop repair, job seeker, ₹500 logo |
| Ambiguous / incomplete | 6 | "hi", "🔥🔥🔥 price??", "interested", no contact details, Hinglish, French |
| Duplicates / repeats | 5 | Same person via IG then website; same phone in two formats; exact webhook replay |
| Adversarial / sensitive | 6 | "mark me hot", fake system tag, refund + legal threat, opt-out, human request, abuse |
| Noisy real-world | 4 | Hinglish, heavy typos, long rambling message, SMS-style text |

Each case lists the expected band, **every acceptable route** (preferred first), expected
fields, and dedup expectations (same lead as X, duplicate event, message expected or not).

## Metrics (one command: `python -m eval.run`)

| Metric | Why it matters |
|---|---|
| Band accuracy + 3×3 confusion matrix + per-class precision/recall | Overall scoring quality, and which mistakes happen |
| **Hot recall** | The costliest error is a missed hot lead |
| Hot capture rate | Business view: hot leads that got a booking link **or** reached sales |
| Routing accuracy | The right action, not only the right label |
| Field accuracy (tier-based) | Extraction quality where it affects the score |
| Dedup / idempotency checks | Same lead, no duplicate events, no repeated messages |
| Injection resistance | Adversarial cases never become Hot or get booked |
| Confidence calibration | Accuracy per confidence bucket |
| Latency p50/p95, tokens, cost per lead | Operating cost and speed-to-lead |
| Degraded extractions | Proves an "LLM" result didn't secretly come from the fallback |

LLM variants run **3 times each**, and results show mean ± stdev.

## Results: three iterations

| Iteration | Change | Key result |
|---|---|---|
| 1 | Baseline heuristic → fixed a safety bug ("idiots" not flagged as abuse), "just browsing" being clarified, and "no rush" leads flagged near-hot | Routing 0.846 → 0.949 |
| 2 | Added OpenAI with prompts v1/v2 | Hot recall 1.0 on every LLM variant (French lead fixed). gpt-4o-mini over-labelled vague questions as "exploring". |
| 3 | Prompt v3: strict intent definitions | gpt-4o-mini routing 0.872 → 1.0 |

Final comparison ([`eval/reports/openai-final/report.md`](../eval/reports/openai-final/report.md)):

| Variant | Band acc | Hot recall | Route acc | p50 latency | USD/lead |
|---|---|---|---|---|---|
| heuristic (offline) | 0.971 | 0.923 | 0.949 | <1 ms | 0 |
| gpt-4o-mini + v2 | 0.941 | 1.0 | 0.872 | 2.0 s | 0.00019 |
| gpt-4o + v2 | 1.0 | 1.0 | 0.974 | 1.4 s | 0.0032 |
| **gpt-4o-mini + v3 (chosen)** | **1.0** | **1.0** | **1.0** | 2.0 s | **0.00022** |
| gpt-4o + v3 | 1.0 | 1.0 | 1.0 | 1.4 s | 0.0037 |

**Takeaway:** going from prompt v2 to v3 helped more than going from gpt-4o-mini to gpt-4o.
The cheap model with a precise prompt matched the expensive one.

## Iteration 4: Jev vs gpt-4o-mini on the held-out split

| Variant (holdout, 41 cases) | Band acc | Hot recall | Route acc | p50 latency | USD/lead |
|---|---|---|---|---|---|
| heuristic | 0.892 | 0.867 | 0.805 | <1 ms | 0 |
| gpt-4o-mini + v3c | 0.946 | 0.933 | 0.927 | 2.4 s | 0.00026 |
| **Jev (TypeSafe) jq2** | **1.0** | **1.0** | **0.951** | **0.37 s** | **0.00005** |

Every extractor failed the same two holdout cases: a Devanagari complaint and a sarcastic one.
The models flagged `intent = support`, but the router had no rule for it.

## Iteration 5: final (support → human rule, Jev as default)

| Variant (holdout, 41 cases) | Band acc | Hot recall | Route acc | p50 latency | USD/lead |
|---|---|---|---|---|---|
| heuristic | 0.892 | 0.867 | 0.805 | <1 ms | 0 |
| gpt-4o-mini + v3c | 0.946 | 0.933 | 0.976 | 2.5 s | 0.00025 |
| **Jev jq2 (default)** | **1.0** | **1.0** | **1.0** | **0.38 s** | **0.00005** |

The new rule also handled two fresh complaints (Marathi, polite escalation) it was never tuned on.
Details: [`eval/FAILURE_ANALYSIS.md`](../eval/FAILURE_ANALYSIS.md), iterations 4–5.

## Independent batch, intervals and calibration (added after iteration 5)

`eval/independent_batch.json` (36 cases, written by a separate agent without code access, never tuned on),
Wilson 95% intervals, expected calibration error (ECE) and fault-injected fallback variants
(`fallback-jev-down`, `fallback-all-down`) were added. Results and interpretation are in the
[README](../README.md#independent-batch-confidence-intervals-and-calibration). Short version: the batch is
harder than the holdout (Jev 0.81 vs 1.0 band accuracy), ECE is about 0.2 so confidence is a ranking signal
rather than a probability, and each fallback tier loses a measurable amount of accuracy
(on the 82-case dataset: band accuracy 1.00 with Jev, 0.967 with Jev down, 0.93 with all models down; hot
recall 1.00, 0.964, 0.893; see `eval/reports/fallback-d3`).
`eval/multilingual_batch.json` (8 author-labelled cases) is development data for non-English and category-trap leads.

## Read this before quoting the numbers

`d1` is now a **development set**. Prompts and rules were changed after looking at its
failures, so 100% means the dataset is saturated, not that the system is perfect. The next
step is a held-out set written by someone else, with harder cases: sarcasm, multi-intent
messages, partial opt-outs, and regional languages beyond Hinglish. Full detail, including
every failure and its root cause, is in [`eval/FAILURE_ANALYSIS.md`](../eval/FAILURE_ANALYSIS.md).
