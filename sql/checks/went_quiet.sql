with recipient as (
  select l.recipient_key, max(l.starts_on) as last_start, max(l.last_seen) as last_seen, max(l.ends_on) as last_end,
         sum(l.value) as total, count(*) as agreements,
         count(distinct extract(year from l.starts_on)) as years,
         (array_agg(l.recipient order by l.starts_on desc nulls last, l.row_id))[1] as recipient,
         array_agg(l.row_id order by l.value desc nulls last, l.row_id) as row_ids
  from grants.latest_version l
  join grants.first_version f using (owner_org, agreement, recipient_key)
  group by l.recipient_key
  having bool_or(l.recipient_type in ('F', 'N'))
), quiet as (
  select *, %(as_of)s::date - make_interval(years => %(quiet_years)s) as cutoff
  from recipient
  where total >= %(total)s and years >= %(years)s
    and last_seen < %(as_of)s::date - make_interval(years => %(quiet_years)s)
    and (last_end is null or last_end < %(as_of)s::date)
), main as (
  select distinct on (recipient_key) recipient_key, owner_org, department, program, sum(l.value) as held
  from grants.latest_version l join quiet using (recipient_key)
  group by recipient_key, owner_org, department, program
  order by recipient_key, sum(l.value) desc nulls last, program
)
select 'recipient:' || q.recipient_key as subject, q.recipient, q.recipient_key, m.department, m.program,
       round(100 * m.held / q.total) as program_percent,
       q.total as current_value, q.agreements, q.years, q.last_start, q.last_seen, q.last_end, q.cutoff,
       q.row_ids[1:20] as row_ids
from quiet q join main m using (recipient_key)
-- The same name published with and without a business number, or with two, is one organization.
where not exists (
  select 1 from grants.latest_version same
  where same.name_key = grants.name_key(q.recipient) and same.last_seen >= q.cutoff)
order by q.total desc, subject
