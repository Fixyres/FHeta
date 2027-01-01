create table if not exists meta (
    key text primary key,
    value bigint not null default 0
);

create table if not exists modules (
    id text primary key check (id ~ '^[a-z2-7]{12}$'),
    repo text not null,
    path text not null,
    name text not null,
    author text,
    version text,
    description jsonb not null default '{}',
    commands jsonb not null default '[]',
    placeholders jsonb not null default '[]',
    icon text,
    banner text,
    banner_width integer,
    banner_height integer,
    banner_checked_at timestamptz,
    tags text,
    platform text not null check (platform in ('heroku', 'ataraxia', 'ethene', 'hikka', 'mcub', 'hotaru')),
    official boolean not null default false,
    revision text not null,
    hint text,
    likes integer not null default 0 check (likes >= 0),
    dislikes integer not null default 0 check (dislikes >= 0),
    removed boolean not null default false,
    created_at timestamptz not null,
    updated_at timestamptz not null,
    unique (repo, path)
);
create index if not exists modules_active on modules (platform) where not removed;
alter table modules drop constraint if exists modules_platform_check;
alter table modules add constraint modules_platform_check check (platform in ('heroku', 'ataraxia', 'ethene', 'hikka', 'mcub', 'hotaru'));
alter table modules add column if not exists banner_width integer;
alter table modules add column if not exists banner_height integer;
alter table modules add column if not exists banner_checked_at timestamptz;

create table if not exists revisions (
    module_id text not null references modules (id) on delete cascade,
    sha256 text not null check (sha256 ~ '^[0-9a-f]{64}$'),
    source text not null,
    package bytea,
    created_at timestamptz not null,
    primary key (module_id, sha256)
);
alter table revisions add column if not exists package bytea;
create index if not exists revisions_history on revisions (module_id, created_at desc);

create table if not exists embeddings (
    module_id text primary key references modules (id) on delete cascade,
    text_hash text not null,
    model text not null,
    vector bytea not null
);

create table if not exists users (
    uid bytea primary key check (length(uid) = 32),
    tg_id bytea not null,
    lang text,
    token bytea,
    token_hash bytea unique check (length(token_hash) = 32),
    banned_at timestamptz,
    ban_reason bytea,
    name text,
    username text,
    photo text,
    connected_at timestamptz,
    platform text check (platform in ('heroku', 'ataraxia', 'ethene', 'hikka', 'mcub', 'hotaru')),
    userbot_prefix text,
    userbot_bot text,
    photo_id text,
    profile_at timestamptz,
    profile_tried_at timestamptz,
    created_at timestamptz not null default now()
);
alter table users add column if not exists name text;
alter table users add column if not exists username text;
alter table users add column if not exists photo text;
alter table users add column if not exists connected_at timestamptz;
alter table users add column if not exists platform text check (platform in ('heroku', 'ataraxia', 'ethene', 'hikka', 'mcub', 'hotaru'));
alter table users drop constraint if exists users_platform_check;
alter table users add constraint users_platform_check check (platform in ('heroku', 'ataraxia', 'ethene', 'hikka', 'mcub', 'hotaru'));
alter table users add column if not exists userbot_prefix text;
alter table users drop column if exists accepts_installs;
alter table users add column if not exists userbot_bot text;
alter table users add column if not exists photo_id text;
alter table users add column if not exists profile_at timestamptz;
alter table users add column if not exists profile_tried_at timestamptz;
create index if not exists users_username on users (lower(username));
create index if not exists users_profile_queue on users (profile_tried_at nulls first);

create table if not exists write_limits (
    uid bytea not null references users (uid) on delete cascade,
    action text not null check (action in ('collection', 'comment')),
    available_at timestamptz,
    recent timestamptz[] not null default '{}',
    strikes integer not null default 0,
    primary key (uid, action)
);

