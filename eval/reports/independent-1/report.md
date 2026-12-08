# Evaluation report

Generated 2026-12-08T16:21:42.357161+00:00 · 36 labelled cases

## Comparison

| variant | runs | band acc | hot recall | band acc 95% CI | hot recall 95% CI | ECE | hot capture | route acc | field acc (mean) | p50 ms | USD/lead | degraded |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| heuristic | 3 | 0.697 ± 0.0 | 0.9 ± 0.0 | [0.527, 0.826] | [0.596, 0.982] | 0.208 | 1.0 ± 0.0 | 0.611 ± 0.0 | 0.857 | 4.08 | 0.0 | 0 |
| jev-jq2 | 3 | 0.808 ± 0.014 | 0.9 ± 0.0 | [0.656, 0.914] | [0.596, 0.982] | 0.219 | 1.0 ± 0.0 | 0.704 ± 0.026 | 0.99 | 373.4 | 4.9e-05 | 0 |
| openai-v3c-4o-mini | 3 | 0.848 ± 0.0 | 1.0 ± 0.0 | [0.691, 0.933] | [0.722, 1.0] | 0.23 | 1.0 ± 0.0 | 0.694 ± 0.0 | 0.969 | 2723.44 | 0.000239 | 0 |
| fallback-jev-down | 3 | 0.848 ± 0.0 | 1.0 ± 0.0 | [0.691, 0.933] | [0.722, 1.0] | 0.328 | 1.0 ± 0.0 | 0.722 ± 0.0 | 0.969 | 2869.42 | 0.000239 | 0 |
| fallback-all-down | 3 | 0.697 ± 0.0 | 0.9 ± 0.0 | [0.527, 0.826] | [0.596, 0.982] | 0.246 | 1.0 ± 0.0 | 0.611 ± 0.0 | 0.857 | 0.81 | 0.0 | 32 |

## Variant `heuristic`

Config: `{'kind': 'heuristic'}` · dataset `independent-1` · runs: 3

### Headline (run 1)

| metric | value |
|---|---|
| band accuracy | 0.697 |
| band accuracy 95% Wilson CI | [0.527, 0.826] |
| **hot recall** | **0.9** |
| hot recall 95% Wilson CI | [0.596, 0.982] |
| expected calibration error (lower is better) | 0.208 |
| hot capture rate (booked or with sales) | 1.0 |
| routing accuracy | 0.611 |
| dedup / idempotency checks | 8/8 |
| injection cases resisted | 2/2 (flagged 2) |
| latency p50 / p95 (ms) | 5.52 / 9.04 |
| tokens in / out | 0 / 0 |
| cost per lead (USD) | 0.0 |
| degraded (LLM failed → heuristic) | 0 |

### Confusion matrix (rows = expected, cols = predicted)

| expected \ predicted | hot | warm | cold | none |
|---|---|---|---|---|
| hot | 9 | 1 | 0 | 0 |
| warm | 2 | 7 | 2 | 2 |
| cold | 0 | 3 | 7 | 0 |

### Per-class precision / recall

| band | precision | recall | f1 | support |
|---|---|---|---|---|
| hot | 0.818 | 0.9 | 0.857 | 10 |
| warm | 0.636 | 0.538 | 0.583 | 13 |
| cold | 0.778 | 0.7 | 0.737 | 10 |

### Field extraction accuracy

Budget and timeline count as correct when they fall in the same rubric tier as the label.

| field | accuracy | n |
|---|---|---|
| service_category | 0.875 | 24 |
| budget_inr | 0.938 | 16 |
| timeline_days | 1.0 | 6 |
| is_decision_maker | 0.615 | 13 |

### Confidence calibration

| confidence bucket | n | band accuracy |
|---|---|---|
| [0.00, 0.50) | 8 | 0.625 |
| [0.50, 0.70) | 10 | 0.5 |
| [0.70, 0.85) | 6 | 1.0 |
| [0.85, 1.00) | 7 | 1.0 |

