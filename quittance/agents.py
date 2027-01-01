"""Auditors raise leads. An investigator explains some, a sealer checks each reason, and every later auditor can use it.

A lead is dropped only when three things agree, and each is kept as a step of the decision's trace:

  1. Meko's search finds a sealed reason.                        Agent.explained, step "search"
  2. The reason holds on this lead's own rows in Postgres.       reasons.fits, step "test"
  3. The model says it makes sense here, and nobody withdrew it. Agent.judge, steps "think" and "withdrawn"

The model isn't asked again about the very lead a reason was written for.

The sealer never trusts the agent that wrote a reason. It looks the quote or the name up again itself, then asks how the
reason could be wrong. An agent can't seal its own. The investigator is in investigate.py.
"""
from dataclasses import dataclass

from . import checks
from .country import here
from .model import NoAnswer
from .reasons import MARK, WITHDRAWN, Quittance, fits, read, withdrawal_text, withdrawn_ids
from .thinking import TEXT, Thinker, covers, describe, quoted_in, shape
from .trace import Trace

AUDITOR = (
    "You are an auditor of {grants}. A fixed check raised a lead, and shared memory holds a reason that "
    "another agent wrote while looking at a different lead. Decide whether that reason really explains this one. Dropping a "
    "lead for the wrong reason hides a real problem. Keep every answer to one or two short sentences.")
SEALER = (
    "You are the sealer on an audit of {grants}. Another agent has written a reason for dropping a lead, and "
    "once you seal it every other agent will rely on it. You look at the evidence yourself and decide whether a careful person "
    "would accept it. Two mistakes matter: treating two different organizations as one, and using what a note says about one "
    "program for another. Small slips of spelling or punctuation, a missing 'The', and names cut short by the records don't "
    "matter. Dates and amounts are checked on the records separately, so leave them out of it. Keep every answer to one or two "
    "short sentences.")
EXPLAINS = shape(what_the_records_show=TEXT, explains_this_lead={"type": "boolean"}, why=TEXT)
VERDICT = shape(what_the_evidence_shows=TEXT, how_it_could_be_wrong=TEXT, seal={"type": "boolean"}, why=TEXT)


@dataclass
class Decision:
    lead: checks.Lead
    raised: bool
    why: str
    quittance: str | None
    case: str


def ask(lead: checks.Lead) -> str:
    f = lead.facts
    return (f"Has {lead.check.replace('_', ' ')} been cleared for {f['recipient']} "
            f"in {f.get('program') or 'any program'} at {f.get('department')}? {lead.subject}")


