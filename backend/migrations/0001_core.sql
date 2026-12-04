-- migrate:up
-- Shared helpers. (schema_migrations is created by the runner itself.)
create or replace function set_updated_at() returns trigger as $$
begin
    new.updated_at = now();
    return new;
end;
$$ language plpgsql;

-- Which seed ran, with what source checksum (see src/agri/db/seed.py)
create table seed_history (
    name        text primary key,
    checksum    text not null,
    row_count   integer not null,
    seeded_at   timestamptz not null default now()
);

-- migrate:down
drop table if exists seed_history;
drop function if exists set_updated_at();
