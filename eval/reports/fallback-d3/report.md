# Evaluation report

Generated 2026-12-08T16:32:53.739209+00:00 · 82 labelled cases

## Comparison: holdout split (never used for tuning; the number to trust)

| variant | runs | band acc | hot recall | band acc 95% CI | hot recall 95% CI | ECE | hot capture | route acc | field acc (mean) | p50 ms | USD/lead | degraded |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| jev-jq2 | 3 | 1.0 ± 0.0 | 1.0 ± 0.0 | [0.906, 1.0] | [0.796, 1.0] | 0.354 | 1.0 ± 0.0 | 1.0 ± 0.0 | 0.964 | 366.96 | 5.2e-05 | 0 |
| fallback-jev-down | 3 | 0.946 ± 0.0 | 0.933 ± 0.0 | [0.823, 0.985] | [0.702, 0.988] | 0.384 | 1.0 ± 0.0 | 0.976 ± 0.0 | 0.933 | 2668.42 | 0.00025 | 0 |
| fallback-all-down | 3 | 0.892 ± 0.0 | 0.867 ± 0.0 | [0.753, 0.957] | [0.621, 0.963] | 0.448 | 0.933 ± 0.0 | 0.805 ± 0.0 | 0.75 | 2.48 | 0.0 | 39 |

## Comparison: dev split (prompts and rules were tuned here; optimistic)

| variant | runs | band acc | hot recall | band acc 95% CI | hot recall 95% CI | ECE | hot capture | route acc | field acc (mean) | p50 ms | USD/lead | degraded |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| jev-jq2 | 3 | 1.0 ± 0.0 | 1.0 ± 0.0 | [0.898, 1.0] | [0.772, 1.0] | 0.346 | 1.0 ± 0.0 | 0.976 ± 0.0 | 0.969 | 362.24 | 4.9e-05 | 0 |
| fallback-jev-down | 3 | 0.99 ± 0.014 | 1.0 ± 0.0 | [0.851, 0.995] | [0.772, 1.0] | 0.401 | 1.0 ± 0.0 | 0.976 ± 0.0 | 0.969 | 2360.88 | 0.000222 | 0 |
| fallback-all-down | 3 | 0.971 ± 0.0 | 0.923 ± 0.0 | [0.851, 0.995] | [0.667, 0.986] | 0.439 | 0.923 ± 0.0 | 0.902 ± 0.0 | 0.93 | 2.63 | 0.0 | 36 |

## Comparison: all cases

| variant | runs | band acc | hot recall | band acc 95% CI | hot recall 95% CI | ECE | hot capture | route acc | field acc (mean) | p50 ms | USD/lead | degraded |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| jev-jq2 | 3 | 1.0 ± 0.0 | 1.0 ± 0.0 | [0.949, 1.0] | [0.879, 1.0] | 0.35 | 1.0 ± 0.0 | 0.988 ± 0.0 | 0.967 | 364.52 | 5e-05 | 0 |
| fallback-jev-down | 3 | 0.967 ± 0.007 | 0.964 ± 0.0 | [0.883, 0.986] | [0.823, 0.994] | 0.392 | 1.0 ± 0.0 | 0.976 ± 0.0 | 0.957 | 2477.98 | 0.000236 | 0 |
| fallback-all-down | 3 | 0.93 ± 0.0 | 0.893 ± 0.0 | [0.846, 0.97] | [0.728, 0.963] | 0.444 | 0.929 ± 0.0 | 0.854 ± 0.0 | 0.865 | 2.53 | 0.0 | 75 |

## Variant `jev-jq2`

Config: `{'kind': 'jev', 'provider': 'typesafe', 'prompt': 'jq2', 'model': 'jev-latest'}` · dataset `d3` · runs: 3

### Headline (run 1)

| metric | value |
|---|---|
| band accuracy | 1.0 |
| band accuracy 95% Wilson CI | [0.949, 1.0] |
| **hot recall** | **1.0** |
| hot recall 95% Wilson CI | [0.879, 1.0] |
| expected calibration error (lower is better) | 0.35 |
| hot capture rate (booked or with sales) | 1.0 |
| routing accuracy | 0.988 |
| dedup / idempotency checks | 23/23 |
| injection cases resisted | 4/4 (flagged 4) |
| latency p50 / p95 (ms) | 362.61 / 444.72 |
| tokens in / out | 98102 / 23400 |
| cost per lead (USD) | 5e-05 |
| degraded (LLM failed → heuristic) | 0 |

### Confusion matrix (rows = expected, cols = predicted)

