-- migrate:up

-- Canonical start locations (data/reference/locations.csv)
create table locations (
    location_id              text primary key,
    division                 text, district text, upazila text,
    latitude                 numeric(9,6) not null,
    longitude                numeric(9,6) not null,
    weather_grid_latitude    numeric(9,6),
    weather_grid_longitude   numeric(9,6),
    weather_grid_offset_km   numeric(6,2),
    elevation_m              numeric(7,1),
    aez_no                   smallint references aez(aez_no),
    aez_status               text,
    aez_distance_to_edge_km  numeric(8,3),
    aez_neighbor_no          smallint,
    aez_neighbor_name        text,
    aez_neighbor_km          numeric(8,3),
    aez_at_weather_grid      smallint,
    aez_same_at_grid         boolean,
    aez_source               text
);

-- BRRI rice varieties (scraped from riceprofile.brri.gov.bd). season is null where BRRI gives none.
create table varieties (
    variety_id       text primary key,
    variety_name     text not null,
    variety_name_bn  text,
    season           text check (season in ('Aus','Aman','Boro')),
    maturity_days    smallint,
    yield_t_ha       numeric(4,2),
    plant_height_cm  numeric(5,1),
    source_url       text
);

create table variety_seasons (
    variety_id            text primary key references varieties(variety_id) on delete cascade,
    suitable_area         text,
    planting_window       text,
    sowing_window         text,
    transplanting_window  text,
    seedling_age_text     text,
    seedling_age_min_days smallint,
    seedling_age_max_days smallint,
    land_type             text,
    cropping_pattern      text,
    source_url            text
);

-- length_basis documents how stage_length_days was made. 'ratio_of_total_duration' = the scraper split
-- BRRI's total duration 20/25/35/20 %; it is an assumption, not a BRRI stage table.
create table variety_kc_stages (
    variety_id        text not null references varieties(variety_id) on delete cascade,
    stage             text not null check (stage in ('initial','development','mid','late')),
    kc_value          numeric(4,2) not null,
    stage_length_days smallint not null,
    length_basis      text not null default 'ratio_of_total_duration',
    source_type       text,
    primary key (variety_id, stage)
);

create table variety_stress_tags (
    variety_id         text primary key references varieties(variety_id) on delete cascade,
    frg_dose_tier      text,
    suitable_area_bn   text,
    salinity_tolerant  boolean, drought_tolerant boolean, flood_tolerant boolean, tidal_suitable boolean,
    cold_tolerant      boolean, haor_suitable boolean, char_suitable boolean, hill_suitable boolean,
    general_all_region boolean, northern_region boolean, southern_region boolean, eastern_region boolean,
    not_saline         boolean, not_drought boolean
);

-- Generation rule of these YES/NO/CONDITIONAL labels is not in the repository (see CONTEXT.md, open item).
create table variety_location_suitability (
    variety_id   text not null references varieties(variety_id) on delete cascade,
    location_id  text not null references locations(location_id) on delete cascade,
    suitability  text not null check (suitability in ('YES','NO','CONDITIONAL','UNKNOWN')),
    primary key (variety_id, location_id)
);

-- Irrigation reference. Values come from the three guide documents; verified = false until a
-- BRRI/FAO publication is attached (see CONTEXT.md).
create table soil_types (
    soil_type_id          text primary key,
    display_name          text not null,
    percolation_min_mm_day numeric(5,2),
    percolation_max_mm_day numeric(5,2),
    drainable_porosity    numeric(4,3) not null check (drainable_porosity > 0 and drainable_porosity <= 1),
    source                text not null,
    verified              boolean not null default false
);

create table irrigation_protocols (
    protocol_id               text primary key,
    description               text,
    z_trigger_mm              numeric(6,1) not null,   -- tube depth that triggers irrigation (negative = below ground)
    z_trigger_flowering_mm    numeric(6,1) not null,   -- trigger while flowering (0 = keep flooded)
    s_target_mm               numeric(6,1) not null,   -- refill level, mm of standing water
    source                    text not null,
    verified                  boolean not null default false
);

-- Open-Meteo daily data for the seeded locations (stored at the weather grid centre)
create table weather_daily (
    location_id                 text not null references locations(location_id) on delete cascade,
    obs_date                    date not null,
    julian_day                  smallint not null,
    temperature_2m_max          numeric(5,2), temperature_2m_min numeric(5,2),
    relative_humidity_2m_max    numeric(5,1), relative_humidity_2m_min numeric(5,1), relative_humidity_2m_mean numeric(5,1),
    precipitation_sum           numeric(7,2),
    shortwave_radiation_sum     numeric(6,2),
    wind_speed_10m_mean         numeric(5,2), wind_speed_10m_max numeric(5,2),
    et0_open_meteo              numeric(5,2),
    et0_custom_mm               numeric(6,3),
    primary key (location_id, obs_date)
);

-- migrate:down
drop table if exists weather_daily, irrigation_protocols, soil_types, variety_location_suitability,
    variety_stress_tags, variety_kc_stages, variety_seasons, varieties, locations;