class Agent(Thinker):
    """What auditors and the investigator share: asking shared memory, and not believing what it says."""

    def __init__(self, name: str, db, memory, run: str = "", model=None):
        super().__init__(name, memory, model, run)
        self.db = db

    def explained(self, lead: checks.Lead, case: str, trace: Trace) -> tuple[Quittance | None, str]:
        """The first sealed reason that holds for this lead, tested on the records and then thought about."""
        question = ask(lead)
        with trace.step("search", "knowledgebase_search", asked=question) as did:
            found = self.memory.approved(case, self.name, question)
            reasons = [q for q in read(f.text for f in found) if q.sealed_by]
            source = {q.id: f for f in found for q in read([f.text])}
            did["found"] = [{"quittance": q.id, "memory": source[q.id].memory, "score": source[q.id].score} for q in reasons]
        close = []
        for quittance in reasons:
            with trace.step("test", "postgres", quittance=quittance.id) as did:
                ok, reason = fits(quittance, lead, self.db)
                did |= {"held": ok, "found": reason}
            if ok:
                # A search returns the closest records, so ask for the withdrawal by name before relying on this.
                with trace.step("withdrawn", "knowledgebase_search", quittance=quittance.id) as did:
                    did["found"] = quittance.id in withdrawn_ids(f.text for f in self.memory.approved(
                        case, self.name, f"Withdrawn: quittance {quittance.id} no longer holds."))
                if did["found"]:
                    ok, reason = False, "It was withdrawn."
            if ok and self.model and quittance.subject != lead.subject:
                said = self.judge(lead, quittance, reason, trace)
                if not said["explains_this_lead"]:
                    ok, reason = False, said["why"]
                    close.append(f"Quittance {quittance.id} passed its test on the records and was still not used. {reason}")
            if ok:
                return quittance, f"{quittance.because} {reason} Written by {quittance.decided_by}, sealed by {quittance.sealed_by}."
            if quittance.check == lead.check and lead.subject == quittance.subject:
                close.append(f"Quittance {quittance.id} was found but not used. {reason}")
        return None, " ".join(close) or "Nothing sealed in shared memory explains it."

    def judge(self, lead: checks.Lead, quittance: Quittance, shown: str, trace: Trace) -> dict:
        """The records allow the reason. Does it make sense here? Only asked about a reason written for another lead."""
        f, about = lead.facts, describe(lead)
        if quittance.program:
            about = (f"Lead: an agreement in the program '{f.get('program')}' at {f['department']} was extended by amendment.\n"
                     f"Recipient: {f['recipient']}\nProject: {str(f.get('title') or 'not given')[:160]}"
                     + (f"\nFederal listing: {f['listing']}" if f.get("listing") else ""))
            settled = ("The dates and the yearly amount are already checked, and they pass. One question is left: are the reason and its "
                       "evidence about this agreement's program, or about something else, such as one pilot, one project or another "
                       "program? Say no if they are about something else.")
        else:
            habit = {"was_cut_short": " This department's older rows cut long names off partway, so an old name can be only the first "
                                      "words of the newer one.",
                     "drop_before_dash": " This department's older rows put initials and a dash first."}.get(quittance.name_rule, "")
            settled = (f"This lead was raised because '{lead.facts['recipient']}' stopped appearing. It is explained if nothing really "
                       f"stopped, because the same organization is still funded under a later name.{habit} Is the later name the same "
                       "organization? Say no if it is another branch, mission, member or line of work.")
        asked = (f"{about}\n\nReason in shared memory, about {covers(quittance)}: {quittance.because}\nIts evidence:\n"
                 + "\n".join(f"- {e}" for e in quittance.evidence[:4])
                 + ("" if quittance.program else f"\n\nTested on this lead: {shown}") + f"\n\n{settled}")
        try:
            return self.think(trace, "whether the reason explains this lead", AUDITOR.format(grants=here().grants), asked, EXPLAINS, 300, quittance=quittance.id)
        except NoAnswer as error:
            return {"explains_this_lead": False, "why": str(error)}


class Auditor(Agent):
    def look(self, check: str, **options) -> list[Decision]:
        return [self.decide(lead) for lead in checks.run(self.db, check, **options)]

    def decide(self, lead: checks.Lead, again: str = "") -> Decision:
        """`again` names the withdrawn reason that makes an earlier decision worth a second look, in the same case."""
        trace = Trace()
        case = self.memory.open_case(self.name, f"{lead.check}: {lead.facts['recipient']}", self.run,
                                     {"key": lead.id, "check": lead.check})
        trace.steps.append({"kind": "query", "tool": "postgres", "check": lead.check, "rows": len(lead.row_ids), **lead.query}
                           if lead.query else {"kind": "reopen", "tool": "artifact_get", "rows": len(lead.row_ids), "ms": 0})
        with trace.step("keep", "artifact_put") as did:
            did["file"] = self.memory.keep_file(case, self.name, f"lead-{lead.id}.json", lead.packet())
        quittance, why = self.explained(lead, case, trace)
        raised, used = quittance is None, quittance and quittance.id
        self.memory.record(case, self.name, ask(lead),
                           f"{'Raised' if raised else 'Not raised'}: {lead.facts['recipient']}", why,
                           [f"Run {lead.check} on the published rows", "Look for a sealed reason",
                            "Test that reason against the rows", "Ask whether it makes sense for this lead",
                            "Raise the lead unless it does"],
                           {"kind": "decision", "lead": lead.id, "fingerprint": lead.fingerprint, "raised": raised,
                            "quittance": used, "again": again, "steps": trace.steps})
        return Decision(lead, raised, why, used, case)


