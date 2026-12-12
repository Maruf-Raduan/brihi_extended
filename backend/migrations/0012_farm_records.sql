-- migrate:up
-- What a farmer spent, harvested and sold on a land, per season. A row from a memo is saved only after the farmer
-- has checked it.
create table farm_entries (
    id         uuid primary key default gen_random_uuid(),
    land_id    uuid not null references lands(id) on delete cascade,
    season     text not null check (season in ('Aus','Aman','Boro')),
    year       int  not null check (year between 2000 and 2100),  -- the year the crop is harvested
    kind       text not null check (kind in ('expense','income','harvest')),
    category   text check (category in ('seed','fertilizer','pesticide','irrigation','labor','land_prep','transport','other')),
    item       text not null default '',
    entry_date date,
    qty_kg     numeric check (qty_kg >= 0),
    amount_bdt numeric check (amount_bdt >= 0),
    source     text not null check (source in ('manual','memo')),
    created_at timestamptz not null default now(),
    check ((kind = 'expense') = (category is not null)),
    check (kind = 'harvest' and qty_kg is not null or kind <> 'harvest' and amount_bdt is not null)
);
create index farm_entries_land_idx on farm_entries (land_id, year, season);

-- migrate:down
drop table if exists farm_entries;