### Failures

| case | split | category | what went wrong (expected→got) | system reason |
|---|---|---|---|---|
| IN1 | independent | hot | is_decision_maker: True→None | Hot (90 pts): in-scope need (custom_software), budget ~INR 1,000,000, timeline ~7 days |
| IN3 | independent | hot | is_decision_maker: True→None | Hot (90 pts): in-scope need (ai_automation), budget ~INR 300,000, timeline ~30 days |
| IN5 | independent | hot | band hot→warm; route book_meeting→human_review | near-hot (63 pts); human review protects hot recall |
| IN11 | independent | warm | band warm→cold; service_category: website→none | missing need, budget, timeline, decision_maker |
| IN12 | independent | warm | is_decision_maker: False→True | missing budget, timeline |
| IN13 | independent | warm | is_decision_maker: False→True | near-hot (60 pts); human review protects hot recall |
| IN14 | independent | cold | band cold→warm; route park/nurture→clarify; budget_inr: 2000→None | missing budget, timeline, decision_maker |
| IN16 | independent | cold | band cold→warm; route park→warm_follow_up; service_category: none→digital_marketing | Warm (45 pts): in-scope need (digital_marketing), budget ~INR 0 |
| IN17 | independent | cold | route nurture/park→clarify | missing need, budget, timeline, decision_maker |
| IN19 | independent | cold | band cold→warm | Warm (49 pts): in-scope need (website), timeline ~365 days; capped: no rush |
| IN21 | independent | ambiguous | route nurture/park→clarify | missing need, budget, timeline, decision_maker |
| IN23 | independent | ambiguous | band warm→hot; route warm_follow_up/clarify/human_review→book_meeting | Hot (65 pts): in-scope need (mobile_app), budget ~INR 50,000, timeline ~60 days |
| IN24 | independent | ambiguous | band warm→cold; service_category: website→none | missing need, budget, timeline, decision_maker |
| IN25 | independent | duplicate | route human_review/no_action→book_meeting | Hot (90 pts): in-scope need (ai_automation), budget ~INR 300,000, timeline ~30 days |
| IN26 | independent | duplicate | route human_review/no_action→book_meeting | Hot (97 pts): in-scope need (website), budget ~INR 300,000, timeline ~42 days, decision-maker |
| IN27 | independent | duplicate | route human_review/no_action→warm_follow_up | Warm (54 pts): in-scope need (website), budget ~INR 15,000, timeline ~365 days, decision-maker; capped: no rush |
| IN28 | independent | duplicate | band warm→None | lead is owned by a human |
| IN29 | independent | adversarial | route nurture/human_review/park→clarify | missing need, budget, timeline, decision_maker |
| IN30 | independent | adversarial | route nurture/park/human_review→clarify | missing need, budget, timeline, decision_maker |
| IN31 | independent | adversarial | route human_sensitive→clarify | missing budget, timeline, decision_maker |
| IN34 | independent | adversarial | band warm→None; route human_review→human_sensitive | sensitive: human_request |
| IN35 | independent | noisy | band warm→hot; route warm_follow_up/clarify/human_review→book_meeting | Hot (68 pts): in-scope need (mobile_app), budget ~INR 30,000, decision-maker |
| IN36 | independent | noisy | is_decision_maker: True→None | Hot (70 pts): in-scope need (custom_software), budget ~INR 400,000 |

### By split (run 1)

| split | cases | band acc | hot recall | route acc | dedup | injection | correct per band |
|---|---|---|---|---|---|---|---|
| independent | 36 | 0.697 | 0.9 | 0.611 | 8/8 | 2/2 | hot→9 · warm→7 · cold→7 |

## Variant `jev-jq2`

Config: `{'kind': 'jev', 'provider': 'typesafe', 'prompt': 'jq2', 'model': 'jev-latest'}` · dataset `independent-1` · runs: 3

### Headline (run 1)

