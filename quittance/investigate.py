"""The investigator works out why a lead might be nothing to worry about.

It thinks with the language model and isn't believed: a quote has to be in the source word for word, a new name has to be
in the records, and nothing it writes reaches another agent until the sealer, who didn't write it, has sealed it.
How it looks into an agreement that grew is in grew.py, and into a name that stopped in moved.py.
"""
from . import checks
from .agents import Agent, ask
from .country import here
from .grew import WhyItGrew
from .model import NoAnswer
from .moved import WhereItWent
from .reasons import Quittance, fits
from .trace import Trace

INVESTIGATOR = (
    "You are an investigator on an audit of {grants}. A fixed check raised a lead. Most leads have an "
    "ordinary explanation, and some don't. You look for the ordinary explanation, and you say so plainly when what you "
    "were given does not show one. Never use anything as evidence that you were not shown. A wrong explanation hides a "
    "real problem, so when in doubt the lead stays open. Keep every answer to one or two short sentences.")


class Investigator(WhyItGrew, WhereItWent, Agent):
    def __init__(self, name, db, memory, run, model, library, notes: dict, later):
        super().__init__(name, db, memory, run, model)
        self.place = here()
        self.role = INVESTIGATOR.format(grants=self.place.grants)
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

    def tested(self, quittance, lead, trace, why):
        with trace.step("test", "postgres", quittance=quittance.id) as did:
            did["held"], did["found"] = fits(quittance, lead, self.db)
        return (quittance, f"{why} {did['found']}") if did["held"] else (
            None, f"{why} But the records don't bear it out. {did['found']}")
