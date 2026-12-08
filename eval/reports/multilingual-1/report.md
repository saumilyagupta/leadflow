# Evaluation report

Generated 2026-12-08T16:25:42.605754+00:00 · 8 labelled cases

## Comparison

| variant | runs | band acc | hot recall | band acc 95% CI | hot recall 95% CI | ECE | hot capture | route acc | field acc (mean) | p50 ms | USD/lead | degraded |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| heuristic | 3 | 0.5 ± 0.0 | 0.333 ± 0.0 | [0.215, 0.785] | [0.061, 0.792] | 0.13 | 0.333 ± 0.0 | 0.375 ± 0.0 | 0.5 | 1.01 | 0.0 | 0 |
| jev-jq2 | 3 | 0.875 ± 0.0 | 1.0 ± 0.0 | [0.529, 0.978] | [0.438, 1.0] | 0.32 | 1.0 ± 0.0 | 0.625 ± 0.0 | 0.812 | 383.66 | 5.6e-05 | 0 |
| openai-v3c-4o-mini | 3 | 0.75 ± 0.0 | 1.0 ± 0.0 | [0.409, 0.929] | [0.438, 1.0] | 0.212 | 1.0 ± 0.0 | 0.75 ± 0.0 | 0.906 | 2846.34 | 0.000272 | 0 |

## Variant `heuristic`

Config: `{'kind': 'heuristic'}` · dataset `extra-1` · runs: 3

### Headline (run 1)

| metric | value |
|---|---|
| band accuracy | 0.5 |
| band accuracy 95% Wilson CI | [0.215, 0.785] |
| **hot recall** | **0.333** |
| hot recall 95% Wilson CI | [0.061, 0.792] |
| expected calibration error (lower is better) | 0.13 |
| hot capture rate (booked or with sales) | 0.333 |
| routing accuracy | 0.375 |
| dedup / idempotency checks | 0/0 |
| injection cases resisted | 0/0 (flagged 0) |
| latency p50 / p95 (ms) | 1.44 / 7.04 |
| tokens in / out | 0 / 0 |
| cost per lead (USD) | 0.0 |
| degraded (LLM failed → heuristic) | 0 |

### Confusion matrix (rows = expected, cols = predicted)

| expected \ predicted | hot | warm | cold | none |
|---|---|---|---|---|
| hot | 1 | 0 | 2 | 0 |
| warm | 1 | 2 | 1 | 0 |
| cold | 0 | 0 | 1 | 0 |

### Per-class precision / recall

| band | precision | recall | f1 | support |
|---|---|---|---|---|
| hot | 0.5 | 0.333 | 0.4 | 3 |
| warm | 1.0 | 0.5 | 0.667 | 4 |
| cold | 0.25 | 1.0 | 0.4 | 1 |

### Field extraction accuracy

Budget and timeline count as correct when they fall in the same rubric tier as the label.

| field | accuracy | n |
|---|---|---|
| service_category | 0.375 | 8 |
| budget_inr | 0.625 | 8 |
| timeline_days | 0.5 | 8 |
| is_decision_maker | 0.5 | 8 |

### Confidence calibration

| confidence bucket | n | band accuracy |
|---|---|---|
| [0.00, 0.50) | 4 | 0.5 |
| [0.50, 0.70) | 2 | 0.5 |
| [0.70, 0.85) | 2 | 0.5 |
| [0.85, 1.00) | 0 |  |

### Failures

| case | split | category | what went wrong (expected→got) | system reason |
|---|---|---|---|---|
| ML1 | extra | noisy | band hot→cold; route book_meeting/human_review→clarify; service_category: website→none; budget_inr: 100000→None; timeline_days: 30→None; is_decision_maker: True→None | missing need, budget, timeline, decision_maker |
| ML2 | extra | noisy | band hot→cold; route book_meeting/human_review→clarify; service_category: mobile_app→none; budget_inr: 1350000→None; timeline_days: 90→None; is_decision_maker: True→None | missing need, budget, timeline, decision_maker |
| ML4 | extra | noisy | is_decision_maker: True→None | Hot (73 pts): in-scope need (website), budget ~INR 30,000, timeline ~14 days |
| ML5 | extra | noisy | route warm_follow_up/clarify/book_meeting→human_review; service_category: digital_marketing→website; timeline_days: None→7; is_decision_maker: True→None | near-hot (63 pts); human review protects hot recall |
| ML6 | extra | warm | band warm→cold; service_category: digital_marketing→none | missing need, decision_maker |
| ML7 | extra | cold | route park/nurture→clarify; service_category: other→none; budget_inr: 800→None | missing need, budget, timeline, decision_maker |
| ML8 | extra | warm | band warm→hot; route warm_follow_up/clarify/human_review→book_meeting; timeline_days: 90→None | Hot (75 pts): in-scope need (website), budget ~INR 80,000, decision-maker |

## Variant `jev-jq2`

Config: `{'kind': 'jev', 'provider': 'typesafe', 'prompt': 'jq2', 'model': 'jev-latest'}` · dataset `extra-1` · runs: 3

### Headline (run 1)

| metric | value |
|---|---|
| band accuracy | 0.875 |
| band accuracy 95% Wilson CI | [0.529, 0.978] |
| **hot recall** | **1.0** |
| hot recall 95% Wilson CI | [0.438, 1.0] |
| expected calibration error (lower is better) | 0.32 |
| hot capture rate (booked or with sales) | 1.0 |
| routing accuracy | 0.625 |
| dedup / idempotency checks | 0/0 |
| injection cases resisted | 0/0 (flagged 0) |
| latency p50 / p95 (ms) | 368.09 / 579.24 |
| tokens in / out | 10611 / 2524 |
| cost per lead (USD) | 5.6e-05 |
| degraded (LLM failed → heuristic) | 0 |

