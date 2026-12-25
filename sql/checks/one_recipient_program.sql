with share as (
  select owner_org, department, program, recipient_key, max(recipient) as recipient,
         sum(value) as held, array_agg(row_id order by value desc nulls last, row_id) as row_ids,
         sum(sum(value)) over (partition by owner_org, department, program) as whole,
         count(*) over (partition by owner_org, department, program) as recipients
  from grants.latest_version
  where program is not null and value > 0
  group by owner_org, department, program, recipient_key
)
select 'program:' || owner_org || '/' || program || '/' || recipient_key as subject,
       recipient, recipient_key, department, program, held as current_value, whole as program_value,
       round(100 * held / whole, 1) as percent, recipients, row_ids[1:20] as row_ids
from share
where recipients >= %(recipients)s and held >= %(held)s and held >= %(share)s * whole
order by held desc, subject
