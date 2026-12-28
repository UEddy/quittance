-- One agency's grants from USAspending, the United States' record of federal awards, kept exactly as published.
-- Each row is one transaction: the first award, or a later change with the money that change added or took back. The rows have the
-- same columns as Canada's, so the agents don't know which country they are reading.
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
  row_id  bigint generated always as identity primary key,
  load_id int not null references grants.loads on delete cascade,
  line_no int not null,
  assistance_transaction_unique_key         text,
  assistance_award_unique_key               text,
  award_id_fain                             text,
  modification_number                       text,
  federal_action_obligation                 text,
  total_obligated_amount                    text,
  action_date                               text,
  period_of_performance_start_date          text,
  period_of_performance_current_end_date    text,
  awarding_agency_name                      text,
  awarding_sub_agency_code                  text,
  awarding_sub_agency_name                  text,
  recipient_uei                             text,
  recipient_name                            text,
  recipient_name_raw                        text,
  recipient_city_name                       text,
  recipient_state_code                      text,
  cfda_number                               text,
  cfda_title                                text,
  assistance_type_code                      text,
  transaction_description                   text,
  prime_award_base_transaction_description  text,
  business_types_code                       text,
  correction_delete_indicator_code          text,
  action_type_code                          text,
  record_type_code                          text,
  usaspending_permalink                     text,
  last_modified_date                        text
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

create or replace function grants.name_key(t text) returns text language sql immutable as $$
  select nullif(trim(regexp_replace(regexp_replace(lower(split_part(coalesce(t, ''), '|', 1)),
    '\m(inc|incorporated|ltd|limited|ltee|corp|corporation|co|company|llc|lp|the)\M\.?', ' ', 'g'),
    '[^[:alnum:]]+', ' ', 'g')), '')
$$;

-- An award's number starts with a code for the program it belongs to: T73 for one training program, H80 for health centers. The federal
-- listing is broader, and one listing can hold dozens of programs, so the code is what tells them apart.
create or replace function grants.program_code(fain text) returns text language sql immutable as $$
  select substring(upper(coalesce(fain, '')) from '^[A-Z][A-Z0-9]{2}')
$$;

create materialized view if not exists grants.rows as
with base as materialized (
  select p.row_id, p.load_id, p.line_no, p.assistance_transaction_unique_key as ref_number, p.assistance_award_unique_key as agreement,
         p.modification_number, p.award_id_fain, grants.program_code(p.award_id_fain) as code,
         grants.to_date(p.action_date) as amended_on, grants.to_money(p.federal_action_obligation) as change,
         grants.to_date(p.period_of_performance_start_date) as starts_on, grants.to_date(p.period_of_performance_current_end_date) as ends_on,
         -- P is an individual, M and N are non-profits, H is a public university and O a private one.
         case when p.business_types_code like '%P%' then 'P' when p.business_types_code ~ '[MN]' then 'N' else left(p.business_types_code, 1) end as recipient_type,
         trim(p.recipient_name) as recipient, grants.name_key(p.recipient_name) as name_key, nullif(trim(p.recipient_uei), '') as uei,
         p.awarding_sub_agency_code as owner_org, p.awarding_sub_agency_name as department,
         trim(regexp_replace(p.prime_award_base_transaction_description, '\s+', ' ', 'g')) as title, p.cfda_number, p.cfda_title,
         p.action_type_code
  from grants.published p
  where p.correction_delete_indicator_code is distinct from 'D'
), named as (
  -- The program's name is the one most of its awards are described by. Each description is written by the agency.
  select distinct on (code) code, title as program
  from base where code is not null and title is not null
  group by code, title order by code, count(distinct agreement) desc, title
)
select b.row_id, b.load_id, b.line_no, null::text as portal_id, b.ref_number, b.agreement, false as unjoined,
       (row_number() over whole - 1)::int as amendment, b.amended_on, b.recipient_type,
       coalesce('uei:' || b.uei, 'name:' || b.name_key) as recipient_key, b.uei is null as matched_by_name, 1 as name_numbers,
       b.name_key, b.recipient, b.owner_org, b.department, coalesce(n.program || ' (' || b.code || ')', b.cfda_title) as program, b.title, b.cfda_title as listing,
       -- A transaction carries only its own change, so an award's value on any day is what had been added up to then.
       sum(b.change) over (partition by b.agreement order by b.amended_on, b.action_type_code, b.modification_number, b.row_id) as value,
       b.starts_on, b.ends_on, b.change
from base b left join named n using (code)
window whole as (partition by b.agreement order by b.amended_on, b.action_type_code, b.modification_number, b.row_id);
create unique index if not exists rows_row_id on grants.rows (row_id);

-- An award here lives in rounds. A new round is won in a competition and moves the end date by three to five years. An extension isn't, and
-- moves it by one or two. (Of the 14,000 moves up to 2021, hardly any fall between.) Money is paid a year at a time inside a round, as
-- planned from its start. So what can be compared is what a round had been given before it was kept going past its planned end, and what it
-- has been given since. An award that began before the files do is only followed from its first new round.
create materialized view if not exists grants.rounds as
with moves as (
  select *, max(ends_on) over (partition by agreement order by amendment rows between unbounded preceding and 1 preceding) as due_before
  from grants.rows
), numbered as (
  select *, count(*) filter (where ends_on > due_before + 800) over (partition by agreement order by amendment) as round from moves
), planned as (
  select *, first_value(ends_on) over whole as planned_end,
         first_value(case when round = 0 then starts_on else due_before + 1 end) over whole as began
  from numbered window whole as (partition by agreement, round order by amendment)
), kept_going as (
  -- The money for an extra year is often signed for shortly before the planned end, so it counts from half a year before.
  select agreement, round, greatest(min(amended_on) filter (where ends_on > planned_end), min(planned_end) - 180) as since
  from planned group by agreement, round having bool_or(ends_on > planned_end)
)
select p.agreement, p.round, p.began, p.planned_end, max(p.ends_on) as last_end,
       sum(p.change) filter (where p.amended_on < k.since) as first_value, sum(p.change) as current_value,
       count(*) filter (where p.amended_on >= k.since) as amendments,
       (array_agg(p.row_id order by p.amendment desc) filter (where p.amended_on < k.since))[1] as first_row,
       (array_agg(p.row_id order by p.amendment desc))[1] as last_row
from planned p join kept_going k using (agreement, round)
where p.began >= date '2007-10-01' and p.planned_end > p.began
group by p.agreement, p.round, p.began, p.planned_end;
create index if not exists rounds_agreement on grants.rounds (agreement);
