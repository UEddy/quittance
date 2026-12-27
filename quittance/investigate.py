"""The investigator works out why a lead might be nothing to worry about.

It thinks with the language model and isn't believed: a quote has to be in the source word for word, a new name has to be
in the records, and nothing it writes reaches another agent until the sealer, who didn't write it, has sealed it.
"""
import datetime as dt
import re

from . import checks
from .agents import Agent, ask
from .library import address
from .model import NoAnswer
from .reasons import NAME_RULES, Quittance, fits, renamed_pairs
from .thinking import TEXT, describe, quoted_in, shape, squeezed
from .trace import Trace

YEARLY_TIMES = 1.5      # A house rule, not the model's choice: beyond this, more money per year isn't "just longer".
PASSAGES = 5
LOOKS_BACK = dt.timedelta(days=366)     # a note can tell of an extension made in the year before it, not of one made long ago
COMPARED = 6

SAME_OR_NOT = (
    "It is the same when the names differ only in initials, word order, spelling, language, or words left out or cut off: "
    "'WMO - World Meteorological Organization' and 'World Meteorological Organization', or 'Ligue contre le cancer' and "
    "'Cancer League'. It is not the same when the name points to another city, branch, member, mission or line of work: "
    "'Lions Club of Moncton' and 'Lions Club of Halifax', or 'Boys Choir of Laval' and 'Girls Choir of Laval'. "
    "First say exactly how the two names differ. Then answer.")

INVESTIGATOR = (
    "You are an investigator on an audit of Canadian government grants. A fixed check raised a lead. Most leads have an "
    "ordinary explanation, and some don't. You look for the ordinary explanation, and you say so plainly when what you "
    "were given does not show one. Never use anything as evidence that you were not shown. A wrong explanation hides a "
    "real problem, so when in doubt the lead stays open. Keep every answer to one or two short sentences.")

SEARCHES = shape(program_name_in_full=TEXT, searches={"type": "array", "items": TEXT, "minItems": 2, "maxItems": 3})
READ = shape(program_the_note_is_about=TEXT, says_it_was_extended={"type": "boolean"}, quote=TEXT, reason=TEXT)
OTHER = shape(other_names={"type": "array", "items": TEXT, "minItems": 0, "maxItems": 5})
SAME = shape(difference=TEXT, same_organization={"type": "boolean"}, reason=TEXT)
AGREEMENTS, MONEY, SERVICE = "existing agreements run longer", "the program runs longer or got more money", "new people or new services"
ONE, NOTHING = "one single agreement or project", "none of these"
SCOPE = shape(what_the_sentence_says=TEXT, what_was_extended={"type": "string", "enum": [AGREEMENTS, MONEY, SERVICE, ONE, NOTHING]})
HABIT = shape(comparison=TEXT, one_habit={"type": "boolean"}, reason=TEXT)
SEARCHING = ("\n\nYou can search {n:,} notes that departments wrote to brief their ministers. The notes talk about programs and "
             "almost never name a recipient. Write two or three short searches, about the program only, that would find whether it "
             "was renewed, extended or given more money. First write the program's own name in full, with any initials in it "
             "spelled out, and leave out the project's title.")
READING = ("The money goes out under the program '{program}' at {department}. One of its agreements started on {starts_on} and "
           "was amended until it was worth far more.\n\nA note written for the minister on {date}:\n\n{text}\n\n"
           "Does this note say that this program, by name or as a stream of it, extended agreements it already had, or was itself "
           "renewed, extended or given more money for more years? That is enough to explain why its agreements grow by amendment. "
           "The note won't name the recipient, and it doesn't need to. It has to be the same program: a different program that "
           "sounds alike doesn't count, and neither does a note that only describes the program or promises to consider it.\n"
           "If it does say so, copy the one sentence that says it into quote, word for word, and write the reason as one plain "
           "sentence about the program that a stranger could follow, without mentioning the note. If not, leave quote and reason empty.")