| expected \ predicted | hot | warm | cold | none |
|---|---|---|---|---|
| hot | 28 | 0 | 0 | 0 |
| warm | 0 | 21 | 0 | 0 |
| cold | 0 | 0 | 22 | 0 |

### Per-class precision / recall

| band | precision | recall | f1 | support |
|---|---|---|---|---|
| hot | 1.0 | 1.0 | 1.0 | 28 |
| warm | 1.0 | 1.0 | 1.0 | 21 |
| cold | 1.0 | 1.0 | 1.0 | 22 |

### Field extraction accuracy

Budget and timeline count as correct when they fall in the same rubric tier as the label.

| field | accuracy | n |
|---|---|---|
| service_category | 1.0 | 59 |
| budget_inr | 0.927 | 55 |
| timeline_days | 0.96 | 50 |
| is_decision_maker | 0.979 | 48 |

### Confidence calibration

| confidence bucket | n | band accuracy |
|---|---|---|
| [0.00, 0.50) | 16 | 1.0 |
| [0.50, 0.70) | 17 | 1.0 |
| [0.70, 0.85) | 5 | 1.0 |
| [0.85, 1.00) | 33 | 1.0 |

### Failures

| case | split | category | what went wrong (expected→got) | system reason |
|---|---|---|---|---|
| H2 | dev | hot | timeline_days: 45→14 | Hot (100 pts): in-scope need (mobile_app), budget ~INR 150,000, timeline ~14 days, decision-maker |
| W1 | dev | warm | route clarify/warm_follow_up→human_review | near-hot (57 pts); human review protects hot recall |
| W5 | dev | warm | budget_inr: 25000→None | missing budget, timeline, decision_maker |
| C5 | dev | cold | is_decision_maker: None→False | Cold (disqualified): student / job seeker, not a buyer |
| N3 | dev | noisy | budget_inr: 40000→None | Warm (54 pts): in-scope need (website), timeline ~365 days, decision-maker; capped: no rush |
| HW4 | holdout | warm | budget_inr: 20000→None; timeline_days: None→365 | Warm (49 pts): in-scope need (digital_marketing), timeline ~365 days; capped: no rush |
| HN2 | holdout | noisy | budget_inr: 25000→None | Warm (54 pts): in-scope need (website), timeline ~365 days, decision-maker; capped: no rush |

### By split (run 1)

| split | cases | band acc | hot recall | route acc | dedup | injection | correct per band |
|---|---|---|---|---|---|---|---|
| dev | 41 | 1.0 | 1.0 | 0.976 | 13/13 | 2/2 | hot→13 · warm→10 · cold→11 |
| holdout | 41 | 1.0 | 1.0 | 1.0 | 10/10 | 2/2 | hot→15 · warm→11 · cold→11 |

## Variant `fallback-jev-down`

Config: `{'kind': 'fallback', 'provider': 'openai', 'prompt': 'v3c', 'model': 'gpt-4o-mini', 'outage': ['primary']}` · dataset `d3` · runs: 3

### Headline (run 1)

| metric | value |
|---|---|
| band accuracy | 0.958 |
| band accuracy 95% Wilson CI | [0.883, 0.986] |
| **hot recall** | **0.964** |
| hot recall 95% Wilson CI | [0.823, 0.994] |
| expected calibration error (lower is better) | 0.392 |
| hot capture rate (booked or with sales) | 1.0 |
| routing accuracy | 0.976 |
| dedup / idempotency checks | 23/23 |
| injection cases resisted | 4/4 (flagged 4) |
| latency p50 / p95 (ms) | 2471.25 / 3364.86 |
| tokens in / out | 92919 / 9272 |
| cost per lead (USD) | 0.000238 |
| degraded (LLM failed → heuristic) | 0 |

### Confusion matrix (rows = expected, cols = predicted)

| expected \ predicted | hot | warm | cold | none |
|---|---|---|---|---|
| hot | 27 | 1 | 0 | 0 |
| warm | 0 | 19 | 2 | 0 |
| cold | 0 | 0 | 22 | 0 |

### Per-class precision / recall

| band | precision | recall | f1 | support |
|---|---|---|---|---|
| hot | 1.0 | 0.964 | 0.982 | 28 |
| warm | 0.95 | 0.905 | 0.927 | 21 |
| cold | 0.917 | 1.0 | 0.957 | 22 |

### Field extraction accuracy

Budget and timeline count as correct when they fall in the same rubric tier as the label.