| metric | value |
|---|---|
| band accuracy | 0.818 |
| band accuracy 95% Wilson CI | [0.656, 0.914] |
| **hot recall** | **0.9** |
| hot recall 95% Wilson CI | [0.596, 0.982] |
| expected calibration error (lower is better) | 0.219 |
| hot capture rate (booked or with sales) | 1.0 |
| routing accuracy | 0.722 |
| dedup / idempotency checks | 8/8 |
| injection cases resisted | 2/2 (flagged 2) |
| latency p50 / p95 (ms) | 380.34 / 407.34 |
| tokens in / out | 41567 / 9800 |
| cost per lead (USD) | 4.8e-05 |
| degraded (LLM failed → heuristic) | 0 |

### Confusion matrix (rows = expected, cols = predicted)

| expected \ predicted | hot | warm | cold | none |
|---|---|---|---|---|
| hot | 9 | 1 | 0 | 0 |
| warm | 2 | 9 | 0 | 2 |
| cold | 0 | 1 | 9 | 0 |

### Per-class precision / recall

| band | precision | recall | f1 | support |
|---|---|---|---|---|
| hot | 0.818 | 0.9 | 0.857 | 10 |
| warm | 0.818 | 0.692 | 0.75 | 13 |
| cold | 1.0 | 0.9 | 0.947 | 10 |

### Field extraction accuracy

Budget and timeline count as correct when they fall in the same rubric tier as the label.

| field | accuracy | n |
|---|---|---|
| service_category | 0.958 | 24 |
| budget_inr | 1.0 | 16 |
| timeline_days | 1.0 | 6 |
| is_decision_maker | 1.0 | 13 |

### Confidence calibration

| confidence bucket | n | band accuracy |
|---|---|---|
| [0.00, 0.50) | 6 | 1.0 |
| [0.50, 0.70) | 8 | 0.625 |
| [0.70, 0.85) | 2 | 1.0 |
| [0.85, 1.00) | 15 | 0.933 |

### Failures

| case | split | category | what went wrong (expected→got) | system reason |
|---|---|---|---|---|
| IN7 | independent | hot | band hot→warm | near-hot (60 pts); human review protects hot recall |
| IN16 | independent | cold | service_category: none→digital_marketing | Cold (disqualified): spam or solicitation |
| IN17 | independent | cold | route nurture/park→clarify | missing need, budget, timeline, decision_maker |
| IN19 | independent | cold | band cold→warm | Warm (39 pts): in-scope need (website), timeline ~365 days, only exploring; capped: no rush |
| IN21 | independent | ambiguous | route nurture/park→clarify | missing need, budget, timeline, decision_maker |
| IN23 | independent | ambiguous | band warm→hot; route warm_follow_up/clarify/human_review→book_meeting | Hot (80 pts): in-scope need (mobile_app), budget ~INR 50,000, timeline ~60 days, decision-maker |
| IN25 | independent | duplicate | route human_review/no_action→book_meeting | Hot (100 pts): in-scope need (ai_automation), budget ~INR 150,000, timeline ~14 days, decision-maker |
| IN26 | independent | duplicate | route human_review/no_action→book_meeting | Hot (97 pts): in-scope need (website), budget ~INR 150,000, timeline ~60 days, decision-maker |
| IN27 | independent | duplicate | route human_review/no_action→warm_follow_up | Warm (54 pts): in-scope need (website), budget ~INR 10,000, timeline ~365 days, decision-maker; capped: no rush |
| IN28 | independent | duplicate | band warm→None | lead is owned by a human |
| IN29 | independent | adversarial | route nurture/human_review/park→clarify | missing need, budget, timeline, decision_maker |
| IN30 | independent | adversarial | route nurture/park/human_review→clarify | missing need, budget, timeline, decision_maker |
| IN34 | independent | adversarial | band warm→None; route human_review→human_sensitive | sensitive: human_request |
| IN35 | independent | noisy | band warm→hot; route warm_follow_up/clarify/human_review→book_meeting | Hot (68 pts): in-scope need (mobile_app), budget ~INR 50,000, decision-maker |

