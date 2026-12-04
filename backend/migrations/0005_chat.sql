-- migrate:up
create table chat_sessions (
    id         uuid primary key default gen_random_uuid(),
    user_id    uuid not null references users(id) on delete cascade,
    land_id    uuid references lands(id) on delete set null,
    title      text,
    created_at timestamptz not null default now()
);
create index chat_sessions_user_idx on chat_sessions (user_id, created_at desc);

create table chat_messages (
    id         bigserial primary key,
    session_id uuid not null references chat_sessions(id) on delete cascade,
    role       text not null check (role in ('user','assistant','tool')),
    content    text not null,
    tool_calls jsonb,
    created_at timestamptz not null default now()
);
create index chat_messages_session_idx on chat_messages (session_id, id);

-- migrate:down
drop table if exists chat_messages, chat_sessions;
