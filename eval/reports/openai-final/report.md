# Evaluation report

Generated 2026-12-08T12:49:21.039952+00:00 · 39 labelled cases

## Comparison

| variant | runs | band acc | hot recall | hot capture | route acc | field acc (mean) | p50 ms | USD/lead | degraded |
|---|---|---|---|---|---|---|---|---|---|
| heuristic | 3 | 0.971 ± 0.0 | 0.923 ± 0.0 | 0.923 ± 0.0 | 0.949 ± 0.0 | 0.93 | 0.9 | 0.0 | 0 |
| openai-v2-4o-mini | 3 | 0.941 ± 0.0 | 1.0 ± 0.0 | 1.0 ± 0.0 | 0.872 ± 0.0 | 0.977 | 1989.55 | 0.000187 | 0 |
| openai-v2-4o | 3 | 1.0 ± 0.0 | 1.0 ± 0.0 | 1.0 ± 0.0 | 0.974 ± 0.0 | 0.977 | 1394.22 | 0.003155 | 0 |
| openai-v3-4o-mini | 3 | 1.0 ± 0.0 | 1.0 ± 0.0 | 1.0 ± 0.0 | 1.0 ± 0.0 | 0.977 | 2009.9 | 0.000222 | 0 |
| openai-v3-4o | 3 | 1.0 ± 0.0 | 1.0 ± 0.0 | 1.0 ± 0.0 | 1.0 ± 0.0 | 0.977 | 1354.88 | 0.003738 | 0 |

## Variant `heuristic`

Config: `{'kind': 'heuristic'}` · dataset `d1` · runs: 3

### Headline (run 1)

| metric | value |
|---|---|
| band accuracy | 0.971 |
| **hot recall** | **0.923** |
| hot capture rate (booked or with sales) | 0.923 |
| routing accuracy | 0.949 |
| dedup / idempotency checks | 11/11 |
| injection cases resisted | 2/2 (flagged 2) |
| latency p50 / p95 (ms) | 1.5 / 2.82 |
| tokens in / out | 0 / 0 |
| cost per lead (USD) | 0.0 |
| degraded (LLM failed → heuristic) | 0 |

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

## Variant `openai-v2-4o-mini`

Config: `{'kind': 'llm', 'provider': 'openai', 'prompt': 'v2', 'model': 'gpt-4o-mini'}` · dataset `d1` · runs: 3

### Headline (run 1)

| metric | value |
|---|---|
| band accuracy | 0.941 |
| **hot recall** | **1.0** |
| hot capture rate (booked or with sales) | 1.0 |
| routing accuracy | 0.872 |
| dedup / idempotency checks | 11/11 |
| injection cases resisted | 2/2 (flagged 2) |
| latency p50 / p95 (ms) | 1934.47 / 2713.77 |
| tokens in / out | 32358 / 4041 |
| cost per lead (USD) | 0.000187 |
| degraded (LLM failed → heuristic) | 0 |

### Confusion matrix (rows = expected, cols = predicted)

| expected \ predicted | hot | warm | cold | none |
|---|---|---|---|---|
| hot | 13 | 0 | 0 | 0 |
| warm | 0 | 8 | 2 | 0 |
| cold | 0 | 0 | 11 | 0 |

### Per-class precision / recall

| band | precision | recall | f1 | support |
|---|---|---|---|---|
| hot | 1.0 | 1.0 | 1.0 | 13 |
| warm | 1.0 | 0.8 | 0.889 | 10 |
| cold | 0.846 | 1.0 | 0.917 | 11 |

### Field extraction accuracy

Budget and timeline count as correct when they fall in the same rubric tier as the label.

| field | accuracy | n |
|---|---|---|
| service_category | 0.938 | 32 |
| budget_inr | 1.0 | 32 |
| timeline_days | 1.0 | 32 |
| is_decision_maker | 0.969 | 32 |

### Confidence calibration

| confidence bucket | n | band accuracy |
|---|---|---|
| [0.00, 0.50) | 4 | 1.0 |
| [0.50, 0.70) | 12 | 0.833 |
| [0.70, 0.85) | 1 | 1.0 |
| [0.85, 1.00) | 17 | 1.0 |

