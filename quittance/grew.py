"""An agreement that grew by amendment. Does its program pay by extending agreements it already has?

The investigator searches the country's own sources for the program, reads the closest passages that name it, and has to copy the sentence
that says so. Code then checks the sentence is there, that it speaks for the whole program, and that its dates reach this agreement.
"""
import datetime as dt
import re

from . import checks
from .country import here
from .model import NoAnswer
from .reasons import Quittance
from .thinking import TEXT, describe, quoted_in, shape, squeezed

YEARLY_TIMES = 1.5      # A house rule, not the model's choice: beyond this, more money per year isn't "just longer".
PASSAGES = 5
LOOKS_BACK = dt.timedelta(days=366)     # a note can tell of an extension made in the year before it, not of one made long ago

SEARCHES = shape(program_name_in_full=TEXT, searches={"type": "array", "items": TEXT, "minItems": 2, "maxItems": 3})
READ = shape(program_the_note_is_about=TEXT, says_it_was_extended={"type": "boolean"}, quote=TEXT, reason=TEXT)
AGREEMENTS, MONEY, SERVICE = "existing agreements run longer", "the program runs longer or got more money", "new people or new services"
ONE, NOTHING = "one single agreement or project", "none of these"
SCOPE = shape(what_the_sentence_says=TEXT, what_was_extended={"type": "string", "enum": [AGREEMENTS, MONEY, SERVICE, ONE, NOTHING]})
CALLED = shape(name_in_the_titles=TEXT)
DONE, COMING = "it has already been done", "it is being done now or will be done"
REACH = shape(who_gets_what_and_how_long=TEXT, recipients={"type": "integer", "minimum": 0}, months_added={"type": "integer", "minimum": 0},
              when={"type": "string", "enum": [DONE, COMING]})
SPEAKS_FOR = ("A note about the program '{program}' says:\n\n“{quote}”\n\nIn a few words, say what this sentence says was extended, renewed or "
              f"given more. Then choose what that is: '{AGREEMENTS}', '{MONEY}', '{SERVICE}' when the program only opened to more people "
              f"or offered more, even for a set time, '{ONE}' when it is about one recipient's agreement and not the others, or '{NOTHING}'.")
TITLES = ("The records call a program '{program}'. Its federal listing is '{listing}'.\n\nA search brought back notices with these titles:\n{titles}"
          "\n\nThe agency may use another name for the same program in its notices. If one of these titles names this program, give that "
          "name as the title writes it. A title that would fit any program, or that names another program, doesn't count. If none does, "
          "leave it empty.")
HOW_FAR = ("A notice printed on {date} says:\n\n{text}\n\nIn a few words, say who gets more time or money, and for how long. Then answer three "
           "questions. How many recipients get it? Answer 0 only if it says all of them, or gives no number. How many months does it add "
           "for each of them? A year is 12. Answer 0 only if it doesn't say. And by the tense of its verbs, does it say that "
           f"'{DONE}', as in 'provided' or 'was awarded', or that '{COMING}', as in 'is extending' or 'will provide'?")

EXTENDED = re.compile(r"extend|extension|renew|additional|increas|prolong|top.?up|\$|over the next|more years", re.I)

COMMON = {"program", "programme", "contribution", "contributions", "funding", "project", "projects", "support", "initiative", "stream",
          "grants", "for", "and", "the", "with", "from", "in", "of", "to", "la", "le", "des", "de"}


def names(passage: str, recorded: str, in_full: str = "", share: float = 0.75) -> bool:
    """Does the passage name the program? Its recorded name counts, or that name with its initials spelled out."""
    said, recorded = set(squeezed(passage).split()), re.sub(here().code, "", recorded)
    recorded, in_full = ([w for w in squeezed(name).split() if w not in COMMON and len(w) > 1] for name in (recorded, in_full))
    for own in (recorded, in_full if set(recorded) & set(in_full) else []):
        if len(own) < 3:        # "Future Skills" has to stand there as a name, not as two words that happen to be in the text
            if own and f" {' '.join(own)} " in f" {squeezed(passage)} ":
                return True
        elif sum(w in said for w in own) >= share * len(own):
            return True
    return False