create table if not exists user_photos (
    uid bytea primary key references users (uid) on delete cascade,
    etag text not null check (etag ~ '^[0-9a-f]{16}$'),
    data bytea not null
);
create index if not exists user_photos_etag on user_photos (etag);

create table if not exists handle_photos (
    username text primary key,
    etag text not null check (etag ~ '^[0-9a-f]{16}$'),
    data bytea not null
);
create index if not exists handle_photos_etag on handle_photos (etag);

create table if not exists votes (
    module_id text not null references modules (id) on delete cascade,
    uid bytea not null references users (uid) on delete cascade,
    value smallint not null check (value in (1, -1)),
    at timestamptz not null default now(),
    primary key (module_id, uid)
);
create index if not exists votes_by_user on votes (uid);

create table if not exists usage (
    uid bytea primary key references users (uid) on delete cascade,
    minute_start timestamptz,
    minute_count integer not null default 0,
    day_start timestamptz,
    day_count integer not null default 0,
    week_start timestamptz,
    week_count integer not null default 0
);

create table if not exists repos (
    name text primary key check (name ~ '^([A-Za-z0-9-]{1,39}|[a-z0-9-]+(\.[a-z0-9-]+)+/[A-Za-z0-9._-]{1,39})/[A-Za-z0-9._-]{1,100}$'),
    enabled boolean not null default true,
    official boolean not null default false,
    branch text,
    files integer,
    crawled_at timestamptz
);
alter table repos drop constraint if exists repos_name_check;
alter table repos add constraint repos_name_check
    check (name ~ '^([A-Za-z0-9-]{1,39}|[a-z0-9-]+(\.[a-z0-9-]+)+/[A-Za-z0-9._-]{1,39})/[A-Za-z0-9._-]{1,100}$');

create table if not exists moderation (
    id bigint generated always as identity primary key,
    kind text not null check (kind in ('new', 'update', 'remove', 'submission')),
    repo text not null,
    path text not null,
    sha256 text not null,
    source bytea,
    official boolean not null default false,
    url text,
    submitter bytea,
    reason text,
    status text not null default 'pending' check (status in ('pending', 'deciding', 'accepted', 'rejected')),
    posted boolean not null default false,
    admin_message_id bigint,
    decided_by bigint,
    decided_at timestamptz,
    created_at timestamptz not null default now(),
    unique (repo, path, sha256)
);
alter table moderation add column if not exists reason text;
alter table moderation add column if not exists name text;
alter table moderation add column if not exists author text;
create unique index if not exists moderation_open on moderation (repo, path) where status in ('pending', 'deciding');
create index if not exists moderation_queue on moderation (created_at) where status = 'pending' and not posted;

create table if not exists rejected (
    sha256 text primary key,
    created_at timestamptz not null default now()
);

create table if not exists events (
    id bigint generated always as identity primary key,
    kind text not null check (kind in ('added', 'updated', 'removed')),
    module_id text not null,
    revision text,
    previous text,
    attempts integer not null default 0,
    done boolean not null default false,
    created_at timestamptz not null default now(),
    done_at timestamptz
);
create index if not exists events_queue on events (created_at) where not done;
create index if not exists events_history on events (module_id, revision, id desc) where kind in ('added', 'updated');

create or replace view revision_history as
select r.module_id, r.sha256, coalesce(e.created_at, r.created_at) as created_at,
       m.revision = r.sha256 as is_current,
       case when e.kind = 'updated' then e.previous
            when e.kind is null then lag(r.sha256) over (partition by r.module_id order by r.created_at, r.sha256)
       end as previous
from revisions r
join modules m on m.id = r.module_id and not m.removed
left join lateral (
    select kind, previous, created_at from events
    where module_id = r.module_id and revision = r.sha256 and kind in ('added', 'updated')
    order by id desc limit 1
) e on true;

delete from events where kind not in ('added', 'updated', 'removed');
alter table events drop column if exists recipient;
alter table events drop constraint if exists events_kind_check;
alter table events add constraint events_kind_check check (kind in ('added', 'updated', 'removed'));

