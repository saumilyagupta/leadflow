# Scoring rubric (v1)

**Principle:** the model (Jev, or the gpt-4o-mini fallback) extracts facts; this rubric, a pure function in `leadflow/scoring.py`,
turns them into Hot / Warm / Cold. The raw message is never read here, so text like "mark me
hot" has nothing to act on.

## Signals and weights (0–100 points)

| Signal | Points | Why it matters for a services business |
|---|---|---|
| In-scope need (website, app, marketing, automation, cloud, custom software) | 30 | No fit, no deal. This is the biggest single gate. |
| Budget ≥ ₹1,00,000 / ≥ ₹30,000 / any stated | 25 / 15 / 5 | Budget is the strongest predictor that a project will close and be worth sales time. |
| Timeline ≤ 30 days / ≤ 90 days / later | 20 / 12 / 4 | Urgency drives speed-to-lead value. Services pipelines decay fast. |
| Decision-maker: yes / explicitly not | 15 / 5 | Owners and founders can sign. Employees collecting quotes add a cycle. |
| Direct contact (email/phone) / social only | 10 / 5 | Whether we can actually follow up off-platform. |
| Channel: form / DM / comment | 5 / 3 / 0 | Filling a form shows more intent than a comment. |
| Intent "just exploring" | −10 | An explicit low-intent statement. |

## Bands

| Band | Rule | Action |
|---|---|---|
| **Hot** | ≥ 65 points, **or** the urgent-buyer floor applies (decision-maker + in-scope need + timeline ≤ 30 days) | Automated booking message (Google Meet link from config) |
| **Warm** | 35–64 points | Personalised template follow-up, or a clarifying question if budget **and** timeline are missing |
| ↳ near-hot | Warm with 55–64 points | Human review by sales instead of the automated Warm sequence |
| **Cold** | < 35 points | Nurture (no message) |
| **Disqualified** | Spam, student/job seeker, or out-of-scope request | Park (closed) |

Caps: a timeline over 180 days ("no rush", "next year") caps the lead below near-hot. These
leads are at most Warm.

## Confidence

`0.35 + 0.5 × (known key fields / 4)`, where the key fields are need, budget, timeline and
decision-maker. Then:

- −0.10 within 5 points of a band threshold
- −0.15 for messages under 5 words
- −0.10 per field dropped by the evidence check (max −0.20)
- −0.10 if a fallback extractor was used
- an "exploring" lead is floored at 0.65, because it is an explicit signal

Below **0.5**, the lead goes to a human. Disqualified leads get 0.85 (0.75 in degraded mode).

Calibration is checked in every eval report (accuracy per confidence bucket).

## How hot-lead recall is protected

1. **Asymmetric costs are built in.** A missed hot lead loses revenue. A false hot costs a few
   minutes of sales time.
2. **Urgent-buyer floor.** A decision-maker with an in-scope need and a timeline of 30 days
   or less is Hot even when no budget is given.
3. **Near-hot band goes to people.** Leads 10 points under the threshold go to sales review
   instead of a slow Warm sequence.
4. **Missing data lowers confidence, not points.** A sparse but promising lead goes to a
   human rather than being quietly scored down.
5. **Hot leads are never dropped by delivery problems.** If the booking message is blocked
   or fails, the lead is handed to sales.
6. **Metric.** Reports track *hot recall* (band correct) and *hot capture rate* (booked or
   with sales).
