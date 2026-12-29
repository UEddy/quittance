"""Build the pages from a run's results and traces, with every lead's own rows behind it.

  python -m quittance.site results/2026-12-27.json site/
"""
import argparse
import os
import re
import shutil
from html import escape
from pathlib import Path
from urllib.parse import urlparse

import psycopg

from .abroad import front
from .checks import CHECKS, REFUSED
from .country import here
from .people import is_person, withheld
from .reasons import NAME_RULES
from .page import OPEN, ROWS, dated, day, money, page
from .report import load
from .story import FOLLOWED, HABITS, follow_page, report_page
from .tally import mark, scale, small, tally
from .telling import AGENT, many, raw, steps_of

WEB = Path(__file__).parent.parent / "web"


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
                + "</tbody></table>")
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
    steps = steps_of(trace, dated)
    return (f'<div class="turn"><h3>{AGENT[trace["agent"]]}{about}</h3><p>{escape(steps[-1])}</p>'
            f'<details><summary>{many(len(steps), "step")}</summary><ol>'
            + "".join(f"<li>{escape(s)}</li>" for s in steps) + "</ol></details></div>")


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
    chain = [t for t in lead["traces"] if t["agent"] != "auditor-2"]
    if whole:
        chain += ([] if any(t["quittance"] == q["id"] for t in chain) else [q["trace"]]) + [q["seal"]]
    elif chain and chain[-1]["quittance"] in refused:
        chain.append(refused[chain[-1]["quittance"]]["seal"])
    chain += [t for t in lead["traces"] if t["agent"] == "auditor-2"]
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


def named(leads: list[dict], whole: bool) -> str:
    """Leads large enough to read and to press."""
    return f'<ul class="{"shut" if whole else "open"}">' + "".join(
        f'<li><a href="lead/{r["lead"]}.html">{tally(r["facts"]["current_value"], r["lead"], whole, length=760, grained=False, gap=30, handle=110, tail=30)}'
        f'<b>{escape(r["facts"]["recipient"])}</b><span>{money(r["facts"]["current_value"])}</span></a></li>' for r in leads) + "</ul>"


