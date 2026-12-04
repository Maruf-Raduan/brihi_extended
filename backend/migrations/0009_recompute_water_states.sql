-- migrate:up
-- One-time: forget the engine's stored water states (farmer tube readings are kept). They were computed by earlier
-- engine versions (seedbed days counted, no 2-4 cm standing water after transplanting and at flowering, forecast days
-- stored, irrigations logged afterwards ignored). They are a cache: the next advice replays them with the current rules.
delete from field_water_state where source <> 'farmer_observation';

-- migrate:down
-- nothing to restore: the deleted rows are recomputed on demand
select 1;
