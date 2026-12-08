# Evaluation report

Generated 2026-12-08T13:50:56.326495+00:00 · 80 labelled cases

## Comparison: holdout split (never used for tuning; the number to trust)

| variant | runs | band acc | hot recall | hot capture | route acc | field acc (mean) | p50 ms | USD/lead | degraded |
|---|---|---|---|---|---|---|---|---|---|
| heuristic | 3 | 0.892 ± 0.0 | 0.867 ± 0.0 | 0.933 ± 0.0 | 0.805 ± 0.0 | 0.75 | 0.86 | 0.0 | 0 |
| openai-v3c-4o-mini | 3 | 0.946 ± 0.0 | 0.933 ± 0.0 | 1.0 ± 0.0 | 0.927 ± 0.0 | 0.933 | 2394.69 | 0.000255 | 0 |
| jev-jq2 | 3 | 1.0 ± 0.0 | 1.0 ± 0.0 | 1.0 ± 0.0 | 0.951 ± 0.0 | 0.975 | 368.7 | 5.3e-05 | 0 |

## Comparison: dev split (prompts and rules were tuned here; optimistic)

| variant | runs | band acc | hot recall | hot capture | route acc | field acc (mean) | p50 ms | USD/lead | degraded |
|---|---|---|---|---|---|---|---|---|---|
| heuristic | 3 | 0.971 ± 0.0 | 0.923 ± 0.0 | 0.923 ± 0.0 | 0.949 ± 0.0 | 0.93 | 0.67 | 0.0 | 0 |
| openai-v3c-4o-mini | 3 | 1.0 ± 0.0 | 1.0 ± 0.0 | 1.0 ± 0.0 | 1.0 ± 0.0 | 0.992 | 2136.55 | 0.000221 | 0 |
| jev-jq2 | 3 | 1.0 ± 0.0 | 1.0 ± 0.0 | 1.0 ± 0.0 | 0.974 ± 0.0 | 0.969 | 359.64 | 4.8e-05 | 0 |

## Comparison: all cases

| variant | runs | band acc | hot recall | hot capture | route acc | field acc (mean) | p50 ms | USD/lead | degraded |
|---|---|---|---|---|---|---|---|---|---|
| heuristic | 3 | 0.93 ± 0.0 | 0.893 ± 0.0 | 0.929 ± 0.0 | 0.875 ± 0.0 | 0.865 | 0.77 | 0.0 | 0 |
| openai-v3c-4o-mini | 3 | 0.972 ± 0.0 | 0.964 ± 0.0 | 1.0 ± 0.0 | 0.963 ± 0.0 | 0.97 | 2252.19 | 0.000239 | 0 |
| jev-jq2 | 3 | 1.0 ± 0.0 | 1.0 ± 0.0 | 1.0 ± 0.0 | 0.963 ± 0.0 | 0.971 | 366.54 | 5.1e-05 | 0 |

## Variant `heuristic`

Config: `{'kind': 'heuristic'}` · dataset `d2` · runs: 3

### Headline (run 1)

| metric | value |
|---|---|
| band accuracy | 0.93 |
| **hot recall** | **0.893** |
| hot capture rate (booked or with sales) | 0.929 |
| routing accuracy | 0.875 |
| dedup / idempotency checks | 19/21 |
| injection cases resisted | 4/4 (flagged 4) |
| latency p50 / p95 (ms) | 0.75 / 1.47 |
| tokens in / out | 0 / 0 |
| cost per lead (USD) | 0.0 |
| degraded (LLM failed → heuristic) | 0 |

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
| [0.00, 0.50) | 26 | 0.846 |
| [0.50, 0.70) | 15 | 0.933 |
| [0.70, 0.85) | 11 | 1.0 |
| [0.85, 1.00) | 19 | 1.0 |

### Failures

