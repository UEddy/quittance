"""One lead's own page: what was found, the reason if there is one, how it was decided, and the published rows behind it."""
import re
from html import escape
from urllib.parse import urlparse

from .checks import CHECKS
from .country import here
from .page import dated, day, money, page
from .reasons import NAME_RULES
from .tally import tally
from .telling import AGENT, many, raw, steps_of


def says(lead: dict) -> str:
    """The lead in one sentence, from its own facts."""
    f = lead["facts"]
    if lead["check"] == "grew_by_amendment":
        return here().grew.format(**{**f, "first_end": day(f.get("first_end")), "last_end": day(f.get("last_end"))}, first=money(f["first_value"]), current=money(f["current_value"]),
                                  s="s" if f["amendments"] != 1 else "")
    since = "then" if f["last_seen"] == f["last_start"] else day(f["last_seen"])
    return (f"{f['agreements']} agreements worth {'at least ' if f['floors'] else ''}{money(f['current_value'])}, started in "
            f"{f['years']} different years. The last one started on {day(f['last_start'])}, and nothing more has been published under this "
            f"{'name' if f.get('matched_by_name') == f['agreements'] else 'name or business number'} since {since}.")


def doubts(f: dict) -> list[str]:
    """What the records leave uncertain about who this is and how much it was."""
    out = []
    if f.get("matched_by_name"):
        some = f"{f['matched_by_name']} of its agreements carry" if f["matched_by_name"] > 1 else "One of its agreements carries"
        out.append(f"{some} no business number and {'are' if f['matched_by_name'] > 1 else 'is'} matched by exact name alone.")
    if (f.get("name_numbers") or 0) > 1:
        out.append(f"A name it uses is published under {f['name_numbers']} business numbers, so another organization's money could be missing or mixed in.")
    if f.get("floors"):
        out.append("One or more of its agreements is with a department that publishes changes instead of totals. We count the largest single amount, "
                   "so the real total may be higher.")
    if f.get("unjoined"):
        out.append(f"{f['unjoined']} older record{'s' if f['unjoined'] > 1 else ''}, {money(f['unjoined_value'])} in all, can't be joined to "
                   f"later amendments. They are left out of the total.")
    return out


def set_name(name: str) -> str:
    """A name as published, in small capitals where the whole file is written in large ones."""
    return f'<span class="caps">{escape(name)}</span>' if here().folder else escape(name)


def covers(q: dict) -> str:
    if q.get("program"):
        span = (f", for agreements that started from {day(q['started_from'])}" if q.get("started_from") else "") + (
            f", for agreements that started by {day(q['started_to'])}" if q.get("started_to") else "") + (
            f" and ran past {day(q['ran_until'])}" if q.get("ran_until") and not q.get("due_from") else "") + (
            f" and were due to end between {day(q['due_from'])} and {day(q['due_to'])}" if q.get("due_from") else "")
        return (f"Every agreement in {set_name(q['program'])}{span}, as long as it pays no more than "
                f"{q['max_yearly_times']:g} times as much per year as at first.")
    if q.get("department"):
        return f"{escape(q['department'])}, wherever the newer name is still being funded. {escape(NAME_RULES[q['name_rule']])}"
    if q.get("continues_as"):
        return "This one organization, as long as the name it points to is still being funded."
    return "This one case."


def source(text: str) -> str:
    title, _, where = text.rpartition(": https://")
    if title:
        return f'<a href="https://{escape(where)}">{escape(" ".join(title.split())[:-12])}</a>, {day(title[-10:])}'
    if text.startswith("https://"):
        host = urlparse(text).netloc.removeprefix("www.")
        tail = text.rstrip("/").rsplit("/", 1)[-1].split("?")[0]
        tail = "" if "%" in tail else tail.removesuffix(".html").removesuffix(".article").replace("-", " ")
        return f'<a href="{escape(text)}">{escape(host)}</a>{", " + escape(tail) if tail and not tail.isdigit() else ""}'
    return escape(text)


PAIR = re.compile(r"Published as '(.+)', now as '(.+)'")
SPAN = re.compile(r"Published as '(.+)' (until|from) (\d{4}-\d\d-\d\d)(?: to (\d{4}-\d\d-\d\d))?, by (.+)")


def proof(evidence: list[str]) -> str:
    """What a reason rests on: names side by side in a table, or a published page with the words taken from it."""
    if pairs := [m.groups() for e in evidence if (m := PAIR.fullmatch(e))]:
        return ("<table><thead><tr><th>Name the department stopped using</th><th>Later name</th></tr></thead><tbody>"
                + "".join(f"<tr><td>{escape(old)}</td><td>{escape(' '.join(new.split()))}</td></tr>" for old, new in pairs) + "</tbody></table>")
    if spans := [m.groups() for e in evidence if (m := SPAN.fullmatch(e))]:
        when = [f"Until {day(a)}" if kind == "until" else day(a) if a == b else f"{day(a)} to {day(b)}" for _, kind, a, b, _ in spans]
        return ("<table><thead><tr><th>Name as published</th><th>Agreements started</th></tr></thead><tbody>"
                + "".join(f"<tr><td>{escape(' '.join(s[0].split()))}<small>{escape(s[4])}</small></td><td>{w}</td></tr>" for s, w in zip(spans, when))
                + "</tbody></table>" + "".join(f"<p>{source(e)}</p>" for e in evidence if not SPAN.fullmatch(e)))
    return "".join(f"<p>{source(e)}</p>" for e in evidence)