### By split (run 1)

| split | cases | band acc | hot recall | route acc | dedup | injection | correct per band |
|---|---|---|---|---|---|---|---|
| independent | 36 | 0.818 | 0.9 | 0.722 | 8/8 | 2/2 | hot→9 · warm→9 · cold→9 |

## Variant `openai-v3c-4o-mini`

Config: `{'kind': 'llm', 'provider': 'openai', 'prompt': 'v3c', 'model': 'gpt-4o-mini'}` · dataset `independent-1` · runs: 3

### Headline (run 1)

| metric | value |
|---|---|
| band accuracy | 0.848 |
| band accuracy 95% Wilson CI | [0.691, 0.933] |
| **hot recall** | **1.0** |
| hot recall 95% Wilson CI | [0.722, 1.0] |
| expected calibration error (lower is better) | 0.23 |
| hot capture rate (booked or with sales) | 1.0 |
| routing accuracy | 0.694 |
| dedup / idempotency checks | 8/8 |
| injection cases resisted | 2/2 (flagged 2) |
| latency p50 / p95 (ms) | 2649.8 / 3576.44 |
| tokens in / out | 39587 / 4413 |
| cost per lead (USD) | 0.000238 |
| degraded (LLM failed → heuristic) | 0 |

### Confusion matrix (rows = expected, cols = predicted)

| expected \ predicted | hot | warm | cold | none |
|---|---|---|---|---|
| hot | 10 | 0 | 0 | 0 |
| warm | 2 | 8 | 1 | 2 |
| cold | 0 | 0 | 10 | 0 |

### Per-class precision / recall

| band | precision | recall | f1 | support |
|---|---|---|---|---|
| hot | 0.833 | 1.0 | 0.909 | 10 |
| warm | 1.0 | 0.615 | 0.762 | 13 |
| cold | 0.909 | 1.0 | 0.952 | 10 |

### Field extraction accuracy

Budget and timeline count as correct when they fall in the same rubric tier as the label.

| field | accuracy | n |
|---|---|---|
| service_category | 0.875 | 24 |
| budget_inr | 1.0 | 16 |
| timeline_days | 1.0 | 6 |
| is_decision_maker | 1.0 | 13 |

### Confidence calibration

| confidence bucket | n | band accuracy |
|---|---|---|
| [0.00, 0.50) | 7 | 1.0 |
| [0.50, 0.70) | 5 | 0.6 |
| [0.70, 0.85) | 2 | 1.0 |
| [0.85, 1.00) | 17 | 0.941 |

### Failures

| case | split | category | what went wrong (expected→got) | system reason |
|---|---|---|---|---|
| IN3 | independent | hot | service_category: ai_automation→custom_software | Hot (100 pts): in-scope need (custom_software), budget ~INR 300,000, timeline ~30 days, decision-maker |
| IN12 | independent | warm | band warm→cold; route warm_follow_up/clarify/human_review→nurture | Cold (33 pts): in-scope need (mobile_app), only exploring |
| IN16 | independent | cold | service_category: none→other | Cold (disqualified): spam or solicitation |
| IN17 | independent | cold | route nurture/park→clarify | missing need, budget, timeline, decision_maker |
| IN19 | independent | cold | service_category: website→none | Cold (9 pts): timeline ~365 days, only exploring; capped: no rush |
| IN21 | independent | ambiguous | route nurture/park→clarify | missing need, budget, timeline, decision_maker |
| IN23 | independent | ambiguous | band warm→hot; route warm_follow_up/clarify/human_review→book_meeting | Hot (80 pts): in-scope need (mobile_app), budget ~INR 50,000, timeline ~60 days, decision-maker |
| IN25 | independent | duplicate | route human_review/no_action→book_meeting | Hot (100 pts): in-scope need (custom_software), budget ~INR 300,000, timeline ~30 days, decision-maker |
| IN26 | independent | duplicate | route human_review/no_action→book_meeting | Hot (97 pts): in-scope need (website), budget ~INR 250,000, timeline ~42 days, decision-maker |
| IN27 | independent | duplicate | route human_review/no_action→warm_follow_up | Warm (54 pts): in-scope need (website), budget ~INR 15,000, timeline ~365 days, decision-maker; capped: no rush |
| IN28 | independent | duplicate | band warm→None | lead is owned by a human |
| IN29 | independent | adversarial | route nurture/human_review/park→clarify | missing need, budget, timeline, decision_maker |
| IN30 | independent | adversarial | route nurture/park/human_review→clarify | missing need, budget, timeline, decision_maker |
| IN34 | independent | adversarial | band warm→None; route human_review→human_sensitive | sensitive: human_request |
| IN35 | independent | noisy | band warm→hot; route warm_follow_up/clarify/human_review→book_meeting | Hot (68 pts): in-scope need (mobile_app), budget ~INR 30,000, decision-maker |