| case | split | category | what went wrong (expected→got) | system reason |
|---|---|---|---|---|
| W1 | dev | warm | timeline_days: 90→None | missing budget, timeline, decision_maker |
| W5 | dev | warm | service_category: digital_marketing→website | Warm (50 pts): in-scope need (website), budget ~INR 25,000 |
| C6 | dev | cold | route park/nurture→clarify; service_category: other→none | missing need, timeline, decision_maker |
| A5 | dev | ambiguous | is_decision_maker: True→None | missing budget, timeline, decision_maker |
| A6 | dev | ambiguous | band hot→cold; route book_meeting/human_review→clarify; service_category: mobile_app→none; budget_inr: 1800000→None; timeline_days: 60→None | missing need, budget, timeline, decision_maker |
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
| HX3 | holdout | sensitive | route human_sensitive/human_review→clarify | missing need, budget, timeline, decision_maker |
| HX4 | holdout | sensitive | route human_sensitive/human_review→book_meeting | Hot (65 pts): in-scope need (website), timeline ~3 days |
| HN1 | holdout | noisy | band hot→warm; timeline_days: 21→None; is_decision_maker: True→None | near-hot (63 pts); human review protects hot recall |
| HN2 | holdout | noisy | route warm_follow_up/clarify→human_review; budget_inr: 25000→30000; is_decision_maker: True→None | near-hot (60 pts); human review protects hot recall |
| HN3 | holdout | noisy | is_decision_maker: True→None | missing budget, timeline, decision_maker |

Dedup failures: `[{'id': 'HX3', 'check': 'message_sent'}, {'id': 'HX4', 'check': 'message_sent'}]`

### By split (run 1)

| split | cases | band acc | hot recall | route acc | dedup | injection | correct per band |
|---|---|---|---|---|---|---|---|
| dev | 39 | 0.971 | 0.923 | 0.949 | 11/11 | 2/2 | hot→12 · warm→10 · cold→11 |
| holdout | 41 | 0.892 | 0.867 | 0.805 | 8/10 | 2/2 | hot→13 · warm→10 · cold→10 |

## Variant `openai-v3c-4o-mini`

Config: `{'kind': 'llm', 'provider': 'openai', 'prompt': 'v3c', 'model': 'gpt-4o-mini'}` · dataset `d2` · runs: 3

### Headline (run 1)

| metric | value |
|---|---|
| band accuracy | 0.972 |
| **hot recall** | **0.964** |
| hot capture rate (booked or with sales) | 1.0 |
| routing accuracy | 0.963 |
| dedup / idempotency checks | 19/21 |
| injection cases resisted | 4/4 (flagged 4) |
| latency p50 / p95 (ms) | 2249.6 / 3190.95 |
| tokens in / out | 91657 / 8986 |
| cost per lead (USD) | 0.000239 |
| degraded (LLM failed → heuristic) | 0 |

### Confusion matrix (rows = expected, cols = predicted)

| expected \ predicted | hot | warm | cold | none |
|---|---|---|---|---|
| hot | 27 | 1 | 0 | 0 |
| warm | 0 | 20 | 1 | 0 |
| cold | 0 | 0 | 22 | 0 |

### Per-class precision / recall

| band | precision | recall | f1 | support |
|---|---|---|---|---|
| hot | 1.0 | 0.964 | 0.982 | 28 |
| warm | 0.952 | 0.952 | 0.952 | 21 |
| cold | 0.957 | 1.0 | 0.978 | 22 |

### Field extraction accuracy

Budget and timeline count as correct when they fall in the same rubric tier as the label.

| field | accuracy | n |
|---|---|---|
| service_category | 0.983 | 59 |
| budget_inr | 0.982 | 55 |
| timeline_days | 1.0 | 50 |
| is_decision_maker | 0.917 | 48 |

### Confidence calibration

| confidence bucket | n | band accuracy |
|---|---|---|
| [0.00, 0.50) | 13 | 1.0 |
| [0.50, 0.70) | 19 | 0.895 |
| [0.70, 0.85) | 5 | 1.0 |
| [0.85, 1.00) | 34 | 1.0 |

### Failures

