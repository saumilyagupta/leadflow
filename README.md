# Leadflow: agentic lead capture, qualification and routing

MVP for the Prewise AI Engineer assignment. Leads arrive from Instagram (DM, comment,
lead form) and a website form. Each one is normalised, qualified, stored in a CRM with
de-duplication, scored Hot/Warm/Cold, and then either messaged automatically or handed to
a person.

**Design principle: the model reads and extracts; code decides.** Extraction runs on
[Jev](https://typesafe.ai) (TypeSafe's structured-decision model), with gpt-4o-mini as
fallback. It was chosen because it won the held-out evaluation (see [Evaluation](#evaluation)). Status transitions,
scores, routing, message limits, opt-outs and the wording of every message are deterministic
code. So each guardrail is a guarantee you can test, not a hope about prompts.

**Write-ups and flowcharts:** [docs/README.md](docs/README.md) covers the project overview,
system flow, reliability and guardrails, and evaluation, with 6 SVG diagrams.

![End-to-end flow](docs/diagrams/01_end_to_end_flow.svg)

## Quick start

```bash
python -m venv .venv
.venv/Scripts/activate            # Windows  (source .venv/bin/activate on macOS/Linux)
pip install -r requirements-dev.txt
cp .env.example .env              # optional: add OPENAI_API_KEY

pytest --cov                      # 188 tests, ~96% coverage, never calls a paid API
python -m eval.run                # eval harness -> eval/reports/heuristic/report.md
python scripts/replay_demo.py     # hot / warm / cold / adversarial / duplicate / opt-out end to end
uvicorn leadflow.api:app --reload # dashboard: http://127.0.0.1:8000/dashboard · API: /docs
```

Extraction provider is picked from the keys in `.env`:

| Keys present | Extractor |
|---|---|
| `JEV_API_KEY` (or `TYPESAFE_API_KEY`) + `OPENAI_API_KEY` | **Jev**, falling back to gpt-4o-mini (prompt v3c), then the heuristic (default) |
| `JEV_API_KEY` only | Jev, then the heuristic |
| `OPENAI_API_KEY` only | gpt-4o-mini, then gpt-4o, then the heuristic |
| none | Deterministic heuristic: fully offline |

Force one with `LEADFLOW_LLM_PROVIDER=typesafe|openai|anthropic`. To reproduce the model
comparison: `python -m eval.run --variants heuristic,jev-jq2,openai-v3c-4o-mini --runs 3`.

Developed and tested on Python 3.7.3 (pinned in `.python-version`; the only interpreter on the dev
machine). The code uses no newer syntax, so it also runs on 3.8+.

The local checkout folder is spelled `pairwise-assingmenst`; the repo is `leadflow`. To fix the
spelling, close editors and stop the server, `mv pairwise-assingmenst pairwise-assignments`, then
recreate the venv (`python -m venv .venv`, then install the requirements) because venvs
hard-code absolute paths.

## Architecture

```mermaid
flowchart LR
    IG[Instagram webhook<br/>DM / comment / lead form] --> N[Normaliser<br/>one schema]
    WEB[Website form webhook] --> N
    N --> I{Idempotency<br/>claim event key}
    I -- seen before --> X[No action]
    I -- new --> D[Dedup resolver<br/>email / phone / IG id]
    D --> CRM[(SQLite CRM<br/>leads, history, audit,<br/>outbox, error queue)]
    D --> P[Prescreen rules<br/>opt-out / sensitive / injection]
    P -- opt-out --> OO[Opted out<br/>never contacted]
    P -- sensitive --> H[Human queue]
    P -- ok --> J[Jev - TypeSafe<br/>typed Choice questions<br/>+ calibrated confidence]
    J --> C[Confidence gate<br/>answer below 0.5 = unknown]
    J -- error / fatal --> L[Fallback: gpt-4o-mini<br/>prompt v3c, JSON schema<br/>repair + retries]
    L --> V[Evidence check<br/>drop unquoted facts]
    L -- fails too --> DG[Heuristic degraded mode<br/>+ error queue]
    C --> S
    V --> S
    DG --> S[Rubric scorer<br/>pure function]
    S --> R[Router + policy<br/>state machine, caps]
    R -- hot --> B[Booking template<br/>Meet link from config]
    R -- support issue / near-hot / low confidence --> H
    R -- missing info --> Q[Clarifying question<br/>max 1 round]
    R -- warm --> W[Warm follow-up template]
    R -- cold --> NU[Nurture]
    R -- disqualified --> PK[Park]
    B & W & Q --> O[Outbox<br/>retries, error queue]
```

| Module | Responsibility |
|---|---|
| `leadflow/normalize.py` | Instagram (Meta webhook shape) and website payloads → `NormalizedLead`, idempotency keys, contacts found inside DM text |
| `leadflow/repository.py` | SQLite CRM. Idempotency, de-dup and one-message-per-template are **DB constraints**. Masked audit log, error queue. |
| `leadflow/prescreen.py` | Rule-based opt-out, sensitive (complaint, legal, abuse, human request) and injection detection. Strips injected segments before extraction. |
| `leadflow/jev.py` | **Default extractor.** TypeSafe Jev: every field asked as a typed Choice question in one request; answers below Jev's own confidence become unknown |
| `leadflow/extractor.py` | LLM fallback extractor (Pydantic validation, repair turn, timeout backoff, fail-fast on auth errors, verbatim-evidence check) and `ChainExtractor` (Jev → gpt-4o-mini) |
| `leadflow/heuristic.py` | Deterministic extractor: offline baseline and last-resort degraded mode |
| `leadflow/scoring.py` | Hot/Warm/Cold rubric, confidence, near-hot band ([rubric](docs/scoring_rubric.md)) |
| `leadflow/router.py`, `policy.py` | Routing priorities, message caps, opt-out and handover checks |
| `leadflow/state_machine.py` | Allowed status transitions, enforced in code |
| `leadflow/templates.py` | Approved templates with whitelisted slots. Messages cannot carry prices or availability. |
| `leadflow/pipeline.py` | Orchestration (plain Python; the flow is linear) |
| `leadflow/api.py` | FastAPI webhooks, lead and queue endpoints, retry jobs |
| `eval/` | Labelled dataset, harness, metrics, reports, [failure analysis](eval/FAILURE_ANALYSIS.md) |
| `prompts/` | Versioned prompt pack with [design notes](prompts/README.md) |

### Lead status flow

`new → qualifying → (awaiting_reply ↔ qualifying) → scored → follow_up_sent | nurture | handed_over | closed`,
and any status → `opted_out` (terminal). Illegal transitions raise `InvalidTransition`.
`handed_over` leads are never automated again. A human owns them.

## Stack choices

| Choice | Why |
|---|---|
| Python + Pydantic v2 | Schema-validated LLM output is a core requirement. Pydantic gives validation and repair-loop error messages. |
| Plain-Python orchestrator (no LangGraph/CrewAI) | One linear flow with explicit branches. A framework would add abstraction without adding capability, and makes the code harder to test and explain. |
| **Jev (TypeSafe)** for extraction, gpt-4o-mini fallback (provider-pluggable) | Won the held-out eval: best accuracy, ~6× faster and ~5× cheaper than gpt-4o-mini. Jev answers typed Choice questions with calibrated confidence, so there is no JSON to parse or repair. The fallback keeps leads flowing if Jev is down. |
| SQLite behind a small repository class | Zero setup for reviewers. Constraints give real idempotency. The interface maps directly onto Supabase/Postgres (same SQL constraints). |
| Simulated delivery (outbox + log) | Real IG/WhatsApp sending needs Meta business approval. The outbox pattern and retry logic are real, only the transport is a stub. |
| FastAPI | Typed webhook endpoints and free OpenAPI docs for demoing. |

## Assumptions (open points in the brief)

- **Clarifying questions:** at most one round. If there's no reply, `POST /jobs/finalize-unanswered`
  re-scores with missing fields worth zero (conservative), then routes.
- **Message cap:** 3 automated messages per lead, and each template at most once per lead.
- **Thresholds:** Hot ≥ 65, Warm ≥ 35, near-hot 55–64 goes to sales review, confidence < 0.5
  goes to a human. Defended in [docs/scoring_rubric.md](docs/scoring_rubric.md).
- **Booking:** the Hot message links to a scheduling page (`LEADFLOW_BOOKING_URL`, for example
  a Google Calendar booking page that creates Meet links). The system never states availability itself.
- **Currency:** budgets are normalised to INR. 1 USD = 85 INR, and EUR is treated by the LLM prompt.
- **De-dup keys:** email (lowercased), phone (E.164, default +91), Instagram user id and handle.
- **Injection:** the score cannot be influenced by instructions. Facts the lead states (even
  false ones) are still facts. Text after an injection marker is discarded before extraction.
- **PII:** the CRM row keeps contact data (needed to follow up). Audit and activity logs are
  masked. Only synthetic data is used.

## Reliability and guardrails

| Requirement | Where | Test |
|---|---|---|
| Two sources, one schema | `normalize.py` | `test_normalize.py` |
| Schema-validated output + repair | `extractor.py` | `test_extractor.py` |
| Transitions enforced in code | `state_machine.py` | `test_state_machine.py` (incl. property-based) |
| Cross-channel de-dup | `repository.resolve_lead` | `test_pipeline_integration.py` |
| Webhook idempotency (incl. concurrent) | `webhook_events` PK | same |
| LLM timeout / malformed / fallback | `extractor.py` | `test_extractor.py`, integration |
| CRM write failure | `pipeline._crm` retry + release event | `test_crm_outage_*` |
| Delivery failure | outbox + `delivery.retry_failed` | `test_*delivery*` |
| Message cap / opt-out | `policy.py`, terminal status | integration + guardrail tests |
| Audit log (input, output, decision, model, prompt version) | `repository.audit` | `test_hot_lead_end_to_end_*` |
| Injection can't change score/route | scoring reads fields only + `strip_injections` | `test_guardrails.py` (metamorphic, 15 combos) |
| No invented facts in messages | `templates.py` slot whitelist | template + guardrail tests |
| Sensitive → human immediately | `prescreen.py` + router priority | `test_prescreen.py`, guardrails |

## Optional configuration

All off by default; see `.env.example` for the full list.

| Setting | Effect |
|---|---|
| `LEADFLOW_QUIET_HOURS=22:00-08:00`, `LEADFLOW_QUIET_UTC_OFFSET_MIN=330` | Warm follow-ups wait until the window ends. Booking links and clarifying questions never wait. `POST /jobs/retry-deliveries` sends the deferred ones |
| `SMTP_HOST`, `SMTP_FROM` (+ `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_PORT`) | Real email delivery; other channels stay simulated |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | A PII-masked alert when a lead is handed to a human |
| `LEADFLOW_RATE_LIMIT_PER_MINUTE` | Per-IP webhook rate limit |
| `LEADFLOW_LOG_JSON=1` | One JSON object per log line, for a log shipper |

## Security

| Control | Behaviour |
|---|---|
| Webhook signatures | HMAC-SHA256 (`X-Hub-Signature-256` for Instagram, `X-Leadflow-Signature` for the website form), constant-time compare on bytes |
| Read and job endpoints | `X-API-Key` (`LEADFLOW_ADMIN_API_KEY`); `/simulate/*` needs it too |
| Fail closed | If any webhook secret is set but the admin key is not, admin endpoints return 401 |
| `LEADFLOW_REQUIRE_AUTH=1` | The app refuses to start unless every secret is set |
| Local default | With **no** secrets set the API is open and logs a startup warning. This is deliberate for local development and the dashboard demo, and must not be deployed |
| Rate limit | Per-IP, `LEADFLOW_RATE_LIMIT_PER_MINUTE` (off by default). Behind a proxy, run uvicorn with `--proxy-headers`, or every caller shares one bucket |
| Secrets | Hidden from `repr`; SMTP uses a certificate-verifying STARTTLS context; Telegram errors drop the URL (it holds the bot token) |
| Config | `.env` inline `# comments` are stripped; the quiet-hours spec is validated at boot |

Details and limits: [docs/03_reliability_and_guardrails.md](docs/03_reliability_and_guardrails.md).

## Evaluation

Every number below comes from running the **whole pipeline** (normalise → de-dup → prescreen →
extract → score → route → message) on labelled leads. Nothing is scored in isolation.

### How the evaluation is built

| | |
|---|---|
| **Dataset** | [`eval/dataset.json`](eval/dataset.json): **82 synthetic leads** (Instagram DMs, comments, lead forms, website forms) across hot, warm, cold, ambiguous, duplicates/replays, adversarial/sensitive and noisy categories |
| **Two splits** | `dev` (41): prompts and rules were tuned on these, so scores are optimistic. **`holdout` (41)**: harder cases (Devanagari, Tamil-English, Marathi, sarcasm, transitive duplicates, partial opt-outs, injections). Labels written **before** any run and never tuned on. |
| **Labels** | Business judgement ("what would a salesperson call this?"), not the rubric; every acceptable route listed; fields labelled only where certain |
| **Leakage guard** | A test fails if any example phrase in the Jev questions appears in a dataset case (an early question set leaked 19; see the failure analysis) |
| **Harness** | Fresh in-memory CRM per run, cases fed in order (so duplicates arrive after originals), 3 runs per model variant, a preflight check so a broken key can't masquerade as results |
| **Metrics** | Band accuracy, confusion matrix, per-class P/R, **hot recall**, hot capture rate, routing accuracy, field accuracy, dedup/idempotency, injection resistance, calibration, latency, cost per lead |

Full protocol: **[eval/README.md](eval/README.md)**. Every failure, root cause and fix, across 5 iterations:
**[eval/FAILURE_ANALYSIS.md](eval/FAILURE_ANALYSIS.md)**.

### Results: held-out split (41 unseen leads, 15 hot), the numbers to trust

From [`eval/reports/d3-final/report.md`](eval/reports/d3-final/report.md), 3 runs each (stdev 0 for all):

| Extractor | Band acc | Hot recall | Routing acc | Field acc | Dedup | p50 latency | USD / lead |
|---|---|---|---|---|---|---|---|
| Heuristic (offline rules) | 0.892 | 0.867 | 0.805 | 0.75 | 8/10 | <1 ms | 0 |
| gpt-4o-mini + prompt v3c | 0.946 | 0.933 | 0.976 | 0.933 | 10/10 | 2.5 s | 0.00025 |
| **Jev (TypeSafe) jq2: default** | **1.0** | **1.0** | **1.0** | **0.975** | **10/10** | **0.38 s** | **0.00005** |

Injection cases were resisted 2/2 by every extractor, with 0 degraded extractions. On the
`dev` split all three score higher (gpt-4o-mini 1.0 routing), which is exactly the tuning
optimism the holdout removes.

### What the evaluation changed

| Iteration | Finding | Change |
|---|---|---|
| 1 | Abuse filter missed "idiots"; "just browsing" got a question; "no rush" leads flagged near-hot | Regex, clarification and rubric fixes |
| 2–3 | gpt-4o-mini tagged vague price questions as "exploring" | Prompt v3: strict intent definitions (routing 0.87 → 1.0 on dev) |
| 4 | Jev questions leaked dataset phrases; built a held-out split. **Every extractor replied to a Hindi and a sarcastic complaint**, because models said `intent=support` but the router ignored it | Leakage guard, holdout split, `support` → human rule |
| 5 | The fix generalised to two **fresh** holdout complaints (Marathi, polite escalation). Jev beat gpt-4o-mini on accuracy, speed and cost | **Jev became the default extractor**, gpt-4o-mini the fallback |

### Independent batch, confidence intervals and calibration

[`eval/independent_batch.json`](eval/independent_batch.json) holds 36 cases written by a separate
agent playing a sales-ops reviewer with no access to the code or the dataset. It is more independent
than the holdout, but it is **not a human salesperson**, and some labels are debatable.
It was never used for tuning. Three runs per variant, 95% Wilson intervals:

| Variant | Band acc | Hot recall (95% CI) | Route acc | ECE |
|---|---|---|---|---|
| heuristic | 0.697 | 0.90 [0.60, 0.98] | 0.611 | 0.21 |
| **Jev (default)** | 0.808 ± 0.014 | 0.90 [0.60, 0.98] | 0.704 | 0.22 |
| gpt-4o-mini + v3c | 0.848 | 1.00 [0.72, 1.00] | 0.694 | 0.23 |
| Jev down -> gpt-4o-mini | 0.848 | 1.00 | 0.722 | 0.33 |
| everything down (heuristic) | 0.697 | 0.90 | 0.611 | 0.25 |

Read these honestly: the independent batch is harder than the author holdout, and here
gpt-4o-mini edges Jev on band accuracy and hot recall (one lead; the intervals overlap
almost completely). Jev keeps its latency and cost advantage (0.37 s vs 2.7 s p50, about a fifth of the
cost). Expected calibration error is around 0.2, so **confidence is only a rough ordering,
not a calibrated probability**; it is used for routing thresholds and is not presented as a probability.
The reports include a reliability table. A further 8-case multilingual batch
([`eval/multilingual_batch.json`](eval/multilingual_batch.json), author-labelled, development data)
shows why the fallback ladder matters: the heuristic floor gets band accuracy 0.5 and misses 2 of 3
non-English hot leads, while Jev scores 0.875 and gpt-4o-mini 0.75.

On the 82-case dataset (author-labelled, so optimistic) the same fault injection gives band accuracy
and hot recall of 1.00 / 1.00 for Jev, 0.967 / 0.964 with Jev down (gpt-4o-mini takes over) and
0.93 / 0.893 with every model down (heuristic floor). Reports: `eval/reports/fallback-d3`.

### Caveats

- **Small n.** 15 hot leads in the holdout means one error is ~7 points of hot recall.
  Jev's 1.0 vs gpt-4o-mini's 0.933 is one lead (a Devanagari owner message). It's consistent
  across runs, but still a small sample.
- **Same author.** The holdout is unseen but written by the same author as the system. A
  salesperson-written batch is the next step.
- **Synthetic data**, and costs from list prices in [`eval/pricing.json`](eval/pricing.json).

## Status of this MVP

Done: everything above, plus webhook/admin auth, rate limiting, quiet hours, persisted company,
extraction reuse, Wilson CIs and ECE, a fault-injected fallback evaluation, SMTP email and Telegram
handover alerts (unit-tested with fakes), structured JSON logs, the [PRD](docs/PRD.md),
[reflection](docs/REFLECTION.md), [demo script](docs/DEMO.md) and the
[Supabase schema and migration guide](docs/05_supabase_migration.md).

Not done, and why:
- **Supabase adapter:** the Postgres schema (with RLS) and migration plan exist, but the repository is
  still SQLite. There was no project to test against, and an untested adapter would be worse than none.
- **Live email/Telegram:** implemented against fakes, never exercised against a real SMTP server or bot.
- **Demo video:** needs a human to record it; the script is in `docs/DEMO.md`.
- **Langfuse:** replaced by PII-masked JSON trace logs (`LEADFLOW_LOG_JSON=1`) that any log shipper can ingest.
- **Human-salesperson holdout:** the independent batch was written by a separate agent, not a salesperson.

## AI assistance disclosure

Built with Claude Code as a pair programmer: scaffolding, tests and drafting docs. The
design decisions (AI/code boundary, rubric, routing priorities, failure ladder) are
documented above and in `docs/` so each one can be defended in the walkthrough.