create table if not exists attachments (
    chat_id bigint not null,
    message_id bigint not null,
    module_id text not null references modules (id) on delete cascade,
    install boolean not null,
    votes boolean not null,
    links boolean not null default false,
    diff boolean not null default false,
    at timestamptz not null default now(),
    primary key (chat_id, message_id)
);
create index if not exists attachments_by_module on attachments (module_id) where votes;
alter table attachments add column if not exists extra jsonb not null default '[]';

create table if not exists dirty_votes (
    module_id text primary key references modules (id) on delete cascade
);

create table if not exists comments (
    id bigint generated always as identity primary key,
    module_id text not null references modules (id) on delete cascade,
    uid bytea not null references users (uid) on delete cascade,
    parent_id bigint references comments (id) on delete cascade,
    root_id bigint references comments (id) on delete cascade,
    body text not null check (length(body) between 1 and 2000),
    likes integer not null default 0 check (likes >= 0),
    dislikes integer not null default 0 check (dislikes >= 0),
    deleted boolean not null default false,
    created_at timestamptz not null default now(),
    edited_at timestamptz
);
alter table write_limits add column if not exists regular_full_at timestamptz;
alter table write_limits add column if not exists total_full_at timestamptz;
alter table write_limits add column if not exists comment_history jsonb not null default '[]';
alter table comments add column if not exists edit_count integer not null default 0;
create index if not exists comments_by_root on comments (root_id, created_at) where root_id is not null;
create index if not exists comments_by_user on comments (uid);

create table if not exists comment_votes (
    comment_id bigint not null references comments (id) on delete cascade,
    uid bytea not null references users (uid) on delete cascade,
    value smallint not null check (value in (1, -1)),
    at timestamptz not null default now(),
    primary key (comment_id, uid)
);

create table if not exists collections (
    id text primary key check (id ~ '^[a-z2-7]{10}$'),
    uid bytea not null references users (uid) on delete cascade,
    name text not null check (length(name) between 1 and 64),
    description text not null default '' check (length(description) <= 500),
    public boolean not null default true,
    likes integer not null default 0 check (likes >= 0),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);
create index if not exists collections_by_user on collections (uid, updated_at desc);
create index if not exists collections_popular on collections (likes desc, updated_at desc) where public;

create table if not exists collection_items (
    collection_id text not null references collections (id) on delete cascade,
    module_id text not null references modules (id) on delete cascade,
    position integer not null,
    added_at timestamptz not null default now(),
    primary key (collection_id, module_id)
);

alter table collections add column if not exists dislikes integer not null default 0 check (dislikes >= 0);
alter table collections add column if not exists descriptions jsonb not null default '{}'
    check (jsonb_typeof(descriptions) = 'object');

create table if not exists collection_votes (
    collection_id text not null references collections (id) on delete cascade,
    uid bytea not null references users (uid) on delete cascade,
    value smallint not null check (value in (1, -1)),
    at timestamptz not null default now(),
    primary key (collection_id, uid)
);
do $$
begin
    if to_regclass('collection_likes') is not null then
        insert into collection_votes (collection_id, uid, value, at)
        select collection_id, uid, 1, at from collection_likes on conflict do nothing;
        drop table collection_likes;
    end if;
end $$;

alter table comments add column if not exists collection_id text references collections (id) on delete cascade;
alter table comments alter column module_id drop not null;
alter table comments add column if not exists target text generated always as (coalesce(module_id, collection_id)) stored;
alter table comments drop constraint if exists comments_target_check;
alter table comments add constraint comments_target_check check (num_nonnulls(module_id, collection_id) = 1);
drop index if exists comments_by_module;
create index if not exists comments_by_target on comments (target, created_at) where root_id is null;
create index if not exists comments_live_by_target on comments (target) where not deleted;