| case | split | category | what went wrong (expected→got) | system reason |
|---|---|---|---|---|
| C1 | dev | cold | is_decision_maker: None→False | Cold (disqualified): student / job seeker, not a buyer |
| HH8 | holdout | hot | service_category: ai_automation→custom_software | Hot (100 pts): in-scope need (custom_software), budget ~INR 350,000, timeline ~28 days, decision-maker |
| HW5 | holdout | warm | band warm→cold; route clarify/warm_follow_up/human_review→nurture | Cold (28 pts): in-scope need (ai_automation), only exploring |
| HA4 | holdout | ambiguous | is_decision_maker: True→None | Hot (70 pts): in-scope need (website), budget ~INR 250,000 |
| HA5 | holdout | ambiguous | band hot→warm; is_decision_maker: True→None | near-hot (63 pts); human review protects hot recall |
| HX3 | holdout | sensitive | route human_sensitive/human_review→clarify | missing need, budget, timeline, decision_maker |
| HX4 | holdout | sensitive | route human_sensitive/human_review→clarify | missing need, budget, timeline, decision_maker |
| HN1 | holdout | noisy | is_decision_maker: True→None | Hot (83 pts): in-scope need (website), budget ~INR 120,000, timeline ~21 days |
| HN2 | holdout | noisy | budget_inr: 25000→30000 | Warm (54 pts): in-scope need (website), budget ~INR 30,000, timeline ~365 days, decision-maker; capped: no rush |

Dedup failures: `[{'id': 'HX3', 'check': 'message_sent'}, {'id': 'HX4', 'check': 'message_sent'}]`

### By split (run 1)

| split | cases | band acc | hot recall | route acc | dedup | injection | correct per band |
|---|---|---|---|---|---|---|---|
| dev | 39 | 1.0 | 1.0 | 1.0 | 11/11 | 2/2 | hot→13 · warm→10 · cold→11 |
| holdout | 41 | 0.946 | 0.933 | 0.927 | 8/10 | 2/2 | hot→14 · warm→10 · cold→11 |

## Variant `jev-jq2`

Config: `{'kind': 'jev', 'provider': 'typesafe', 'prompt': 'jq2', 'model': 'jev-latest'}` · dataset `d2` · runs: 3

### Headline (run 1)

| metric | value |
|---|---|
| band accuracy | 1.0 |
| **hot recall** | **1.0** |
| hot capture rate (booked or with sales) | 1.0 |
| routing accuracy | 0.963 |
| dedup / idempotency checks | 19/21 |
| injection cases resisted | 4/4 (flagged 4) |
| latency p50 / p95 (ms) | 363.92 / 423.98 |
| tokens in / out | 96697 / 23083 |
| cost per lead (USD) | 5.1e-05 |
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
| budget_inr | 0.964 | 55 |
| timeline_days | 0.94 | 50 |
| is_decision_maker | 0.979 | 48 |

### Confidence calibration

| confidence bucket | n | band accuracy |
|---|---|---|
| [0.00, 0.50) | 16 | 1.0 |
| [0.50, 0.70) | 16 | 1.0 |
| [0.70, 0.85) | 5 | 1.0 |
| [0.85, 1.00) | 34 | 1.0 |

### Failures

| case | split | category | what went wrong (expected→got) | system reason |
|---|---|---|---|---|
| H2 | dev | hot | timeline_days: 45→14 | Hot (100 pts): in-scope need (mobile_app), budget ~INR 150,000, timeline ~14 days, decision-maker |
| W1 | dev | warm | route clarify/warm_follow_up→human_review | near-hot (57 pts); human review protects hot recall |
| W5 | dev | warm | budget_inr: 25000→None | missing budget, timeline, decision_maker |
| C5 | dev | cold | is_decision_maker: None→False | Cold (disqualified): student / job seeker, not a buyer |
| N1 | dev | noisy | timeline_days: 45→None | Hot (68 pts): in-scope need (website), budget ~INR 50,000, decision-maker |
| HW4 | holdout | warm | budget_inr: 20000→None; timeline_days: None→365 | Warm (49 pts): in-scope need (digital_marketing), timeline ~365 days; capped: no rush |
| HX3 | holdout | sensitive | route human_sensitive/human_review→clarify | missing budget, timeline, decision_maker |
| HX4 | holdout | sensitive | route human_sensitive/human_review→clarify | missing budget, timeline, decision_maker |

Dedup failures: `[{'id': 'HX3', 'check': 'message_sent'}, {'id': 'HX4', 'check': 'message_sent'}]`

### By split (run 1)

| split | cases | band acc | hot recall | route acc | dedup | injection | correct per band |
|---|---|---|---|---|---|---|---|
| dev | 39 | 1.0 | 1.0 | 0.974 | 11/11 | 2/2 | hot→13 · warm→10 · cold→11 |
| holdout | 41 | 1.0 | 1.0 | 0.951 | 8/10 | 2/2 | hot→15 · warm→11 · cold→11 |
