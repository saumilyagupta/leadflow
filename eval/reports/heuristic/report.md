# Evaluation report

Generated 2026-12-07T18:52:32.964006+00:00 · 39 labelled cases

## Comparison

| variant | runs | band acc | hot recall | hot capture | route acc | field acc (mean) | p50 ms | USD/lead |
|---|---|---|---|---|---|---|---|---|
| heuristic | 1 | 0.971 ± 0.0 | 0.923 ± 0.0 | 0.923 ± 0.0 | 0.949 ± 0.0 | 0.93 | 0.64 | 0.0 |

## Variant `heuristic`

Config: `{'kind': 'heuristic'}` · dataset `d1` · runs: 1

### Headline (run 1)

| metric | value |
|---|---|
| band accuracy | 0.971 |
| **hot recall** | **0.923** |
| hot capture rate (booked or with sales) | 0.923 |
| routing accuracy | 0.949 |
| dedup / idempotency checks | 11/11 |
| injection cases resisted | 2/2 (flagged 2) |
| latency p50 / p95 (ms) | 0.64 / 5.35 |
| tokens in / out | 0 / 0 |
| cost per lead (USD) | 0.0 |

### Confusion matrix (rows = expected, cols = predicted)

| expected \ predicted | hot | warm | cold | none |
|---|---|---|---|---|
| hot | 12 | 0 | 1 | 0 |
| warm | 0 | 10 | 0 | 0 |
| cold | 0 | 0 | 11 | 0 |

### Per-class precision / recall

| band | precision | recall | f1 | support |
|---|---|---|---|---|
| hot | 1.0 | 0.923 | 0.96 | 13 |
| warm | 1.0 | 1.0 | 1.0 | 10 |
| cold | 0.917 | 1.0 | 0.957 | 11 |

### Field extraction accuracy

Budget and timeline count as correct when they fall in the same rubric tier as the label.

| field | accuracy | n |
|---|---|---|
| service_category | 0.906 | 32 |
| budget_inr | 0.969 | 32 |
| timeline_days | 0.938 | 32 |
| is_decision_maker | 0.906 | 32 |

### Confidence calibration

| confidence bucket | n | band accuracy |
|---|---|---|
| [0.00, 0.50) | 11 | 0.909 |
| [0.50, 0.70) | 6 | 1.0 |
| [0.70, 0.85) | 2 | 1.0 |
| [0.85, 1.00) | 15 | 1.0 |

### Failures

| case | category | what went wrong (expected→got) | system reason |
|---|---|---|---|
| W1 | warm | timeline_days: 90→None | missing budget, timeline, decision_maker |
| W5 | warm | service_category: digital_marketing→website | Warm (50 pts): in-scope need (website), budget ~INR 25,000 |
| C6 | cold | route park/nurture→clarify; service_category: other→none | missing need, timeline, decision_maker |
| A5 | ambiguous | is_decision_maker: True→None | missing budget, timeline, decision_maker |
| A6 | ambiguous | band hot→cold; route book_meeting/human_review→clarify; service_category: mobile_app→none; budget_inr: 1800000→None; timeline_days: 60→None | missing need, budget, timeline, decision_maker |
| N2 | noisy | is_decision_maker: True→None | Hot (82 pts): in-scope need (mobile_app), budget ~INR 200,000, timeline ~60 days |
| N3 | noisy | is_decision_maker: True→None | Warm (54 pts): in-scope need (website), budget ~INR 50,000, timeline ~365 days; capped: no rush |
