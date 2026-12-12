-- migrate:up
-- A field walk: what the farmer saw at five spots (g = fine, y = some plants, r = many), the sign picked, and a
-- photo only when something was wrong.
alter table disease_reports add column spots text[], add column sign text check (sign in ('spot','burn','yellow','bug'));
alter table disease_reports alter column photo drop not null, alter column photo_mime drop not null;

-- migrate:down
delete from disease_reports where photo is null;
alter table disease_reports drop column spots, drop column sign;
alter table disease_reports alter column photo set not null, alter column photo_mime set not null;