create table if not exists collection_posts (
    collection_id text primary key,
    pending text check (pending in ('added', 'updated', 'removed')),
    announced boolean not null default false,
    name text not null,
    owner text not null,
    attempts integer not null default 0,
    queued_at timestamptz not null default now()
);
create index if not exists collection_posts_queue on collection_posts (queued_at) where pending is not null;

create table if not exists collection_avatars (
    collection_id text primary key references collections (id) on delete cascade,
    data bytea not null,
    mime text not null check (mime in ('image/jpeg', 'image/png')),
    etag text not null,
    updated_at timestamptz not null default now()
);

create table if not exists collection_events (
    id bigint generated always as identity primary key,
    collection_id text not null references collections (id) on delete cascade,
    kind text not null check (kind in ('created', 'renamed', 'described', 'avatar_set', 'avatar_removed',
        'public', 'private', 'module_added', 'module_removed')),
    module_id text references modules (id) on delete set null,
    detail text,
    at timestamptz not null default now()
);
create index if not exists collection_events_history on collection_events (collection_id, at desc);
insert into collection_events (collection_id, kind, module_id, detail, at)
select c.id, 'created', null, c.name, c.created_at from collections c
where not exists (select 1 from collection_events e where e.collection_id = c.id)
union all
select i.collection_id, 'module_added', i.module_id, m.name, i.added_at
from collection_items i join modules m on m.id = i.module_id join collections c on c.id = i.collection_id
where i.added_at > c.created_at and not exists (select 1 from collection_events e where e.collection_id = i.collection_id);

create table if not exists installs (
    id bigint generated always as identity primary key,
    uid bytea not null references users (uid) on delete cascade,
    module_id text not null references modules (id) on delete cascade,
    revision text not null,
    via text not null check (via in ('app', 'bot', 'module')),
    action text not null default 'install' check (action in ('install', 'uninstall')),
    status text not null default 'queued' check (status in ('queued', 'sent', 'installed', 'removed', 'failed')),
    detail text,
    created_at timestamptz not null default now(),
    done_at timestamptz
);
alter table installs add column if not exists action text not null default 'install' check (action in ('install', 'uninstall'));
alter table installs drop constraint if exists installs_status_check;
alter table installs add constraint installs_status_check check (status in ('queued', 'sent', 'installed', 'removed', 'failed'));
create index if not exists installs_queue on installs (uid, created_at) where status = 'queued';
create index if not exists installs_stats on installs (module_id, created_at) where status = 'installed';
alter table installs add column if not exists collection_id text references collections (id) on delete set null;
create index if not exists installs_by_collection on installs (collection_id, created_at) where collection_id is not null and status = 'installed';
alter table installs add column if not exists userbot text;

create table if not exists userbots (
    uid bytea not null references users (uid) on delete cascade,
    id text not null,
    platform text not null check (platform in ('heroku', 'ataraxia', 'ethene', 'hikka', 'mcub', 'hotaru')),
    accepts_installs boolean not null,
    connected_at timestamptz not null default now(),
    primary key (uid, id)
);
alter table userbots drop constraint if exists userbots_platform_check;
alter table userbots add constraint userbots_platform_check
    check (platform in ('heroku', 'ataraxia', 'ethene', 'hikka', 'mcub', 'hotaru'));

create table if not exists user_modules (
    uid bytea not null references users (uid) on delete cascade,
    userbot text not null default '',
    module_id text not null references modules (id) on delete cascade,
    synced_at timestamptz not null default now(),
    revision text,
    primary key (uid, userbot, module_id)
);
alter table user_modules add column if not exists userbot text not null default '';
do $$
begin
    if not exists (
        select 1 from pg_index i join pg_attribute a on a.attrelid = i.indrelid and a.attnum = any(i.indkey)
        where i.indrelid = 'user_modules'::regclass and i.indisprimary and a.attname = 'userbot'
    ) then
        alter table user_modules drop constraint user_modules_pkey;
        alter table user_modules add primary key (uid, userbot, module_id);
    end if;
