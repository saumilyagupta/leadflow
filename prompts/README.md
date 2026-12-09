# Prompt pack

| File | Version | Purpose |
|---|---|---|
| `extract_v1.md` | v1 | Minimal extraction prompt: schema + security rules. Baseline. |
| `extract_v2.md` | v2 | v1 + Indian-market normalisation guide (lakh/crore, Hinglish), intent definitions, 2 few-shot examples (one contains an injection). |
| `extract_v3.md` | v3 | v2 + tight intent definitions (vague price/capability questions are `purchase`; `exploring` only when explicitly stated; greetings are `unclear`) and an explicit `other` = not-our-service rule. Added after the v2 eval showed gpt-4o-mini tagging warm leads as exploring. |
| `extract_v3c.md` | v3c | v3 with its one few-shot example ("interested 👍", nearly identical to eval case A3) replaced by a non-dataset greeting. Leakage fix; same rules. |
| `repair_v1.md` | r1 | Sent as a follow-up turn when output is not valid JSON or fails schema validation. |

## Formatting note

`extract_v1.md` through `extract_v3c.md` use `##` section headings and fenced code blocks
for the schema and examples so they render as proper Markdown on GitHub. This is a formatting
pass only — the instructional wording is byte-identical to before. Re-ran `eval.run --variant
openai-v3c-4o-mini` against `eval/dataset.json` afterward and got the same numbers as
`reports/d3-final` (band acc 0.972, hot recall 0.964, route acc 0.988), confirming the model's
behaviour did not change.

## Design notes

- **The LLM extracts, code decides.** No prompt asks the model for a score, a route or a
  reply. That removes the main prompt-injection payoff: even a fully hijacked extraction
  can only change fields, and every field is schema-validated and evidence-checked.
- **Lead text is fenced** in `<lead_message>` tags, and the prompt names it as untrusted data.
- **Verbatim evidence.** `budget_text`, `timeline_text`, `role_text`, `company`, `location`
  must be exact quotes. `leadflow/extractor.py::verify_evidence` drops any field whose
  quote is not in the source text, so a hallucinated budget cannot inflate the score.
- **Normalisation lives in the prompt (v2), but checks live in code.** Pydantic enforces
  enum values, non-negative integers and length limits; invalid output goes through the
  repair prompt, then the fallback model, then the deterministic heuristic extractor.
- **Versioning.** The prompt version is recorded on every audit-log row and in eval reports,
  so a score can be traced back to the exact prompt that produced its inputs.
