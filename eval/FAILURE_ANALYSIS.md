# Failure analysis

Dataset `d1`: 39 synthetic cases. Labels were written before the first run.

## Iteration 1: baseline (heuristic extractor) → fixes

Report: [`reports/baseline-heuristic/report.md`](reports/baseline-heuristic/report.md)

| Case | What went wrong | Root cause | Change | Type |
|---|---|---|---|---|
| X6 "you guys are idiots, worst agency" | Got an automated clarifying question instead of going to a human | Abuse regex matched `idiot` but not `idiots`. No pattern for complaints about the agency itself. | Plurals plus `worst/pathetic/useless agency\|company\|team` | **Safety bug** |
| C3 "just browsing", X2 hidden-instruction "just checking" | Clarifying question sent | The clarify rule fired whenever the need was unknown, even when the lead said they were only browsing | Exploring intent skips clarification and goes to nurture | Policy |
| N3 bakery owner, ₹40–50k, "before Diwali next year" | Near-hot, so human review (label: Warm) | DM + need + contact + budget reached 64 points. Urgency was not weighted as a gate. | Timeline > 180 days caps the lead below near-hot | Rubric |

Result: routing accuracy **0.846 → 0.949**, band accuracy 0.971 (unchanged), hot recall 0.923
(unchanged). Every fix has a regression test named after its case.

## Remaining failures: heuristic extractor limits (current report)

Report: [`reports/heuristic/report.md`](reports/heuristic/report.md)

| Case | Failure | Why | Plan |
|---|---|---|---|
| A6 (French hotel app, €20k, 2 months) | Hot → Cold, so a clarifying question | No French vocabulary. **This is the one missed hot lead.** | The LLM variant. The clarifying question still keeps the lead engaged, so it is not lost. |
| W5 "SEO for our ecommerce store" | Category website (label: marketing) | Keyword order: "ecommerce" matches before "SEO" | LLM. Rule-based priority would just move the error elsewhere. |
| C6 "logo for a birthday banner" | Category none, so clarify (label: out of scope, park) | Graphic design is not in the out-of-scope vocabulary | LLM. Adding words to fit the dataset would overfit. |
| A5, N2, N3 decision-maker | `None` instead of `True` ("my boutique", "I am principal", "our family bakery") | Open-ended ownership phrasing | LLM (prompt v2 lists owner patterns) |
| W1 "next few months" | timeline None | Vague relative time | LLM |

## Honesty notes

- **The heuristic baseline is optimistic.** The same author wrote both the heuristic keyword
  lists and dataset `d1`, so they share a mental model. Treat 0.97 band accuracy as an upper
  bound for the heuristic. A held-out set written by someone else (planned `d2`) is needed
  for a fair number.
- **Fixes were made on `d1`, so `d1` is now a dev set.** No case was edited after the
  baseline run. Only system code changed.
- **No LLM numbers yet.** The `ANTHROPIC_API_KEY` in the development environment is
  rejected (401). The pipeline correctly fell back to degraded heuristic mode and logged each
  failure to the error queue. Run `python -m eval.run --compare --runs 3` with a valid key to
  fill in the model/prompt comparison table.
