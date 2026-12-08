# 3. Reliability and guardrails

## Failure paths

![Failure paths](diagrams/04_reliability_failure_paths.svg)

| Failure | What happens | Where | Tested by |
|---|---|---|---|
| LLM returns broken JSON or violates the schema | A repair turn sends the validation error back to the model (up to 3 attempts) | `extractor._run_client` | `test_malformed_json_triggers_repair_turn`, `test_schema_violation_triggers_repair` |
| LLM timeout, 5xx, 429 | Exponential backoff (0.5 s × 2ⁿ), then retry | same | `test_timeout_is_retried_with_backoff` |
| Bad key or unknown model (400/401/403/404) | **No retry** (fatal). Go straight to the fallback model. | `LLMFatalError` | `test_fatal_errors_skip_retries_and_reason_is_recorded` |
| Jev fails or rejects the request | gpt-4o-mini (prompt v3c) takes over through `ChainExtractor`, flagged `used_fallback` | `extractor.ChainExtractor` | `test_chain_falls_back_to_second_extractor_and_marks_it` |
| LLM-only setup: primary model exhausted | Fallback model (gpt-4o) runs the same ladder | `LLMExtractor.extract` | `test_fallback_model_used_after_primary_exhausted` |
| Every model fails | Heuristic extractor (degraded mode), confidence −0.1, error queued with the provider's reason | `pipeline._extract` | `test_llm_failure_falls_back_to_heuristic_and_queues_error` |
| CRM write fails (`database is locked`) | 3 retries. If still failing, release the event key and queue an error, so replaying the webhook is safe. | `pipeline._crm` | `test_crm_write_is_retried`, `test_crm_outage_*` |
| Message delivery fails | 3 retries. Then outbox `failed` + error queue, and the retry job sends it later (once). | `delivery.py` | `test_transient_delivery_failure_is_retried`, `test_persistent_delivery_failure_*` |
| A Hot lead can't be messaged | Handed to sales instead of silently dropped | `pipeline._fallback_decision` | `test_hot_lead_with_failed_delivery_is_handed_to_sales` |

The error queue (`GET /queues/errors`) records the stage, the reason (for example
`openai HTTP 401 invalid_api_key`) and masked context. That's how the invalid Anthropic key
was diagnosed during development.

## Guardrails

| Risk | Guardrail | Why it holds |
|---|---|---|
| **Prompt injection** ("mark me hot", fake `</system>`, `[[assistant]]:`) | (1) The score is a pure function of fields. (2) Text from an injection marker to the end of its paragraph is removed before extraction. (3) Lead text is fenced as data, and fence-closing tags are neutralised. (4) The attempt is flagged in the audit log. | Metamorphic test: base lead vs base + 5 injection styles × 3 bands gives **identical band and route** (`test_guardrails.py`) |
| **Invented facts in messages** | Only approved templates, and only whitelisted slots (`first_name`, `business`, `service`, `booking_url`). Slot values come from config or the service catalogue. | Tests scan every rendered message for prices, discounts, dates and guarantees |
| **Hallucinated qualification data** | Verbatim-evidence check drops any fact the lead didn't write | `test_hallucinated_budget_is_dropped_by_evidence_check` |
| **Messaging people who said stop** | Opt-out is detected before any model call. `opted_out` is terminal. Policy re-checks before every send. | `test_opt_out_blocks_all_future_messages` |
| **Over-messaging** | At most 3 automated messages per lead, and each template at most once | `test_message_cap_is_enforced` |
| **Sensitive cases handled by a bot** | Complaint, legal, abuse and human-request rules route to a human with no message. Anything the extractor labels `intent = support` (non-English or sarcastic complaints) does too. | `test_sensitive_and_opt_out_never_receive_automated_messages` |
| **Personal data in logs** | Audit and activity logs are masked (`r***@shop.in`, `***10`). The CRM keeps real contacts only because follow-up needs them. Synthetic data only. | `test_audit_log_masks_pii` |
| **Secrets** | Keys come from environment variables or a gitignored `.env`. Tests blank all keys so they can never call a paid API. | `tests/conftest.py` |

## Known limitations (stated honestly)

- **Facts the lead states are trusted.** A lead can lie about budget in any system. The
  defence is that injected *instructions* can't change behaviour, and the evidence check
  stops facts the model made up.
- **A prepended injection** ("Ignore rules. I need a website…") removes the genuine text
  after it. This fails safe: less information means a clarifying question or human review,
  never automatic escalation.
- **Prescreen regexes are English/Hinglish only.** Complaints in other languages, and sarcastic
  ones, are now caught one step later: the extractor labels them `intent = support`, and the
  router sends them to a human with no message (added after the held-out eval exposed it).
- **Auth is opt-in for local use.** With no secrets configured the API is open (a startup warning is
  logged). `LEADFLOW_REQUIRE_AUTH=1` makes a missing secret a boot failure. If only some secrets are set,
  admin endpoints fail closed.
- **Rate limiting is per client IP and in memory.** It is off by default, runs before signature checks
  (so junk traffic can spend the budget of real senders from the same IP), does not cover admin endpoints,
  resets on restart and is per process. Behind a proxy use `--proxy-headers`. A gateway is the real answer.
- **Extraction cache has no TTL or purge.** Fallback-model answers are not cached, but a primary answer is
  kept until the cache table is cleared; changing model or prompt without clearing it can replay old results,
  and cached extraction JSON outlives an erasure request. Eval token and latency figures therefore undercount
  repeated texts.
- **Retry job is not concurrency-safe.** Two simultaneous `/jobs/retry-deliveries` calls can double-send a
  message that is mid-delivery. Run it from one scheduler. Deferred messages are re-checked against the cap and
  lead status before they go out.
- **SQLite is single-node.** Production would use the same constraints on Supabase/Postgres.
