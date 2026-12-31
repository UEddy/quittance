"""A name that stopped appearing. Is the same organization still funded under another one?

The model suggests other names it may have, or a public register gives them. Code finds the closest names in later records, and the model
says whether one of them is the same organization. If the department wrote many names the same old way, one reason covers them all.
"""
import datetime as dt

from . import checks
from .reasons import NAME_RULES, Quittance, renamed_pairs
from .thinking import TEXT, describe, shape

COMPARED = 6

SAME_OR_NOT = (
    "It is the same when the names differ only in initials, word order, spelling, language, or words left out or cut off: "
    "'WMO - World Meteorological Organization' and 'World Meteorological Organization', or 'Ligue contre le cancer' and "
    "'Cancer League'. It is not the same when the name points to another city, branch, member, mission or line of work: "
    "'Lions Club of Moncton' and 'Lions Club of Halifax', or 'Boys Choir of Laval' and 'Girls Choir of Laval'. "
    "First say exactly how the two names differ. Then answer.")

OTHER = shape(other_names={"type": "array", "items": TEXT, "minItems": 0, "maxItems": 5})
SAME = shape(difference=TEXT, same_organization={"type": "boolean"}, reason=TEXT)
HABIT = shape(comparison=TEXT, one_habit={"type": "boolean"}, reason=TEXT)
ONE_HABIT = ("Is this one habit in how the department wrote names, so that each pair is one organization written two ways? The pairs "
             "are different organizations from each other, and that is expected. Say no if within any pair the two names look like "
             "two different organizations. Write the reason as one plain sentence about how the department used to write names "
             "and how it writes them now.")


ONE_NUMBER = ("\n\nThe government gives every registered charity one number for life. Its lists show these names under one number:\n{lines}\n\n"
              "Are both names above names of that one charity? A name can be cut short or written in another language. Say no if the later "
              "name is another charity, a branch or a member. First say how the two names relate. Then answer.")


class WhereItWent:
    def where_it_went(self, lead, trace):
        f, charity = lead.facts, None
        if self.place.suits:        # a register: it says what the organization is called now, so nobody has to guess
            charity = self.in_the_register(lead, trace)
            if not charity:
                return None, "The list of charities gives it no other name."
            others = self.place.sources.other_names(charity, f["recipient"])
        else:
            others = self.think(trace, "other names it may have", self.role, describe(lead) + self.place.naming, OTHER, 200)["other_names"]
        with trace.step("names", "postgres", asked=[f["recipient"], *others]) as did:
            found = {}
            for name in others if charity else [f["recipient"], *others]:
                for c in self.later.like(name, f["department"], str(f["last_start"]), COMPARED):
                    if c["score"] > found.get(c["recipient_key"], c)["score"] or c["recipient_key"] not in found:
                        found[c["recipient_key"]] = c
            if charity:     # nothing but the charity itself, whatever else sounds like it
                found = {k: c for k, c in found.items() if self.place.sources.suits(charity, c)}
            closest = sorted(found.values(), key=lambda c: -c["score"])[:COMPARED]
            did["found"] = [{"recipient": c["recipient"], "score": c["score"]} for c in closest]
        rule = ONE_NUMBER.format(lines="\n".join(self.place.sources.lines(charity))) if charity else f"\n\n{SAME_OR_NOT}"
        for c in closest:
            said = self.think(
                trace, "whether a later name is the same organization", self.role,
                "An organization stopped appearing in the records. Is a later name the same organization?\n\n"
                f"STOPPED: {f['recipient']}\nFunded by {f['department']}, program: {f.get('program') or 'not given'}. "
                f"Last agreement {f['last_start']}.\n\nLATER: {c['recipient']}\n"
                f"Funded by {', '.join(filter(None, c['departments']))}, program: "
                f"{', '.join(p[:60] for p in c['programs'] if p) or 'not given'}. {c['first_start']} to {c['last_start']}."
                f"{rule}", SAME, 260, name=c["recipient"])
            if said["same_organization"]:
                return self.renamed(lead, c, said, trace, charity)
        return None, ("None of the closest later names is the same organization." if closest else
                      "No later record carries a name like it.")

    def in_the_register(self, lead, trace) -> dict | None:
        """The one charity in the library that this lead is about. A name that several have had can't say which."""
        with trace.step("register", "knowledgebase_search", asked=lead.facts["recipient"]) as did:
            hits = self.library.passages(self.desk, self.name, lead.facts["recipient"], self.place.look_through)
            mine = {h["note"]: self.notes[h["note"]] for h in hits if h["note"] in self.notes and self.place.suits(self.notes[h["note"]], lead.facts)}
            did["found"] = [name for charity in mine.values() for name, _ in charity["names"]]
        return next(iter(mine.values())) if len(mine) == 1 else None

    def renamed(self, lead, new, said, trace, charity=None):
        f = lead.facts
        quittance = Quittance(
            check=lead.check, reason="continues_as", because=f"'{f['recipient']}' is now published as '{new['recipient']}'. {said['reason']}",
            decided_by=self.name, subject=lead.subject,
            continues_as=new["recipient_key"], decided_on=dt.date.today().isoformat(),
            evidence=(f"Published as '{f['recipient']}' until {f['last_start']}, by {f['department']}",
                      f"Published as '{new['recipient']}' from {new['first_start']} to {new['last_start']}, by "
                      f"{', '.join(filter(None, new['departments']))}",
                      *([self.place.sources.proof(charity)] if charity else ())),
            id=checks.digest(["continues_as", lead.subject, new["recipient_key"]])[:12])
        # If the department wrote many names the same old way, one reason can cover them all.
        for rule, meaning in () if charity else NAME_RULES.items():
            with trace.step("names", "postgres", asked=meaning) as did:
                did["found"] = pairs = renamed_pairs(self.db, lead, rule)[:8]
            if len(pairs) < 3 or pairs[0][0] != f["recipient"]:
                continue
            shown = "\n".join(f"'{old}', now '{now}'" for old, now in pairs)
            habit = self.think(trace, "whether it is a habit of the department", self.role,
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