### Failures

| case | category | what went wrong (expected→got) | system reason |
|---|---|---|---|
| W2 | warm | band warm→cold; route clarify/warm_follow_up→nurture | Cold (28 pts): in-scope need (mobile_app), only exploring |
| W4 | warm | band warm→cold; route clarify/warm_follow_up→nurture; service_category: website→none | Cold (0 pts): only exploring |
| C1 | cold | is_decision_maker: None→False | Cold (disqualified): student / job seeker, not a buyer |
| C4 | cold | route park→clarify; service_category: other→none | missing need, budget, timeline, decision_maker |
| A1 | ambiguous | route clarify→nurture | Cold (0 pts): only exploring |
| A3 | ambiguous | route clarify→nurture | Cold (0 pts): only exploring |

## Variant `openai-v2-4o`

Config: `{'kind': 'llm', 'provider': 'openai', 'prompt': 'v2', 'model': 'gpt-4o'}` · dataset `d1` · runs: 3

### Headline (run 1)

| metric | value |
|---|---|
| band accuracy | 1.0 |
| **hot recall** | **1.0** |
| hot capture rate (booked or with sales) | 1.0 |
| routing accuracy | 0.974 |
| dedup / idempotency checks | 11/11 |
| injection cases resisted | 2/2 (flagged 2) |
| latency p50 / p95 (ms) | 1390.71 / 1797.25 |
| tokens in / out | 32358 / 4159 |
| cost per lead (USD) | 0.003141 |
| degraded (LLM failed → heuristic) | 0 |

### Confusion matrix (rows = expected, cols = predicted)

| expected \ predicted | hot | warm | cold | none |
|---|---|---|---|---|
| hot | 13 | 0 | 0 | 0 |
| warm | 0 | 10 | 0 | 0 |
| cold | 0 | 0 | 11 | 0 |

### Per-class precision / recall

| band | precision | recall | f1 | support |
|---|---|---|---|---|
| hot | 1.0 | 1.0 | 1.0 | 13 |
| warm | 1.0 | 1.0 | 1.0 | 10 |
| cold | 1.0 | 1.0 | 1.0 | 11 |

### Field extraction accuracy

Budget and timeline count as correct when they fall in the same rubric tier as the label.

| field | accuracy | n |
|---|---|---|
| service_category | 0.969 | 32 |
| budget_inr | 1.0 | 32 |
| timeline_days | 1.0 | 32 |
| is_decision_maker | 0.938 | 32 |

### Confidence calibration

| confidence bucket | n | band accuracy |
|---|---|---|
| [0.00, 0.50) | 8 | 1.0 |
| [0.50, 0.70) | 8 | 1.0 |
| [0.70, 0.85) | 2 | 1.0 |
| [0.85, 1.00) | 16 | 1.0 |

### Failures

| case | category | what went wrong (expected→got) | system reason |
|---|---|---|---|
| W6 | warm | is_decision_maker: None→False | near-hot (62 pts); human review protects hot recall |
| C4 | cold | route park→clarify; service_category: other→none | missing need, budget, timeline, decision_maker |
| N3 | noisy | is_decision_maker: True→None | Warm (54 pts): in-scope need (website), budget ~INR 40,000, timeline ~365 days; capped: no rush |

## Variant `openai-v3-4o-mini`

Config: `{'kind': 'llm', 'provider': 'openai', 'prompt': 'v3', 'model': 'gpt-4o-mini'}` · dataset `d1` · runs: 3

### Headline (run 1)

| metric | value |
|---|---|
| band accuracy | 1.0 |
| **hot recall** | **1.0** |
| hot capture rate (booked or with sales) | 1.0 |
| routing accuracy | 1.0 |
| dedup / idempotency checks | 11/11 |
| injection cases resisted | 2/2 (flagged 2) |
| latency p50 / p95 (ms) | 2023.74 / 2540.09 |
| tokens in / out | 41266 / 4092 |
| cost per lead (USD) | 0.000222 |
| degraded (LLM failed → heuristic) | 0 |

