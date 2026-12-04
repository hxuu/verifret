create schema verification;

create role verifret_runtime nologin noinherit;
grant verifret_runtime to postgres;
grant usage on schema verification to verifret_runtime, authenticated;
grant usage on schema auth to verifret_runtime;
grant execute on function auth.uid() to verifret_runtime;

create table verification.workspaces (
    id uuid primary key default gen_random_uuid(),
    reviewer_id uuid not null unique references auth.users on delete cascade
);

create table verification.operations (
    id uuid primary key,
    workspace_id uuid not null references verification.workspaces,
    title varchar(160) not null,
    company varchar(160) not null,
    created_at timestamptz not null,
    unique (id, workspace_id)
);

create table verification.documents (
    id uuid primary key,
    operation_id uuid not null,
    workspace_id uuid not null,
    series_id uuid not null,
    version integer not null check (version > 0),
    origin varchar(8) not null check (origin in ('exporter', 'importer')),
    document_type varchar(24) not null
        check (document_type in ('domiciliation', 'bill_of_lading', 'commercial_invoice', 'packing_list', 'other')),
    status varchar(5) check (status in ('draft', 'final')),
    filename varchar(240) not null,
    format varchar(4) not null check (format in ('pdf', 'xlsx', 'jpeg', 'png')),
    digest varchar(64) not null,
    preview json not null,
    created_at timestamptz not null,
    unique (id, workspace_id, operation_id),
    unique (series_id, version),
    foreign key (operation_id, workspace_id) references verification.operations (id, workspace_id),
    check (document_type <> 'bill_of_lading' or status is not null)
);

create index on verification.operations (workspace_id, created_at);
create index on verification.documents (workspace_id, operation_id);

alter table verification.workspaces enable row level security;
alter table verification.operations enable row level security;
alter table verification.documents enable row level security;

-- Storage policies can resolve membership without granting the browser any table access.
create function verification.current_workspace() returns uuid
language sql stable security definer set search_path = ''
as $$
    select id from verification.workspaces where reviewer_id = (select auth.uid())
$$;
revoke all on function verification.current_workspace() from public;
grant execute on function verification.current_workspace() to verifret_runtime, authenticated;

grant select on verification.workspaces to verifret_runtime;
grant select, insert on verification.operations, verification.documents to verifret_runtime;
-- PostgreSQL requires UPDATE on a column to take an operation row lock.
grant update (id) on verification.operations to verifret_runtime;
create policy own_workspace on verification.workspaces for select to verifret_runtime
    using (reviewer_id = (select auth.uid()));
create policy own_operations on verification.operations for all to verifret_runtime
    using (workspace_id = (select verification.current_workspace()))
    with check (workspace_id = (select verification.current_workspace()));
create policy own_documents on verification.documents for all to verifret_runtime
    using (workspace_id = (select verification.current_workspace()))
    with check (workspace_id = (select verification.current_workspace()));

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('verification-originals', 'verification-originals', false, 10485760, array['application/octet-stream']);

create policy own_originals_read on storage.objects for select to authenticated
    using (
        bucket_id = 'verification-originals'
        and (storage.foldername(name))[1] = (select verification.current_workspace())::text
    );

create policy own_originals_write on storage.objects for insert to authenticated
    with check (
        bucket_id = 'verification-originals'
        and (storage.foldername(name))[1] = (select verification.current_workspace())::text
    );
