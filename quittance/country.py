"""What changes from one country to the next. Everything that isn't here, or named here, is shared.

A country has its own rows, its own published sources and its own words for them. It gets its own Postgres database and its own
Meko datapack too, because a sealed reason names a program or a department there and means nothing anywhere else.

Set QUITTANCE_COUNTRY to choose one. Canada is used when it isn't set.
"""
import datetime as dt
import os
import re
from dataclasses import dataclass, field, replace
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
    growth: str = ("First value ${first_value:,.0f}, now ${current_value:,.0f} after {amendments} amendments.\n"
                   "Started {starts_on}. First end date {first_end}, now {last_end}. ")
    spans: Callable[..., dict] = lambda printed, *reach: {}   # how far a source about a whole program reaches, from the day it was printed
    one_award_named: bool = False               # do the sources name who was given an extension?
    look_through: int = 20                      # how many passages of a search are considered
    kept_going: str = ""                        # a query for how many of a program's grants were extended around a time, where sources say how many
    code: str = r"(?!)"                         # what a program's name carries that its sources may leave out. Nothing, as a rule
    group: Callable[[dict], object] = lambda f: f.get("program")    # leads one reason might settle together. The largest of each is read
    busy: int = 3                               # where a group has this many
    how_chosen: str = ("Of the leads that an extension or a new name could explain, the {largest} largest from each check, and the largest "
                       "in every program that had 3 or more. Leads about a grant to one named person were left out.")
    folder: str = ""                            # where its pages go on the site
    rows: str = ""                              # how many published rows were loaded, as the pages say it
    paper: str = "note"                         # what one of its sources is called
    shelf: str = ""                             # and how many sources the library holds
    suits: Callable[[dict, dict], bool] | None = None   # can this source be about this lead at all? Asked in code, before the model reads it
    credit: str = ""                            # what the pages say about where the records come from
    number: Callable[[dict], str] = lambda r: r["ref_number"]   # what a published row is called on a page
    grew: str = ("This agreement was first published at {first}. After {amendments} amendment{s} it stands at {current}, "
                 "{times_larger:g} times as much.")
    two_rows: str = "The first and latest published versions of one agreement with {where}."

    @property
    def sources(self):
        return import_module(f".{self.library}", __package__)

    @property
    def load(self):
        return import_module(f".{self.loader}", __package__)


def one_extension(printed: str, months: int = 0, coming: bool = False) -> dict:
    """A United States notice is about the grants due to end around then, and adds the time it says, or two years at most.
    One that says what will be done can't explain what had been done long before."""
    day, year = dt.date.fromisoformat(printed), dt.timedelta(days=366)
    return {"due_from": (day - (dt.timedelta(days=61) if coming else year)).isoformat(), "due_to": (day + year).isoformat(),
            "max_extra_days": min(800, months * 31 + 31) if months > 0 else 800}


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
    shelf="7,686 government notes", rows="1,383,317",   # as loaded on 25 December 2026
    credit=("<p>Built on the Government of Canada’s published grants and contributions, read on 25 December 2026. A lead is something\n"
            "to look into. It is never a claim of wrongdoing.</p>\n"
            "<p>Contains information licensed under the <a href=\"https://open.canada.ca/en/open-government-licence-canada\">Open Government "
            "Licence – Canada</a>.</p>"),
    # The research councils publish a grant to a university under the name of the researcher who holds it.
    is_person=lambda name, kind, org: not ORGANIZATION.search(name) and (kind == "P" or (org in COUNCILS and name.count(",") == 1)))

# The same records with another shelf beside them: what the federal budgets give money to. It is for the leads a first run left open.
CANADA_BUDGETS = replace(
    CANADA, key="canada-budgets", library="budgets", checks=("grew_by_amendment",), paper="budget", shelf="1,707 budget measures",
    how_chosen=("Every open lead whose program a budget names in the two years before its last amendment, where the budget says for which "
                "years it pays and the agreement's added time falls inside them. Leads about a grant to one named person were left out."),
    searching=("\n\nYou can search {n:,} measures from every federal budget since 2016. Each says what gets money, how much and for which years. "
               "They talk about programs and almost never name a recipient. Write two or three short searches, about the program only, that "
               "would find the money it was given. First write the program's own name in full, with any initials in it spelled out, and leave "
               "out the project's title."),
    reading=("The money goes out under the program '{program}' at {department}. One of its agreements started on {starts_on}, was due to end "
             "on {first_end}, and was amended to run until {last_end} for more money.\n\nFrom the federal budget tabled on {date}:\n\n{text}\n\n"
             "Does this budget give this program, by name, more money or more years? It has to be the same program: a new program, one that "
             "sounds alike, or a wider subject that this program has something to do with doesn't count, and neither does money for one place, "
             "one project or one organization.\n"
             "If it does, copy the one sentence that gives the program the money into quote, word for word, and write the reason as one plain "
             "sentence about the program that a stranger could follow, with the years, without mentioning the budget's page. If not, leave "
             "quote and reason empty."),
    suits=lambda note, facts: import_module(".budgets", __package__).suits(note, facts))