class Sealer(Thinker):
    """Didn't write the reason. Opens the source itself, and is asked how the reason could be wrong."""

    def __init__(self, name: str, memory, run: str = "", model=None, library=None):
        super().__init__(name, memory, model, run)
        self.library = library
        self.desk = library and library.open_case(name, f"Reading for {run}", run, {"key": "reading"})

    def judge(self, lead: checks.Lead, quittance: Quittance, written_in: str = "") -> bool:
        if quittance.decided_by == self.name:
            raise ValueError("an agent can't seal its own reason")
        trace = Trace()
        case = self.memory.open_case(self.name, f"Seal: {quittance.id}", self.run, {"key": quittance.id, "check": lead.check})
        kept = {"kind": "seal", "lead": lead.id, "quittance": quittance.id, "written_in": written_in, "steps": trace.steps}
        try:
            said = self.think(trace, "whether to seal the reason", SEALER.format(grants=here().grants), self.question(lead, quittance, trace), VERDICT, 400)
        except NoAnswer as error:
            said = {"seal": False, "why": str(error)}
        kept["sealed"] = said["seal"]
        if said["seal"]:
            with trace.step("write", "memory_add", sources=len(quittance.evidence)) as did:
                did["memory"] = kept["memory"] = self.propose(case, quittance.sealed(self.name))
            with trace.step("seal", "memory_promote", memory=kept["memory"]):
                self.memory.approve(case, self.name, kept["memory"])
        self.memory.record(case, self.name, f"Would a careful person accept this? {quittance.because}",
                           f"{'Sealed' if said['seal'] else 'Refused'}: quittance {quittance.id}",
                           said["why"], ["Open the source", "Ask how the reason could be wrong",
                                         "Seal it for every agent, or refuse it"], kept)
        return said["seal"]

    def question(self, lead: checks.Lead, quittance: Quittance, trace: Trace) -> str:
        if quittance.reason in ("program_design", "explained_once"):
            where, quote = quittance.evidence
            with trace.step("look_up", "knowledgebase_search", asked=quote.strip("“”")) as did:
                hits = self.library.passages(self.desk, self.name, quote.strip("“”"))
                there = next((h for h in hits if quoted_in(quote, h["text"])), None)
                did["found"] = [{"note": there["note"], "score": there["score"]}] if there else []
            if not there:
                raise NoAnswer("The sealer looked for the quote in the library and didn't find it.")
            what = (f"the program '{quittance.program}'" if quittance.program else
                    f"the project '{lead.facts.get('title')}', run by {lead.facts['recipient']}")
            if lead.facts.get("listing"):
                what += f" (federal listing: {lead.facts['listing']})"
            return (f"Reason: {quittance.because}\nIt is meant to explain {what}.\nIt rests on this sentence: {quote}\n\n"
                    f"The passage it comes from, in \"{where.rsplit(': ', 1)[0]}\":\n\n{there['text']}\n\n"
                    f"What is the sentence about? Is that {what}, or something else in the same passage, such as one pilot inside a "
                    "larger program? Does it say agreements were extended, or that it was renewed, extended or given more money?")
        evidence = "\n".join(f"- {e}" for e in quittance.evidence)
        if quittance.reason == "department_renamed":
            return (f"Reason: {quittance.because}\nIt would cover {covers(quittance)}.\n\n{evidence}\n\n"
                    "In each line, are the two names one organization written two ways?")
        if here().suits:        # the names rest on a register, so the sealer opens it too
            name = lead.facts["recipient"]
            with trace.step("look_up", "knowledgebase_search", asked=name) as did:
                hits = self.library.passages(self.desk, self.name, name)
                there = next((h for h in hits if h["note"].split("_")[0] in quittance.evidence[-1]), None)
                did["found"] = [{"note": there["note"], "score": there["score"]}] if there else []
            if not there:
                raise NoAnswer("The sealer looked for the charity in the library and didn't find it.")
            return (f"Reason: {quittance.because}\n\n{evidence}\n\nThe government's lists of charities give each charity one number for life. What they "
                    f"say about this one:\n\n{there['text']}\n\nDo they show that the two published names are one organization?")
        return (f"Reason: {quittance.because}\n\n{evidence}\n\nWould a careful person treat these two names as one organization? "
                "One organization can be funded by more than one department.")

    def propose(self, case: str, quittance: Quittance) -> str:
        return self.memory.propose(case, self.name, quittance.text(),
                                   {"kind": MARK.rstrip(":"), "quittance_id": quittance.id, "check": quittance.check})

    def withdraw(self, case: str, quittance_id: str, because: str):
        text, trace = withdrawal_text(quittance_id, because, self.name), Trace()
        with trace.step("write", "memory_add") as did:
            did["memory"] = memory = self.memory.propose(
                case, self.name, text, {"kind": WITHDRAWN.rstrip(":"), "quittance_id": quittance_id})
        with trace.step("seal", "memory_promote", memory=memory):
            self.memory.approve(case, self.name, memory)
        self.memory.record(case, self.name, f"Does quittance {quittance_id} still hold?", f"Withdrawn: {quittance_id}",
                           because, ["Write the withdrawal", "Seal it, so every auditor finds it"],
                           {"kind": "withdrawal", "withdrawn": quittance_id, "steps": trace.steps})
