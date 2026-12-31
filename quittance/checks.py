"""The fixed checks. SQL does the arithmetic; nothing here guesses."""
import datetime as dt
import hashlib
import json
import time
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from .country import here

SQL = Path(__file__).parent.parent / "sql"


@dataclass(frozen=True)
class Check:
    name: str
    question: str
    params: dict
    weakened_by: tuple[str, ...]
    needs_whole_file: bool = False

    @property
    def sql(self) -> str:
        own = SQL / "checks" / here().key / f"{self.name}.sql"     # a country can ask the same question in its own way
        return (own if own.exists() else SQL / "checks" / f"{self.name}.sql").read_text()


CHECKS = {c.name: c for c in (
    Check("grew_by_amendment",
          "Which agreements are now worth far more than when they were signed?",
          {"times": 2, "increase": 1_000_000},
          ("The program renews by amending one agreement, so growth is how it is designed.",
           "The first published value was a typing error or a first instalment.",
           "The scope was widened in a public decision.")),
    Check("went_quiet",
          "Which well-funded organizations stopped appearing in the record?",
          {"total": 5_000_000, "years": 3, "quiet_years": 3, "as_of": None},
          ("The organization was renamed, merged or bought, and is funded under another name.",
           "Its program ended.",
           "Its later records carry a different business number."),
          needs_whole_file=True),
    Check("one_recipient_program",
          "In which programs does one recipient hold nearly all the money?",
          {"recipients": 5, "held": 10_000_000, "share": 0.8},
          ("The program was set up by law or budget for that recipient.",
           "The other recipients are funded under a differently spelled program name."),
          needs_whole_file=True),
)}

# Questions people ask of this data that it cannot answer. Saying so is part of the job.
REFUSED = {
    "sole_source": "The file has no field for how a recipient was chosen, so it can't show a missing competition.",
    "shared_directors": "The file names organizations, not the people who run them.",
    "money_loops": "The file shows money leaving government. It doesn't show what a recipient passed on.",
    "results_delivered": "The file holds expected results, not what was delivered.",
}


class Refused(Exception):
    """The loaded records can't support this question."""


def _plain(value):
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, (dt.date, dt.datetime)):
        return value.isoformat()
    return value


@dataclass
class Lead:
    check: str
    subject: str
    facts: dict
    row_ids: list[int]
    sql: str
    params: dict
    weakened_by: tuple[str, ...] = field(default=())
    query: dict = field(default_factory=dict)   # how long the check took, and how many leads came out of it

    @property
    def id(self) -> str:
        return digest([self.check, self.subject])[:12]

    @property
    def fingerprint(self) -> str:
        """Changes when the records behind the lead change."""
        return digest([self.facts, self.row_ids])

    def packet(self) -> dict:
        return {"lead": self.id, "check": self.check, "question": CHECKS[self.check].question,
                "subject": self.subject, "facts": self.facts, "row_ids": self.row_ids,
                "fingerprint": self.fingerprint, "rerun": {"sql": self.sql, "params": self.params},
                "could_be_explained_by": list(self.weakened_by),
                "limits": "A lead to look into. It is not a finding of wrongdoing."}


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


def run(db, name: str, **overrides) -> list[Lead]:
    if name in REFUSED:
        raise Refused(REFUSED[name])
    check = CHECKS[name]
    if check.needs_whole_file:
        narrowed = [r[0] for r in db.execute(
            "select narrowed_to from grants.loads where narrowed_to is not null order by load_id")]
        if narrowed and not overrides.pop("accept_narrowed", False):
            raise Refused(f"This check compares across the whole file, and what is loaded covers only: "
                          f"{'; '.join(narrowed)}.")
    overrides.pop("accept_narrowed", None)
    params = {**check.params, **here().params.get(name, {}), **overrides}
    if "as_of" in params and params["as_of"] is None:       # counted from the day the file was loaded, so the same rows always give the same leads
        params["as_of"] = db.execute(
            "select max(starts_on) from grants.rows where starts_on <= (select max(loaded_at)::date from grants.loads)").fetchone()[0]
    params = {k: _plain(v) for k, v in params.items()}
    began = time.perf_counter()
    cursor = db.execute(check.sql, params)
    query = {"ms": round((time.perf_counter() - began) * 1000, 1), "leads": cursor.rowcount}
    names = [c.name for c in cursor.description]
    leads = []
    for values in cursor.fetchall():
        facts = {k: _plain(v) for k, v in zip(names, values)}
        leads.append(Lead(name, facts.pop("subject"), facts, facts.pop("row_ids"),
                          check.sql, params, check.weakened_by, query))
    return leads


def replay(db, packet: dict) -> bool:
    """Run a stored lead's own query again and say whether it still gives the same lead."""
    cursor = db.execute(packet["rerun"]["sql"], packet["rerun"]["params"])
    names = [c.name for c in cursor.description]
    for values in cursor.fetchall():
        facts = {k: _plain(v) for k, v in zip(names, values)}
        if facts.pop("subject") == packet["subject"]:
            row_ids = facts.pop("row_ids")
            return digest([facts, row_ids]) == packet["fingerprint"]
    return False
