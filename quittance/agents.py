"""Auditors raise leads. A reviewer clears them. What the reviewer learns reaches every auditor."""
from dataclasses import dataclass

from . import checks
from .reasons import MARK, Quittance, fits, read, withdrawal_text, withdrawn_ids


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
    def __init__(self, name: str, db, memory):
        self.name, self.db, self.memory = name, db, memory

    def look(self, check: str, **options) -> list[Decision]:
        return [self.decide(lead) for lead in checks.run(self.db, check, **options)]

    def decide(self, lead: checks.Lead) -> Decision:
        question = ask(lead)
        case = self.memory.open_case(self.name, f"{lead.check}: {lead.facts['recipient']}"[:120])
        self.memory.keep_file(case, self.name, f"lead-{lead.id}.json", lead.packet())
        raised, why, used = True, "Nothing approved in shared memory explains it.", None
        rejected = []
        for quittance in read(self.memory.approved(case, self.name, question)):
            ok, reason = fits(quittance, lead, self.db)
            # A search returns the closest records, so ask for the withdrawal by name before relying on this.
            if ok and quittance.id in withdrawn_ids(self.memory.approved(
                    case, self.name, f"Withdrawn: quittance {quittance.id} no longer holds.")):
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
                            "Test that reason against the rows", "Raise the lead unless the reason fits"])
        return Decision(lead, raised, why, used, case)


class Reviewer:
    def __init__(self, name: str, memory):
        self.name, self.memory = name, memory

    def propose(self, decision: Decision, quittance: Quittance) -> str:
        return self.memory.propose(decision.case, self.name, quittance.text(),
                                   {"kind": MARK.rstrip(":"), "quittance_id": quittance.id,
                                    "check": quittance.check})

    def approve(self, decision: Decision, memory_id: str):
        self.memory.approve(decision.case, self.name, memory_id)

    def withdraw(self, case: str, quittance_id: str, because: str):
        text = withdrawal_text(quittance_id, because, self.name)
        self.memory.approve(case, self.name, self.memory.propose(
            case, self.name, text, {"kind": "quittance-withdrawn", "quittance_id": quittance_id}))