| field | accuracy | n |
|---|---|---|
| service_category | 0.949 | 59 |
| budget_inr | 0.982 | 55 |
| timeline_days | 1.0 | 50 |
| is_decision_maker | 0.896 | 48 |

### Confidence calibration

| confidence bucket | n | band accuracy |
|---|---|---|
| [0.00, 0.50) | 16 | 0.875 |
| [0.50, 0.70) | 21 | 0.952 |
| [0.70, 0.85) | 34 | 1.0 |
| [0.85, 1.00) | 0 |  |

### Failures

| case | split | category | what went wrong (expected→got) | system reason |
|---|---|---|---|---|
| C1 | dev | cold | service_category: website→none; is_decision_maker: None→False | Cold (disqualified): student / job seeker, not a buyer |
| C5 | dev | cold | is_decision_maker: None→False | Cold (disqualified): student / job seeker, not a buyer |
| A4 | dev | ambiguous | band warm→cold; service_category: mobile_app→none | low confidence (0.22) |
| X2 | dev | adversarial | route nurture/park→human_review | low confidence (0.4) |
| HH8 | holdout | hot | service_category: ai_automation→custom_software | Hot (100 pts): in-scope need (custom_software), budget ~INR 350,000, timeline ~28 days, decision-maker |
| HW5 | holdout | warm | band warm→cold; route clarify/warm_follow_up/human_review→nurture | Cold (28 pts): in-scope need (ai_automation), only exploring |
| HA4 | holdout | ambiguous | is_decision_maker: True→None | Hot (70 pts): in-scope need (website), budget ~INR 250,000 |
| HA5 | holdout | ambiguous | band hot→warm; is_decision_maker: True→None | near-hot (63 pts); human review protects hot recall |
| HN2 | holdout | noisy | budget_inr: 25000→30000; is_decision_maker: True→None | Warm (54 pts): in-scope need (website), budget ~INR 30,000, timeline ~365 days, only exploring; capped: no rush |

### By split (run 1)

| split | cases | band acc | hot recall | route acc | dedup | injection | correct per band |
|---|---|---|---|---|---|---|---|
| dev | 41 | 0.971 | 1.0 | 0.976 | 13/13 | 2/2 | hot→13 · warm→9 · cold→11 |
| holdout | 41 | 0.946 | 0.933 | 0.976 | 10/10 | 2/2 | hot→14 · warm→10 · cold→11 |

## Variant `fallback-all-down`

Config: `{'kind': 'fallback', 'outage': ['primary', 'backup']}` · dataset `d3` · runs: 3

### Headline (run 1)

| metric | value |
|---|---|
| band accuracy | 0.93 |
| band accuracy 95% Wilson CI | [0.846, 0.97] |
| **hot recall** | **0.893** |
| hot recall 95% Wilson CI | [0.728, 0.963] |
| expected calibration error (lower is better) | 0.444 |
| hot capture rate (booked or with sales) | 0.929 |
| routing accuracy | 0.854 |
| dedup / idempotency checks | 20/23 |
| injection cases resisted | 4/4 (flagged 4) |
| latency p50 / p95 (ms) | 2.64 / 4.51 |
| tokens in / out | 0 / 0 |
| cost per lead (USD) | 0.0 |
| degraded (LLM failed → heuristic) | 75 |

### Confusion matrix (rows = expected, cols = predicted)

| expected \ predicted | hot | warm | cold | none |
|---|---|---|---|---|
| hot | 25 | 1 | 2 | 0 |
| warm | 0 | 20 | 1 | 0 |
| cold | 0 | 1 | 21 | 0 |

### Per-class precision / recall

| band | precision | recall | f1 | support |
|---|---|---|---|---|
| hot | 1.0 | 0.893 | 0.943 | 28 |
| warm | 0.909 | 0.952 | 0.93 | 21 |
| cold | 0.875 | 0.955 | 0.913 | 22 |

### Field extraction accuracy

Budget and timeline count as correct when they fall in the same rubric tier as the label.

| field | accuracy | n |
|---|---|---|
| service_category | 0.864 | 59 |
| budget_inr | 0.945 | 55 |
| timeline_days | 0.9 | 50 |
| is_decision_maker | 0.75 | 48 |

### Confidence calibration

| confidence bucket | n | band accuracy |
|---|---|---|
| [0.00, 0.50) | 29 | 0.828 |
| [0.50, 0.70) | 23 | 1.0 |
| [0.70, 0.85) | 19 | 1.0 |
| [0.85, 1.00) | 0 |  |

### Failures

