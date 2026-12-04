-- migrate:up
-- Farmer data: user -> lands -> crop cycles -> irrigation history, fertilizer history, water state.

create table users (
    id            uuid primary key default gen_random_uuid(),
    phone         text not null unique check (phone ~ '^\+?[0-9]{7,15}$'),
    full_name     text not null,
    password_hash text not null,
    language      text not null default 'bn' check (language in ('bn','en')),
    is_active     boolean not null default true,
    created_at    timestamptz not null default now(),
    updated_at    timestamptz not null default now()
);
create trigger users_updated_at before update on users for each row execute function set_updated_at();

create table lands (
    id                 uuid primary key default gen_random_uuid(),
    user_id            uuid not null references users(id) on delete cascade,
    name               text not null,
    latitude           numeric(9,6) not null check (latitude between 20 and 27),
    longitude          numeric(9,6) not null check (longitude between 87.5 and 93),
    area_decimal       numeric(10,2) not null check (area_decimal > 0),
    land_type          text check (land_type in ('HL','MHL','MLL','LL','VLL')),
    soil_type_id       text references soil_types(soil_type_id),
    percolation_mm_day numeric(5,2) check (percolation_mm_day >= 0),   -- overrides soil_types when the farmer/advisor knows it
    bund_height_mm     numeric(6,1) check (bund_height_mm > 0),         -- H_bund in the water balance
    elevation_m        numeric(7,1),
    -- zone found from latitude/longitude on the BARC AEZ map when the land is saved
    aez_no             smallint references aez(aez_no),
    aez_status         text,
    aez_neighbor_no    smallint,
    aez_checked_at     timestamptz,
    created_at         timestamptz not null default now(),
    updated_at         timestamptz not null default now(),
    unique (user_id, name)
);
create index lands_user_idx on lands (user_id);
create trigger lands_updated_at before update on lands for each row execute function set_updated_at();

create table crop_cycles (
    id                    uuid primary key default gen_random_uuid(),
    land_id               uuid not null references lands(id) on delete cascade,
    variety_id            text references varieties(variety_id),
    season                text not null check (season in ('Aus','Aman','Boro')),
    establishment         text not null default 'transplanted' check (establishment in ('transplanted','direct_seeded')),
    sowing_date           date,
    transplanting_date    date,
    expected_harvest_date date,
    harvested_on          date,
    yield_goal_t_ha       numeric(4,2) check (yield_goal_t_ha > 0),
    status                text not null default 'active' check (status in ('planned','active','harvested','abandoned')),
    notes                 text,
    created_at            timestamptz not null default now(),
    updated_at            timestamptz not null default now(),
    check (status = 'planned' or sowing_date is not null or transplanting_date is not null)
);
create index crop_cycles_land_idx on crop_cycles (land_id, created_at desc);
create unique index crop_cycles_one_active_per_land on crop_cycles (land_id) where status = 'active';
create trigger crop_cycles_updated_at before update on crop_cycles for each row execute function set_updated_at();

-- Irrigation history. source = who produced the entry. tube_level_before_mm is the farmer's AWD tube
-- reading (Z, mm, negative = below ground) taken before irrigating.
create table irrigation_logs (
    id                   uuid primary key default gen_random_uuid(),
    land_id              uuid not null references lands(id) on delete cascade,
    crop_cycle_id        uuid references crop_cycles(id) on delete set null,
    irrigated_on         date not null,
    amount_mm            numeric(7,1) not null check (amount_mm >= 0),
    method               text not null default 'AWD' check (method in ('AWD','continuous_flooding','other')),
    tube_level_before_mm numeric(6,1),
    source               text not null default 'farmer' check (source in ('farmer','advice_followed')),
    notes                text,
    created_at           timestamptz not null default now()
);
create index irrigation_logs_land_date_idx on irrigation_logs (land_id, irrigated_on desc);

-- Fertilizer history. n/p/k/s/zn_kg are NUTRIENT kg (not product kg), computed when the row is written.
create table fertilizer_logs (
    id               uuid primary key default gen_random_uuid(),
    land_id          uuid not null references lands(id) on delete cascade,
    crop_cycle_id    uuid references crop_cycles(id) on delete set null,
    applied_on       date not null,
    material_kind    text not null check (material_kind in ('chemical','organic')),
    material_name    text not null,
    amount_kg        numeric(10,3) not null check (amount_kg > 0),   -- product applied on this land in total
    purpose          text,                                           -- e.g. basal, top_dress_1
    n_kg numeric(10,3), p_kg numeric(10,3), k_kg numeric(10,3), s_kg numeric(10,3), zn_kg numeric(10,3),
    nutrient_basis   text,                                           -- where the nutrient kg came from (book page, or 'unknown material')
    notes            text,
    created_at       timestamptz not null default now()
);
create index fertilizer_logs_land_date_idx on fertilizer_logs (land_id, applied_on desc);

-- S_t memory of the daily water balance (equivalent water depth, mm). One row per land per day.
create table field_water_state (
    land_id        uuid not null references lands(id) on delete cascade,
    state_date     date not null,
    s_mm           numeric(7,2) not null,
    z_obs_mm       numeric(6,1),                                      -- farmer's tube reading, if any
    source         text not null check (source in ('initial','engine','farmer_observation')),
    crop_cycle_id  uuid references crop_cycles(id) on delete set null,
    created_at     timestamptz not null default now(),
    primary key (land_id, state_date)
);

-- Audit trail of every recommendation produced (inputs, outputs, engine version).
create table advice_records (
    id             uuid primary key default gen_random_uuid(),
    land_id        uuid not null references lands(id) on delete cascade,
    kind           text not null check (kind in ('fertilizer','irrigation')),
    engine_version text not null,
    input          jsonb not null,
    output         jsonb not null,
    created_at     timestamptz not null default now()
);
create index advice_records_land_idx on advice_records (land_id, created_at desc);

-- migrate:down
drop table if exists advice_records, field_water_state, fertilizer_logs, irrigation_logs, crop_cycles, lands, users;