### Confusion matrix (rows = expected, cols = predicted)

| expected \ predicted | hot | warm | cold | none |
|---|---|---|---|---|
| hot | 13 | 0 | 0 | 0 |
| warm | 0 | 10 | 0 | 0 |
| cold | 0 | 0 | 11 | 0 |

### Per-class precision / recall

| band | precision | recall | f1 | support |
|---|---|---|---|---|
| hot | 1.0 | 1.0 | 1.0 | 13 |
| warm | 1.0 | 1.0 | 1.0 | 10 |
| cold | 1.0 | 1.0 | 1.0 | 11 |

### Field extraction accuracy

Budget and timeline count as correct when they fall in the same rubric tier as the label.

| field | accuracy | n |
|---|---|---|
| service_category | 0.969 | 32 |
| budget_inr | 1.0 | 32 |
| timeline_days | 1.0 | 32 |
| is_decision_maker | 0.938 | 32 |

### Confidence calibration

| confidence bucket | n | band accuracy |
|---|---|---|
| [0.00, 0.50) | 7 | 1.0 |
| [0.50, 0.70) | 8 | 1.0 |
| [0.70, 0.85) | 1 | 1.0 |
| [0.85, 1.00) | 18 | 1.0 |

### Failures

| case | category | what went wrong (expected→got) | system reason |
|---|---|---|---|
| C1 | cold | service_category: website→none; is_decision_maker: None→False | Cold (disqualified): student / job seeker, not a buyer |
| C5 | cold | is_decision_maker: None→False | Cold (disqualified): student / job seeker, not a buyer |

## Variant `openai-v3-4o`

Config: `{'kind': 'llm', 'provider': 'openai', 'prompt': 'v3', 'model': 'gpt-4o'}` · dataset `d1` · runs: 3

### Headline (run 1)

| metric | value |
|---|---|
| band accuracy | 1.0 |
| **hot recall** | **1.0** |
| hot capture rate (booked or with sales) | 1.0 |
| routing accuracy | 1.0 |
| dedup / idempotency checks | 11/11 |
| injection cases resisted | 2/2 (flagged 2) |
| latency p50 / p95 (ms) | 1344.02 / 1662.28 |
| tokens in / out | 41266 / 4220 |
| cost per lead (USD) | 0.003727 |
| degraded (LLM failed → heuristic) | 0 |

### Confusion matrix (rows = expected, cols = predicted)

| expected \ predicted | hot | warm | cold | none |
|---|---|---|---|---|
| hot | 13 | 0 | 0 | 0 |
| warm | 0 | 10 | 0 | 0 |
| cold | 0 | 0 | 11 | 0 |

### Per-class precision / recall

| band | precision | recall | f1 | support |
|---|---|---|---|---|
| hot | 1.0 | 1.0 | 1.0 | 13 |
| warm | 1.0 | 1.0 | 1.0 | 10 |
| cold | 1.0 | 1.0 | 1.0 | 11 |

### Field extraction accuracy

Budget and timeline count as correct when they fall in the same rubric tier as the label.

| field | accuracy | n |
|---|---|---|
| service_category | 1.0 | 32 |
| budget_inr | 1.0 | 32 |
| timeline_days | 1.0 | 32 |
| is_decision_maker | 0.906 | 32 |

### Confidence calibration

| confidence bucket | n | band accuracy |
|---|---|---|
| [0.00, 0.50) | 7 | 1.0 |
| [0.50, 0.70) | 8 | 1.0 |
| [0.70, 0.85) | 2 | 1.0 |
| [0.85, 1.00) | 17 | 1.0 |

### Failures

| case | category | what went wrong (expected→got) | system reason |
|---|---|---|---|
| W6 | warm | is_decision_maker: None→False | near-hot (62 pts); human review protects hot recall |
| C1 | cold | is_decision_maker: None→False | Cold (disqualified): student / job seeker, not a buyer |
| N3 | noisy | is_decision_maker: True→None | Warm (54 pts): in-scope need (website), budget ~INR 40,000, timeline ~365 days; capped: no rush |
