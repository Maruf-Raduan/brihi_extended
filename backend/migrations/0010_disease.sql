-- migrate:up
-- Leaf photos of a land, what the image model saw in them, and the follow-up photo that answers each one.
create table disease_reports (
    id           uuid primary key default gen_random_uuid(),
    land_id      uuid not null references lands(id) on delete cascade,
    parent_id    uuid references disease_reports(id) on delete cascade,  -- set on a follow-up photo
    disease      text not null check (disease in ('blast','brown_spot','bacterial_blight','sheath_blight','tungro','healthy','unsure')),
    confidence   text not null check (confidence in ('high','medium','low')),
    seen         text not null default '',
    change       text check (change in ('better','same','worse','unclear')),
    action       text not null check (action in ('follow_up','see_officer','none')),
    follow_up_on date,
    photo        bytea not null,
    photo_mime   text not null,
    created_at   timestamptz not null default now()
);
create index disease_reports_land_idx on disease_reports (land_id, created_at desc);

-- migrate:down
drop table if exists disease_reports;
