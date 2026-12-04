create table verification.field_revisions (
    id uuid primary key,
    observation_id uuid not null,
    revision integer not null check (revision > 0),
    workspace_id uuid not null,
    operation_id uuid not null,
    document_id uuid not null,
    payload json not null,
    reviewer_id uuid not null references auth.users,
    created_at timestamptz not null,
    unique (observation_id, revision),
    foreign key (document_id, workspace_id, operation_id)
        references verification.documents (id, workspace_id, operation_id)
);

create table verification.equation_revisions (
    id uuid primary key,
    observation_id uuid not null,
    revision integer not null check (revision > 0),
    workspace_id uuid not null,
    operation_id uuid not null,
    document_id uuid not null,
    payload json not null,
    reviewer_id uuid not null references auth.users,
    created_at timestamptz not null,
    unique (observation_id, revision),
    foreign key (document_id, workspace_id, operation_id)
        references verification.documents (id, workspace_id, operation_id)
);

create table verification.runs (
    id uuid primary key,
    workspace_id uuid not null,
    operation_id uuid not null,
    snapshot json not null,
    findings json not null,
    reviewer_id uuid not null references auth.users,
    created_at timestamptz not null,
    unique (id, workspace_id, operation_id),
    foreign key (operation_id, workspace_id) references verification.operations (id, workspace_id)
);

create index on verification.field_revisions (workspace_id, operation_id, document_id);
create index on verification.equation_revisions (workspace_id, operation_id, document_id);
create index on verification.runs (workspace_id, operation_id, created_at);

alter table verification.field_revisions enable row level security;
alter table verification.equation_revisions enable row level security;
alter table verification.runs enable row level security;

grant select, insert on verification.field_revisions, verification.equation_revisions, verification.runs
    to verifret_runtime;

create policy own_field_revisions on verification.field_revisions for all to verifret_runtime
    using (workspace_id = (select verification.current_workspace()))
    with check (
        workspace_id = (select verification.current_workspace()) and reviewer_id = (select auth.uid())
    );
create policy own_equation_revisions on verification.equation_revisions for all to verifret_runtime
    using (workspace_id = (select verification.current_workspace()))
    with check (
        workspace_id = (select verification.current_workspace()) and reviewer_id = (select auth.uid())
    );
create policy own_runs on verification.runs for all to verifret_runtime
    using (workspace_id = (select verification.current_workspace()))
    with check (
        workspace_id = (select verification.current_workspace()) and reviewer_id = (select auth.uid())
    );
