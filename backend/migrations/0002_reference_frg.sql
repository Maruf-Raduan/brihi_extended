-- migrate:up
-- BARC FRG-2024 reference data. Every row carries its book page (source_book_page).

create table aez (
    aez_no                        smallint primary key check (aez_no between 1 and 30),
    aez_name                      text not null,
    area_ha                       bigint,
    listed_district_area_vs_total numeric,
    source_book_page              text
);

create table aez_land_types (
    aez_no           smallint not null references aez(aez_no),
    aez_name         text,
    land_type        text not null check (land_type in ('HL','MHL','MLL','LL','VLL','HS+WB')),
    extent_pct       numeric,
    source_book_page text,
    primary key (aez_no, land_type)
);

-- status_source = 'guide' (printed) or 'inferred' (copied from the nearest land type; see caveat)
create table aez_soil_status (
    aez_no           smallint not null references aez(aez_no),
    land_type        text not null,
    extent_pct       numeric,
    status_source    text not null check (status_source in ('guide','inferred')),
    inferred_from    text,
    soil_ph_range    text,
    om text, n text, p text, k text, s text, ca text, mg text, zn text, b text,
    source_book_page text,
    caveat           text,
    primary key (aez_no, land_type)
);

create table soil_classes (
    soil_test_class          text primary key,
    percent_of_critical_limit text not null,
    expected_crop_response   text,
    source_book_page         text,
    sort_order               smallint not null
);

create table critical_limits (
    nutrient          text primary key,
    unit              text,
    critical_limit    text not null,          -- text: 'Organic C' is printed as C:N=10:1
    extraction_method text,
    source_book_page  text
);

-- Appendix 8: class boundaries. lower/upper are null for the open-ended classes.
create table soil_test_interpretation (
    nutrient         text not null,
    applies_to       text not null,
    unit             text,
    soil_class       text not null,
    lower_value      numeric,
    upper_value      numeric,
    as_printed       text not null,
    source_book_page text,
    note             text,
    primary key (nutrient, applies_to, soil_class)
);

-- Chapter 7, rice: dose range per (table, nutrient, soil class). Guide prints only 4 classes.
create table rice_dose_table (
    table_id                  text not null,
    season                    text not null,
    yield_goal_t_ha           numeric not null,
    yield_goal_tolerance      numeric,
    nutrient                  text not null,
    soil_class                text not null,
    dose_min_kg_ha            numeric,
    dose_max_kg_ha            numeric,
    dose_as_printed           text not null,
    organic_fertilizer_t_ha_as_printed text,
    source_book_page          text,
    note                      text,
    primary key (table_id, nutrient, soil_class)
);

-- table_id -> varieties the guide lists for that yield-goal table
create table frg_dose_table_varieties (
    table_id         text not null,
    season           text,
    yield_goal_t_ha  numeric,
    variety          text not null,
    variety_type     text,
    also_listed_in   text,
    source_book_page text,
    primary key (table_id, variety)
);

-- Chapter 8: zone-wise rice patterns for farmers without a soil test.
create table ch8_rice_patterns (
    pattern_id       text not null,
    aez_no           smallint not null references aez(aez_no),
    book_page        text,
    season           text not null,
    crop             text not null,
    yield_goal_t_ha  numeric,
    n_kg_ha numeric, p_kg_ha numeric, k_kg_ha numeric, s_kg_ha numeric,
    mg_kg_ha numeric, zn_kg_ha numeric, b_kg_ha numeric,
    of_t_ha_pattern  text,                    -- printed organic-fertilizer t/ha ('' = not printed, not zero)
    ocr_crosscheck   text,
    primary key (pattern_id, season, crop)
);
create index ch8_rice_patterns_lookup on ch8_rice_patterns (aez_no, season, crop);

create table fertilizer_composition (
    fertilizer text primary key,
    formula    text,
    n_pct numeric, p_pct numeric, k_pct numeric, s_pct numeric, zn_pct numeric,
    mn_pct numeric, ca_pct numeric, mg_pct numeric, b_pct numeric, mo_pct numeric,
    source_book_page text
);

create table conversion_factors (
    nutrient         text not null,
    fertilizer       text not null,
    multiply_by      numeric not null,
    source_book_page text,
    note             text,
    primary key (nutrient, fertilizer)
);

create table organic_manure_composition (
    appendix         smallint not null,
    material         text not null,
    moisture_pct     text, n_pct text, p_pct text, k_pct text, s_pct text,   -- printed with +/- ranges
    source_book_page text,
    primary key (appendix, material)
);

-- Appendix 6: kg nutrient supplied per tonne of material
create table organic_nutrient_supply (
    material         text primary key,
    n_kg_per_t       numeric, p_kg_per_t numeric, k_kg_per_t numeric,
    source_book_page text
);

create table regression_equations_rice (
    crop              text not null,
    nutrient          text not null,
    intercept_a       numeric,
    slope_b           numeric,
    equation_as_printed text,
    source_book_page  text,
    note              text,
    primary key (crop, nutrient)
);

create table frg_rules (
    id               text primary key,
    season_or_crop   text,
    topic            text,
    rule_text        text not null,
    source_book_page text
);

create table frg_ecosystems (
    ecosystem             text primary key,
    title                 text,
    summary               text,
    relevant_target_regions text,
    delta_plan_region     text,
    source_book_page      text
);

create table frg_limitations (
    id          text primary key,
    area        text,
    limitation  text not null,
    detail      text,
    impact      text,
    how_handled text
);

-- migrate:down
drop table if exists frg_limitations, frg_ecosystems, frg_rules, regression_equations_rice,
    organic_nutrient_supply, organic_manure_composition, conversion_factors, fertilizer_composition,
    ch8_rice_patterns, frg_dose_table_varieties, rice_dose_table, soil_test_interpretation,
    critical_limits, soil_classes, aez_soil_status, aez_land_types, aez;
