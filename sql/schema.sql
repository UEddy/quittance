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

-- The department's own number for an agreement, when it is long enough to be one.
create or replace function grants.number_key(t text) returns text language sql immutable as $$
  select case when length(n) >= 5 and n ~ '[0-9]' then n end
  from (select upper(regexp_replace(coalesce(t, ''), '\s', '', 'g')) as n) s
$$;

-- The ending of a reference number, where some departments repeat the agreement number.
create or replace function grants.ref_tail(ref text) returns text language sql immutable as $$
  select trim(substring(ref from '^[0-9]{3}-[0-9]{4}-[0-9]{4}-Q[0-9]-(.+)$'))
$$;

-- For rows with no usable agreement number. Amendments should repeat the reference number, but some departments issue
-- a new one each quarter and keep only the ending, as in 094-2019-2020-Q4-S213924003 and 094-2022-2023-Q4-S213924003.
-- A long ending with the same start date is one agreement; a short one is just a line number.
create or replace function grants.agreement_key(ref text, starts text) returns text language sql immutable as $$
  select case when length(tail) >= 7 then tail || '@' || coalesce(left(starts, 10), '') else ref end
  from (select grants.ref_tail(ref) as tail) s
$$;

-- Most departments restate an agreement's running total on every amendment. These four publish the change instead:
-- their later rows are often far smaller than the first and several are negative (measured on the December 2026 file).
create or replace function grants.publishes_changes(org text) returns boolean language sql immutable as $$
  select org in ('isc-sac', 'aandc-aadnc', 'phac-aspc', 'cannor')
$$;

-- Rebuilt after each load. They hold nothing that isn't in grants.published.
create materialized view if not exists grants.rows as
with base as materialized (
  select p.row_id, p.load_id, p.line_no, p.portal_id, p.ref_number,
         grants.number_key(p.agreement_number) as number_key,
         grants.agreement_key(p.ref_number, p.agreement_start_date) as by_reference,
         coalesce(nullif(left(regexp_replace(coalesce(p.amendment_number, ''), '\D', '', 'g'), 6), '')::int, 0) as amendment,
         grants.to_date(p.amendment_date) as amended_on,
         p.recipient_type,
         grants.bn9(p.recipient_business_number) as business_number,
         grants.name_key(p.recipient_legal_name) as name_key,
         trim(split_part(p.recipient_legal_name, '|', 1)) as recipient,
         p.owner_org, trim(split_part(p.owner_org_title, '|', 1)) as department,
         p.prog_name_en as program, p.agreement_title_en as title,
         grants.to_money(p.agreement_value) as value,
         grants.to_date(p.agreement_start_date) as starts_on,
         grants.to_date(p.agreement_end_date) as ends_on
  from grants.published p
), umbrella as (
  -- A number shared by many recipients names a program, not an agreement.
  select owner_org, number_key from base where number_key is not null
  group by owner_org, number_key having count(distinct name_key) > 5
), numbers as (
  select name_key, count(distinct business_number) as name_numbers, min(business_number) as only_number
  from base where name_key is not null group by name_key
), known as (
  -- A row that leaves the agreement number out may still end its reference with one published elsewhere.
  select distinct owner_org, name_key, number_key from base where number_key is not null
), named as (
  -- A row with no business number takes the one published with exactly the same name, if there is only one.
  select b.*, coalesce(n.name_numbers, 0) as name_numbers,
         case when b.number_key is not null and u.number_key is null then b.number_key
              when k.number_key is not null then k.number_key else b.by_reference end as own_key,
         coalesce('bn:' || b.business_number, case when n.name_numbers = 1 then 'bn:' || n.only_number end,
                  'name:' || b.name_key) as recipient_key
  from base b left join umbrella u using (owner_org, number_key) left join numbers n using (name_key)
  left join known k on b.number_key is null and k.owner_org = b.owner_org and k.name_key = b.name_key
                   and k.number_key = grants.number_key(grants.ref_tail(b.ref_number))
), linked as (
  -- Global Affairs renumbered its agreements and published the same reference, start and amount again.
  select *, min(own_key) over (partition by owner_org, recipient_key, ref_number, starts_on, value) as link from named
)
select row_id, load_id, line_no, portal_id, ref_number,
       case when own_key is null then null
            else min(link) over (partition by owner_org, recipient_key, own_key) end as agreement,
       -- Older records are numbered by their line in one quarter's list, so a later amendment can't be joined to them.
       coalesce(own_key ~ '^([0-9]{3}-)?[0-9]{4}(-[0-9]{4})?-Q[0-9]-A?[0-9]{1,6}$' or own_key ~ '^GC-[0-9]{4}-Q[0-9]-', true) as unjoined,
       amendment, amended_on, recipient_type, recipient_key, business_number is null as matched_by_name, name_numbers,
       name_key, recipient, owner_org, department, program, title, value, starts_on, ends_on
from linked;
create unique index if not exists rows_row_id on grants.rows (row_id);

-- agreement_value restates the running total on every amendment, so rows must never be summed.
-- Numbers are reused across recipients, so the recipient is part of the key.
create materialized view if not exists grants.first_version as
select distinct on (owner_org, agreement, recipient_key) *
from grants.rows where agreement is not null and amendment = 0
order by owner_org, agreement, recipient_key, coalesce(amended_on, starts_on), row_id;
create index if not exists first_version_recipient on grants.first_version (recipient_key, starts_on);
create index if not exists first_version_agreement on grants.first_version (owner_org, agreement, recipient_key);

-- One row per agreement: the highest amendment, or the largest amount where several rows share it. Where a department
-- publishes changes, the largest single amount stands for the agreement, so its value is a floor and never a guess.
create materialized view if not exists grants.latest_version as
select distinct on (owner_org, agreement, recipient_key)
       row_id, load_id, line_no, portal_id, ref_number, agreement, amendment, amended_on, recipient_type, recipient_key,
       bool_or(matched_by_name) over whole as matched_by_name, bool_and(unjoined) over whole and count(*) over whole = 1 as unjoined, name_numbers, name_key, recipient, owner_org, department,
       program, title, value, grants.publishes_changes(owner_org) as value_is_floor,
       min(starts_on) over whole as starts_on, ends_on,
       max(greatest(starts_on, amended_on)) over whole as last_seen, -- an amendment is a sign of life too
       count(*) over whole as versions
from grants.rows where agreement is not null
window whole as (partition by owner_org, agreement, recipient_key)
order by owner_org, agreement, recipient_key,
         case when grants.publishes_changes(owner_org) then 0 else amendment end desc,
         value desc nulls last, coalesce(amended_on, starts_on) desc nulls last, row_id desc;
create index if not exists latest_version_recipient on grants.latest_version (recipient_key, last_seen);
create index if not exists latest_version_name on grants.latest_version (name_key, last_seen);
create index if not exists latest_version_agreement on grants.latest_version (owner_org, agreement);
