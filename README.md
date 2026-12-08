# Leadflow: agentic lead capture, qualification and routing

MVP for the Prewise AI Engineer assignment. Leads arrive from Instagram (DM, comment,
lead form) and a website form. Each one is normalised, qualified, stored in a CRM with
de-duplication, scored Hot/Warm/Cold, and then either messaged automatically or handed to
a person.

**Design principle: the LLM reads and extracts; code decides.** Status transitions,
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

pytest --cov                      # 173 tests, ~96% coverage, never calls a paid API
python -m eval.run                # eval harness -> eval/reports/heuristic/report.md
python scripts/replay_demo.py     # hot / warm / cold / adversarial / duplicate / opt-out end to end
uvicorn leadflow.api:app --reload # dashboard: http://127.0.0.1:8000/dashboard · API: /docs
```

With `OPENAI_API_KEY` in `.env`, extraction uses gpt-4o-mini with prompt v3 and falls back
to gpt-4o. `LEADFLOW_LLM_PROVIDER=anthropic` with `ANTHROPIC_API_KEY` is also supported.
Without any key, the deterministic heuristic extractor runs instead, so everything works
offline. To compare models and prompts:
`python -m eval.run --variants heuristic,openai-v3-4o-mini,openai-v3-4o --runs 3`.

Developed and tested on Python 3.7 (the only interpreter on the dev machine). The code uses
no newer syntax, so it also runs on 3.8+.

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
    P -- ok --> E[LLM extractor<br/>schema + repair + retries]
    E -- all models fail --> DG[Heuristic degraded mode<br/>+ error queue]
    E --> V[Evidence check<br/>drop unquoted facts]
    DG --> S
    V --> S[Rubric scorer<br/>pure function]
    S --> R[Router + policy<br/>state machine, caps]
    R -- hot --> B[Booking template<br/>Meet link from config]
    R -- near-hot / low confidence --> H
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
| `leadflow/extractor.py` | LLM extraction with Pydantic validation, repair turn, timeout backoff, fallback model, fail-fast on auth errors, verbatim-evidence check |
| `leadflow/heuristic.py` | Deterministic extractor: offline baseline and degraded-mode fallback |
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
| OpenAI gpt-4o-mini + prompt v3 primary, gpt-4o fallback (provider-pluggable) | Chosen by the eval: same accuracy as gpt-4o on every metric at ~17× lower cost (~$0.0002/lead). JSON mode guarantees parseable output; Pydantic still enforces the schema. |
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

## Evaluation

`eval/dataset.json`: **80 labelled synthetic leads**. The `dev` split (39) was used for
tuning; the `holdout` split (41, harder) never was. How the eval is built:
[eval/README.md](eval/README.md).

**Held-out results (the numbers to trust):** Jev (TypeSafe) band 1.0 / hot recall 1.0 /
routing 0.951 at 0.37 s and $0.00005 per lead; gpt-4o-mini + v3c 0.946 / 0.933 / 0.927 at 2.4 s
and $0.00026; heuristic 0.892 / 0.867 / 0.805. All extractors missed two non-English or
sarcastic complaints because the router has no `support` → human rule (fix pending).

Final comparison (`eval/reports/openai-final/report.md`, 3 runs each, mean ± stdev):

| Variant | Band acc | Hot recall | Route acc | p50 latency | USD/lead |
|---|---|---|---|---|---|
| heuristic (offline) | 0.971 | 0.923 | 0.949 | <1 ms | 0 |
| gpt-4o-mini + v2 | 0.941 | 1.0 | 0.872 | 2.0 s | 0.00019 |
| gpt-4o + v2 | 1.0 | 1.0 | 0.974 | 1.4 s | 0.0032 |
| **gpt-4o-mini + v3 (chosen)** | **1.0 ± 0** | **1.0** | **1.0** | 2.0 s | **0.00022** |
| gpt-4o + v3 | 1.0 ± 0 | 1.0 | 1.0 | 1.4 s | 0.0037 |

All variants: dedup/idempotency 11/11, injection 2/2 resisted, 0 degraded extractions.

**Caveat:** these are dev-set numbers. Prompts and fixes were iterated on this dataset, so
100% means the dataset is saturated, not that the system is perfect. A held-out set is the
next step. [eval/FAILURE_ANALYSIS.md](eval/FAILURE_ANALYSIS.md) covers three iterations:
what failed, why, what changed, and the honesty notes.

## Status of this MVP

Done: everything above.
Not yet: a held-out dataset written by someone other than the system author, Supabase adapter, real Telegram/email delivery, mini PRD,
demo video, reflection, Langfuse tracing.

## AI assistance disclosure

Built with Claude Code as a pair programmer: scaffolding, tests and drafting docs. The
design decisions (AI/code boundary, rubric, routing priorities, failure ladder) are
documented above and in `docs/` so each one can be defended in the walkthrough.