# And a register that knows what an organization is called now, for names that stopped.
CANADA_REGISTER = replace(
    CANADA, key="canada-register", library="register", checks=("went_quiet",), paper="register", shelf="the lists of charities",
    how_chosen="Every open lead about an organization that the government's lists of charities show under more than one name.",
    suits=lambda charity, facts: import_module(".register", __package__).suits(charity, facts))

UNITED_STATES = Country(
    key="us", name="the United States", grants="United States government grants", schema="united_states.sql", loader="usaspending",
    library="notices",
    # One agency's file can't show that an organization stopped being funded, because another agency may have taken over.
    checks=("grew_by_amendment",),
    # A round usually runs three to five years, so one more year on the same terms adds a fifth or more. The grants are smaller too.
    params={"grew_by_amendment": {"times": 1.2, "increase": 250_000}},
    searching=("\n\nYou can search {n:,} notices the agency has printed in the Federal Register. Some of them announce that grants of one "
               "program were extended or given more money without a new competition. Write two or three short searches, about the program "
               "only, that would find such a notice. First write the name the agency itself uses for the program, in full. The records and the federal "
               "listing may both word it differently. Leave out its code and the recipient."),
    reading=("The money goes out under the program '{program}' at {department}. One of its grants, to {recipient}, was due to end on {first_end}. "
             "It was kept going until {last_end} and given more money.\n\nA notice printed on {date}:\n\n{text}\n\n"
             "Does this notice say that grants of this program, or this recipient's own grant, were extended or given more money for more "
             "time? It has to be the same program: a different program that sounds alike doesn't count. Neither does a notice that extends "
             "a deadline for applications or comments, invites applications, or only describes the program.\n"
             "If it does say so, copy the one sentence that says it into quote, word for word, and write the reason as one plain "
             "sentence about the program that a stranger could follow, without mentioning the notice. If not, leave quote and reason empty."),
    naming=CANADA.naming.replace("its name in the other official language", "its trading name"),
    record=lambda r: f"https://www.usaspending.gov/award/{quote(r['agreement'])}",
    is_person=lambda name, kind, org: kind == "P" or "REDACTED" in name.upper(),
    growth=("Federal listing: {listing}\nThis round of the grant started on {starts_on} and was due to end on {first_end}. It had been given "
            "${first_value:,.0f} for that. It was then kept going until {last_end}, and has been given ${current_value:,.0f} in all.\n"),
    one_award_named=True, look_through=50,
    # Its sources are about one time, so grants of one program that were due to end in different years are different groups.
    group=lambda f: (f["program"], f["first_end"][:4]), busy=1,
    how_chosen=("Of the leads that an extension could explain, the {largest} largest, and the largest in every program for every year in which "
                "its grants were due to end. Leads about a grant to one private person were left out."),
    kept_going=("select count(*) from grants.rounds r join grants.rows l on l.row_id = r.last_row "
                "where l.program = %s and r.planned_end between %s and %s"),
    spans=one_extension, code=r"\s*\([A-Z][A-Z0-9]{2}\)$", folder="us", paper="notice", rows="404,954", shelf="2,504 public notices", number=lambda r: r["agreement"].split("_")[2],
    credit=("<p>Built on USAspending’s published grants of the Health Resources and Services Administration, from the files of 6 December "
            "2026, and on the agency’s notices in the Federal Register, read on 28 December 2026. A lead is something to look into. It is "
            "never a claim of wrongdoing.</p>"),
    grew=("This grant was due to end on {first_end}, and had been given {first} for that. It was kept going until {last_end} and given "
          "{current} in all, {times_larger:g} times as much."),
    two_rows="The last payment under the plan, and the last one after it was extended, for one grant from {where}.")

COUNTRIES = {c.key: c for c in (CANADA, CANADA_BUDGETS, CANADA_REGISTER, UNITED_STATES)}


def here() -> Country:
    key = os.environ.get("QUITTANCE_COUNTRY") or CANADA.key
    if key not in COUNTRIES:
        raise SystemExit(f"QUITTANCE_COUNTRY is {key!r}. It can be {' or '.join(COUNTRIES)}.")
    return COUNTRIES[key]