end
$$;

create or replace function notify_install() returns trigger language plpgsql as $$
begin
    perform pg_notify('installs', encode(new.uid, 'hex'));
    return new;
end $$;
drop trigger if exists installs_notify on installs;
create trigger installs_notify after insert on installs for each row when (new.status = 'queued') execute function notify_install();

create table if not exists module_views (
    module_id text not null references modules (id) on delete cascade,
    day date not null,
    views integer not null default 0,
    primary key (module_id, day)
);

create index if not exists modules_by_repo on modules (lower(repo));

create table if not exists repo_binds (
    id bigint generated always as identity primary key,
    uid bytea not null references users (uid) on delete cascade,
    repo text not null check (repo ~ '^([A-Za-z0-9-]{1,39}|[a-z0-9-]+(\.[a-z0-9-]+)+/[A-Za-z0-9._-]{1,39})/[A-Za-z0-9._-]{1,100}$'),
    status text not null default 'pending'
        check (status in ('pending', 'approved', 'rejected', 'cancelled', 'replaced', 'revoked', 'unlinked', 'shared')),
    decided_by bigint,
    decided_at timestamptz,
    ended_at timestamptz,
    notified boolean not null default false,
    settled boolean not null default false,
    admin_messages jsonb not null default '[]',
    created_at timestamptz not null default now()
);
alter table repo_binds drop constraint if exists repo_binds_repo_check;
alter table repo_binds add constraint repo_binds_repo_check
    check (repo ~ '^([A-Za-z0-9-]{1,39}|[a-z0-9-]+(\.[a-z0-9-]+)+/[A-Za-z0-9._-]{1,39})/[A-Za-z0-9._-]{1,100}$');
alter table repo_binds drop constraint if exists repo_binds_status_check;
alter table repo_binds add constraint repo_binds_status_check
    check (status in ('pending', 'approved', 'rejected', 'cancelled', 'replaced', 'revoked', 'unlinked', 'shared'));
create unique index if not exists repo_binds_owner on repo_binds (lower(repo)) where status = 'approved';
create unique index if not exists repo_binds_current on repo_binds (uid) where status = 'approved';
create unique index if not exists repo_binds_pending on repo_binds (uid) where status = 'pending';
create index if not exists repo_binds_by_user on repo_binds (uid, created_at desc);
create index if not exists repo_binds_by_repo on repo_binds (lower(repo), created_at desc);
create index if not exists repo_binds_queue on repo_binds (created_at) where not settled;

alter table repo_binds add column if not exists owner_bind_id bigint references repo_binds(id) on delete cascade;
create unique index if not exists repo_binds_shared on repo_binds (uid, lower(repo)) where status = 'shared';
create index if not exists repo_binds_team on repo_binds (owner_bind_id) where status = 'shared';

create or replace function close_repo_team() returns trigger language plpgsql as $$
begin
    update repo_binds set status = 'unlinked', ended_at = now()
    where owner_bind_id = old.id and status = 'shared';
    return new;
end;
$$;

create or replace trigger close_repo_team after update of status on repo_binds
    for each row when (old.status = 'approved' and new.status <> 'approved')
    execute function close_repo_team();

drop view if exists collection_view;
create view collection_view as
select c.*, u.name owner_name, u.username owner_username, u.photo owner_photo, b.repo owner_repo,
    u.banned_at is not null owner_banned,
    (select count(*) from collection_items i join modules m on m.id = i.module_id
     where i.collection_id = c.id and not m.removed) size,
    a.mime avatar_mime, a.etag avatar_etag
from collections c join users u on u.uid = c.uid left join collection_avatars a on a.collection_id = c.id
left join repo_binds b on b.uid = c.uid and b.status = 'approved';

drop view if exists comment_view;
create view comment_view as
select c.*, u.name author_name, u.username author_username, u.photo author_photo, b.repo author_repo,
    u.banned_at is not null author_banned