SPEAKS_FOR = ("A note about the program '{program}' says:\n\n“{quote}”\n\nIn a few words, say what this sentence says was extended, renewed or "
              f"given more. Then choose what that is: '{AGREEMENTS}', '{MONEY}', '{SERVICE}' when the program only opened to more people "
              f"or offered more, even for a set time, '{ONE}' when it is about one recipient's agreement and not the others, or '{NOTHING}'.")
NAMING = ("\n\nIt may still be funded under another name. List other names the same organization could be published under: its "
          "full name if this one is short or cut off, its name in the other official language, or the name it took after a "
          "merger or a sale if you know of one. List none if you know of none.")
ONE_HABIT = ("Is this one habit in how the department wrote names, so that each pair is one organization written two ways? The pairs "
             "are different organizations from each other, and that is expected. Say no if within any pair the two names look like "
             "two different organizations. Write the reason as one plain sentence about how the department used to write names "
             "and how it writes them now.")


EXTENDED = re.compile(r"extend|extension|renew|additional|increas|prolong|top.?up|\$|over the next|more years", re.I)
COMMON = {"program", "programme", "contribution", "contributions", "funding", "project", "projects", "support", "initiative", "stream",
          "grants", "for", "and", "the", "with", "from", "in", "of", "to", "la", "le", "des", "de"}


def names(passage: str, recorded: str, in_full: str = "", share: float = 0.75) -> bool:
    """Does the passage name the program? Its recorded name counts, or that name with its initials spelled out."""
    said = set(squeezed(passage).split())
    recorded, in_full = ([w for w in squeezed(name).split() if w not in COMMON and len(w) > 1] for name in (recorded, in_full))
    for own in (recorded, in_full if set(recorded) & set(in_full) else []):
        if len(own) < 3:        # "Future Skills" has to stand there as a name, not as two words that happen to be in the text
            if own and f" {' '.join(own)} " in f" {squeezed(passage)} ":
                return True
        elif sum(w in said for w in own) >= share * len(own):
            return True
    return False


def could_be_longer(lead: checks.Lead) -> bool:
    """Whether an extension could explain it at all. If it pays far more per year, no note about one can."""
    return lead.check != "grew_by_amendment" or (lead.facts.get("yearly_times") or 99) <= YEARLY_TIMES


