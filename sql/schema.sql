-- Canada's proactive disclosure of grants and contributions, kept exactly as published.
-- Everything derived lives in views, so a reader can always get back to the source row.
create schema if not exists grants;

create table if not exists grants.loads (
  load_id      int generated always as identity primary key,
  file_name    text not null,
  sha256       text not null unique,
  rows_loaded  int  not null,
  -- what the file leaves out, in words ("one department only"); null means the whole file
  narrowed_to  text,
  loaded_at    timestamptz not null default now()
);

create table if not exists grants.published (
  row_id                    bigint generated always as identity primary key,
  load_id                   int not null references grants.loads on delete cascade,
  line_no                   int not null,
  portal_id                 text,
  ref_number                text,
  amendment_number          text,
  amendment_date            text,
  agreement_type            text,
  recipient_type            text,
  recipient_business_number text,
  recipient_legal_name      text,
  recipient_operating_name  text,
  recipient_province        text,
  recipient_city            text,
  prog_name_en              text,
  agreement_title_en        text,
  agreement_number          text,
  agreement_value           text,
  agreement_start_date      text,
  agreement_end_date        text,
  description_en            text,
  expected_results_en       text,
  additional_information_en text,
  owner_org                 text,
  owner_org_title           text
);

create or replace function grants.to_date(t text) returns date language plpgsql immutable as $$
begin
  return left(trim(t), 10)::date;
exception when others then
  return null;
end $$;

create or replace function grants.to_money(t text) returns numeric language sql immutable as $$
  select case when regexp_replace(coalesce(t, ''), '[$, ]', '', 'g') ~ '^-?[0-9]+(\.[0-9]+)?$'
              then regexp_replace(t, '[$, ]', '', 'g')::numeric end
$$;

-- The first nine digits identify a business; the rest is a program account. Placeholders such as "-",
-- "999999999" and "320000000" are shared by strangers. Real numbers end in a check digit (Luhn), so
-- anything that fails it is treated as no number at all.
create or replace function grants.bn9(t text) returns text language sql immutable as $$
  select case when d ~ '^[0-9]{9}' and left(d, 9) <> '000000000' and
    (substr(d, 1, 1)::int + substr(d, 3, 1)::int + substr(d, 5, 1)::int + substr(d, 7, 1)::int
     + substr(d, 9, 1)::int
     + substr('0246813579', substr(d, 2, 1)::int + 1, 1)::int
     + substr('0246813579', substr(d, 4, 1)::int + 1, 1)::int
     + substr('0246813579', substr(d, 6, 1)::int + 1, 1)::int
     + substr('0246813579', substr(d, 8, 1)::int + 1, 1)::int) % 10 = 0
    then left(d, 9) end
  from (select regexp_replace(coalesce(t, ''), '\s', '', 'g') as d) s
$$;

create or replace function grants.name_key(t text) returns text language sql immutable as $$
  select nullif(trim(regexp_replace(regexp_replace(lower(split_part(coalesce(t, ''), '|', 1)),
    '\m(inc|incorporated|ltd|limited|ltee|corp|corporation|co|company|llc|lp|the)\M\.?', ' ', 'g'),
    '[^[:alnum:]]+', ' ', 'g')), '')
$$;

-- Amendments should repeat the agreement's reference number. Some departments issue a new one each
-- quarter and keep only the ending, as in 094-2019-2020-Q4-S213924003 and 094-2022-2023-Q4-S213924003.
-- A long ending with the same start date is one agreement; a short one is just a line number.
create or replace function grants.agreement_key(ref text, starts text) returns text language sql immutable as $$
  select case when length(tail) >= 7 then tail || '@' || coalesce(left(starts, 10), '') else ref end
  from (select trim(substring(ref from '^[0-9]{3}-[0-9]{4}-[0-9]{4}-Q[0-9]-(.+)$')) as tail) s
$$;

-- Rebuilt after each load. They hold nothing that isn't in grants.published.
create materialized view if not exists grants.rows as
select p.row_id, p.load_id, p.line_no, p.portal_id, p.ref_number,
       grants.agreement_key(p.ref_number, p.agreement_start_date) as agreement,
       coalesce(nullif(left(regexp_replace(coalesce(p.amendment_number, ''), '\D', '', 'g'), 6), '')::int, 0) as amendment,
       grants.to_date(p.amendment_date) as amended_on,
       p.recipient_type,
       coalesce('bn:' || grants.bn9(p.recipient_business_number),
                'name:' || grants.name_key(p.recipient_legal_name)) as recipient_key,
       grants.name_key(p.recipient_legal_name) as name_key,
       trim(split_part(p.recipient_legal_name, '|', 1)) as recipient,
       p.owner_org, trim(split_part(p.owner_org_title, '|', 1)) as department,
       p.prog_name_en as program, p.agreement_title_en as title,
       grants.to_money(p.agreement_value) as value,
       grants.to_date(p.agreement_start_date) as starts_on,
       grants.to_date(p.agreement_end_date) as ends_on
from grants.published p;
create unique index if not exists rows_row_id on grants.rows (row_id);

-- agreement_value restates the running total on every amendment, so rows must never be summed.
-- Reference numbers are reused across recipients, so the recipient is part of the key.
create materialized view if not exists grants.first_version as
select distinct on (owner_org, agreement, recipient_key) *
from grants.rows where agreement is not null and amendment = 0
order by owner_org, agreement, recipient_key, row_id;
create index if not exists first_version_recipient on grants.first_version (recipient_key, starts_on);

create materialized view if not exists grants.latest_version as
select distinct on (owner_org, agreement, recipient_key) *,
       -- An amendment is a sign of life too.
       max(greatest(starts_on, amended_on)) over (partition by owner_org, agreement, recipient_key) as last_seen
from grants.rows where agreement is not null
order by owner_org, agreement, recipient_key, amendment desc, amended_on desc nulls last, row_id desc;
create index if not exists first_version_agreement on grants.first_version (owner_org, agreement, recipient_key);
create index if not exists latest_version_recipient on grants.latest_version (recipient_key, last_seen);
create index if not exists latest_version_name on grants.latest_version (name_key, last_seen);
