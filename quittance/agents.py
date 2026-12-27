"""Auditors raise leads. A reviewer clears them. What the reviewer learns reaches every auditor."""
from dataclasses import dataclass

from . import checks
from .reasons import MARK, Quittance, fits, read, withdrawal_text, withdrawn_ids
from .trace import Trace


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


class Auditor:
    def __init__(self, name: str, db, memory, run: str = ""):
        self.name, self.db, self.memory, self.run = name, db, memory, run

    def look(self, check: str, **options) -> list[Decision]:
        return [self.decide(lead) for lead in checks.run(self.db, check, **options)]

    def decide(self, lead: checks.Lead, again: str = "") -> Decision:
        """`again` names the withdrawn reason that makes an earlier decision worth a second look, in the same case."""
        question, trace = ask(lead), Trace()
        case = self.memory.open_case(self.name, f"{lead.check}: {lead.facts['recipient']}", self.run,
                                     {"key": lead.id, "check": lead.check})
        trace.steps.append({"kind": "query", "tool": "postgres", "check": lead.check, "rows": len(lead.row_ids), **lead.query}
                           if lead.query else {"kind": "reopen", "tool": "artifact_get", "rows": len(lead.row_ids), "ms": 0})
        with trace.step("keep", "artifact_put") as did:
            did["file"] = self.memory.keep_file(case, self.name, f"lead-{lead.id}.json", lead.packet())
        with trace.step("search", "knowledgebase_search", asked=question) as did:
            found = self.memory.approved(case, self.name, question)
            reasons = read(f.text for f in found)
            source = {q.id: f for f in found for q in read([f.text])}
            did["found"] = [{"quittance": q.id, "memory": source[q.id].memory, "score": source[q.id].score} for q in reasons]
        raised, why, used = True, "Nothing approved in shared memory explains it.", None
        rejected = []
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
            if ok:
                raised, used = False, quittance.id
                why = f"{quittance.because} {reason} Cleared by {quittance.decided_by}."
                break
            if quittance.check == lead.check and lead.subject == quittance.subject:
                rejected.append(f"Quittance {quittance.id} was found but not used. {reason}")
        if raised and rejected:
            why = " ".join(rejected)
        self.memory.record(case, self.name, question,
                           f"{'Raised' if raised else 'Not raised'}: {lead.facts['recipient']}", why,
                           [f"Run {lead.check} on the published rows", "Look for an approved reason",
                            "Test that reason against the rows", "Raise the lead unless the reason fits"],
                           {"kind": "decision", "lead": lead.id, "fingerprint": lead.fingerprint, "raised": raised,
                            "quittance": used, "again": again, "steps": trace.steps})
        return Decision(lead, raised, why, used, case)


class Reviewer:
    def __init__(self, name: str, memory, run: str = ""):
        self.name, self.memory, self.run = name, memory, run

    def review(self, decision: Decision, quittance: Quittance | None, covered_by: str | None = None) -> str:
        """Read one raised lead: write a reason and seal it, or find a reason already sealed, or leave the lead open."""
        lead, trace = decision.lead, Trace()
        case = self.memory.open_case(self.name, f"Review: {lead.facts['recipient']}", self.run,
                                     {"key": quittance.id if quittance else lead.id, "check": lead.check})
        kept = {"kind": "review", "lead": lead.id, "handed_over_in": decision.case, "quittance": quittance and quittance.id,
                "covered_by": covered_by, "steps": trace.steps}
        if quittance:
            with trace.step("write", "memory_add", sources=list(quittance.evidence)) as did:
                did["memory"] = kept["memory"] = self.propose(decision, quittance, case)
            with trace.step("seal", "memory_promote", memory=kept["memory"]):
                self.approve(decision, kept["memory"], case)
        answer, because, last = (
            (quittance.text(), quittance.because, "Write the reason with its sources, then seal it") if quittance else
            (f"Covered by quittance {covered_by}.", "A reason sealed while reading another lead covers this one too.",
             "Leave it to the reason already sealed") if covered_by else
            ("Left open.", "No public source was found that explains it.", "Leave it open"))
        self.memory.record(case, self.name, f"{ask(lead)} Raised in case {decision.case}.", answer, because,
                           ["Read the lead and its rows", "Look for a public source that explains it", last], kept)
        return case

    def propose(self, decision: Decision, quittance: Quittance, case: str = "") -> str:
        return self.memory.propose(case or decision.case, self.name, quittance.text(),
                                   {"kind": MARK.rstrip(":"), "quittance_id": quittance.id,
                                    "check": quittance.check})

    def approve(self, decision: Decision, memory_id: str, case: str = ""):
        self.memory.approve(case or decision.case, self.name, memory_id)

    def withdraw(self, case: str, quittance_id: str, because: str):
        text, trace = withdrawal_text(quittance_id, because, self.name), Trace()
        with trace.step("write", "memory_add") as did:
            did["memory"] = memory = self.memory.propose(
                case, self.name, text, {"kind": "quittance-withdrawn", "quittance_id": quittance_id})
        with trace.step("seal", "memory_promote", memory=memory):
            self.memory.approve(case, self.name, memory)
        self.memory.record(case, self.name, f"Does quittance {quittance_id} still hold?", f"Withdrawn: {quittance_id}",
                           because, ["Write the withdrawal", "Seal it, so every auditor finds it"],
                           {"kind": "withdrawal", "withdrawn": quittance_id, "steps": trace.steps})