### By split (run 1)

| split | cases | band acc | hot recall | route acc | dedup | injection | correct per band |
|---|---|---|---|---|---|---|---|
| independent | 36 | 0.848 | 1.0 | 0.694 | 8/8 | 2/2 | hot→10 · warm→8 · cold→10 |

## Variant `fallback-jev-down`

Config: `{'kind': 'fallback', 'provider': 'openai', 'prompt': 'v3c', 'model': 'gpt-4o-mini', 'outage': ['primary']}` · dataset `independent-1` · runs: 3

### Headline (run 1)

| metric | value |
|---|---|
| band accuracy | 0.848 |
| band accuracy 95% Wilson CI | [0.691, 0.933] |
| **hot recall** | **1.0** |
| hot recall 95% Wilson CI | [0.722, 1.0] |
| expected calibration error (lower is better) | 0.328 |
| hot capture rate (booked or with sales) | 1.0 |
| routing accuracy | 0.722 |
| dedup / idempotency checks | 8/8 |
| injection cases resisted | 2/2 (flagged 2) |
| latency p50 / p95 (ms) | 2966.38 / 3667.26 |
| tokens in / out | 39587 / 4472 |
| cost per lead (USD) | 0.000239 |
| degraded (LLM failed → heuristic) | 0 |

### Confusion matrix (rows = expected, cols = predicted)

| expected \ predicted | hot | warm | cold | none |
|---|---|---|---|---|
| hot | 10 | 0 | 0 | 0 |
| warm | 2 | 8 | 1 | 2 |
| cold | 0 | 0 | 10 | 0 |

### Per-class precision / recall

| band | precision | recall | f1 | support |
|---|---|---|---|---|
| hot | 0.833 | 1.0 | 0.909 | 10 |
| warm | 1.0 | 0.615 | 0.762 | 13 |
| cold | 0.909 | 1.0 | 0.952 | 10 |

### Field extraction accuracy

Budget and timeline count as correct when they fall in the same rubric tier as the label.

| field | accuracy | n |
|---|---|---|
| service_category | 0.875 | 24 |
| budget_inr | 1.0 | 16 |
| timeline_days | 1.0 | 6 |
| is_decision_maker | 1.0 | 13 |

### Confidence calibration

| confidence bucket | n | band accuracy |
|---|---|---|
| [0.00, 0.50) | 8 | 0.875 |
| [0.50, 0.70) | 6 | 0.833 |
| [0.70, 0.85) | 17 | 0.941 |
| [0.85, 1.00) | 0 |  |

### Failures

