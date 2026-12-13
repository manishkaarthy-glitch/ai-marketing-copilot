-- AI Marketing Copilot: Multi-tenant PostgreSQL schema, indexes, RLS, and Storage policies

create extension if not exists pgcrypto;

-- 1. Campaigns
create table if not exists public.campaigns (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
    brand_name text not null,
    title text not null,
    brief_markdown text not null default '',
    is_demo boolean not null default false,
    created_at timestamptz not null default now()
);
create index if not exists campaigns_user_id_idx on public.campaigns (user_id);

-- 2. Scopes (Markets / Audiences / Placements)
create table if not exists public.scopes (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
    campaign_id uuid not null references public.campaigns(id) on delete cascade,
    scope_code text not null,
    is_peer boolean not null default false,
    country text not null,
    region text,
    audience text not null,
    platform text not null,
    channel text not null,
    device text,
    os text,
    language text,
    age_band text,
    eligible integer check (eligible in (0, 1)),
    max_spend_usd double precision check (max_spend_usd is null or max_spend_usd >= 0),
    unique (campaign_id, scope_code)
);
create index if not exists scopes_user_id_idx on public.scopes (user_id);
create index if not exists scopes_campaign_id_idx on public.scopes (campaign_id);

-- 3. Ads (Client & Peer Creatives)
create table if not exists public.ads (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
    campaign_id uuid not null references public.campaigns(id) on delete cascade,
    ad_code text not null,
    ad_source text not null default 'campaign' check (ad_source in ('campaign', 'peer')),
    brand text not null,
    ad_copy text,
    cta text,
    media_paths text[] not null default '{}',
    unique (campaign_id, ad_code)
);
create index if not exists ads_user_id_idx on public.ads (user_id);
create index if not exists ads_campaign_id_idx on public.ads (campaign_id);

-- 4. Ad Limits (Time-varying Spend & Fulfillment Caps)
create table if not exists public.ad_limits (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
    campaign_id uuid not null references public.campaigns(id) on delete cascade,
    limit_code text not null,
    scope_code text not null,
    ad_code text not null,
    max_spend_usd double precision check (max_spend_usd is null or max_spend_usd >= 0),
    remaining_capacity integer check (remaining_capacity is null or remaining_capacity >= 0),
    effective_on text not null,
    reported_on text not null,
    reason text not null default '',
    unique (campaign_id, limit_code)
);
create index if not exists ad_limits_user_id_idx on public.ad_limits (user_id);
create index if not exists ad_limits_campaign_id_idx on public.ad_limits (campaign_id);

-- 5. Deliveries (Ad Spend, Impressions, Clicks)
create table if not exists public.deliveries (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
    campaign_id uuid not null references public.campaigns(id) on delete cascade,
    delivery_code text not null,
    scope_code text not null,
    ad_code text not null,
    delivery_date text not null,
    impressions integer not null default 0 check (impressions >= 0),
    clicks integer not null default 0 check (clicks >= 0),
    interactions integer check (interactions is null or interactions >= 0),
    video_starts integer check (video_starts is null or video_starts >= 0),
    spend_usd double precision not null default 0 check (spend_usd >= 0),
    unique (campaign_id, delivery_code)
);
create index if not exists deliveries_user_id_idx on public.deliveries (user_id);
create index if not exists deliveries_campaign_id_idx on public.deliveries (campaign_id);

-- 6. Outcome & Funnel Reports
create table if not exists public.outcome_reports (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
    campaign_id uuid not null references public.campaigns(id) on delete cascade,
    report_code text not null,
    delivery_code text not null,
    event text not null,
    stage text not null default 'outcome' check (stage in ('funnel', 'outcome')),
    count integer check (count is null or count >= 0),
    reported_on text not null,
    settles_on text,
    measurement_definition text,
    unique (campaign_id, report_code)
);
create index if not exists outcome_reports_user_id_idx on public.outcome_reports (user_id);
create index if not exists outcome_reports_campaign_id_idx on public.outcome_reports (campaign_id);

-- 7. Secondary Guardrail Reports
create table if not exists public.secondary_reports (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
    campaign_id uuid not null references public.campaigns(id) on delete cascade,
    report_code text not null,
    delivery_code text not null,
    metric text not null,
    numerator integer check (numerator is null or numerator >= 0),
    denominator integer check (denominator is null or denominator >= 0),
    window_days integer not null default 7 check (window_days >= 0),
    reported_on text not null,
    settles_on text,
    unique (campaign_id, report_code)
);
create index if not exists secondary_reports_user_id_idx on public.secondary_reports (user_id);
create index if not exists secondary_reports_campaign_id_idx on public.secondary_reports (campaign_id);