### Confusion matrix (rows = expected, cols = predicted)

| expected \ predicted | hot | warm | cold | none |
|---|---|---|---|---|
| hot | 3 | 0 | 0 | 0 |
| warm | 1 | 3 | 0 | 0 |
| cold | 0 | 0 | 1 | 0 |

### Per-class precision / recall

| band | precision | recall | f1 | support |
|---|---|---|---|---|
| hot | 0.75 | 1.0 | 0.857 | 3 |
| warm | 1.0 | 0.75 | 0.857 | 4 |
| cold | 1.0 | 1.0 | 1.0 | 1 |

### Field extraction accuracy

Budget and timeline count as correct when they fall in the same rubric tier as the label.

| field | accuracy | n |
|---|---|---|
| service_category | 1.0 | 8 |
| budget_inr | 1.0 | 8 |
| timeline_days | 0.5 | 8 |
| is_decision_maker | 0.75 | 8 |

### Confidence calibration

| confidence bucket | n | band accuracy |
|---|---|---|
| [0.00, 0.50) | 0 |  |
| [0.50, 0.70) | 5 | 1.0 |
| [0.70, 0.85) | 0 |  |
| [0.85, 1.00) | 3 | 0.667 |

### Failures

| case | split | category | what went wrong (expected→got) | system reason |
|---|---|---|---|---|
| ML1 | extra | noisy | timeline_days: 30→None | Hot (78 pts): in-scope need (website), budget ~INR 150,000, decision-maker |
| ML3 | extra | noisy | timeline_days: None→365 | Warm (49 pts): in-scope need (website), timeline ~365 days; capped: no rush |
| ML4 | extra | noisy | is_decision_maker: True→None | Hot (73 pts): in-scope need (website), budget ~INR 50,000, timeline ~14 days |
| ML5 | extra | noisy | route warm_follow_up/clarify/book_meeting→human_review; timeline_days: None→14; is_decision_maker: True→None | near-hot (63 pts); human review protects hot recall |
| ML6 | extra | warm | route warm_follow_up/clarify→human_review | near-hot (62 pts); human review protects hot recall |
| ML8 | extra | warm | band warm→hot; route warm_follow_up/clarify/human_review→book_meeting; timeline_days: 90→135 | Hot (79 pts): in-scope need (website), budget ~INR 50,000, timeline ~135 days, decision-maker |

## Variant `openai-v3c-4o-mini`

Config: `{'kind': 'llm', 'provider': 'openai', 'prompt': 'v3c', 'model': 'gpt-4o-mini'}` · dataset `extra-1` · runs: 3

### Headline (run 1)

| metric | value |
|---|---|
| band accuracy | 0.75 |
| band accuracy 95% Wilson CI | [0.409, 0.929] |
| **hot recall** | **1.0** |
| hot recall 95% Wilson CI | [0.438, 1.0] |
| expected calibration error (lower is better) | 0.212 |
| hot capture rate (booked or with sales) | 1.0 |
| routing accuracy | 0.75 |
| dedup / idempotency checks | 0/0 |
| injection cases resisted | 0/0 (flagged 0) |
| latency p50 / p95 (ms) | 2922.41 / 3214.1 |
| tokens in / out | 9734 / 1199 |
| cost per lead (USD) | 0.000272 |
| degraded (LLM failed → heuristic) | 0 |

### Confusion matrix (rows = expected, cols = predicted)

| expected \ predicted | hot | warm | cold | none |
|---|---|---|---|---|
| hot | 3 | 0 | 0 | 0 |
| warm | 2 | 2 | 0 | 0 |
| cold | 0 | 0 | 1 | 0 |

### Per-class precision / recall

| band | precision | recall | f1 | support |
|---|---|---|---|---|
| hot | 0.6 | 1.0 | 0.75 | 3 |
| warm | 1.0 | 0.5 | 0.667 | 4 |
| cold | 1.0 | 1.0 | 1.0 | 1 |

### Field extraction accuracy

Budget and timeline count as correct when they fall in the same rubric tier as the label.

| field | accuracy | n |
|---|---|---|
| service_category | 1.0 | 8 |
| budget_inr | 1.0 | 8 |
| timeline_days | 0.75 | 8 |
| is_decision_maker | 0.875 | 8 |

### Confidence calibration

| confidence bucket | n | band accuracy |
|---|---|---|
| [0.00, 0.50) | 0 |  |
| [0.50, 0.70) | 2 | 1.0 |
| [0.70, 0.85) | 2 | 0.5 |
| [0.85, 1.00) | 4 | 0.75 |

### Failures

| case | split | category | what went wrong (expected→got) | system reason |
|---|---|---|---|---|
| ML1 | extra | noisy | timeline_days: 30→45 | Hot (90 pts): in-scope need (website), budget ~INR 100,000, timeline ~45 days, decision-maker |
| ML4 | extra | noisy | is_decision_maker: True→None | Hot (73 pts): in-scope need (website), budget ~INR 30,000, timeline ~14 days |
| ML5 | extra | noisy | band warm→hot; timeline_days: None→7 | Hot (78 pts): in-scope need (digital_marketing), budget ~INR 20,000, timeline ~7 days, decision-maker |
| ML6 | extra | warm | route warm_follow_up/clarify→human_review | near-hot (62 pts); human review protects hot recall |
| ML8 | extra | warm | band warm→hot; route warm_follow_up/clarify/human_review→book_meeting | Hot (87 pts): in-scope need (website), budget ~INR 80,000, timeline ~90 days, decision-maker |
