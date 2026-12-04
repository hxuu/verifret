create table verification.reports (
    id uuid primary key,
    workspace_id uuid not null,
    operation_id uuid not null,
    run_id uuid not null,
    acknowledgments_digest varchar(64) not null,
    sha256 varchar(64) not null,
    pdf bytea not null,
    created_at timestamptz not null,
    unique (id, workspace_id, operation_id, sha256),
    unique (run_id, acknowledgments_digest),
    foreign key (run_id, workspace_id, operation_id) references verification.runs (id, workspace_id, operation_id)
);

create table verification.report_approvals (
    report_id uuid primary key,
    workspace_id uuid not null,
    operation_id uuid not null,
    sha256 varchar(64) not null,
    reviewer_id uuid not null references auth.users,
    approved_at timestamptz not null,
    foreign key (report_id, workspace_id, operation_id, sha256)
        references verification.reports (id, workspace_id, operation_id, sha256)
);

alter table verification.reports enable row level security;
alter table verification.report_approvals enable row level security;

grant select, insert on verification.reports, verification.report_approvals to verifret_runtime;

create policy own_reports on verification.reports for all to verifret_runtime
    using (workspace_id = (select verification.current_workspace()))
    with check (workspace_id = (select verification.current_workspace()));

create policy own_report_approvals on verification.report_approvals for all to verifret_runtime
    using (workspace_id = (select verification.current_workspace()))
    with check (
        workspace_id = (select verification.current_workspace()) and reviewer_id = (select auth.uid())
    );
