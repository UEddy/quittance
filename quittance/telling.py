"""Tells what a trace holds, in words for someone who has never seen the system. Nothing here looks anywhere else."""
import datetime as dt
from collections import Counter
from html import escape

from .country import here

AGENT = {"auditor-1": "The first auditor", "investigator": "The investigator", "sealer": "The sealer",
         "auditor-2": "The second auditor"}
TOOL = {"postgres": "Records", "model": "Language model", "library": "Library", "knowledgebase_search": "Shared memory, search", "artifact_put": "Shared memory, file",
        "artifact_get": "Shared memory, file", "memory_add": "Shared memory, new learning",
        "memory_promote": "Shared memory, sealed"}
MISSES = {"It covers a different program.": "about another program", "It covers a different case.": "about another case",
          "It covers a different department.": "about another department", "It was given for a different check.": "about the other check",
          "The records show no recent funding under the name it points to.": "pointing to a name with no recent money",
          "This name isn't written the old way.": "about a way of writing names this one doesn't use",
          "This name is too short to tell which longer name it became.": "about cut-off names, which this one is too short for"}


def clock(at: str) -> str:
    return dt.datetime.fromisoformat(at[:19]).strftime("%H:%M:%S")


def took(ms: float) -> str:
    return "under 0.1 seconds" if ms < 100 else f"{ms / 1000:.1f} seconds"


def many(n: int, one: str, more: str = "") -> str:
    return f"{n:,} {one if n == 1 else more or one + 's'}"


def searched(s: dict) -> str:
    n = len(s["found"])
    return "Asked shared memory whether anyone had explained this. " + (
        f"It returned {many(n, 'sealed reason')}." if n else "Nothing had been sealed.")


def tested(tests: list[dict], dated) -> list[str]:
    """Most reasons a search returns are about something else, so they are counted. One that comes close is told in full."""
    out, missed = [], Counter(MISSES.get(t["found"], "") for t in tests if not t["held"])
    if missed.pop("", 0):
        out += [f"One came close and failed. {dated(t['found'])}" for t in tests if not t["held"] and t["found"] not in MISSES]
    if missed:
        said = [f"{'one' if k == 1 else k} {'was' if k == 1 else 'were'} {why}" for why, k in missed.most_common()]
        said = said[0] if len(said) == 1 else ", ".join(said[:-1]) + " and " + said[-1]
        out.insert(0, f"Tested {'it' if len(tests) == 1 else 'them'} against the records. {'It' + said[3:] if len(tests) == 1 else said[0].upper() + said[1:]}.")
    return out


def thought(s: dict) -> str:
    """What the model was asked and what it answered, as one sentence or two."""
    said, about = s["said"], s["about"]
    if about == "what to search for":
        return "Thought about where to look, and chose to search for " + "; ".join(f"“{w}”" for w in said["searches"]) + "."
    if about == "whether a note explains it":
        return (f"Read a {here().paper} from {s['note'][-10:]}. It says the program was extended." if said["says_it_was_extended"] else
                f"Read a {here().paper} from {s['note'][-10:]}. It doesn’t say the program was extended.")
    if about == "what the agency calls the program":
        name = said["name_in_the_titles"]
        return f"Found that the agency’s notices call the program “{name}”." if name.strip() else "None of the titles it found names the program in other words."
    if about == "how many grants it covers and for how long":
        n, months = said["recipients"], said["months_added"]
        return (f"Read how far the notice reaches: {many(n, 'grant') if n else 'no number of grants given'}, "
                f"{many(months, 'more month') if months else 'no length given'}, {said['when'].removeprefix('it ')}.")
    if about == "whether the sentence speaks for the whole program":
        return f"Asked what that sentence says was extended, and chose “{said['what_was_extended']}”."
    if about == "other names it may have":
        names = said["other_names"]
        return ("Thought of other names it might carry: " + "; ".join(f"“{n}”" for n in names) + ".") if names else (
            "Thought of no other name it might carry.")
    if about == "whether a later name is the same organization":
        return f"Compared it with “{s['name']}”. {'The same organization.' if said['same_organization'] else 'Not the same.'} {said['reason']}"
    if about == "whether it is a habit of the department":
        return ("Looked at the department’s other names and saw one habit in all of them." if said["one_habit"] else
                "Looked at the department’s other names and saw no single habit.")
    if about == "whether to seal the reason":
        wrong = said["how_it_could_be_wrong"]
        return f"Asked how the reason could be wrong. {'It found nothing.' if wrong.strip(' .').lower() in ('', 'none', 'no') else wrong}"
    return f"Asked whether it makes sense for this lead. {'It does.' if said['explains_this_lead'] else 'It doesn’t.'} {said['why']}"