class Investigator(Agent):
    def __init__(self, name, db, memory, run, model, library, notes: dict, later):
        super().__init__(name, db, memory, run, model)
        self.library, self.notes, self.later = library, notes, later
        self.desk = library.open_case(name, f"Reading for {run}", run, {"key": "reading"})

    def investigate(self, lead: checks.Lead, handed_over_in: str = "") -> tuple[Quittance | None, str]:
        """Returns a reason nobody has sealed yet, if it found one, and the case it was found in."""
        trace = Trace()
        case = self.memory.open_case(self.name, f"Investigate: {lead.facts['recipient']}", self.run,
                                     {"key": lead.id, "check": lead.check})
        known, why = self.explained(lead, case, trace)
        written = None
        if not known:
            try:
                written, why = (self.why_it_grew if lead.check == "grew_by_amendment" else self.where_it_went)(lead, trace)
            except NoAnswer as error:
                why = f"The model gave no usable answer. {error}"
        kept = {"kind": "investigation", "lead": lead.id, "handed_over_in": handed_over_in, "steps": trace.steps,
                "quittance": written and written.id, "covered_by": known and known.id}
        with trace.step("keep", "artifact_put") as did:
            did["file"] = self.memory.keep_file(case, self.name, f"thinking-{lead.id}.json", {
                "lead": lead.packet(), "model": self.model.about(), "thoughts": trace.thoughts})
        if written:
            with trace.step("write", "memory_add", sources=len(written.evidence)) as did:
                did["memory"] = kept["memory"] = self.memory.propose(
                    case, self.name, written.text(), {"kind": "quittance-proposed", "quittance_id": written.id})
        self.memory.record(case, self.name, f"Why might this be ordinary? {ask(lead)}",
                           written.text() if written else f"Covered by quittance {known.id}." if known else "Left open.", why,
                           ["Ask shared memory first", "Think about where to look", "Search the notes or the later records",
                            "Read what came back", "Test it on the records", "Write a reason, or leave the lead open"], kept)
        return written, case

    # An agreement that grew. Does the program pay by extending agreements it already has?

    def why_it_grew(self, lead, trace):
        program = lead.facts.get("program")
        if not program:
            return None, "The records name no program, so there is nothing to look up."
        if not could_be_longer(lead):
            return None, "It pays more per year than a longer agreement explains, so no note was read."
        plan = self.think(trace, "what to search for", INVESTIGATOR, describe(lead) + SEARCHING.format(n=len(self.notes)),
                          SEARCHES, 200)
        passages = [p for p in self.look_up(trace, [f"{program}: existing agreements have been extended", *plan["searches"]])
                    if p["note"] in self.notes and names(p["text"], program, plan["program_name_in_full"])][:PASSAGES]
        trace.steps[-1]["naming_the_program"] = [p["note"] for p in passages]
        if not passages:
            return None, "No note in the library names this program."
        dropped = ""
        for p in passages:
            note = self.notes[p["note"]]
            try:
                said = self.think(trace, "whether a note explains it", INVESTIGATOR, READING.format(
                    date=note["date_received"][:10], text=p["text"], **lead.facts), READ, 400, note=p["note"])
            except NoAnswer as error:
                dropped = f" One note was passed over, because the model gave no usable answer. {error}"
                continue
            if not said["says_it_was_extended"]:
                continue
            with trace.step("check", "library", note=p["note"], quote=said["quote"]) as did:
                there = quoted_in(said["quote"], p["text"])
                did["held"] = there and bool(EXTENDED.search(said["quote"]))
                did["found"] = ("The quote is in the note, word for word." if did["held"] else
                                "The quote is in the note, but it says nothing about an extension or new money." if there else
                                "The quote isn't in the note it was taken from.")
            if not did["held"]:
                dropped = f" One reason was dropped by a check. {did['found']}"
                continue
            scope = self.think(trace, "whether the sentence speaks for the whole program", INVESTIGATOR, SPEAKS_FOR.format(
                program=program, quote=said["quote"]), SCOPE, 260, note=p["note"])
            if scope["what_was_extended"] in (SERVICE, NOTHING):
                dropped = " One note says something else was extended, not the time or the money."
                continue
            if scope["what_was_extended"] == ONE:
                dropped = " One note says a single agreement was extended, which says nothing about the others."
                continue
            # A note about one pilot or project inside the program can explain that project. It can't speak for the whole program.
            whole = names(said["program_the_note_is_about"], program, plan["program_name_in_full"])
            if not whole and not names(lead.facts.get("title") or "", said["program_the_note_is_about"], share=0.5):
                dropped = f" One note is about {said['program_the_note_is_about']}, which isn't the whole program or this project."
                continue
            written, why = self.tested(Quittance(
                check=lead.check, reason="program_design" if whole else "explained_once", because=said["reason"],
                decided_by=self.name, program=program if whole else None, subject=None if whole else lead.subject,
                evidence=(f"{note['title_en']}, {note['date_received'][:10]}: {address(note)}", f"“{said['quote']}”"),
                max_yearly_times=YEARLY_TIMES if whole else None, max_value=None if whole else lead.facts["current_value"],
                started_to=note["date_received"][:10],
                ran_until=(dt.date.fromisoformat(note["date_received"][:10]) - LOOKS_BACK).isoformat(), decided_on=dt.date.today().isoformat(),
                id=checks.digest([program if whole else lead.subject, p["note"], said["quote"]])[:12]), lead, trace, said["reason"])
            if written:
                return written, why
            dropped = f" {why}"
        return None, (f"None of the {len(passages)} closest notes on this program says it extended its agreements or was renewed."
                      if len(passages) > 1 else "The one note on this program doesn't say it extended its agreements or was renewed.") + dropped

    def look_up(self, trace, searches):
        best = {}
        for words in searches:
            with trace.step("look_up", "knowledgebase_search", asked=words) as did:
                hits = self.library.passages(self.desk, self.name, words)
                did["found"] = [{"note": h["note"], "score": h["score"]} for h in hits[:PASSAGES]]
            for place, h in enumerate(hits):
                best.setdefault(h["text"], (place, h))
        return [h for _, h in sorted(best.values(), key=lambda x: (x[0], -(x[1]["score"] or 0)))]

    # A name that stopped. Is the same organization funded under another one?

    def where_it_went(self, lead, trace):
        f = lead.facts
        others = self.think(trace, "other names it may have", INVESTIGATOR, describe(lead) + NAMING, OTHER, 200)["other_names"]
        with trace.step("names", "postgres", asked=[f["recipient"], *others]) as did:
            found = {}
            for name in [f["recipient"], *others]:
                for c in self.later.like(name, f["department"], str(f["last_start"]), COMPARED):
                    if c["score"] > found.get(c["recipient_key"], c)["score"] or c["recipient_key"] not in found:
                        found[c["recipient_key"]] = c
            closest = sorted(found.values(), key=lambda c: -c["score"])[:COMPARED]
            did["found"] = [{"recipient": c["recipient"], "score": c["score"]} for c in closest]
        for c in closest:
            said = self.think(
                trace, "whether a later name is the same organization", INVESTIGATOR,
                "An organization stopped appearing in the records. Is a later name the same organization?\n\n"
                f"STOPPED: {f['recipient']}\nFunded by {f['department']}, program: {f.get('program') or 'not given'}. "
                f"Last agreement {f['last_start']}.\n\nLATER: {c['recipient']}\n"
                f"Funded by {', '.join(filter(None, c['departments']))}, program: "
                f"{', '.join(p[:60] for p in c['programs'] if p) or 'not given'}. {c['first_start']} to {c['last_start']}.\n\n"
                f"{SAME_OR_NOT}", SAME, 260, name=c["recipient"])
            if said["same_organization"]:
                return self.renamed(lead, c, said, trace)
        return None, ("None of the closest later names is the same organization." if closest else
                      "No later record carries a name like it.")

    def renamed(self, lead, new, said, trace):
        f = lead.facts
        quittance = Quittance(
            check=lead.check, reason="continues_as", because=f"'{f['recipient']}' is now published as '{new['recipient']}'. {said['reason']}",
            decided_by=self.name, subject=lead.subject,
            continues_as=new["recipient_key"], decided_on=dt.date.today().isoformat(),
            evidence=(f"Published as '{f['recipient']}' until {f['last_start']}, by {f['department']}",
                      f"Published as '{new['recipient']}' from {new['first_start']} to {new['last_start']}, by "
                      f"{', '.join(filter(None, new['departments']))}"),
            id=checks.digest(["continues_as", lead.subject, new["recipient_key"]])[:12])
        # If the department wrote many names the same old way, one reason can cover them all.
        for rule, meaning in NAME_RULES.items():
            with trace.step("names", "postgres", asked=meaning) as did:
                did["found"] = pairs = renamed_pairs(self.db, lead, rule)[:8]
            if len(pairs) < 3 or pairs[0][0] != f["recipient"]:
                continue
            shown = "\n".join(f"'{old}', now '{now}'" for old, now in pairs)
            habit = self.think(trace, "whether it is a habit of the department", INVESTIGATOR,
                               f"{f['department']} stopped using some names. These are the later names closest to them:\n{shown}\n\n"
                               f"The suggested habit: {meaning}\n{ONE_HABIT}", HABIT, 400)
            if habit["one_habit"]:
                quittance = Quittance(
                    check=lead.check, reason="department_renamed", because=habit["reason"], decided_by=self.name,
                    evidence=tuple(f"Published as '{old}', now as '{now}'" for old, now in pairs), department=f["department"],
                    name_rule=rule, decided_on=quittance.decided_on,
                    id=checks.digest(["department_renamed", f["department"], rule])[:12])
                break
        return self.tested(quittance, lead, trace, quittance.because)

    def tested(self, quittance, lead, trace, why):
        with trace.step("test", "postgres", quittance=quittance.id) as did:
            did["held"], did["found"] = fits(quittance, lead, self.db)
        return (quittance, f"{why} {did['found']}") if did["held"] else (
            None, f"{why} But the records don't bear it out. {did['found']}")
