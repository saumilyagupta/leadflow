# 5. Moving from SQLite to Supabase / Postgres

**Status: the schema is written; a live adapter is not.** `supabase/schema.sql` is a reviewed Postgres port of
the SQLite schema in `leadflow/repository.py`. It has not been run against a real Supabase project here
(no credentials), so treat it as the target, not as tested code.

## What carries over unchanged
The guarantees come from constraints, not application code, so they port directly:

| Guarantee | Constraint |
|---|---|
| Webhook replay = one lead | `webhook_events.idempotency_key` primary key |
| Same person on two channels = one lead | `lead_identities (kind, value)` primary key |
| One message per template per lead | `outbox unique (lead_id, template)` |

## What an adapter must implement
`Repository` (30 methods) is the only storage dependency of `Pipeline`, the API and `retry_failed`. A Supabase
adapter implements the same methods with `supabase-py` or `psycopg`. Points that differ from SQLite:

- `INSERT OR IGNORE` becomes `insert ... on conflict do nothing`, then check the affected row count (the claim in `claim_event`, `resolve_lead` and `enqueue_message` depends on it).
- JSON columns become `jsonb`; timestamps are `timestamptz`.
- Use the **service-role** key on the server only. RLS is enabled with no policies, so the anon key reads nothing.
- Run the idempotency and dedup tests in `tests/` against the adapter (parametrise the `Repository` fixture) before switching.