from comments c join users u on u.uid = c.uid
left join repo_binds b on b.uid = c.uid and b.status = 'approved';

create table if not exists telegram_handles (
    username text primary key check (username ~ '^[a-z][a-z0-9_]{3,31}$'),
    kind text check (kind in ('user', 'bot', 'channel', 'group', 'none')),
    name text,
    photo text,
    checked_at timestamptz,
    tried_at timestamptz not null default now()
);

create or replace function author_handles(author text) returns setof text language sql immutable rows 3 as $$
    select lower(m[1]) from regexp_matches(coalesce(author, ''),
        '(?:^|[^A-Za-z0-9_.])(?:@|t\.me/)([A-Za-z][A-Za-z0-9_]{3,31})(?![A-Za-z0-9_])', 'g') m
$$;

create table if not exists notifications (
    id bigint generated always as identity primary key,
    uid bytea not null references users (uid) on delete cascade,
    kind text not null check (kind in (
        'comment_reply', 'module_accepted', 'module_rejected', 'module_deleted', 'comment_deleted', 'collection_deleted'
    )),
    actor bytea references users (uid) on delete cascade,
    comment_id bigint references comments (id) on delete cascade,
    review_id bigint references moderation (id) on delete cascade,
    module_id text references modules (id) on delete cascade,
    details jsonb not null default '{}',
    attempts integer not null default 0,
    created_at timestamptz not null default now()
);
alter table notifications add column if not exists module_id text references modules (id) on delete cascade;
alter table notifications add column if not exists details jsonb not null default '{}';
alter table notifications drop constraint if exists notifications_kind_check;
alter table notifications add constraint notifications_kind_check
    check (kind in (
        'comment_reply', 'module_accepted', 'module_rejected', 'module_deleted', 'comment_deleted', 'collection_deleted'
    ));
create index if not exists notifications_queue on notifications (created_at);

insert into meta (key, value) values ('catalog', 0) on conflict do nothing;

create table if not exists admin_log (
    id bigint generated always as identity primary key,
    actor bigint,
    action text not null,
    target text,
    details jsonb not null default '{}',
    notified boolean not null default false,
    at timestamptz not null default now()
);
create index if not exists admin_log_feed on admin_log (id desc);
create index if not exists admin_log_queue on admin_log (id) where not notified;

create table if not exists admin_keys (
    id bigint generated always as identity primary key,
    admin_id bigint not null,
    public_key text not null unique check (public_key ~ '^[A-Za-z0-9_-]{43}$'),
    created_at timestamptz not null default now(),
    revoked_at timestamptz
);
create unique index if not exists admin_keys_active on admin_keys (admin_id) where revoked_at is null;

create table if not exists signatures (
    id bigint generated always as identity primary key,
    review_id bigint not null references moderation (id) on delete cascade,
    admin_id bigint not null,
    key_id bigint not null references admin_keys (id),
    module_id text not null,
    sha256 text not null,
    verdict text not null check (verdict in ('accept', 'reject')),
    reason text check (length(reason) <= 500),
    payload text not null,
    signature text not null,
    at timestamptz not null default now(),
    unique (review_id, admin_id)
);
create index if not exists signatures_by_revision on signatures (module_id, sha256) where verdict = 'accept';

create table if not exists sign_requests (
    review_id bigint not null references moderation (id) on delete cascade,
    admin_id bigint not null,
    requested_at timestamptz not null default now(),
    delivered_at timestamptz,
    primary key (review_id, admin_id)
);

create table if not exists revision_signatures (
    key_id bigint not null references admin_keys (id),
    admin_id bigint not null,
    module_id text not null,
    sha256 text not null,
    payload text not null,
    signature text not null,
    at timestamptz not null default now(),
    primary key (key_id, module_id, sha256)
);
create index if not exists revision_signatures_by_revision on revision_signatures (module_id, sha256);
