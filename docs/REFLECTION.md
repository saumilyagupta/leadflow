# Reflection

## What worked
- **Putting the score outside the model.** Injection resistance became a structural property, not a prompt hope: 2/2 on every extractor.
- **A held-out split.** Dev numbers looked excellent (gpt-4o-mini routing 1.0). The holdout showed every extractor replying to complaints in Hindi and sarcasm, a bug the dev set could not reveal. Fixing it generalised to two fresh complaints.
- **Measuring rather than choosing.** Jev became the default because it won on accuracy, latency (0.38 s vs 2.5 s) and cost on unseen data, not because it was the planned choice.
- **Failure ladders.** Jev down -> gpt-4o-mini -> heuristic + error queue. The eval now injects those outages and reports how much each tier loses.

## What I would do differently
- Build the holdout and the leakage guard first. An early Jev question set leaked 19 dataset phrases, which inflated results until the guard caught it.
- Label with a salesperson from the start. Several remaining "misses" on the independent batch are label disagreements about what counts as hot, not model errors.

## Honest limits
- Small samples (15 hot leads in the holdout; one lead is ~7 points of recall). Confidence intervals are reported for that reason.
- The independent batch is harder than the author-labelled holdout (Jev 0.81 +/- 0.01 band accuracy over 3 runs vs 1.0; gpt-4o-mini edges it there by one hot lead, within the intervals). I did not tune on it, so it stays a fair measure.
- Instagram/WhatsApp delivery, a live Supabase adapter, and Langfuse tracing are not built; email (SMTP) and Telegram handover alerts are implemented and unit-tested but not exercised against live services.
- Extraction results are cached by text, so token and cost totals undercount repeated texts in eval runs.
- Confidence is poorly calibrated (ECE about 0.2 on the independent batch). It orders leads but is not a probability, and the fallback penalty makes it worse (0.33 with Jev down).

## Next
1. A salesperson-labelled batch and monthly re-evaluation on real (consented) leads.
2. Live Supabase adapter with the existing idempotency tests parametrised over both repositories.
3. Meta app review for real Instagram/WhatsApp sending.
