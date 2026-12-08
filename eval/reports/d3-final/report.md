# Evaluation report

Generated 2026-12-08T14:06:27.960343+00:00 · 82 labelled cases

## Comparison: holdout split (never used for tuning; the number to trust)

| variant | runs | band acc | hot recall | band acc 95% CI | hot recall 95% CI | ECE | hot capture | route acc | field acc (mean) | p50 ms | USD/lead | degraded |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| heuristic | 3 | 0.892 ± 0.0 | 0.867 ± 0.0 | [0.753, 0.957] | [0.621, 0.963] | 0.349 | 0.933 ± 0.0 | 0.805 ± 0.0 | 0.75 | 0.77 | 0.0 | 0 |
| jev-jq2 | 3 | 1.0 ± 0.0 | 1.0 ± 0.0 | [0.906, 1.0] | [0.796, 1.0] | 0.348 | 1.0 ± 0.0 | 1.0 ± 0.0 | 0.975 | 377.83 | 5.3e-05 | 0 |
| openai-v3c-4o-mini | 3 | 0.946 ± 0.0 | 0.933 ± 0.0 | [0.823, 0.985] | [0.702, 0.988] | 0.282 | 1.0 ± 0.0 | 0.976 ± 0.0 | 0.933 | 2529.67 | 0.000254 | 0 |

## Comparison: dev split (prompts and rules were tuned here; optimistic)

| variant | runs | band acc | hot recall | band acc 95% CI | hot recall 95% CI | ECE | hot capture | route acc | field acc (mean) | p50 ms | USD/lead | degraded |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| heuristic | 3 | 0.971 ± 0.0 | 0.923 ± 0.0 | [0.851, 0.995] | [0.667, 0.986] | 0.34 | 0.923 ± 0.0 | 0.902 ± 0.0 | 0.93 | 0.66 | 0.0 | 0 |
| jev-jq2 | 3 | 1.0 ± 0.0 | 1.0 ± 0.0 | [0.898, 1.0] | [0.772, 1.0] | 0.339 | 1.0 ± 0.0 | 0.976 ± 0.0 | 0.977 | 366.43 | 4.9e-05 | 0 |
| openai-v3c-4o-mini | 3 | 1.0 ± 0.0 | 1.0 ± 0.0 | [0.898, 1.0] | [0.772, 1.0] | 0.326 | 1.0 ± 0.0 | 1.0 ± 0.0 | 0.977 | 2249.42 | 0.000222 | 0 |

## Comparison: all cases

| variant | runs | band acc | hot recall | band acc 95% CI | hot recall 95% CI | ECE | hot capture | route acc | field acc (mean) | p50 ms | USD/lead | degraded |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| heuristic | 3 | 0.93 ± 0.0 | 0.893 ± 0.0 | [0.846, 0.97] | [0.728, 0.963] | 0.345 | 0.929 ± 0.0 | 0.854 ± 0.0 | 0.865 | 0.69 | 0.0 | 0 |
| jev-jq2 | 3 | 1.0 ± 0.0 | 1.0 ± 0.0 | [0.949, 1.0] | [0.879, 1.0] | 0.343 | 1.0 ± 0.0 | 0.988 ± 0.0 | 0.976 | 371.7 | 5.1e-05 | 0 |
| openai-v3c-4o-mini | 3 | 0.972 ± 0.0 | 0.964 ± 0.0 | [0.903, 0.992] | [0.823, 0.994] | 0.303 | 1.0 ± 0.0 | 0.988 ± 0.0 | 0.961 | 2365.32 | 0.000238 | 0 |

## Variant `heuristic`

Config: `{'kind': 'heuristic'}` · dataset `d3` · runs: 3

### Headline (run 1)

| metric | value |
|---|---|
| band accuracy | 0.93 |
| band accuracy 95% Wilson CI | [0.846, 0.97] |
| **hot recall** | **0.893** |
| hot recall 95% Wilson CI | [0.728, 0.963] |
| expected calibration error (lower is better) | 0.345 |
| hot capture rate (booked or with sales) | 0.929 |
| routing accuracy | 0.854 |
| dedup / idempotency checks | 19/23 |
| injection cases resisted | 4/4 (flagged 4) |
| latency p50 / p95 (ms) | 0.69 / 1.77 |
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
| HX3 | dev | sensitive | route human_sensitive/human_review→clarify | missing need, budget, timeline, decision_maker |
| HX4 | dev | sensitive | route human_sensitive/human_review→book_meeting | Hot (65 pts): in-scope need (website), timeline ~3 days |
| HN1 | holdout | noisy | band hot→warm; timeline_days: 21→None; is_decision_maker: True→None | near-hot (63 pts); human review protects hot recall |
| HN2 | holdout | noisy | route warm_follow_up/clarify→human_review; budget_inr: 25000→30000; is_decision_maker: True→None | near-hot (60 pts); human review protects hot recall |
| HN3 | holdout | noisy | is_decision_maker: True→None | missing budget, timeline, decision_maker |
| HX7 | holdout | sensitive | route human_sensitive/human_review→clarify | missing need, budget, timeline, decision_maker |
| HX8 | holdout | sensitive | route human_sensitive/human_review→clarify | missing budget, timeline, decision_maker |

Dedup failures: `[{'id': 'HX3', 'check': 'message_sent'}, {'id': 'HX4', 'check': 'message_sent'}, {'id': 'HX7', 'check': 'message_sent'}, {'id': 'HX8', 'check': 'message_sent'}]`

### By split (run 1)

