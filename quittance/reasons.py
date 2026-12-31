"""Why a lead was cleared, written so another agent can test whether the reason fits its own lead.

A quittance never silences a lead by itself. The agent finds it in shared memory, then checks it
against the records: same check, same recipient or program, and the condition it was given still true.
"""
import datetime as dt
import json
import re
import uuid
from dataclasses import asdict, dataclass, field, replace

from .checks import Lead

REASONS = {
    "continues_as": "The organization carries on under another name or number.",
    "department_renamed": "The department changed how it writes names, so one organization has two.",
    "program_design": "The program works this way by design.",
    "record_error": "The published record is wrong.",
    "explained_once": "This one case has a documented explanation.",
}
# How a department's old way of writing a name maps to the new one. A quittance can name one of these
# rules but can never carry code or a pattern of its own.
NAME_RULES = {
    "drop_before_dash": "The old name put initials and a dash first: 'IAEA - International Atomic Energy Agency'.",
    "was_cut_short": "The old name stops partway: 'UN Support to the African Union' for '... Mission in Somalia'.",
}
MARK = "quittance-record:"
WITHDRAWN = "quittance-withdrawn:"


@dataclass(frozen=True)
class Quittance:
    check: str
    reason: str
    because: str
    decided_by: str
    evidence: tuple[str, ...]
    subject: str | None = None          # one lead
    program: str | None = None          # every lead in a program (program_design only)
    continues_as: str | None = None     # recipient_key of the successor (continues_as only)
    department: str | None = None       # every lead in a department (department_renamed only)
    name_rule: str | None = None        # which of NAME_RULES gives the new name (department_renamed only)
    max_value: float | None = None      # stops applying once the value passes this
    max_yearly_times: float | None = None  # a program that pays by extending: how much more per year is still ordinary
    started_from: str | None = None     # only agreements that started in this span, where the source covers no others
    started_to: str | None = None
    ran_until: str | None = None        # only agreements that ran at least this long, where the source is about later years
    due_from: str | None = None         # only agreements first due to end in this span, where a source is about one group of them
    due_to: str | None = None
    max_extra_days: int | None = None   # and kept going no longer than this
    amended_from: str | None = None     # only agreements last amended in this span, after a budget gave the money
    amended_to: str | None = None
    funded_from: str | None = None      # and only where the time that was added is inside the years the money was for
    funded_to: str | None = None
    sealed_by: str | None = None        # the agent that checked it. Never the one that wrote it
    decided_on: str = field(default_factory=lambda: dt.date.today().isoformat())
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])

    def __post_init__(self):
        if self.sealed_by and self.sealed_by == self.decided_by:
            raise ValueError("a reason can't be sealed by the agent that wrote it")
        if self.reason not in REASONS:
            raise ValueError(f"unknown reason {self.reason!r}")
        if not self.evidence:
            raise ValueError("a quittance needs at least one source")
        if (self.reason == "program_design") != (self.program is not None):
            raise ValueError("a program is named when, and only when, the program's design is the reason")
        if self.reason == "program_design" and self.check == "grew_by_amendment" and not self.max_yearly_times:
            raise ValueError("say how much more per year is still ordinary for this program")
        if (self.reason == "continues_as") != (self.continues_as is not None):
            raise ValueError("a successor is named when, and only when, the recipient continues as another")
        renamed = self.department is not None and self.name_rule in NAME_RULES
        if (self.reason == "department_renamed") != renamed:
            raise ValueError("a department and a known name rule go with a department's change of names, and only that")
        if [self.program, self.subject, self.department].count(None) != 2:
            raise ValueError("a quittance covers one lead, one program or one department's names")

    def sealed(self, by: str) -> "Quittance":
        return replace(self, sealed_by=by)

    def text(self) -> str:
        """A sentence a person can read, then the record an agent can test."""
        record = {k: v for k, v in asdict(self).items() if v is not None}
        return (f"Cleared {self.check.replace('_', ' ')} for {self.subject or self.program or self.department}. "
                f"{self.because}\n{MARK} {json.dumps(record, sort_keys=True)}")


