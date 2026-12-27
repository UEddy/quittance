"""How an agent asks the model something, and what it is told about a lead. Everything it says goes into its trace."""
import re

from . import checks
from .model import Model
from .trace import Trace


TEXT = {"type": "string"}


def shape(**properties):
    return {"type": "object", "properties": properties, "required": list(properties)}


def dollars(value) -> str:
    return f"${float(value or 0):,.0f}"


def describe(lead: checks.Lead) -> str:
    f = lead.facts
    if lead.check == "grew_by_amendment":
        return (f"Lead: one funding agreement is now worth far more than when it was signed.\n"
                f"Recipient: {f['recipient']}\nProgram: {f.get('program')}\nDepartment: {f['department']}\n"
                f"Project: {str(f.get('title') or '')[:160]}\n"
                f"First value {dollars(f['first_value'])}, now {dollars(f['current_value'])} after {f['amendments']} amendments.\n"
                f"Started {f['starts_on']}. First end date {f['first_end']}, now {f['last_end']}. "
                f"Per year it now pays {f['yearly_times']} times what it first did.")
    return (f"Lead: a well-funded organization stopped appearing in the records.\n"
            f"Recipient: {f['recipient']}\nMain department: {f['department']}\nMain program: {f.get('program') or 'not given'}\n"
            f"{dollars(f['current_value'])} over {f['agreements']} agreements. Last agreement started {f['last_start']}.")


def covers(q) -> str:
    return (f"every agreement in the program '{q.program}'" if q.program else
            f"how {q.department} writes names" if q.department else "one organization with two names")


def squeezed(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def quoted_in(quote: str, passage: str) -> bool:
    """Word for word, apart from spacing and punctuation. At least six words, so a stray phrase can't pass."""
    q = squeezed(quote)
    return len(q.split()) >= 6 and f" {q} " in f" {squeezed(passage)} "


class Thinker:
    def __init__(self, name: str, memory, model: Model | None, run: str = ""):
        self.name, self.memory, self.model, self.run = name, memory, model, run

    def think(self, trace: Trace, about: str, system: str, asked: str, schema: dict, room: int = 400, **detail) -> dict:
        with trace.step("think", "model", about=about, **detail) as did:
            answer = self.model.ask(system, asked, schema, room)
            did |= {"asked": answer["asked"], "said": answer["said"], "read": answer["prompt_tokens"],
                    "wrote": answer["answer_tokens"], "model_ms": answer["ms"], **({"kept": True} if answer.get("kept") else {})}
        trace.thoughts.append({"about": about, "system": system, "asked": asked, "said": answer["said"]})
        return answer["said"]
