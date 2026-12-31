select 'agreement:' || l.owner_org || '/' || l.agreement || '/' || l.recipient_key as subject,
       l.recipient, l.recipient_key, l.department, l.program, l.title, l.ref_number,
       f.value as first_value, l.value as current_value,
       round(l.value / f.value, 2) as times_larger, l.amendment as amendments,
       l.starts_on, f.ends_on as first_end, l.ends_on as last_end, l.amended_on as last_amended,
       case when f.ends_on >= f.starts_on and l.ends_on >= l.starts_on then
         round((l.value / (l.ends_on - l.starts_on + 1)) / (f.value / (f.ends_on - f.starts_on + 1)), 2)
       end as yearly_times,
       array[f.row_id, l.row_id] as row_ids
from grants.latest_version l
join grants.first_version f using (owner_org, agreement, recipient_key)
where l.amendment > 0 and f.value > 0 and not l.value_is_floor
  and l.value >= %(times)s * f.value and l.value - f.value >= %(increase)s
order by l.value - f.value desc, subject