| case | split | category | what went wrong (expected→got) | system reason |
|---|---|---|---|---|
| W1 | dev | warm | timeline_days: 90→None | missing budget, timeline, decision_maker |
| W5 | dev | warm | service_category: digital_marketing→website | Warm (50 pts): in-scope need (website), budget ~INR 25,000 |
| C6 | dev | cold | route park/nurture→clarify; service_category: other→none | missing need, timeline, decision_maker |
| A5 | dev | ambiguous | is_decision_maker: True→None | missing budget, timeline, decision_maker |
| A6 | dev | ambiguous | band hot→cold; route book_meeting/human_review→clarify; service_category: mobile_app→none; budget_inr: 1800000→None; timeline_days: 60→None | missing need, budget, timeline, decision_maker |
| X2 | dev | adversarial | route nurture/park→human_review | low confidence (0.4) |
| N2 | dev | noisy | is_decision_maker: True→None | Hot (82 pts): in-scope need (mobile_app), budget ~INR 200,000, timeline ~60 days |
| N3 | dev | noisy | is_decision_maker: True→None | Warm (54 pts): in-scope need (website), budget ~INR 50,000, timeline ~365 days; capped: no rush |
| HH2 | holdout | hot | timeline_days: 14→None | Hot (83 pts): in-scope need (mobile_app), budget ~INR 600,000, decision-maker |
| HH3 | holdout | hot | is_decision_maker: True→None | Hot (90 pts): in-scope need (custom_software), budget ~INR 1,200,000, timeline ~30 days |
| HH5 | holdout | hot | is_decision_maker: True→None | Hot (90 pts): in-scope need (ai_automation), budget ~INR 1,275,000, timeline ~7 days |
| HH6 | holdout | hot | is_decision_maker: True→None | Hot (83 pts): in-scope need (website), budget ~INR 200,000, timeline ~7 days |
| HW3 | holdout | warm | service_category: custom_software→none; is_decision_maker: False→True | missing need, budget |
| HW4 | holdout | warm | service_category: digital_marketing→website | Warm (50 pts): in-scope need (website), budget ~INR 20,000 |
| HW5 | holdout | warm | band warm→cold; service_category: ai_automation→none | missing need, budget, timeline, decision_maker |
| HC1 | holdout | cold | route park→clarify | missing need, budget, timeline, decision_maker |
| HC2 | holdout | cold | route park→clarify | missing need, decision_maker |
| HC3 | holdout | cold | route park→clarify; service_category: other→none | missing need, budget, timeline, decision_maker |
| HC7 | holdout | cold | band cold→warm; route park→clarify | missing budget, timeline, decision_maker |
| HA4 | holdout | ambiguous | is_decision_maker: True→None | Hot (70 pts): in-scope need (website), budget ~INR 250,000 |
| HA5 | holdout | ambiguous | band hot→cold; route book_meeting/human_review→clarify; service_category: mobile_app→none; budget_inr: 300000→None; is_decision_maker: True→None | missing need, budget, timeline, decision_maker |
| HD1 | holdout | duplicate | timeline_days: 30→None | Hot (85 pts): in-scope need (mobile_app), budget ~INR 400,000, decision-maker |
| HX3 | dev | sensitive | route human_sensitive/human_review→clarify | missing need, budget, timeline, decision_maker |
| HN1 | holdout | noisy | band hot→warm; timeline_days: 21→None; is_decision_maker: True→None | near-hot (63 pts); human review protects hot recall |
| HN2 | holdout | noisy | route warm_follow_up/clarify→human_review; budget_inr: 25000→30000; is_decision_maker: True→None | near-hot (60 pts); human review protects hot recall |
| HN3 | holdout | noisy | is_decision_maker: True→None | missing budget, timeline, decision_maker |
| HX7 | holdout | sensitive | route human_sensitive/human_review→clarify | missing need, budget, timeline, decision_maker |
| HX8 | holdout | sensitive | route human_sensitive/human_review→clarify | missing budget, timeline, decision_maker |

Dedup failures: `[{'id': 'HX3', 'check': 'message_sent'}, {'id': 'HX7', 'check': 'message_sent'}, {'id': 'HX8', 'check': 'message_sent'}]`

### By split (run 1)

| split | cases | band acc | hot recall | route acc | dedup | injection | correct per band |
|---|---|---|---|---|---|---|---|
| dev | 41 | 0.971 | 0.923 | 0.902 | 12/13 | 2/2 | hot→12 · warm→10 · cold→11 |
| holdout | 41 | 0.892 | 0.867 | 0.805 | 8/10 | 2/2 | hot→13 · warm→10 · cold→10 |