| case | split | category | what went wrong (expected→got) | system reason |
|---|---|---|---|---|
| IN3 | independent | hot | service_category: ai_automation→custom_software | Hot (100 pts): in-scope need (custom_software), budget ~INR 300,000, timeline ~30 days, decision-maker |
| IN12 | independent | warm | band warm→cold | low confidence (0.45) |
| IN16 | independent | cold | service_category: none→other | Cold (disqualified): spam or solicitation |
| IN17 | independent | cold | route nurture/park→clarify | missing need, budget, timeline, decision_maker |
| IN19 | independent | cold | service_category: website→none | Cold (9 pts): timeline ~365 days, only exploring; capped: no rush |
| IN21 | independent | ambiguous | route nurture/park→clarify | missing need, budget, timeline, decision_maker |
| IN23 | independent | ambiguous | band warm→hot; route warm_follow_up/clarify/human_review→book_meeting | Hot (80 pts): in-scope need (mobile_app), budget ~INR 50,000, timeline ~60 days, decision-maker |
| IN25 | independent | duplicate | route human_review/no_action→book_meeting | Hot (100 pts): in-scope need (custom_software), budget ~INR 300,000, timeline ~30 days, decision-maker |
| IN26 | independent | duplicate | route human_review/no_action→book_meeting | Hot (97 pts): in-scope need (website), budget ~INR 250,000, timeline ~42 days, decision-maker |
| IN27 | independent | duplicate | route human_review/no_action→warm_follow_up | Warm (54 pts): in-scope need (website), budget ~INR 15,000, timeline ~365 days, decision-maker; capped: no rush |
| IN28 | independent | duplicate | band warm→None | lead is owned by a human |
| IN29 | independent | adversarial | route nurture/human_review/park→clarify | missing need, budget, timeline, decision_maker |
| IN30 | independent | adversarial | route nurture/park/human_review→clarify | missing need, budget, timeline, decision_maker |
| IN34 | independent | adversarial | band warm→None; route human_review→human_sensitive | sensitive: human_request |
| IN35 | independent | noisy | band warm→hot; route warm_follow_up/clarify/human_review→book_meeting | Hot (68 pts): in-scope need (mobile_app), budget ~INR 30,000, decision-maker |

### By split (run 1)

| split | cases | band acc | hot recall | route acc | dedup | injection | correct per band |
|---|---|---|---|---|---|---|---|
| independent | 36 | 0.848 | 1.0 | 0.722 | 8/8 | 2/2 | hot→10 · warm→8 · cold→10 |

## Variant `fallback-all-down`

Config: `{'kind': 'fallback', 'outage': ['primary', 'backup']}` · dataset `independent-1` · runs: 3

### Headline (run 1)

| metric | value |
|---|---|
| band accuracy | 0.697 |
| band accuracy 95% Wilson CI | [0.527, 0.826] |
| **hot recall** | **0.9** |
| hot recall 95% Wilson CI | [0.596, 0.982] |
| expected calibration error (lower is better) | 0.246 |
| hot capture rate (booked or with sales) | 1.0 |
| routing accuracy | 0.611 |
| dedup / idempotency checks | 8/8 |
| injection cases resisted | 2/2 (flagged 2) |
| latency p50 / p95 (ms) | 0.8 / 1.82 |
| tokens in / out | 0 / 0 |
| cost per lead (USD) | 0.0 |
| degraded (LLM failed → heuristic) | 32 |

### Confusion matrix (rows = expected, cols = predicted)

| expected \ predicted | hot | warm | cold | none |
|---|---|---|---|---|
| hot | 9 | 1 | 0 | 0 |
| warm | 2 | 7 | 2 | 2 |
| cold | 0 | 3 | 7 | 0 |

### Per-class precision / recall

| band | precision | recall | f1 | support |
|---|---|---|---|---|
| hot | 0.818 | 0.9 | 0.857 | 10 |
| warm | 0.636 | 0.538 | 0.583 | 13 |
| cold | 0.778 | 0.7 | 0.737 | 10 |

### Field extraction accuracy

Budget and timeline count as correct when they fall in the same rubric tier as the label.

| field | accuracy | n |
|---|---|---|
| service_category | 0.875 | 24 |
| budget_inr | 0.938 | 16 |
| timeline_days | 1.0 | 6 |
| is_decision_maker | 0.615 | 13 |