def steps_of(trace: dict, dated=lambda s: s) -> list[str]:
    """One agent's turn as sentences, in the order things happened."""
    out, steps, agent = [], trace["steps"], trace["agent"]
    for s in steps:
        kind = s["kind"]
        if kind == "query":
            out.append(f"Ran a fixed check over every record. This is one of the {many(s['leads'], 'lead')} it raised, "
                       f"from {many(s['rows'], 'published row')}.")
        elif kind == "reopen":
            out.append("Opened the lead again from the file it kept.")
        elif kind == "search":
            out.append(searched(s))
            known = {f["quittance"] for f in s["found"]}
            out += tested([t for t in steps if t["kind"] == "test" and t["quittance"] in known], dated)
        elif kind == "test" and s["held"]:
            out.append(f"Tested it on the records, and it held. {dated(s['found'])}")
        elif kind == "test" and agent == "investigator" and s["quittance"] not in {f["quittance"] for x in steps if x["kind"] == "search" for f in x["found"]}:
            out.append(f"Tested it on the records, and it failed. {dated(s['found'])}")
        elif kind == "withdrawn":
            out.append("Checked that the reason hadn’t been withdrawn." if not s["found"] else "Found that the reason had been withdrawn.")
        elif kind == "think":
            out.append(dated(thought(s)))
        elif kind == "register":
            out.append("Looked it up in the list of charities, which gives it these names under one number: " + "; ".join(f"“{n}”" for n in s["found"]) + "."
                       if s["found"] else "Looked it up in the list of charities, and found no other name for it.")
        elif kind == "names" and isinstance(s["asked"], list):
            n = len(s["found"])
            out.append(f"Searched every later record for names like these and took the {many(n, 'closest one') if n != 1 else 'closest one'}." if n else
                       "Searched every later record for names like these and found none.")
        elif kind == "count":
            out.append(f"Counted in the records that {many(s['found'], 'grant')} of this program {'was' if s['found'] == 1 else 'were'} kept going around then.")
        elif kind == "check":
            out.append(s["found"].replace("n't", "n’t"))
        elif kind == "seal":
            out.append("Sealed it, so that every agent can find it and rely on it.")
        elif kind == "write" and agent == "investigator":
            out.append("Wrote the reason down and passed it to the sealer. No other agent can use it yet.")
        elif kind == "look_up" and agent == "sealer":
            out.append("Opened the source itself and found the sentence." if s["found"] else "Looked for the sentence in the source and didn’t find it.")
    looked = [s for s in steps if s["kind"] == "look_up"]
    if agent == "investigator" and looked:
        at = next(i for i, x in enumerate(out) if x.startswith("Thought about where")) + 1
        n = len(looked[-1].get("naming_the_program", []))
        out.insert(at, f"Searched {here().shelf}. " + (f"{many(n, 'passage')} named the program." if n else "None of the closest named the program."))
    if agent == "investigator":
        out.append("Used that reason and went on to the next lead." if trace.get("covered_by") else "" if trace["quittance"] else "Left the lead open.")
    elif agent == "sealer":
        out.append("" if trace["sealed"] else "Refused it, so no other agent will ever see it.")
    else:
        out.append("Left the lead alone." if trace["quittance"] else "Raised the lead for a person to look into.")
    return [x for x in out if x]


def raw(trace: dict) -> str:
    """The same turn as a table of what was called, what came back and how long it took."""
    rows = []
    for s in trace["steps"]:
        if s["kind"] == "test":
            what, back = f"Test reason {s['quittance']}", ("Held. " if s["held"] else "Failed. ") + s["found"]
        else:
            what, back = {
                "query": lambda: (f"Check {s['check']}", f"{many(s['leads'], 'lead')} from one query, this one among them"),
                "reopen": lambda: ("Open the kept lead", many(s["rows"], "row")),
                "keep": lambda: ("Keep the lead" + (" and every question" if trace["agent"] == "investigator" else " and its query"), f"File {s['file'][:12]}"),
                "search": lambda: ("Search for sealed reasons", many(len(s["found"]), "reason")),
                "withdrawn": lambda: (f"Look for a withdrawal of {s['quittance']}", "Withdrawn" if s["found"] else "None"),
                "think": lambda: (f"Ask {s['about']}", "; ".join(f"{k.replace('_', ' ')}: {', '.join(v) if isinstance(v, list) else v}"
                                                                        for k, v in s["said"].items() if v != "")),
                "look_up": lambda: (f"Search the library for “{s['asked']}”", many(len(s["found"]), "passage")),
                "register": lambda: ("Look it up in the list of charities", many(len(s["found"]), "name")),
                "names": lambda: ("Look for later names", many(len(s["found"]), "name")),
                "count": lambda: ("Count the program’s extended grants", f"{s['found']:,}"),
                "check": lambda: ("Look for the quote in the note", s["found"]),
                "write": lambda: ("Write the reason", f"Learning {s['memory'][:8]}"),
                "seal": lambda: ("Seal it", f"Learning {s['memory'][:8]} is shared"),
            }[s["kind"]]()
        rows.append(f"<tr><td>{TOOL[s['tool']]}</td><td>{escape(what)}</td><td>{escape(back)}</td><td class=\"n\">{s['ms']:,.0f}</td></tr>")
    return (f"<h3>{AGENT[trace['agent']]}, {clock(trace['at'])} UTC</h3><p class=\"quiet\">Case {trace['case']}</p>"
            f"<div class=\"scroll\"><table><thead><tr><th>Where</th><th>What it did</th><th>What came back</th>"
            f"<th class=\"n\">Milliseconds</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>")
