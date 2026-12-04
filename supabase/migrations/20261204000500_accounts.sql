-- Accounts: self-service sign-up, profiles, roles, an admin console, sensitive
-- terms kept away from the AI reader, and archiving for shipment files.

-- ---------------------------------------------------------------- profiles
create table verification.profiles (
    user_id uuid primary key references auth.users on delete cascade,
    email varchar(320) not null default '',
    full_name varchar(120) not null default '',
    company varchar(160) not null default '',
    role varchar(8) not null default 'reviewer' check (role in ('reviewer', 'admin')),
    status varchar(9) not null default 'active' check (status in ('active', 'suspended')),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);
create index on verification.profiles (role, status);

create function verification.is_admin() returns boolean
language sql stable security definer set search_path = ''
as $$
    select exists (
        select 1 from verification.profiles
        where user_id = (select auth.uid()) and role = 'admin' and status = 'active'
    )
$$;
revoke all on function verification.is_admin() from public;
grant execute on function verification.is_admin() to verifret_runtime, authenticated;

-- Role and status changes: only an active admin, never on their own account,
-- and never removing the last active admin.
-- Security invoker on purpose: current_user is the caller (verifret_runtime for
-- the API, postgres for the SQL editor and the security-definer helpers below).
create function verification.guard_profile_change() returns trigger
language plpgsql security invoker set search_path = ''
as $$
begin
    if new.user_id is distinct from old.user_id or new.email is distinct from old.email
       or new.created_at is distinct from old.created_at then
        if current_user not in ('postgres', 'supabase_admin', 'supabase_auth_admin', 'service_role') then
            raise exception 'Account identity cannot be changed' using errcode = '42501';
        end if;
    end if;
    if new.role is distinct from old.role or new.status is distinct from old.status then
        if current_user not in ('postgres', 'supabase_admin', 'supabase_auth_admin', 'service_role') then
            if not verification.is_admin() then
                raise exception 'Only an administrator can change roles or access' using errcode = '42501';
            end if;
            if old.user_id = (select auth.uid()) then
                raise exception 'Administrators cannot change their own role or access' using errcode = '42501';
            end if;
        end if;
        if old.role = 'admin' and old.status = 'active' and (new.role <> 'admin' or new.status <> 'active')
           and (select count(*) from verification.profiles
                where role = 'admin' and status = 'active' and user_id <> old.user_id) = 0 then
            raise exception 'Keep at least one active administrator' using errcode = '23514';
        end if;
    end if;
    new.updated_at := now();
    return new;
end
$$;
create trigger guard_profile_change before update on verification.profiles
    for each row execute function verification.guard_profile_change();

alter table verification.profiles enable row level security;
grant select on verification.profiles to verifret_runtime;
grant update (full_name, company, role, status, updated_at) on verification.profiles to verifret_runtime;
create policy read_profiles on verification.profiles for select to verifret_runtime
    using (user_id = (select auth.uid()) or (select verification.is_admin()));
create policy update_profiles on verification.profiles for update to verifret_runtime
    using (user_id = (select auth.uid()) or (select verification.is_admin()))
    with check (user_id = (select auth.uid()) or (select verification.is_admin()));

-- ---------------------------------------- sign-up creates profile + workspace
create function verification.handle_new_user() returns trigger
language plpgsql security definer set search_path = ''
as $$
begin
    insert into verification.profiles (user_id, email, full_name, company)
    values (
        new.id,
        left(coalesce(new.email, ''), 320),
        left(btrim(coalesce(new.raw_user_meta_data ->> 'full_name', '')), 120),
        left(btrim(coalesce(new.raw_user_meta_data ->> 'company', '')), 160)
    )
    on conflict (user_id) do nothing;
    insert into verification.workspaces (reviewer_id) values (new.id)
    on conflict (reviewer_id) do nothing;
    return new;
end
$$;
create trigger verification_new_user after insert on auth.users
    for each row execute function verification.handle_new_user();

create function verification.sync_user_email() returns trigger
language plpgsql security definer set search_path = ''
as $$
begin
    update verification.profiles set email = left(coalesce(new.email, ''), 320) where user_id = new.id;
    return new;
end
$$;
create trigger verification_user_email after update of email on auth.users
    for each row when (new.email is distinct from old.email)
    execute function verification.sync_user_email();

