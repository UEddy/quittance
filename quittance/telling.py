"""Tells what a trace holds, in words for someone who has never seen the system. Nothing here looks anywhere else."""
import datetime as dt
from collections import Counter
from html import escape

AGENT = {"auditor-1": "The first auditor", "reviewer": "The reviewer", "auditor-2": "The second auditor"}
TOOL = {"postgres": "Records", "knowledgebase_search": "Shared memory, search", "artifact_put": "Shared memory, file",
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


def steps_of(trace: dict, dated=lambda s: s) -> list[str]:
    """One auditor's or reviewer's turn as sentences, in the order things happened."""
    out, tests = [], [s for s in trace["steps"] if s["kind"] == "test"]
    for s in trace["steps"]:
        if s["kind"] == "query":
            out.append(f"Ran a fixed check over every record. This is one of the {many(s['leads'], 'lead')} it raised, "
                       f"from {many(s['rows'], 'published row')}.")
        elif s["kind"] == "reopen":
            out.append("Opened the lead again from the file it kept.")
        elif s["kind"] == "search":
            n = len(s["found"])
            out.append("Asked shared memory whether anyone had explained this. " + (
                f"It returned {many(n, 'sealed reason')}." if n else "Nothing had been sealed."))
            missed = Counter(MISSES.get(t["found"], "") for t in tests if not t["held"])
            near = missed.pop("", 0)
            if missed:
                said = [f"{'One' if k == 1 else k} {'was' if k == 1 else 'were'} {why}" for why, k in missed.most_common()]
                out.append("Tested them against the records. " + (", ".join([said[0], *(x.replace("One", "one") for x in said[1:-1])]) + " and " + said[-1].replace("One", "one") if len(said) > 1 else said[0]) + ".")
            if near:
                out += [f"One came close and failed. {dated(t['found'])}" for t in tests
                        if not t["held"] and t["found"] not in MISSES]
        elif s["kind"] == "test" and s["held"]:
            out.append(f"One held. {dated(s['found'])}")
        elif s["kind"] == "withdrawn":
            out.append("Checked that the reason hadn't been withdrawn." if not s["found"] else "Found that the reason had been withdrawn.")
        elif s["kind"] == "write":
            out.append(f"Wrote down why, with {many(len(s['sources']), 'public source')}.")
        elif s["kind"] == "seal":
            out.append("Sealed the reason, so that every auditor can find it.")
    if trace["agent"] == "reviewer":
        if trace.get("covered_by"):
            out.append("Read the lead, and found that a reason it had already sealed covers this one too.")
        elif not trace["quittance"]:
            out.append("Read the lead, found no public source that explains it, and left it open.")
        else:
            out.insert(0, "Read the lead in the case where the first auditor raised it.")
    else:
        out.append("Left the lead alone." if trace["quittance"] else "Raised the lead for a person to look into.")
    return out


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
                "keep": lambda: ("Keep the lead and its query", f"File {s['file'][:12]}"),
                "search": lambda: ("Search for sealed reasons", many(len(s["found"]), "reason")),
                "withdrawn": lambda: (f"Look for a withdrawal of {s['quittance']}", "Withdrawn" if s["found"] else "None"),
                "write": lambda: ("Write the reason", f"Learning {s['memory'][:8]}"),
                "seal": lambda: ("Seal it", f"Learning {s['memory'][:8]} is shared"),
            }[s["kind"]]()
        rows.append(f"<tr><td>{TOOL[s['tool']]}</td><td>{escape(what)}</td><td>{escape(back)}</td><td class=\"n\">{s['ms']:,.0f}</td></tr>")
    return (f"<h3>{AGENT[trace['agent']]}, {clock(trace['at'])} UTC</h3><p class=\"quiet\">Case {trace['case']}</p>"
            f"<div class=\"scroll\"><table><thead><tr><th>Where</th><th>What it did</th><th>What came back</th>"
            f"<th class=\"n\">Milliseconds</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>")