def field(leads: list[dict], across: int, kind: str, whole=False) -> str:
    """Leads as small sticks. They are here to be seen together. The list below has each one."""
    cells = "".join(small(r["facts"]["current_value"], whole, 1 + i % across * 40, 5 + i // across * 15) for i, r in enumerate(leads))
    return (f'<svg class="field {kind}" viewBox="0 0 {across * 40 - 2} {15 * (-(-len(leads) // across)) + 2}" role="img" '
            f'aria-label="{len(leads):,} {"joined" if whole else "split"} sticks">{cells}</svg>')


NAMED = 36      # as many as can be read before the eye gives up. The rest are laid out small


def wall(data: dict, leads: list[dict]) -> str:
    """Every lead of a run as a stick, with the switch between working alone and sharing reasons."""
    alone, shared = sum(r["raised_alone"] for r in leads), sum(r["raised_shared"] for r in leads)
    read, sealed = sum(r["investigated"] for r in leads), len(data["quittances"])
    shut, still = [r for r in leads if not r["raised_shared"]], [r for r in leads if r["raised_shared"]]
    big, rest = (shut[:NAMED], shut[NAMED:]) if len(shut) > NAMED + 6 else (shut, [])
    more = field(rest, 21, "desk", True) + field(rest, 10, "phone", True) if rest else ""
    return f"""<section class="table-cloth wall" id="wall">
<div class="count"><h2 id="tell" data-alone="Working alone, every auditor raises all {alone:,} leads" data-shared="With shared reasons, {alone - shared} of {alone:,} leads are explained">With shared reasons, {alone - shared} of {alone:,} leads are explained</h2>
<div class="switch" role="group" aria-label="Shared memory"><button type="button" data-set="alone" aria-pressed="false">Working alone</button><button type="button" data-set="remembering" aria-pressed="true">Sharing reasons</button></div></div>
<div class="key"><p>It took {sealed} reasons, written while reading {read} of the leads. Each stick is a lead, and its notches add up to its value.</p>{scale()}</div>
<div class="sides"><section><h3><span data-alone="{alone - shared} that a shared reason would explain" data-shared="{alone - shared} explained">{alone - shared} explained</span><span class="phone">, the 12 largest</span></h3>{named(big, True)}{more}</section>
<section><h3 data-alone="{shared:,} more, the largest first" data-shared="{shared:,} still open, the largest first">{shared:,} still open, the largest first</h3>{named(still[:8], False)}
{field(still[8:], 14, "desk")}{field(still[8:158], 10, "phone")}<p class="phone key">These are the next 150.</p></section></div>
</section>"""


def whole_list(leads: list[dict]) -> str:
    one, under = len(here().checks) == 1, "program" if here().folder else "department"     # one agency is the same department on every line
    listing = "".join(
        f'<tr data-check="{r["check"]}" data-state="{"open" if r["raised_shared"] else "shut"}">'
        f'<td class="stick"><svg viewBox="0 0 37 11">{small(r["facts"]["current_value"], not r["raised_shared"], 0, 3)}</svg></td>'
        f'<td><a href="lead/{r["lead"]}.html">{escape(r["facts"]["recipient"])}</a><small>{escape(r["facts"][under] or "")}</small></td>'
        f'{"" if one else f"<td>{OPEN[r["check"]]}</td>"}<td class="n">{money(r["facts"]["current_value"])}</td>'
        f'<td>{"Still open" if r["raised_shared"] else "Explained"}</td></tr>' for r in leads)
    return f"""<section class="wide" id="leads"><h2>All {len(leads):,} leads</h2>
<form id="find" class="find"><label>Find an organization or {under}<input type="search" name="q" autocomplete="off"></label>
{'<input type="hidden" name="check" value="">' if one else '<label>Check<select name="check"><option value="">Both</option><option value="grew_by_amendment">Grew by amendment</option><option value="went_quiet">Went quiet</option></select></label>'}
<label>State<select name="state"><option value="">Any</option><option value="open">Still open</option><option value="shut">Explained</option></select></label></form>
<div class="scroll"><table class="list"><thead><tr><td></td><th>Recipient</th>{"" if one else "<th>Check</th>"}<th class="n">Value</th><th>State</th></tr></thead><tbody>{listing}</tbody></table></div>
<button type="button" id="more" hidden>Show more leads</button></section>"""


def index(data: dict) -> str:
    leads = sorted(data["leads"], key=lambda r: -r["facts"]["current_value"])
    unseen = sum(not r["raised_shared"] and not r["investigated"] for r in leads)
    read, sealed = sum(r["investigated"] for r in leads), len(data["quittances"])
    result = "".join(
        f"<tr><th scope=\"row\">{label}</th>" + "".join(f'<td class="n">{v:,}</td>' for v in (
            len(some), sum(r["raised_alone"] for r in some), sum(r["raised_shared"] for r in some))) + "</tr>"
        for label, some in ((f"Leads the investigator read", [r for r in leads if r["investigated"]]),
                            ("Leads it never read", [r for r in leads if not r["investigated"]])))
    refused = "".join(f"<dt>{ASKED[k]}</dt><dd>{escape(v)}</dd>" for k, v in REFUSED.items())
    lead = next(r for r in leads if r["lead"] == FOLLOWED)
    f, q = lead["facts"], data["quittances"][lead["quittance"]]
    return page("Quittance: public grants, audited once", f"""<section class="table-cloth hero">
<h1>Explain a false alarm once, and the next auditor won’t chase it</h1>
<p class="says">Quittance is a team of AI agents that checks {ROWS} public grant records. One works out why a lead is
ordinary, another seals the reason in Meko, and every auditor after that can use it.</p>
<p class="ways"><a class="go" href="follow.html">Follow one decision</a></p>
<div class="pair" id="pair">
<div class="foot upper"><p class="half"><b>One agent’s question</b> Canada’s records show the World Trade Organization’s funding stopping in {f["last_start"][:4]}. Did it disappear?</p>
<p class="ways"><button type="button" id="split">See it without the answer</button></p></div>
{tally(f["current_value"], lead["lead"], True, title="A tally stick in two halves")}
<p class="half lower"><b>Another agent’s answer, sealed earlier</b> {escape(q["because"])}</p>
</div>
</section>
{wall(data, leads)}
<div class="sheet">
<section><h2>{unseen} leads explained by reasons written about other leads</h2>
<p>The investigator read {read} leads and wrote {sealed + len(data["refused"])} reasons. The sealer refused {len(data["refused"]) or "none"} of them.
A second auditor then ran the same two checks over the whole file.</p>
<div class="scroll"><table class="result"><thead><tr><td></td><th class="n">Leads</th><th class="n">Raised working alone</th><th class="n">Raised sharing reasons</th></tr></thead><tbody>{result}</tbody></table></div></section>
<section class="named"><h2>Named after a receipt</h2>
<p>The medieval Exchequer recorded a payment by cutting notches across a hazel stick and splitting it down its length. The payer kept one half
and the Exchequer the other. When the halves were brought together and the notches met, the account was settled.</p>
<p>Here a lead is one half and a sealed reason is the other. The notches are the lead’s real value, on the Exchequer’s own scale of widths:
a palm is $1 billion, a thumb $100 million, a little finger $10 million and a barleycorn $1 million.</p></section>
{WHO}
{USE}
{whole_list(leads)}
<section class="wide" id="limits"><h2>What these records can’t answer</h2>
<p>Ask Quittance one of these and it says no, because the file holds nothing that could settle it.</p><dl class="refused">{refused}</dl>
<p>Some grants are published under the name of the researcher who holds them. Those names are left out here: a lead is about the agreement,
and its number leads to the published record.</p></section>
</div>""", kind="front")


WHO = """<section id="who"><h2>Who it’s for</h2>
<ul><li><b>Audit offices and internal auditors</b>, who have to show why a flagged payment was dropped, not only that it was.</li>
<li><b>Departments and foundations that give grants</b>, who want to know what an auditor will ask before the auditor asks it.</li>
<li><b>Journalists and watchdog groups</b>, who work from the same public files with far fewer people.</li></ul>
<p class="after">It isn’t for deciding that somebody did wrong. It clears what a published source can explain, and leaves the rest to a person.</p></section>"""

USE = """<section id="use"><h2>How to use it</h2>
<ol><li><a href="follow.html">Follow one decision</a> from the question to the answer another agent had already sealed.</li>
<li><a href="#leads">Find an organization or a department</a> in the list of leads. Each lead has a page with its published rows, every step
the agents took and the query that raised it.</li>
<li><a href="reasons.html">Read a sealed reason</a>, with the source it rests on and every lead it explained.</li>
<li><a href="report.html">Check the figures</a> in the audit report.</li>
<li><a href="us/index.html">See a second country</a>, where the same agents read United States health grants.</li></ol></section>
<section class="wide" id="run"><h2>Run it on your own machine</h2>
<div class="two"><div><p>Start with one recorded decision. From a copy of the code, this needs only Python 3.11 or later.</p>
<pre><code>pip install -e .
quittance explain results/2026-12-27.json d7ee13cc7e1a</code></pre>
<p>It prints every step the agents took on the World Trade Organization’s funding, in order.</p></div>
<div><p>Then run a small audit on 957 real rows. It needs an empty Postgres database and Meko running, but no model, because the model’s
answers come with the sample.</p>
<pre><code>export DATABASE_URL=postgresql://localhost/a_new_database
export MEKO_TOKEN=$(meko token)
sh sample/run.sh</code></pre>
<p>It raises 21 leads, writes and seals six reasons, then audits again with them. 10 leads are still open at the end. The README has the
steps for all """ + ROWS + """ rows.</p></div></div></section>"""

ASKED = {"sole_source": "Was this awarded without a competition?", "shared_directors": "Do these organizations share directors?",
         "money_loops": "Did the money come back around?", "results_delivered": "Did the project deliver?"}


def reasons_page(data: dict) -> str:
    items = []
    for q in data["quittances"].values():
        used = [r for r in data["leads"] if r["quittance"] == q["id"]]
        if not used:
            continue
        biggest = max(used, key=lambda r: r["facts"]["current_value"])
        what = q.get("program") or (f"{q['department']}, {HABITS[q['name_rule']]}" if q.get("department") else None) or biggest["facts"]["recipient"]
        new = [r for r in used if not r["investigated"]]
        items.append((len(used), f"""<article id="{q['id']}"><h2>{escape(what)}</h2>
{tally(sum(r['facts']['current_value'] for r in used), q['id'], True, title=f"{many(len(used), 'lead')} explained", sealed=True)}
<blockquote>{escape(q['because'])}</blockquote>
<dl><dt>Covers</dt><dd>{covers(q)}</dd><dt>Rests on</dt><dd>{proof(q['evidence'])}</dd></dl>
<details><summary>{many(len(used), 'lead')} explained{f', {len(new)} of them never read by the investigator' if new else ''}</summary>
<ul class="used">{''.join(f'<li><a href="lead/{r["lead"]}.html">{escape(r["facts"]["recipient"])}</a> {money(r["facts"]["current_value"])}</li>' for r in used)}</ul></details></article>"""))
    items.sort(key=lambda x: -x[0])
    return page("Sealed reasons: Quittance", f"""<section class="table-cloth"><h1>{len(items)} sealed reasons</h1>
<p class="says">The investigator wrote each one from a published source, and the sealer checked it before anyone else could use it. A reason
never silences a lead by itself. It is tested on the records and thought about each time.</p></section>
<div class="sheet reasons">{''.join(i for _, i in items)}</div>{turned_down(data)}""", kind="reasons")


def turned_down(data: dict) -> str:
    """The reasons the sealer refused stay in view. Seeing them is how anyone can tell whether it was too strict."""
    if not data["refused"]:
        return ""
    names = {r["lead"]: r["facts"]["recipient"] for r in data["leads"]}
    items = "".join(f'<li><p><a href="lead/{q["trace"]["lead"]}.html">{escape(names[q["trace"]["lead"]])}</a>. {escape(q["because"])}</p>'
                    f'<p class="quiet">The sealer: {escape(q["seal"]["why"])}</p></li>' for q in data["refused"].values())
    return f"""<div class="sheet"><section class="wide" id="refused"><h2>{many(len(data["refused"]), "reason")} the sealer refused</h2>
<p>No other agent ever saw these, and their leads are still open.</p><ul class="refusals">{items}</ul></section></div>"""


def lost() -> str:
    """The page for an address that isn't there. It can be asked for from any depth, so its links start at the root."""
    return page("Nothing here: Quittance", """<section class="table-cloth hero"><h1>There is nothing at this address</h1>
<p class="says">A lead’s address changes when its records do, so an old one can stop working. Every lead is listed on the front page.</p>
<p class="ways"><a class="go" href="/index.html#leads">See all the leads</a></p></section>""").replace('href="mark.svg"', 'href="/mark.svg"').replace(
        'href="style.css"', 'href="/style.css"').replace('src="app.js"', 'src="/app.js"').replace('href="index.html', 'href="/index.html').replace(
        'href="follow.html"', 'href="/follow.html"').replace('href="reasons.html"', 'href="/reasons.html"').replace('href="report.html"', 'href="/report.html"')


def build(data: dict, results: Path, db, out: Path):
    out.mkdir(parents=True, exist_ok=True)
    (out / "lead").mkdir(exist_ok=True)
    for old in (out / "lead").glob("*.html"):
        old.unlink()
    if not here().folder:
        for name in ("style.css", "app.js"):
            shutil.copy(WEB / name, out / name)
        shutil.copytree(WEB / "fonts", out / "fonts", dirs_exist_ok=True)
        if (WEB / "share.png").exists():
            shutil.copy(WEB / "share.png", out / "share.png")
        (out / "mark.svg").write_text(mark(64, cut="#23405a", back="#23405a").replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1))
    by_value = sorted(data["leads"], key=lambda r: -r["facts"]["current_value"])
    wanted = sorted({i for r in data["leads"] for i in r["row_ids"]})
    names = ("row_id", "owner_org", "ref_number", "agreement", "recipient", "amendment", "starts_on", "ends_on", "value", "recipient_type", "program")
    rows = {v[0]: {**dict(zip(names, v)), "starts_on": v[6] and v[6].isoformat(), "ends_on": v[7] and v[7].isoformat(),
                    "recipient": withheld(v[10]) if is_person(v[4], v[9], v[1]) else v[4]}
            for v in db.execute(f"select {', '.join(names)} from grants.rows where row_id = any(%s)", (wanted,))}
    if here().folder:
        (out / "index.html").write_text(front(data, wall(data, by_value), whole_list(by_value)))
    else:
        (out / "index.html").write_text(index(data))
        (out / "follow.html").write_text(follow_page(data, rows))
        (out / "404.html").write_text(lost())
    (out / "reasons.html").write_text(reasons_page(data))
    (out / "report.html").write_text(report_page(data, results.stem))
    for made in (results, results.with_suffix(".traces.jsonl"), results.with_suffix(".drill.json"), results.with_suffix(".repeat.json")):
        if made.exists():
            shutil.copy(made, out / made.name)
    called = {r["lead"]: r["facts"]["recipient"] for r in data["leads"]}
    for lead in data["leads"]:
        (out / "lead" / f"{lead['lead']}.html").write_text(lead_page(lead, data["quittances"], data["refused"], [rows[i] for i in lead["row_ids"]], called))


def main():
    p = argparse.ArgumentParser(prog="quittance.site", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("results", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        build(load(a.results), a.results, db, a.out)
    print(f"Built {a.out}/index.html")


if __name__ == "__main__":
    main()