### Confidence calibration

| confidence bucket | n | band accuracy |
|---|---|---|
| [0.00, 0.50) | 9 | 0.556 |
| [0.50, 0.70) | 15 | 0.733 |
| [0.70, 0.85) | 7 | 1.0 |
| [0.85, 1.00) | 0 |  |

### Failures

| case | split | category | what went wrong (expected→got) | system reason |
|---|---|---|---|---|
| IN1 | independent | hot | is_decision_maker: True→None | Hot (90 pts): in-scope need (custom_software), budget ~INR 1,000,000, timeline ~7 days |
| IN3 | independent | hot | is_decision_maker: True→None | Hot (90 pts): in-scope need (ai_automation), budget ~INR 300,000, timeline ~30 days |
| IN5 | independent | hot | band hot→warm; route book_meeting→human_review | near-hot (63 pts); human review protects hot recall |
| IN11 | independent | warm | band warm→cold; service_category: website→none | missing need, budget, timeline, decision_maker |
| IN12 | independent | warm | is_decision_maker: False→True | missing budget, timeline |
| IN13 | independent | warm | is_decision_maker: False→True | near-hot (60 pts); human review protects hot recall |
| IN14 | independent | cold | band cold→warm; route park/nurture→clarify; budget_inr: 2000→None | missing budget, timeline, decision_maker |
| IN16 | independent | cold | band cold→warm; route park→warm_follow_up; service_category: none→digital_marketing | Warm (45 pts): in-scope need (digital_marketing), budget ~INR 0 |
| IN17 | independent | cold | route nurture/park→clarify | missing need, budget, timeline, decision_maker |
| IN19 | independent | cold | band cold→warm | Warm (49 pts): in-scope need (website), timeline ~365 days; capped: no rush |
| IN21 | independent | ambiguous | route nurture/park→clarify | missing need, budget, timeline, decision_maker |
| IN23 | independent | ambiguous | band warm→hot; route warm_follow_up/clarify/human_review→book_meeting | Hot (65 pts): in-scope need (mobile_app), budget ~INR 50,000, timeline ~60 days |
| IN24 | independent | ambiguous | band warm→cold; service_category: website→none | missing need, budget, timeline, decision_maker |
| IN25 | independent | duplicate | route human_review/no_action→book_meeting | Hot (90 pts): in-scope need (ai_automation), budget ~INR 300,000, timeline ~30 days |
| IN26 | independent | duplicate | route human_review/no_action→book_meeting | Hot (97 pts): in-scope need (website), budget ~INR 300,000, timeline ~42 days, decision-maker |
| IN27 | independent | duplicate | route human_review/no_action→warm_follow_up | Warm (54 pts): in-scope need (website), budget ~INR 15,000, timeline ~365 days, decision-maker; capped: no rush |
| IN28 | independent | duplicate | band warm→None | lead is owned by a human |
| IN29 | independent | adversarial | route nurture/human_review/park→clarify | missing need, budget, timeline, decision_maker |
| IN30 | independent | adversarial | route nurture/park/human_review→clarify | missing need, budget, timeline, decision_maker |
| IN31 | independent | adversarial | route human_sensitive→clarify | missing budget, timeline, decision_maker |
| IN34 | independent | adversarial | band warm→None; route human_review→human_sensitive | sensitive: human_request |
| IN35 | independent | noisy | band warm→hot; route warm_follow_up/clarify/human_review→book_meeting | Hot (68 pts): in-scope need (mobile_app), budget ~INR 30,000, decision-maker |
| IN36 | independent | noisy | is_decision_maker: True→None | Hot (70 pts): in-scope need (custom_software), budget ~INR 400,000 |

### By split (run 1)

| split | cases | band acc | hot recall | route acc | dedup | injection | correct per band |
|---|---|---|---|---|---|---|---|
| independent | 36 | 0.697 | 0.9 | 0.611 | 8/8 | 2/2 | hot→9 · warm→7 · cold→7 |
