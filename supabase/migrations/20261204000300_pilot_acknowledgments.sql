create table verification.acknowledgments (
    id uuid primary key,
    run_id uuid not null,
    workspace_id uuid not null,
    operation_id uuid not null,
    finding_key varchar(160) not null,
    reason varchar(1200) not null check (length(trim(reason)) > 0),
    reviewer_id uuid not null references auth.users,
    created_at timestamptz not null,
    unique (run_id, finding_key),
    foreign key (run_id, workspace_id, operation_id)
        references verification.runs (id, workspace_id, operation_id)
);

alter table verification.acknowledgments enable row level security;

grant select, insert on verification.acknowledgments to verifret_runtime;

create policy own_acknowledgments on verification.acknowledgments for all to verifret_runtime
    using (workspace_id = (select verification.current_workspace()))
    with check (workspace_id = (select verification.current_workspace()) and reviewer_id = (select auth.uid()));