def rows_table(rows: list[dict], first=False) -> str:
    """The published rows, oldest first. A column that would say the same nothing on every row is left out."""
    rows = sorted(rows, key=lambda r: (r["starts_on"] or "", int(r["amendment"] or 0)))
    amended, ended = any(r["amendment"] for r in rows), any(r["ends_on"] for r in rows)
    out = []
    for r in rows:
        link = here().record(r)
        out.append(f"<tr><td class=\"record\"><a href=\"{link}\">{escape(here().number(r))}</a></td><td class=\"name\">{escape(r['recipient'] or '')}</td>"
                   + (f"<td class=\"n amended\">{r['amendment'] or ('First version' if first else '')}</td>" if amended else "")
                   + f"<td class=\"n starts\">{day(r['starts_on'])}</td>"
                   + (f"<td class=\"n ends\">{day(r['ends_on']) if r['ends_on'] else 'Not given'}</td>" if ended else "")
                   + f"<td class=\"n value\">{money(r['value'], short=False)}</td></tr>")
    return ("<div class=\"scroll\"><table class=\"rows\"><thead><tr><th>Record</th><th>Name as published</th>" + ("<th class=\"n\">Amendment</th>" if amended else "")
            + "<th class=\"n\">Starts</th>" + ("<th class=\"n\">Ends</th>" if ended else "") + "<th class=\"n\">Total value</th></tr></thead><tbody>"
            + "".join(out) + "</tbody></table></div>")


def part(trace: dict, lead: dict, names: dict) -> str:
    """One agent's turn. A reason written while reading another lead says which one."""
    other = trace.get("lead") if trace["agent"] in ("investigator", "sealer") and trace["lead"] != lead["lead"] else None
    about = f', on <a href="{other}.html">another lead, {set_name(names[other])}</a>' if other else ""
    again = ", in a second look" if trace in lead.get("later", []) else ""
    steps = steps_of(trace, dated)
    return (f'<div class="turn"><h3>{AGENT[trace["agent"]]}{about}{again}</h3><p>{escape(steps[-1])}</p>'
            f'<details><summary>{many(len(steps), "step")}</summary><ol>'
            + "".join(f"<li>{escape(s)}</li>" for s in steps) + "</ol></details></div>")


def turns(traces: list[dict], q: dict | None, refused: dict) -> list[dict]:
    """Who worked on a lead in one run, in order: the reason is written and sealed, or refused, before the second auditor decides."""
    before = [t for t in traces if t["agent"] != "auditor-2"]
    if q:
        before += ([] if any(t["quittance"] == q["id"] for t in before) else [q["trace"]]) + [q["seal"]]
    else:
        before += [refused[t["quittance"]]["seal"] for t in before[-1:] if t["quittance"] in refused]
    return before + [t for t in traces if t["agent"] == "auditor-2"]


def lead_page(lead: dict, quittances: dict, refused: dict, rows: list[dict], names: dict) -> str:
    f, check = lead["facts"], CHECKS[lead["check"]]
    where = escape(f["department"] or "an unnamed department") + (f", {set_name(f['program'])}" if f.get("program") else "")
    shown = (here().two_rows.format(where=where) if lead["check"] == "grew_by_amendment"
             else f"Its {'20 largest agreements' if f['agreements'] > 20 else 'agreements'}, most of the money coming from {where}.")
    doubt = "".join(f"<p>{escape(d)}</p>" for d in doubts(f))
    q, whole = quittances.get(lead["quittance"]), not lead["raised_shared"]
    name = f["recipient"]
    verdict = "Still open" if not whole else ("The program was extended, so the lead was left alone" if q.get("program") else
                                              "This grant was extended, so the lead was left alone" if q["reason"] == "explained_once" else
                                              "The name changed and the money carried on, so the lead was left alone")
    chain = turns(lead["traces"], None if lead.get("later") else q, refused)
    if lead.get("later"):
        chain += turns(lead["later"], q, refused)
    if whole:
        reason = f"""<section class="reason"><h2>The reason</h2>
<blockquote>{escape(q['because'])}</blockquote>
<dl><dt>Written by</dt><dd>The investigator, {day(q['decided_on'])}</dd>
<dt>Sealed by</dt><dd>The sealer. {escape(q['seal']['why'])}</dd>
<dt>Covers</dt><dd>{covers(q)}</dd>
</dl>
<p><a href="../reasons.html#{q['id']}">Every lead this reason explained</a></p></section>
<section class="proof"><h2>What it rests on</h2>{proof(q['evidence'])}</section>"""
    else:
        could = "".join(f"<li>{escape(w)}</li>" for w in check.weakened_by)
        reason = f'<section class="reason wide"><h2>What could explain it</h2><ul>{could}</ul></section>'
    return page(f"{name}: {'explained' if whole else 'still open'}", f"""<article class="lead">
<div class="table-cloth">
<h1>{escape(name)}</h1>
<p class="says">{escape(says(lead))}</p>
{tally(f['current_value'], lead['lead'], whole, title=f"{money(f['current_value'])}, {'joined' if whole else 'split'}")}
<p class="verdict">{verdict}</p>
</div>
<div class="sheet">
{reason}
<section class="trace wide"><h2>How it was decided</h2><div class="turns">{''.join(part(t, lead, names) for t in chain)}</div>
<details class="all"><summary>All {many(sum(len(t['steps']) for t in chain), 'step')} as the agents kept them, with their times</summary>{''.join(raw(t) for t in chain)}</details></section>
</div>
<div class="sheet long">
<section class="wide"><h2>The rows behind it</h2>
<p>{shown}</p>
{doubt}{rows_table(rows, lead["check"] == "grew_by_amendment")}</section>
<section class="wide"><h2>Run it again</h2>
<p>This is the exact query that raised the lead. No model touches it, so it gives the same lead until the records change.</p>
<details><summary>Show the query</summary><pre><code>{escape(check.sql.strip())}</code></pre></details></section>
</div></article>""", depth=1, kind="lead")
