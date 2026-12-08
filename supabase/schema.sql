-- Postgres / Supabase port of the SQLite schema in leadflow/repository.py.
-- NOT run against a live project in this repo's tests: it is the reviewed target schema for a
-- future Supabase Repository adapter (see docs/05_supabase_migration.md).
-- The constraints below are what make idempotency and de-duplication hold under concurrency.

create table if not exists leads (
    id text primary key,
    source text not null,
    channel text not null,
    name text, email text, phone text, ig_handle text, ig_user_id text,
    company text,
    extraction_json jsonb,
    band text check (band in ('hot', 'warm', 'cold')),
    points integer, confidence double precision, reason text, signals_json jsonb,
    status text not null,
    owner text,
    clarifications_used integer not null default 0,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);
create index if not exists leads_status_idx on leads (status);

create table if not exists lead_identities (
    kind text not null,
    value text not null,
    lead_id text not null references leads (id),
    primary key (kind, value)
);

create table if not exists lead_messages (
    id bigint generated always as identity primary key,
    lead_id text not null references leads (id),
    channel text not null, text text not null,
    received_at timestamptz not null default now()
);

create table if not exists webhook_events (
    idempotency_key text primary key,
    lead_id text,
    received_at timestamptz not null default now()
);

create table if not exists activities (
    id bigint generated always as identity primary key,
    lead_id text not null, kind text not null, detail_json jsonb,
    created_at timestamptz not null default now()
);
create index if not exists activities_lead_idx on activities (lead_id, id);

create table if not exists audit_log (
    id bigint generated always as identity primary key,
    lead_id text, stage text not null, model text, prompt_version text,
    input_masked text, output_json jsonb, decision text, action text,
    created_at timestamptz not null default now()
);

create table if not exists outbox (
    id bigint generated always as identity primary key,
    lead_id text not null, template text not null, channel text not null, body text not null,
    status text not null check (status in ('pending', 'sent', 'failed', 'blocked')),
    attempts integer not null default 0, last_error text,
    created_at timestamptz not null default now(), sent_at timestamptz,
    unique (lead_id, template)
);

create table if not exists extraction_cache (
    cache_key text primary key,
    result_json jsonb not null,
    created_at timestamptz not null default now()
);

create table if not exists error_queue (
    id bigint generated always as identity primary key,
    lead_id text, stage text not null, error text not null, context_masked text,
    resolved boolean not null default false,
    created_at timestamptz not null default now()
);

-- Leads hold PII. Enable RLS with no policies: only the service-role key (server side) can read or write.
alter table leads enable row level security;
alter table lead_identities enable row level security;
alter table lead_messages enable row level security;
alter table webhook_events enable row level security;
alter table activities enable row level security;
alter table audit_log enable row level security;
alter table outbox enable row level security;
alter table extraction_cache enable row level security;
alter table error_queue enable row level security;
