-- migrate:up
-- Percolation (seepage + percolation, mm/day, puddled lowland rice) per soil type, each number backed by a citation.
-- percolation_min/max_mm_day = lowest/highest sourced value; percolation_typical_mm_day is set ONLY where a source
-- reports a mean/default. NULL means "no sourced value": the API then refuses (422) or needs an explicit scenario.
alter table soil_types
    add column percolation_typical_mm_day numeric(5,2),
    add column percolation_status text not null default 'no_data',
    add column percolation_note text;

create table percolation_evidence (
    evidence_id          text primary key,
    soil_type_id         text,                 -- backend soil key, or null when the source states no texture
    low_mm_day           numeric(5,2),
    typical_mm_day       numeric(5,2),
    high_mm_day          numeric(5,2),
    method               text,
    crop_season          text,
    location             text,
    soil_texture_reported text,
    in_bangladesh        boolean not null,
    citation             text not null,
    url                  text,
    status               text not null,        -- verified_full_text | abstract_only | unverified | secondary
    note                 text
);
create index percolation_evidence_soil_idx on percolation_evidence (soil_type_id);

-- migrate:down
drop table if exists percolation_evidence;
-- force the seeds to run again after the next migrate
delete from seed_history where name in ('percolation_evidence', 'soil_types');
alter table soil_types drop column percolation_typical_mm_day, drop column percolation_status, drop column percolation_note;