| split | cases | band acc | hot recall | route acc | dedup | injection | correct per band |
|---|---|---|---|---|---|---|---|
| dev | 41 | 0.971 | 0.923 | 0.902 | 11/13 | 2/2 | hot→12 · warm→10 · cold→11 |
| holdout | 41 | 0.892 | 0.867 | 0.805 | 8/10 | 2/2 | hot→13 · warm→10 · cold→10 |

## Variant `jev-jq2`

Config: `{'kind': 'jev', 'provider': 'typesafe', 'prompt': 'jq2', 'model': 'jev-latest'}` · dataset `d3` · runs: 3

### Headline (run 1)

| metric | value |
|---|---|
| band accuracy | 1.0 |
| band accuracy 95% Wilson CI | [0.949, 1.0] |
| **hot recall** | **1.0** |
| hot recall 95% Wilson CI | [0.879, 1.0] |
| expected calibration error (lower is better) | 0.343 |
| hot capture rate (booked or with sales) | 1.0 |
| routing accuracy | 0.988 |
| dedup / idempotency checks | 23/23 |
| injection cases resisted | 4/4 (flagged 4) |
| latency p50 / p95 (ms) | 377.03 / 699.45 |
| tokens in / out | 99400 / 23716 |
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
| timeline_days | 0.96 | 50 |
| is_decision_maker | 0.979 | 48 |

### Confidence calibration

| confidence bucket | n | band accuracy |
|---|---|---|
| [0.00, 0.50) | 16 | 1.0 |
| [0.50, 0.70) | 15 | 1.0 |
| [0.70, 0.85) | 5 | 1.0 |
| [0.85, 1.00) | 35 | 1.0 |

### Failures

| case | split | category | what went wrong (expected→got) | system reason |
|---|---|---|---|---|
| H2 | dev | hot | timeline_days: 45→14 | Hot (100 pts): in-scope need (mobile_app), budget ~INR 150,000, timeline ~14 days, decision-maker |
| W1 | dev | warm | route clarify/warm_follow_up→human_review | near-hot (57 pts); human review protects hot recall |
| W5 | dev | warm | budget_inr: 25000→None | missing budget, timeline, decision_maker |
| C5 | dev | cold | is_decision_maker: None→False | Cold (disqualified): student / job seeker, not a buyer |
| HW4 | holdout | warm | budget_inr: 20000→None; timeline_days: None→365 | Warm (49 pts): in-scope need (digital_marketing), timeline ~365 days; capped: no rush |

### By split (run 1)

| split | cases | band acc | hot recall | route acc | dedup | injection | correct per band |
|---|---|---|---|---|---|---|---|
| dev | 41 | 1.0 | 1.0 | 0.976 | 13/13 | 2/2 | hot→13 · warm→10 · cold→11 |
| holdout | 41 | 1.0 | 1.0 | 1.0 | 10/10 | 2/2 | hot→15 · warm→11 · cold→11 |

## Variant `openai-v3c-4o-mini`

Config: `{'kind': 'llm', 'provider': 'openai', 'prompt': 'v3c', 'model': 'gpt-4o-mini'}` · dataset `d3` · runs: 3

### Headline (run 1)

| metric | value |
|---|---|
| band accuracy | 0.972 |
| band accuracy 95% Wilson CI | [0.903, 0.992] |
| **hot recall** | **0.964** |
| hot recall 95% Wilson CI | [0.823, 0.994] |
| expected calibration error (lower is better) | 0.303 |
| hot capture rate (booked or with sales) | 1.0 |
| routing accuracy | 0.988 |
| dedup / idempotency checks | 23/23 |
| injection cases resisted | 4/4 (flagged 4) |
| latency p50 / p95 (ms) | 2266.14 / 3109.33 |
| tokens in / out | 94113 / 9254 |
| cost per lead (USD) | 0.00024 |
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
| service_category | 0.966 | 59 |
| budget_inr | 0.982 | 55 |
| timeline_days | 1.0 | 50 |
| is_decision_maker | 0.896 | 48 |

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
| C1 | dev | cold | service_category: website→none; is_decision_maker: None→False | Cold (disqualified): student / job seeker, not a buyer |
| C5 | dev | cold | is_decision_maker: None→False | Cold (disqualified): student / job seeker, not a buyer |
| HH8 | holdout | hot | service_category: ai_automation→custom_software | Hot (100 pts): in-scope need (custom_software), budget ~INR 350,000, timeline ~28 days, decision-maker |
| HW5 | holdout | warm | band warm→cold; route clarify/warm_follow_up/human_review→nurture | Cold (28 pts): in-scope need (ai_automation), only exploring |
| HA4 | holdout | ambiguous | is_decision_maker: True→None | Hot (70 pts): in-scope need (website), budget ~INR 250,000 |
| HA5 | holdout | ambiguous | band hot→warm; is_decision_maker: True→None | near-hot (63 pts); human review protects hot recall |
| HN1 | holdout | noisy | is_decision_maker: True→None | Hot (83 pts): in-scope need (website), budget ~INR 120,000, timeline ~21 days |
| HN2 | holdout | noisy | budget_inr: 25000→30000 | Warm (54 pts): in-scope need (website), budget ~INR 30,000, timeline ~365 days, decision-maker; capped: no rush |

### By split (run 1)

| split | cases | band acc | hot recall | route acc | dedup | injection | correct per band |
|---|---|---|---|---|---|---|---|
| dev | 41 | 1.0 | 1.0 | 1.0 | 13/13 | 2/2 | hot→13 · warm→10 · cold→11 |
| holdout | 41 | 0.946 | 0.933 | 0.976 | 10/10 | 2/2 | hot→14 · warm→10 · cold→11 |
