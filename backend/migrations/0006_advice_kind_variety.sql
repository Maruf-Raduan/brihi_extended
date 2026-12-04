-- migrate:up
alter table advice_records drop constraint advice_records_kind_check;
alter table advice_records add constraint advice_records_kind_check check (kind in ('fertilizer','irrigation','variety'));

-- migrate:down
delete from advice_records where kind = 'variety';
alter table advice_records drop constraint advice_records_kind_check;
alter table advice_records add constraint advice_records_kind_check check (kind in ('fertilizer','irrigation'));
