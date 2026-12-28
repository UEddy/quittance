"""What changes from one country to the next. Everything that isn't here, or named here, is shared.

A country has its own rows, its own published sources and its own words for them. It gets its own Postgres database and its own
Meko datapack too, because a sealed reason names a program or a department there and means nothing anywhere else.

Set QUITTANCE_COUNTRY to choose one. Canada is used when it isn't set.
"""
import os
import re
from dataclasses import dataclass, field
from importlib import import_module
from typing import Callable
from urllib.parse import quote

ORGANIZATION = re.compile(r"universit|hospital|coll[eè]ge|cent(re|er)|institut|foundation|fondation|council|society|"
                          r"association|network|school|\bcanada\b|, the$|, \.$|\binc\b|\bltd\b|\bcorp", re.I)


@dataclass(frozen=True)
class Country:
    key: str
    name: str
    grants: str                 # how the agents' instructions call the records
    schema: str                 # the file in sql/ that turns the published rows into agreements
    loader: str                 # the module that knows the columns
    library: str                # the module that fetches the sources
    checks: tuple[str, ...]     # the checks a run asks
    searching: str              # told to the investigator before it searches the sources
    reading: str                # and before it reads one of them
    naming: str
    record: Callable[[dict], str]               # where a published row can be seen
    is_person: Callable[[str, str, str], bool]  # (name, recipient type, department): is it one private person?
    params: dict = field(default_factory=dict)  # a check's limits, where they differ from the usual ones

    @property
    def sources(self):
        return import_module(f".{self.library}", __package__)

    @property
    def load(self):
        return import_module(f".{self.loader}", __package__)


COUNCILS = ("nserc-crsng", "sshrc-crsh", "cihr-irsc")

CANADA = Country(
    key="canada", name="Canada", grants="Canadian government grants", schema="schema.sql", loader="load", library="library",
    checks=("grew_by_amendment", "went_quiet"),
    searching=("\n\nYou can search {n:,} notes that departments wrote to brief their ministers. The notes talk about programs and "
               "almost never name a recipient. Write two or three short searches, about the program only, that would find whether it "
               "was renewed, extended or given more money. First write the program's own name in full, with any initials in it "
               "spelled out, and leave out the project's title."),
    reading=("The money goes out under the program '{program}' at {department}. One of its agreements started on {starts_on} and "
             "was amended until it was worth far more.\n\nA note written for the minister on {date}:\n\n{text}\n\n"
             "Does this note say that this program, by name or as a stream of it, extended agreements it already had, or was itself "
             "renewed, extended or given more money for more years? That is enough to explain why its agreements grow by amendment. "
             "The note won't name the recipient, and it doesn't need to. It has to be the same program: a different program that "
             "sounds alike doesn't count, and neither does a note that only describes the program or promises to consider it.\n"
             "If it does say so, copy the one sentence that says it into quote, word for word, and write the reason as one plain "
             "sentence about the program that a stranger could follow, without mentioning the note. If not, leave quote and reason empty."),
    naming=("\n\nIt may still be funded under another name. List other names the same organization could be published under: its "
            "full name if this one is short or cut off, its name in the other official language, or the name it took after a "
            "merger or a sale if you know of one. List none if you know of none."),
    record=lambda r: f"https://search.open.canada.ca/grants/record/{quote(r['owner_org'])}%2C{quote(r['ref_number'])}%2Ccurrent",
    # The research councils publish a grant to a university under the name of the researcher who holds it.
    is_person=lambda name, kind, org: not ORGANIZATION.search(name) and (kind == "P" or (org in COUNCILS and name.count(",") == 1)))

COUNTRIES = {c.key: c for c in (CANADA,)}


def here() -> Country:
    key = os.environ.get("QUITTANCE_COUNTRY") or CANADA.key
    if key not in COUNTRIES:
        raise SystemExit(f"QUITTANCE_COUNTRY is {key!r}. It can be {' or '.join(COUNTRIES)}.")
    return COUNTRIES[key]