def withdrawal_text(quittance_id: str, because: str, decided_by: str) -> str:
    record = {"id": quittance_id, "because": because, "decided_by": decided_by}
    return (f"Withdrawn: quittance {quittance_id} no longer holds. {because}\n"
            f"{WITHDRAWN} {json.dumps(record, sort_keys=True)}")


def _records(texts, mark):
    for text in texts:
        for body in re.findall(rf"^{re.escape(mark)} (\{{.*\}})\s*$", text, re.M):
            try:
                yield json.loads(body)
            except json.JSONDecodeError:
                continue


def withdrawn_ids(texts) -> set[str]:
    return {r.get("id") for r in _records(texts, WITHDRAWN)}


def read(texts) -> list[Quittance]:
    """Quittances in these memories, without the withdrawn ones. Malformed records are ignored."""
    texts = list(texts)
    withdrawn = withdrawn_ids(texts)
    found = {}
    for record in _records(texts, MARK):
        try:
            c = Quittance(**{**record, "evidence": tuple(record.get("evidence", ()))})
        except (TypeError, ValueError):
            continue
        if c.id not in withdrawn:
            found[c.id] = c
    return list(found.values())


def fits(c: Quittance, lead: Lead, db) -> tuple[bool, str]:
    """Does this reason explain this lead, going by the records as they are now?"""
    if c.check != lead.check:
        return False, "It was given for a different check."
    if c.reason == "program_design":
        if c.program != lead.facts.get("program"):
            return False, "It covers a different program."
        if far := _out_of_reach(c, lead):
            return False, far
        if (lead.facts.get("program_percent") or 100) < 80:
            return False, "Most of this recipient's money came from other programs."
        started = str(lead.facts.get("starts_on"))
        if (c.started_from and started < c.started_from) or (c.started_to and started > c.started_to):
            return False, f"The source covers agreements from another period, and this one started {started}."
        if c.ran_until and str(lead.facts.get("last_end")) < c.ran_until:
            return False, f"The source is about later years, and this one was over by {lead.facts.get('last_end')}."
        if c.max_yearly_times is not None:
            return _extended(c, lead)
    elif c.reason == "department_renamed":
        return _renamed(c, lead, db)
    elif c.subject != lead.subject:
        return False, "It covers a different case."
    if far := _out_of_reach(c, lead):
        return False, far
    value = lead.facts.get("current_value")
    if c.max_value is not None and value is not None and value > c.max_value:
        return False, f"The value has passed ${c.max_value:,.0f}, the most this reason covered."
    if c.reason == "continues_as":
        return _funded_later(db, "recipient_key = %s", (c.continues_as,), lead)
    return True, REASONS[c.reason]


def _out_of_reach(c: Quittance, lead: Lead) -> str:
    """Where a source is about one time, why this lead isn't from it."""
    if c.amended_from and (why := too_late({k: getattr(c, k) for k in ("amended_from", "amended_to", "funded_from", "funded_to")}, lead.facts)):
        return why
    if not c.due_from:
        return ""
    due, end = lead.facts["first_end"], lead.facts["last_end"]
    if not c.due_from <= due <= c.due_to:
        return f"The source was printed at another time, and this one was due to end on {due}."
    if (dt.date.fromisoformat(end) - dt.date.fromisoformat(due)).days > c.max_extra_days:
        return f"It was kept going until {end}, longer than one extension explains."
    return ""


def too_late(span: dict, facts: dict) -> str:
    """A budget's money explains an agreement if it was amended soon after, to run on through years that money was for. Why this isn't one."""
    amended, due, end = (str(facts.get(k)) for k in ("last_amended", "first_end", "last_end"))
    if not span["amended_from"] <= amended <= span["amended_to"]:
        return f"The money was given on {span['amended_from']}, and this one was last amended on {amended}."
    day_before = (dt.date.fromisoformat(span["funded_from"]) - dt.timedelta(days=1)).isoformat()
    if not (day_before <= due and end <= span["funded_to"]):
        return f"The money was for {span['funded_from'][:4]} to {span['funded_to'][:4]}, and this one was kept going from {due} to {end}."
    return ""