ANYONE = set("department of health public primary care state county city services service human community center centers and medical".split())


def says_who(passage: str, recipient: str) -> bool:
    """Does the passage name this recipient, as a name and not as words that happen to be in it?"""
    passage, recipient = (squeezed(re.sub(r"['’]", "", t)) for t in (passage, recipient))
    name = re.sub(r"^the | (the|inc|incorporated|llc|corp|corporation|ltd)$", "", re.sub(r" (inc|incorporated|llc)( the)?$", "", recipient))
    return len(name.split()) >= 3 and not set(name.split()) <= ANYONE and f" {name} " in f" {passage} "


def could_be_longer(lead: checks.Lead) -> bool:
    """Whether an extension could explain it at all. If it pays far more per year, no note about one can."""
    return lead.check != "grew_by_amendment" or (lead.facts.get("yearly_times") or 99) <= YEARLY_TIMES


class WhyItGrew:
    def why_it_grew(self, lead, trace):
        program = lead.facts.get("program")
        if not program:
            return None, "The records name no program, so there is nothing to look up."
        if not could_be_longer(lead):
            return None, "It pays more per year than a longer agreement explains, so no note was read."
        plan = self.think(trace, "what to search for", self.role, describe(lead) + self.place.searching.format(n=len(self.notes)),
                          SEARCHES, 200)
        due = lead.facts["first_end"]
        first = [f"{program}: existing agreements have been extended"]
        if self.place.kept_going:       # its sources are about one time, so the year is worth asking for
            year = int(due[:4])
            first = [f"{re.sub(self.place.code, '', program)} extension with funds {y}" for y in (year - 1, year, year + 1)]
        found = [p for p in self.look_up(trace, [*first, *plan["searches"]]) if p["note"] in self.notes and self.near(p["note"], due)]
        called = self.agencys_name(lead, found, trace) if self.place.kept_going else ""

        def names_it(text):
            return names(text, program, plan["program_name_in_full"]) or bool(called) and names(text, called)
        if self.place.one_award_named:      # a notice about this very recipient comes before one about the whole program
            found.sort(key=lambda p: not says_who(p["text"], lead.facts["recipient"]))
        passages = [p for p in found if names_it(p["text"])][:PASSAGES]
        [s for s in trace.steps if s["kind"] == "look_up"][-1]["naming_the_program"] = [p["note"] for p in passages]
        if not passages:
            return None, "No note in the library names this program."
        dropped = ""
        for p in passages:
            note = self.notes[p["note"]]
            try:
                said = self.think(trace, "whether a note explains it", self.role, self.place.reading.format(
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
            scope = self.think(trace, "whether the sentence speaks for the whole program", self.role, SPEAKS_FOR.format(
                program=program, quote=said["quote"]), SCOPE, 260, note=p["note"])
            if scope["what_was_extended"] in (SERVICE, NOTHING):
                dropped = " One note says something else was extended, not the time or the money."
                continue
            # A notice that names this very recipient can explain its grant, and nobody else's.
            alone = scope["what_was_extended"] == ONE
            mine = self.place.one_award_named and says_who(p["text"], lead.facts["recipient"])
            if alone and not mine:
                dropped = " One note says a single agreement was extended, which says nothing about the others."
                continue
            # A note about one pilot or project inside the program can explain that project. It can't speak for the whole program.
            whole, reach = not alone and names_it(said["program_the_note_is_about"]), ()
            if self.place.kept_going:
                enough, reach, why = self.how_far(lead, note, p, trace)
                if whole and not enough and not mine:
                    dropped = f" {why}"
                    continue
                whole = whole and enough
            if not whole and not mine and not names(lead.facts.get("title") or "", said["program_the_note_is_about"], share=0.5):
                dropped = f" One note is about {said['program_the_note_is_about']}, which isn't the whole program or this project."
                continue
            written, why = self.tested(Quittance(
                check=lead.check, reason="program_design" if whole else "explained_once", because=said["reason"],
                decided_by=self.name, program=program if whole else None, subject=None if whole else lead.subject,
                evidence=(f"{note['title_en']}, {note['date_received'][:10]}: {self.place.sources.address(note)}", f"“{said['quote']}”"),
                max_yearly_times=YEARLY_TIMES if whole else None, max_value=None if whole else lead.facts["current_value"],
                started_to=note["date_received"][:10],
                ran_until=(dt.date.fromisoformat(note["date_received"][:10]) - LOOKS_BACK).isoformat(),
                **self.place.spans(note["date_received"][:10], *reach), decided_on=dt.date.today().isoformat(),
                id=checks.digest([program if whole else lead.subject, p["note"], said["quote"]])[:12]), lead, trace, said["reason"])
            if written:
                return written, why
            dropped = f" {why}"
        return None, (f"None of the {len(passages)} closest notes on this program says it extended its agreements or was renewed."
                      if len(passages) > 1 else "The one note on this program doesn't say it extended its agreements or was renewed.") + dropped

    def near(self, note: str, due: str) -> bool:
        """Printed around the time the grant was due to end, in a country whose sources are about one time. Anywhere else, any time."""
        around = self.place.spans(self.notes[note]["date_received"][:10])
        return not around or around["due_from"] <= due <= around["due_to"]

    def agencys_name(self, lead, found, trace) -> str:
        """What the agency calls the program in its own notices, if one of the titles the search returned says so."""
        titles = list(dict.fromkeys(self.notes[p["note"]]["title_en"] for p in found))[:10]
        if not titles:
            return ""
        said = self.think(trace, "what the agency calls the program", self.role, TITLES.format(
            program=lead.facts["program"], listing=lead.facts["listing"], titles="\n".join(f"- {t}" for t in titles)), CALLED, 80)
        name = said["name_in_the_titles"].strip()
        return name if name and any(squeezed(name) in squeezed(t) for t in titles) else ""

    def how_far(self, lead, note, passage, trace) -> tuple[bool, tuple, str]:
        """A notice about 19 grants can't speak for a program that kept 200 going. The number is the notice's, the count is ours."""
        date = note["date_received"][:10]
        said = self.think(trace, "how many grants it covers and for how long", self.role, HOW_FAR.format(date=date, text=passage["text"]),
                          REACH, 140, note=passage["note"])
        reach = said["months_added"], said["when"] == COMING
        around = self.place.spans(date, *reach)
        with trace.step("count", "postgres", asked=f"{lead.facts['program']}, due to end from {around['due_from']} to {around['due_to']}") as did:
            did["found"] = kept = self.db.execute(self.place.kept_going, (lead.facts["program"], around["due_from"], around["due_to"])).fetchone()[0]
        if not said["recipients"] and not said["months_added"]:      # nothing in it to hold against the records
            return False, reach, "One notice says neither how many grants it is about nor for how long."
        several = said["recipients"] == 0 or said["recipients"] * 2 >= kept
        return several, reach, f"One notice is about {said['recipients']} grants, and {kept} of this program's were kept going around then."

    def look_up(self, trace, searches):
        best = {}
        for words in searches:
            with trace.step("look_up", "knowledgebase_search", asked=words) as did:
                hits = self.library.passages(self.desk, self.name, words, self.place.look_through)
                did["found"] = [{"note": h["note"], "score": h["score"]} for h in hits[:PASSAGES]]
            for place, h in enumerate(hits):
                best.setdefault(h["text"], (place, h))
        return [h for _, h in sorted(best.values(), key=lambda x: (x[0], -(x[1]["score"] or 0)))]
