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

## Iteration 2: OpenAI models, prompts v1 and v2

Report: [`reports/openai-iter2/report.md`](reports/openai-iter2/report.md) (3 runs per variant)

| Variant | Band acc | Hot recall | Route acc | USD/lead |
|---|---|---|---|---|
| heuristic | 0.971 | 0.923 | 0.949 | 0 |
| gpt-4o-mini + v1 | 0.863 ± 0.014 | 1.0 | 0.880 | 0.00014 |
| gpt-4o-mini + v2 | 0.941 | 1.0 | 0.872 | 0.00019 |
| gpt-4o + v2 | 0.990 ± 0.014 | 1.0 | 0.974 | 0.0032 |

What the LLMs fixed: A6 (French) and every heuristic vocabulary miss. **Hot recall reached
1.0 for every OpenAI variant.**

What they broke, and why:

| Case(s) | Variant | Failure | Root cause |
|---|---|---|---|
| W2, W4, A5 ("do you make Android apps?", "how much for a website?") | 4o-mini v1/v2 | Warm → Cold, nurture | The model tagged vague price/capability questions as `exploring`. The rubric subtracts 10 points for exploring, and the iteration-1 fix skips clarification for it, so the two compounded. |
| A1, A3 ("hi", "interested") | 4o-mini v2 | clarify → nurture | Same: greetings were labelled `exploring` instead of `unclear` |
| W5 "25k per month" | 4o-mini v1 | Warm → Hot | Budget read as ~₹21 lakh. v1 has no currency guide, and the evidence check passes because the quote is real. |
| W3 "CRM dashboard" | 4o-mini v1 | Disqualified as `other` | v1 has no service definitions |
| C4 laptop repair | 4o-mini v2, 4o v2 | park → clarify | Labelled `support`/`none` instead of out-of-scope `other` |

Harness bug found in this iteration: the invalid Anthropic key produced "LLM" rows that were
really 100% heuristic fallback. The harness now pings each provider first, skips rejected
keys, and reports `degraded_extractions` for every variant.

## Iteration 3: prompt v3 (tight intent definitions)

Change ([`prompts/extract_v3.md`](../prompts/extract_v3.md)):
- `exploring` only when the lead explicitly says so
- vague asks about price or capability are `purchase`
- greetings and emoji are `unclear`
- `other` means a request for something we don't sell
- one few-shot example for "interested 👍"

Report: [`reports/openai-final/report.md`](reports/openai-final/report.md) (3 runs per variant)

| Variant | Band acc | Hot recall | Route acc | Field acc | p50 latency | USD/lead |
|---|---|---|---|---|---|---|
| heuristic | 0.971 | 0.923 | 0.949 | 0.93 | <1 ms | 0 |
| gpt-4o-mini + v2 | 0.941 | 1.0 | 0.872 | 0.977 | 2.0 s | 0.00019 |
| gpt-4o + v2 | 1.0 | 1.0 | 0.974 | 0.977 | 1.4 s | 0.0032 |
| **gpt-4o-mini + v3** | **1.0 ± 0** | **1.0** | **1.0** | 0.977 | 2.0 s | **0.00022** |
| gpt-4o + v3 | 1.0 ± 0 | 1.0 | 1.0 | 0.977 | 1.4 s | 0.0037 |

Remaining field misses don't change any score or route:
- the decision-maker flag on student/job leads (C1, C5), which are disqualified anyway
- W6 "need to discuss with partners", where `False` is an arguably fair reading of an
  ambiguous label
- N3 "our family bakery", returned as `None` by 4o

**Choice: gpt-4o-mini + v3 as primary, gpt-4o as fallback.** It scores the same as gpt-4o
on every metric, costs about 17× less (~$0.0002 vs ~$0.0037 per lead), and its extra ~0.6 s
of latency doesn't matter for speed-to-lead, where minutes are what count. The lesson of
iteration 2 was that the prompt mattered more than the model: v2→v3 moved 4o-mini routing
from 0.87 to 1.0, while 4o-mini→4o on v2 moved it to 0.97.

## Honesty notes

- **`d1` is saturated: 100% is a dev-set number, not a production estimate.** Prompts v2
  and v3 and the iteration-1 code fixes were all made after looking at `d1` failures. No
  label was edited after the baseline run, but this dataset can no longer tell good
  variants apart. The next step is a held-out set `d2`, ideally written by someone other
  than the system author, with harder cases (sarcasm, multi-intent, partial opt-outs,
  regional languages beyond Hinglish).
- **The heuristic baseline is optimistic** for the same reason: the same author wrote its
  keyword lists and `d1`.
- **Calibration can't be judged yet.** Every confidence bucket is 100% accurate on `d1`, so
  whether confidence tracks error is unknown until a dataset produces errors.
- **Costs use assumed list prices** (`eval/pricing.json`). Verify them before quoting.

## Iteration 4: Jev experiment and an 80-case dataset with a held-out split

**Dataset d2:** the 39 original cases became the `dev` split. 41 harder `holdout` cases were
added, with labels written before any run and never used for tuning. See
[README.md](README.md) for the protocol.

**Leakage found and fixed first.** Jev question set `jq1` contained 19 phrases copied verbatim
from the dataset, and prompt v3 had one near-copy, so their 100% dev scores
(`reports/jev-experiment/`) are contaminated. They were replaced by `jq2` and `v3c`, and a
test now blocks dataset phrases in the Jev questions.

Report: [`reports/d2-holdout/report.md`](reports/d2-holdout/report.md) (3 runs per variant)

**Holdout split (41 cases, 15 hot): the number to trust**