-- Accounts that existed before this migration keep working.
insert into verification.profiles (user_id, email, full_name, company)
select id, left(coalesce(email, ''), 320),
       left(btrim(coalesce(raw_user_meta_data ->> 'full_name', '')), 120),
       left(btrim(coalesce(raw_user_meta_data ->> 'company', '')), 160)
from auth.users
on conflict (user_id) do nothing;
insert into verification.workspaces (reviewer_id)
select id from auth.users on conflict (reviewer_id) do nothing;

-- ------------------------------------------------------- admin read model
create function verification.admin_accounts()
returns table (
    user_id uuid, email varchar, full_name varchar, company varchar, role varchar, status varchar,
    created_at timestamptz, last_sign_in_at timestamptz, email_confirmed boolean,
    operations bigint, documents bigint, reports bigint
)
language plpgsql stable security definer set search_path = ''
as $$
begin
    if not verification.is_admin() then
        raise exception 'Administrator access is required' using errcode = '42501';
    end if;
    return query
    select p.user_id, p.email, p.full_name, p.company, p.role, p.status, p.created_at,
           u.last_sign_in_at, u.email_confirmed_at is not null,
           (select count(*) from verification.operations o where o.workspace_id = w.id),
           (select count(*) from verification.documents d where d.workspace_id = w.id),
           (select count(*) from verification.reports r where r.workspace_id = w.id)
    from verification.profiles p
    join auth.users u on u.id = p.user_id
    left join verification.workspaces w on w.reviewer_id = p.user_id
    order by p.created_at desc;
end
$$;
revoke all on function verification.admin_accounts() from public;
grant execute on function verification.admin_accounts() to verifret_runtime;

-- Bootstrap an administrator from the SQL editor (never exposed to the API).
-- Creates the auth account when it does not exist, confirms its email, and
-- promotes it. Run once, then change the password from the app.
create function verification.create_admin(admin_email text, admin_password text, admin_name text default '')
returns uuid
language plpgsql security definer set search_path = ''
as $$
declare
    account uuid;
begin
    if length(coalesce(admin_password, '')) < 10 then
        raise exception 'Use a password of at least 10 characters';
    end if;
    select id into account from auth.users where lower(email) = lower(admin_email);
    if account is null then
        account := gen_random_uuid();
        insert into auth.users (
            instance_id, id, aud, role, email, encrypted_password, email_confirmed_at,
            raw_app_meta_data, raw_user_meta_data, created_at, updated_at,
            confirmation_token, recovery_token, email_change_token_new, email_change
        ) values (
            '00000000-0000-0000-0000-000000000000', account, 'authenticated', 'authenticated',
            lower(admin_email), extensions.crypt(admin_password, extensions.gen_salt('bf')), now(),
            '{"provider":"email","providers":["email"]}'::jsonb,
            jsonb_build_object('full_name', coalesce(admin_name, '')), now(), now(), '', '', '', ''
        );
        insert into auth.identities (id, user_id, provider_id, identity_data, provider, last_sign_in_at, created_at, updated_at)
        values (
            gen_random_uuid(), account, account::text,
            jsonb_build_object('sub', account::text, 'email', lower(admin_email), 'email_verified', true),
            'email', now(), now(), now()
        );
    end if;
    update verification.profiles set role = 'admin', status = 'active' where user_id = account;
    return account;
end
$$;
revoke all on function verification.create_admin(text, text, text) from public, authenticated, anon;

-- ------------------------------------------- sensitive terms (AI redaction)
create table verification.redaction_terms (
    id uuid primary key,
    workspace_id uuid not null references verification.workspaces on delete cascade,
    term varchar(120) not null check (length(btrim(term)) > 1),
    created_at timestamptz not null default now()
);
create unique index redaction_terms_unique on verification.redaction_terms (workspace_id, lower(term));
alter table verification.redaction_terms enable row level security;
grant select, insert, delete on verification.redaction_terms to verifret_runtime;
grant update (term) on verification.redaction_terms to verifret_runtime;
create policy own_redaction_terms on verification.redaction_terms for all to verifret_runtime
    using (workspace_id = (select verification.current_workspace()))
    with check (workspace_id = (select verification.current_workspace()));

-- ------------------------------------------ rename + archive shipment files
alter table verification.operations add column archived_at timestamptz;
alter table verification.documents add column archived_at timestamptz;
grant update (title, company, archived_at) on verification.operations to verifret_runtime;
grant update (archived_at) on verification.documents to verifret_runtime;
