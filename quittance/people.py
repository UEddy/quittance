"""Keep individual people's names out of what Quittance writes down.

The research councils publish a grant to a university under the name of the researcher who holds it. A lead is about the
agreement, so the agreement's own number is enough to find the published record, and the name stays there.
"""
import json
import re

COUNCILS = ("nserc-crsng", "sshrc-crsh", "cihr-irsc")
NOT_A_PERSON = re.compile(r"universit|hospital|coll[eè]ge|cent(re|er)|institut|foundation|fondation|council|society|"
                          r"association|network|school|\bcanada\b|, the$|, \.$|\binc\b|\bltd\b|\bcorp", re.I)


def is_person(recipient: str | None, recipient_type: str | None, owner_org: str) -> bool:
    name = (recipient or "").strip()
    if NOT_A_PERSON.search(name):
        return False
    return recipient_type == "P" or (owner_org in COUNCILS and name.count(",") == 1)


def withheld(program: str | None) -> str:
    return f"Researcher, {program}" if program else "Individual recipient"


def withhold(lead: dict) -> dict:
    """The same lead with the person's name taken out of every part of it, its traces included."""
    facts, text = lead["facts"], json.dumps(lead, ensure_ascii=False)
    instead = withheld(facts.get("program"))
    key = facts.get("recipient_key") or ""
    for name, shown in ((key, "name:withheld") if key.startswith("name:") else ("", ""), (facts["recipient"], instead)):
        if name:
            text = text.replace(json.dumps(name, ensure_ascii=False)[1:-1], json.dumps(shown, ensure_ascii=False)[1:-1])
    return json.loads(text)