| Variant | Band acc | Hot recall | Route acc | Field acc | p50 latency | USD/lead |
|---|---|---|---|---|---|---|
| heuristic | 0.892 | 0.867 | 0.805 | 0.75 | <1 ms | 0 |
| gpt-4o-mini + v3c | 0.946 | 0.933 | 0.927 | 0.933 | 2.4 s | 0.00026 |
| **Jev jq2** | **1.0** | **1.0** | **0.951** | **0.975** | **0.37 s** | **0.00005** |

Every variant was stable across runs (stdev 0). On `dev`, gpt-4o-mini still scores 1.0 and
Jev 0.974 routing. That gap is the tuning advantage the holdout exposes.

### Holdout failures

| Case | Variant(s) | Failure | Root cause |
|---|---|---|---|
| **HX3** Devanagari complaint + consumer-court threat | **all** | Sent a clarifying question to an angry customer | Prescreen regexes are English/Hinglish only. Both LLM and Jev correctly said intent `support`, but **the router has no rule for `support`**, so it fell through to clarify. |
| **HX4** sarcastic complaint ("Great job guys, the site… down for 3 days") | **all** | Clarifying question (heuristic: **booked a meeting**) | Sarcasm defeats the regexes. Same missing `support` route. |
| HA5 Devanagari Hindi, owner, ₹3 lakh app | gpt-4o-mini, heuristic | Hot → near-hot, so human review (4o-mini); Hot → clarify (heuristic) | 4o-mini missed the decision-maker in "अपने ब्रांड". The heuristic can't read Devanagari. |
| HW5 "could a bot help? What's the process?" | gpt-4o-mini | Warm → Cold, nurture | 4o-mini still labels a process question `exploring` despite the v3 rule. Jev got it right. |
| HC1/HC2/HC3/HC7, HW5, HN1, HN2 | heuristic | Various | Vocabulary limits (spam emoji pitch, MBA case study, iPhones, vendor phrasing, SMS-speak) |

### What this means

1. **Jev wins on this task.** Holdout band accuracy is 1.0 vs 0.946, it's 6.5× faster and
   about 5× cheaper per lead. It also answered the Hindi decision-maker and the "process?"
   intent correctly where 4o-mini didn't. With 15 hot leads, 1.0 vs 0.933 is one lead,
   so this is a clear signal but not a large sample.
2. **The biggest finding is a system gap, not a model gap.** Two existing customers
   complaining (Hindi, sarcasm) got an automated reply under every extractor. The models had
   already flagged `intent = support`; the router just ignored it. The fix is one routing
   rule: `support` → human. **Not applied yet:** applying it would turn HX3/HX4 into tuned
   cases, so they'd move to `dev` and new holdout complaints would be needed (README §5).
   *(Applied in iteration 5.)*
3. **Not yet measured:** a Jev Noul "is this a complaint / legal threat?" check as a second
   prescreen layer, which would cover non-English sensitive messages before extraction.

## Iteration 5: support → human rule, Jev as default (dataset d3)

**Changes**
- Router: `intent = support` goes to the human queue with no message (`router.py`). It sits
  between the sensitive and disqualified rules.
- Following the holdout rule, HX3/HX4 (the cases that motivated it) moved to `dev`. Two
  **fresh** holdout complaints were written before any run: HX7 (Marathi, app crashing, no
  reply) and HX8 (polite but escalating, no trigger words).
- Jev (`jq2`) became the default extractor, with gpt-4o-mini (`v3c`) as fallback through
  `ChainExtractor`.

Report: [`reports/d3-final/report.md`](reports/d3-final/report.md) (82 cases, 3 runs each)

| Holdout (41 cases, 15 hot) | Band acc | Hot recall | Route acc | Field acc | Dedup | p50 | USD/lead |
|---|---|---|---|---|---|---|---|
| heuristic | 0.892 | 0.867 | 0.805 | 0.75 | 8/10 | <1 ms | 0 |
| gpt-4o-mini + v3c | 0.946 | 0.933 | 0.976 | 0.933 | 10/10 | 2.5 s | 0.00025 |
| **Jev jq2** | **1.0** | **1.0** | **1.0** | **0.975** | **10/10** | **0.38 s** | **0.00005** |

**The fix generalised:** HX7 and HX8, never seen during the change, were routed to a human
with no message by both Jev and gpt-4o-mini. The heuristic still fails them, because it
never outputs `intent = support`; a reason it is fallback-only.

**Remaining failures**

| Case | Variant | Failure | Root cause |
|---|---|---|---|
| HA5 (Devanagari owner, ₹3 lakh app) | gpt-4o-mini | Hot → near-hot, so sales review | Misses the decision-maker in "अपने ब्रांड". The route is acceptable; the band is wrong. |
| HW5 ("could a bot help? what's the process?") | gpt-4o-mini | Warm → Cold, nurture | Still labels a process question `exploring` |
| W1 (dev) | Jev | Warm (57 pts) → near-hot, so human review | Jev reads "next few months" as ≤ 6 months; the label expected clarify/follow-up. Safe direction. |
| HC1/2/3/7, HN1/2, HW5, HA5, HX7/8 | heuristic | Various | Vocabulary limits and no `support` intent |

**Decision:** Jev is the default. On the holdout it is the most accurate (1.0 vs 0.946 band),
~6.7× faster and ~5× cheaper than gpt-4o-mini. With n = 15 hot leads the accuracy gap is
small in absolute terms, but it is consistent across runs and goes the same way on speed and
cost. gpt-4o-mini stays as the automatic fallback.
