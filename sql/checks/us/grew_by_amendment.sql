select 'agreement:' || l.owner_org || '/' || l.agreement || '/' || r.planned_end as subject,
       l.recipient, l.recipient_key, l.department, l.program, l.listing, l.title, l.ref_number,
       r.first_value, r.current_value, round(r.current_value / r.first_value, 2) as times_larger, r.amendments,
       r.began as starts_on, r.planned_end as first_end, r.last_end,
       -- A grant that is still running has only been paid up to now, so the time to come isn't counted.
       round((r.current_value / (least(r.last_end, d.newest) - r.began + 1)) / (r.first_value / (r.planned_end - r.began + 1)), 2) as yearly_times,
       array[r.first_row, r.last_row] as row_ids
from grants.rounds r
join grants.rows l on l.row_id = r.last_row
cross join (select max(amended_on) as newest from grants.rows) d
where r.first_value > 0 and r.current_value >= %(times)s * r.first_value and r.current_value - r.first_value >= %(increase)s
order by r.current_value - r.first_value desc, subject
