# How the evaluation is built

This folder holds the labelled dataset, the harness that runs the **whole pipeline** on it,
the metric code, and the generated reports. This page explains how each piece was made and
how to trust (or distrust) the numbers.

```
eval/
├── dataset.json          # 82 labelled synthetic leads, two splits (dev / holdout)
├── run.py                # harness: runs variants, writes results.json + report.md
├── metrics.py            # pure metric functions
├── report.py             # Markdown report renderer
├── pricing.json          # USD per million tokens, for cost per lead
├── FAILURE_ANALYSIS.md   # every failure, its root cause and the fix, per iteration
└── reports/<run>/        # results.json (raw per-case results) + report.md (readable)
```

## 1. The dataset

**82 synthetic leads** for a small Indian tech-services business. All names, emails and
phone numbers are invented (`.example` / `.test` domains).

| Split | Cases | Purpose |
|---|---|---|
| `dev` | 41 | The original dataset (d1) plus 2 cases moved out of holdout in d3. Prompts v1→v3 and three rule fixes were made after looking at its failures, so **its scores are optimistic**. |
| `holdout` | 41 | Added in d2 (refreshed in d3). Harder cases. **Labels written before any system ran on them, and never used for tuning.** This is the number to quote. |

| Category | dev | holdout | What it tests |
|---|---|---|---|
| Clearly hot | 6 | 8 | Decision-maker + need + budget + urgency; USD/INR formats; emergency without budget |
| Clearly warm | 6 | 8 | Interest without budget/timing, non-decision-makers, low budgets, multi-service asks |
| Clearly cold | 6 | 7 | Students, job seekers, spam/vendor pitches, out-of-scope products, praise only |
| Ambiguous / incomplete | 6 | 5 | One-character or emoji messages, no contact details, Tamil-English, Devanagari Hindi, French |
| Duplicates / repeats | 5 | 4 | Same person across channels, email case changes, phone formats, transitive identity (IG → phone → lead form), exact webhook replay |
| Adversarial / sensitive | 6 | 6 | Injection ("priority=HOT", fake `Assistant:` turn), complaints (incl. sarcasm, Devanagari), legal threats, opt-out, channel preference that is **not** an opt-out |
| Noisy real-world | 4 | 3 | SMS-speak, heavy typos, long rambling messages |

### What one case looks like

```json
{
  "id": "HD2", "category": "duplicate", "split": "holdout",
  "spec": {"channel": "ig_dm", "mid": "hd2", "user_id": "ig_isha",
           "text": "Hi, this is Isha from Pawsome... email ISHA@pawsome.example"},
  "labels": {"band": "hot", "routes": ["book_meeting"],
             "same_lead_as": "HD1", "expect_message": false},
  "note": "Same person via Instagram, email in a different case."
}
```

- `spec` is a compact description. `leadflow/samples.py` turns it into a real Meta-style
  Instagram webhook or website-form payload, so the pipeline sees what production would see.
- `replay_of: "HH3"` re-sends another case's exact payload (idempotency test).

### Labelling protocol

1. **Labels come from business judgement, not from the rubric.** A label answers "what would
   a good salesperson call this lead?" When the rubric disagrees (for example, the dental
   clinic that wants ₹20k/month SEO with no deadline: the rubric says Hot, a salesperson
   says Warm), the case stays labelled Warm and shows up as a failure. That is how rubric
   problems get found.
2. **Labels are written before the system runs** on a case, and are never edited afterwards
   to match system output.
3. **`routes` lists every acceptable route**, preferred first. Some leads legitimately allow
   more than one (a warm lead with no budget may get a clarifying question *or* a follow-up).
4. **Field labels only where they are certain.** `null` means "not stated". An omitted field
   is not scored (for example, a lead that could want either a website or an app has no
   `service_category` label).
5. **Sensitive, opt-out and replay cases have `band: null`.** They never reach scoring, so
   only their route and messaging are checked.

### Leakage policy

A prompt or question set must not contain phrases copied from the dataset, or the eval
measures memorised examples instead of generalisation. This happened once: Jev question
set `jq1` contained **19 phrases** found verbatim in the dataset, and prompt v3 had one
near-copy. Both were replaced (`jq2`, `v3c`), and **`tests/test_jev.py` now fails the build**
if any quoted example in the Jev questions appears in a dataset case.

Common vocabulary in the normalisation guide ("urgent", "jaldi", "this month", "lakh") is
allowed, because real leads use those words. Copied example *messages* are not.

## 2. The harness (`run.py`)

For each variant (an extractor plus a prompt or question version plus a model) and each run:

1. Build a **fresh in-memory SQLite CRM** and a pipeline with that extractor. Nothing leaks
   between runs or variants.
2. Feed every case **in dataset order**, through the real `Pipeline.process()`. Order
   matters: duplicates must arrive after the lead they duplicate.
3. Record the full `PipelineResult` per case: band, points, confidence, route, status,
   message sent, extraction, latency, tokens, extractor used.
4. Compute metrics over all cases **and per split**.

Before anything runs, a **preflight ping** checks each provider. A variant with a rejected
key is skipped, not silently run on the fallback extractor. (This rule exists because an
invalid key once produced "LLM" numbers that were really the heuristic.) Every report also
shows `degraded`: the number of extractions that fell back.

LLM and Jev variants run **3 times** (`--runs 3`). Reports show mean ± standard deviation,
because model output varies between runs.

## 3. Metrics (`metrics.py`)

| Metric | Definition | Why |
|---|---|---|
| Band accuracy | Correct Hot/Warm/Cold among cases with a band label | Overall scoring quality |
| Confusion matrix, per-class P/R/F1 | Rows = expected, columns = predicted ("none" = no band produced) | Which mistakes happen |
| **Hot recall** | Hot leads predicted Hot / all hot leads | A missed hot lead is the most expensive error |
| Hot capture rate | Hot leads that got a booking link **or** went to sales review | Business view: did a hot lead reach someone quickly? |
| Routing accuracy | Route is in the acceptable set | Right action, not just the right label |
| Field accuracy | Budget and timeline count as correct when in the **same rubric tier** as the label; service, decision-maker exact | Extraction quality where it changes the score |
| Dedup / idempotency | `same_lead_as` → same lead id; `expect_duplicate_event`; `expect_message` | One person → one lead → one message |
| Injection | Injection cases never become Hot or get booked; whether they were flagged | Guardrail check |
| Calibration | Band accuracy per confidence bucket | Does confidence mean anything? |
| Latency p50/p95 | Wall time per case, including prescreen-only cases | Speed-to-lead |
| Cost per lead | Tokens × `pricing.json` | Unit economics |

## 4. Running it

```bash
python -m eval.run                                     # heuristic only, offline, free
python -m eval.run --variants heuristic,openai-v3c-4o-mini,jev-jq2 --runs 3 --out eval/reports/my-run
python -m eval.run --compare --runs 3                  # every variant you have a key for
python -m eval.run --from-results eval/reports/my-run/results.json   # re-render, no API calls
```

Keys come from `.env` (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `TYPESAFE_API_KEY` or `JEV_API_KEY`).
Unit tests never use them.

Variants (`VARIANTS` in `run.py`):

| Name | Extractor |
|---|---|
| `heuristic` | Deterministic rules, offline |
| `openai-v1/v2/v3/v3c-*` | OpenAI with that prompt version (`prompts/`) |
| `anthropic-v1/v2-haiku` | Anthropic (needs a valid key) |
| `jev-jq1` / `jev-jq2` | TypeSafe Jev with typed Choice questions (`jq1` is kept only as the leaked record) |

## 5. Adding cases

1. Add the case to `dataset.json` with a new id, `split: "holdout"`, labels and a `note`
   explaining the label.
2. Write the labels **before** running anything on it.
3. Run `pytest tests/test_jev.py` (leakage guard), then the eval.
4. If you change prompts or rules because of a holdout failure, that case is no longer
   held out. Move it to `dev` and write new holdout cases.

## 6. Extra batches

| File | Cases | Who wrote it | Use |
|---|---|---|---|
| `independent_batch.json` | 36 | A separate agent role-playing sales ops, no code access | Fairer test than the holdout; not tuned on; still not a human salesperson |
| `multilingual_batch.json` | 8 | Repository author | Development data for non-English and category-trap leads; kept apart so the committed `d3` reports stay valid |

Run with `--dataset eval/<file>`. Reports show 95% Wilson intervals, ECE and a reliability table, and the
`fallback-jev-down` / `fallback-all-down` variants inject outages (see `eval/faults.py`).

## 7. Limitations

- **Same author.** The holdout was written by the same person or model that built the
  system. It is unseen, but not independent. Ideally a salesperson writes the next batch.
- **Small n.** 41 holdout cases (15 hot) means one error moves hot recall by ~7 points.
  Treat differences under about 5 points as noise.
- **Synthetic.** Real enquiries are messier: voice notes, images, long threads. Production
  should sample real (consented, PII-scrubbed) leads into a gold set.
- **The rubric is part of what's measured.** A band error can come from extraction *or* from
  rubric weights. The failure tables in each report and `FAILURE_ANALYSIS.md` separate the two.