def _extended(c: Quittance, lead: Lead) -> tuple[bool, str]:
    """More years on the same terms is the program's design. More money per year is not."""
    f = lead.facts
    times = f.get("yearly_times")
    if times is None:
        return False, "The dates in the records can't show whether it only ran longer."
    if times > c.max_yearly_times:
        return False, (f"It pays {times:g} times as much per year as at first, and this reason covers "
                       f"up to {c.max_yearly_times:g}.")
    return True, (f"The end date moved from {f['first_end']} to {f['last_end']}, and the yearly amount is "
                  f"{times:g} times the first one.")


def _renamed(c: Quittance, lead: Lead, db) -> tuple[bool, str]:
    f = lead.facts
    if c.department != f.get("department"):
        return False, "It covers a different department."
    name, pattern = f["recipient"], "{}"
    if c.name_rule == "drop_before_dash":
        if " - " not in name:
            return False, "This name isn't written the old way."
        name = name.split(" - ", 1)[1]
    else:
        if len(name.split()) < 3:
            return False, "This name is too short to tell which longer name it became."
        pattern = "{} %"
        if _could_be_several(db, name, c.department):
            return False, "More than one longer name starts this way, so the short one could be either."
    key = db.execute("select grants.name_key(%s)", (name,)).fetchone()[0]
    return _funded_later(db, "name_key like %s and department = %s", (pattern.format(key), c.department), lead)


def _could_be_several(db, name: str, department: str) -> bool:
    """'United Nations Interim' starts the name of a force in Lebanon and of another in Abyei. Initials in brackets don't count."""
    longer = [key for key, in db.execute(
        "select distinct grants.name_key(regexp_replace(recipient, '\\([^)]*\\)', '', 'g')) from grants.latest_version "
        "where name_key like grants.name_key(%s) || ' %%' and department = %s", (name, department))]
    longest = max(longer, key=len, default="")
    return any(not f"{longest} ".startswith(f"{key} ") for key in longer)


def _funded_later(db, where: str, values: tuple, lead: Lead) -> tuple[bool, str]:
    """The records have to show the new name still being funded. `where` is ours, never from a quittance."""
    count, last, name = db.execute(
        f"select count(*), max(starts_on), (array_agg(recipient order by starts_on desc))[1] "
        f"from grants.latest_version where {where} and last_seen >= %s and starts_on > %s",
        (*values, lead.facts["cutoff"], lead.facts["last_start"])).fetchone()
    if not count:
        return False, "The records show no recent funding under the name it points to."
    return True, f"The records show {count} later agreement{'s' if count > 1 else ''} as {name}, the latest from {last}."


def renamed_pairs(db, lead: Lead, rule: str) -> list[tuple[str, str]]:
    """Names this department stopped using, each with the later name the rule leads to. The lead's own name comes first."""
    old = db.execute(
        "select recipient from (select recipient, sum(value) as held, max(last_seen) as seen from grants.latest_version "
        "where department = %s and recipient_type in ('F', 'N') and not unjoined group by recipient) r "
        "where seen < %s and held > 1000000 order by recipient <> %s, held desc limit 300",
        (lead.facts["department"], lead.facts["cutoff"], lead.facts["recipient"])).fetchall()
    pairs = []
    for (name,) in old:
        made = _new_name(name, rule)
        if not made[0]:
            if name == lead.facts["recipient"]:
                break
            continue
        row = db.execute("select recipient from grants.latest_version where name_key like %s and name_key <> grants.name_key(%s) "
                         "and department = %s and last_seen >= %s order by starts_on desc limit 1",
                         (made[1].format(db.execute("select grants.name_key(%s)", (made[0],)).fetchone()[0]), name,
                          lead.facts["department"], lead.facts["cutoff"])).fetchone()
        if row:
            pairs.append((name, row[0]))
        elif name == lead.facts["recipient"]:
            break
        if len(pairs) == 12:
            break
    return pairs


def _new_name(name: str, rule: str) -> tuple[str | None, str]:
    if rule == "drop_before_dash":
        return (name.split(" - ", 1)[1], "{}") if " - " in name else (None, "")
    return (name, "{} %") if len(name.split()) >= 3 else (None, "")
