# Leadflow documentation

Start here. Read in order for the full story, or jump to what you need.

| # | Document | What it answers |
|---|---|---|
| 1 | [Project overview](01_project_overview.md) | What problem this solves, the "model extracts, code decides" principle, Jev as the extractor, what's automated vs handed to humans, stack choices |
| 2 | [System flow](02_system_flow.md) | How a lead moves through the 9 steps, routing priorities, status lifecycle, de-dup, worked examples, API |
| 3 | [Reliability and guardrails](03_reliability_and_guardrails.md) | What happens when Jev, the LLM fallback, the CRM or delivery fails; injection, opt-out, PII and fabrication guardrails; known limits |
| 4 | [Evaluation](04_evaluation.md) | Dataset (dev + held-out splits), metrics, five improvement iterations, Jev vs gpt-4o-mini comparison, caveats |
| 5 | [Supabase migration](05_supabase_migration.md) | Postgres schema with RLS, what is ported, what still needs doing |
| – | [PRD](PRD.md) | One-page product requirements: users, goals, non-goals, success metrics |
| – | [Reflection](REFLECTION.md) | What worked, what I would change, honest limits |
| – | [Demo script](DEMO.md) | What to show and say in the walkthrough |
| – | [Scoring rubric](scoring_rubric.md) | Signals, weights, bands, confidence formula, how hot-lead recall is protected |
| – | [Failure analysis](../eval/FAILURE_ANALYSIS.md) | Every misclassification, its root cause and the fix |
| – | [Prompt pack](../prompts/README.md) | Versioned LLM prompts v1–v3c (used by the gpt-4o-mini fallback) and design notes |

## Flowcharts (SVG)

| Diagram | Shows |
|---|---|
| [01_end_to_end_flow.svg](diagrams/01_end_to_end_flow.svg) | Sources → 9 pipeline steps → outcomes, with side exits and the CRM |
| [02_routing_decision.svg](diagrams/02_routing_decision.svg) | Routing priority order: the first rule that matches wins |
| [03_lead_status_state_machine.svg](diagrams/03_lead_status_state_machine.svg) | Allowed status transitions |
| [04_reliability_failure_paths.svg](diagrams/04_reliability_failure_paths.svg) | Failure handling for LLM, CRM and delivery |
| [05_dedup_and_idempotency.svg](diagrams/05_dedup_and_idempotency.svg) | One person → one lead → one message |
| [06_evaluation_loop.svg](diagrams/06_evaluation_loop.svg) | Measure → explain → change → regression-test loop |

The diagrams are generated from code (`python docs/diagrams/build_diagrams.py`), so they
stay consistent and are easy to edit. Colour always means the same thing: who acts
(deterministic code, LLM, storage, human, automated message, no message).
