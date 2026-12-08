# Mini PRD: Leadflow

## Problem
A small services business (websites, apps, SEO, automation) gets leads from Instagram DMs, comments, lead
forms and its website. Today the owner reads each one, guesses which are worth a call, and replies hours
later. Hot leads go cold, and sales time goes to students and spam.

## Users
| User | Need |
|---|---|
| Owner / sales rep | See hot leads first, with the reason, and get booked meetings without reading everything |
| The lead | A fast, relevant, honest reply, and a clear way to stop messages |
| The business | No fabricated prices or promises, no messages to people who opted out, no leaked personal data |

## Goals and success metrics
| Goal | Metric | Target (measured on the labelled set) |
|---|---|---|
| Never miss a hot lead | Hot recall | >= 0.9 (held-out: 1.0 with Jev) |
| Right action | Routing accuracy | >= 0.9 |
| Speed to lead | Time from webhook to first reply | seconds, not hours (p50 0.38 s extraction) |
| Safety | Injection resistance, opt-out leaks, fabricated facts | 100% / 0 / 0 |
| Cost | USD per lead | < 0.001 |

## Scope (MVP)
In: Instagram and website capture, extraction, deterministic scoring, routing, templated follow-up,
human handover (dashboard + Telegram), dedup across channels, audit log, error queue, evaluation harness.
Out: real Instagram Graph sending, WhatsApp sending, calendar integration, multi-tenant accounts, a CRM UI beyond the dashboard.

## Key product decisions
1. **Model extracts, code decides.** The score is a pure function of validated fields, so "mark me hot" cannot change it.
2. **Hot recall over precision.** A false hot costs minutes; a missed hot lead costs revenue. Near-hot leads go to a human, not to "warm".
3. **Missing data lowers confidence, not the score.** Low confidence goes to a human or gets one clarifying question.
4. **Templates only.** Messages contain only approved wording and values supplied by code (booking link, business name).
5. **Humans own sensitive cases.** Complaints, legal threats, abuse and support requests get no automated reply.
6. **Quiet hours** delay promotional follow-ups; booking links and clarifying questions to engaged leads are never delayed.

## Non-goals and known risks
- Leads can state false facts; only injected instructions are defended against.
- Labels come from the author; an independent batch exists but a salesperson-labelled set is still needed.
- Instagram and WhatsApp delivery is simulated until Meta app review and credentials exist.
