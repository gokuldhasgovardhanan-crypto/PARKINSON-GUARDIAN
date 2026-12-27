create table public.pg_research_devices (
id text primary key check(id like 'PG-SIM-%'), owner_label text not null, battery numeric check(battery between 0 and 100), last_seen timestamptz, revoked boolean not null default false, synthetic boolean not null default true check(synthetic)
);
create table public.pg_research_events (
id text primary key, device_id text not null references public.pg_research_devices(id), owner_label text not null, captured_at timestamptz not null, pattern text not null check(pattern in ('routine_motion','oscillatory_pattern','low_motion','impact_pattern','unknown')), confidence numeric check(confidence between 0 and 1), quality text not null, model_version text not null, features jsonb not null, synthetic boolean not null default true check(synthetic), ack_by text, ack_at timestamptz, note text
);
create index pg_research_events_device_time on public.pg_research_events(device_id,captured_at desc);
create index pg_research_events_owner_time on public.pg_research_events(owner_label,captured_at desc);
create table public.pg_research_model_runs (version text primary key, metadata jsonb not null, synthetic boolean not null default true check(synthetic), created_at timestamptz not null default now());
alter table public.pg_research_devices enable row level security;
alter table public.pg_research_events enable row level security;
alter table public.pg_research_model_runs enable row level security;
revoke all on public.pg_research_devices, public.pg_research_events, public.pg_research_model_runs from anon, authenticated;
grant select,insert,update on public.pg_research_devices, public.pg_research_events, public.pg_research_model_runs to service_role;