-- 8. Completed A/B Comparisons
create table if not exists public.ab_tests (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
    campaign_id uuid not null references public.campaigns(id) on delete cascade,
    comparison_code text not null,
    arm_code text not null,
    delivery_code text not null,
    assignment_method text not null default 'Randomized split',
    changed_element text not null,
    held_fixed text not null,
    reported_on text not null,
    unique (campaign_id, comparison_code, arm_code, delivery_code)
);
create index if not exists ab_tests_user_id_idx on public.ab_tests (user_id);
create index if not exists ab_tests_campaign_id_idx on public.ab_tests (campaign_id);

-- 9. Video Segment Metrics
create table if not exists public.video_segments (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
    campaign_id uuid not null references public.campaigns(id) on delete cascade,
    segment_code text not null,
    delivery_code text not null,
    segment_start_ms integer not null check (segment_start_ms >= 0),
    segment_end_ms integer not null check (segment_end_ms > segment_start_ms),
    playbacks_at_start integer not null check (playbacks_at_start >= 0),
    playbacks_at_end integer not null check (playbacks_at_end between 0 and playbacks_at_start),
    cta_clicks integer check (cta_clicks is null or cta_clicks >= 0),
    reported_on text not null,
    unique (campaign_id, segment_code)
);
create index if not exists video_segments_user_id_idx on public.video_segments (user_id);
create index if not exists video_segments_campaign_id_idx on public.video_segments (campaign_id);

-- 10. Saved AI Decision Runs
create table if not exists public.decision_runs (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
    campaign_id uuid not null references public.campaigns(id) on delete cascade,
    request_payload jsonb not null,
    plan_output jsonb not null,
    eval_summary jsonb not null,
    trace_payload jsonb not null,
    created_at timestamptz not null default now()
);
create index if not exists decision_runs_user_id_idx on public.decision_runs (user_id);
create index if not exists decision_runs_campaign_id_idx on public.decision_runs (campaign_id);

-- Enable Row Level Security & explicit grants for Data API
do $$
declare
    tbl text;
begin
    foreach tbl in array array[
        'campaigns', 'scopes', 'ads', 'ad_limits', 'deliveries',
        'outcome_reports', 'secondary_reports', 'ab_tests', 'video_segments', 'decision_runs'
    ]
    loop
        execute format('alter table public.%I enable row level security;', tbl);
        execute format('grant select, insert, update, delete on public.%I to authenticated;', tbl);

        execute format(
            'create policy %I_select_own on public.%I for select to authenticated using ((select auth.uid()) = user_id);',
            tbl, tbl
        );
        execute format(
            'create policy %I_insert_own on public.%I for insert to authenticated with check ((select auth.uid()) = user_id);',
            tbl, tbl
        );
        execute format(
            'create policy %I_update_own on public.%I for update to authenticated using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);',
            tbl, tbl
        );
        execute format(
            'create policy %I_delete_own on public.%I for delete to authenticated using ((select auth.uid()) = user_id);',
            tbl, tbl
        );
    end loop;
end $$;

-- Private Storage bucket for uploaded .jpg / .mp4 creatives
insert into storage.buckets (id, name, public)
values ('ad-media', 'ad-media', false)
on conflict (id) do nothing;

create policy "ad_media_select_own" on storage.objects
    for select to authenticated
    using (bucket_id = 'ad-media' and (storage.foldername(name))[1] = (select auth.uid())::text);

create policy "ad_media_insert_own" on storage.objects
    for insert to authenticated
    with check (bucket_id = 'ad-media' and (storage.foldername(name))[1] = (select auth.uid())::text);

create policy "ad_media_update_own" on storage.objects
    for update to authenticated
    using (bucket_id = 'ad-media' and (storage.foldername(name))[1] = (select auth.uid())::text)
    with check (bucket_id = 'ad-media' and (storage.foldername(name))[1] = (select auth.uid())::text);

create policy "ad_media_delete_own" on storage.objects
    for delete to authenticated
    using (bucket_id = 'ad-media' and (storage.foldername(name))[1] = (select auth.uid())::text);
