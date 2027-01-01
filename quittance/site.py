"""Build the pages from a run's results and traces, with every lead's own rows behind it.

  python -m quittance.site results/2026-12-27.json site/
"""
import argparse
import os
import shutil
from html import escape
from pathlib import Path

import psycopg

from .abroad import front
from .checks import REFUSED
from .country import here
from .later import beside, together, told
from .lead_page import covers, lead_page, proof
from .people import is_person, withheld
from .page import OPEN, ROWS, day, money, page
from .report import load
from .story import FOLLOWED, HABITS, follow_page, report_page
from .tally import mark, scale, small, tally
from .telling import many

WEB = Path(__file__).parent.parent / "web"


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


def second_look(data: dict, leads: list[dict]) -> str:
    """What was found out later about the leads the first audit left open. The first audit's own figures stay as they were."""
    if not data.get("looks"):
        return ""
    since = [r for r in leads if r.get("raised_first") and not r["raised_shared"]]
    quiet = [r for r in leads if r["check"] == "went_quiet"]
    back = [r for r in quiet if not r["raised_shared"]]
    share = sum(r["facts"]["current_value"] for r in back) / sum(r["facts"]["current_value"] for r in quiet)
    began = min(look["figures"]["began"] for look in data["looks"])
    return f"""<section class="table-cloth wall later" id="later">
<div class="count"><h2>A second look explained {len(since)} more</h2></div>
<div class="key"><div><p>On {day(began)} the same agents came back to the {sum("raised_first" in r for r in leads):,} leads still open. They found them in Meko, with every
reason already sealed. {" ".join(told(look) for look in data["looks"])}</p>
<p>So of the {len(quiet)} organizations that seemed to disappear, {len(back)} never did. They hold {share:.0%} of the money in question.</p></div></div>
<div class="sides one"><section>{named(since, True)}</section></div>
</section>"""


def whole_list(leads: list[dict]) -> str:
    one, under = len(here().checks) == 1, "program" if here().folder else "department"     # one agency is the same department on every line
    listing = "".join(
        f'<tr data-check="{r["check"]}" data-state="{"open" if r["raised_shared"] else "shut"}">'
        f'<td class="stick"><svg viewBox="0 0 37 11">{small(r["facts"]["current_value"], not r["raised_shared"], 0, 3)}</svg></td>'
        f'<td><a href="lead/{r["lead"]}.html">{escape(r["facts"]["recipient"])}</a><small>{escape(r["facts"][under] or "")}</small></td>'
        + ("" if one else f'<td>{OPEN[r["check"]]}</td>') + f'<td class="n">{money(r["facts"]["current_value"])}</td>'
        f'<td>{"Still open" if r["raised_shared"] else "Explained"}</td></tr>' for r in leads)
    return f"""<section class="wide" id="leads"><h2>All {len(leads):,} leads</h2>
<form id="find" class="find"><label>Find an organization or {under}<input type="search" name="q" autocomplete="off"></label>
{'<input type="hidden" name="check" value="">' if one else '<label>Check<select name="check"><option value="">Both</option><option value="grew_by_amendment">Grew by amendment</option><option value="went_quiet">Went quiet</option></select></label>'}
<label>State<select name="state"><option value="">Any</option><option value="open">Still open</option><option value="shut">Explained</option></select></label></form>
<div class="scroll"><table class="list"><thead><tr><td></td><th>Recipient</th>{"" if one else "<th>Check</th>"}<th class="n">Value</th><th>State</th></tr></thead><tbody>{listing}</tbody></table></div>
<button type="button" id="more" hidden>Show more leads</button></section>"""


def index(data: dict, now: dict) -> str:
    """`data` is the first audit, and `now` the same leads with what a second look has done since."""
    leads, today = (sorted(d["leads"], key=lambda r: -r["facts"]["current_value"]) for d in (data, now))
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
{second_look(now, today)}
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
{whole_list(today)}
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


def reasons_page(data: dict, now: dict) -> str:
    """The first audit's reasons, then those a later look added. Each keeps its own count."""
    first, later = articles(data, data["quittances"]), articles(now, {i: q for i, q in now["quittances"].items() if i not in data["quittances"]})
    more = f"""<section class="table-cloth"><h1>{len(later)} more from a second look</h1>
<p class="says">These were written and sealed in the same way, about leads the first audit had left open.</p></section>
<div class="sheet reasons">{''.join(later)}</div>""" if later else ""
    return page("Sealed reasons: Quittance", f"""<section class="table-cloth"><h1>{len(first)} sealed reasons</h1>
<p class="says">The investigator wrote each one from a published source, and the sealer checked it before anyone else could use it. A reason
never silences a lead by itself. It is tested on the records and thought about each time.</p></section>
<div class="sheet reasons">{''.join(first)}</div>{turned_down(data, data["refused"])}{more}{turned_down(
        data, {i: q for i, q in now["refused"].items() if i not in data["refused"]}, " more", "refused-later")}""", kind="reasons")


def articles(data: dict, quittances: dict) -> list[str]:
    """One sealed reason after another, the one that explained the most first."""
    items = []
    for q in quittances.values():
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
    return [html for _, html in sorted(items, key=lambda x: -x[0])]


def turned_down(data: dict, refused: dict, more: str = "", place: str = "refused") -> str:
    """The reasons the sealer refused stay in view. Seeing them is how anyone can tell whether it was too strict."""
    if not refused:
        return ""
    names = {r["lead"]: r["facts"]["recipient"] for r in data["leads"]}
    items = "".join(f'<li><p><a href="lead/{q["trace"]["lead"]}.html">{escape(names[q["trace"]["lead"]])}</a>. {escape(q["because"])}</p>'
                    f'<p class="quiet">The sealer: {escape(q["seal"]["why"])}</p></li>' for q in refused.values())
    return f"""<div class="sheet"><section class="wide" id="{place}"><h2>{len(refused)}{more} {"reason" if len(refused) == 1 else "reasons"} the sealer refused</h2>
<p>No other agent ever saw these, and their leads are still open.</p><ul class="refusals">{items}</ul></section></div>"""


def lost() -> str:
    """The page for an address that isn't there. It can be asked for from any depth, so its links start at the root."""
    return page("Nothing here: Quittance", """<section class="table-cloth hero"><h1>There is nothing at this address</h1>
<p class="says">A lead’s address changes when its records do, so an old one can stop working. Every lead is listed on the front page.</p>
<p class="ways"><a class="go" href="/index.html#leads">See all the leads</a></p></section>""").replace('href="mark.svg"', 'href="/mark.svg"').replace(
        'href="style.css"', 'href="/style.css"').replace('src="app.js"', 'src="/app.js"').replace('href="index.html', 'href="/index.html').replace(
        'href="follow.html"', 'href="/follow.html"').replace('href="reasons.html"', 'href="/reasons.html"').replace('href="report.html"', 'href="/report.html"')


def build(data: dict, results: Path, db, out: Path):
    now = together(results, data)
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
        (out / "index.html").write_text(index(data, now))
        (out / "follow.html").write_text(follow_page(data, rows))
        (out / "404.html").write_text(lost())
    (out / "reasons.html").write_text(reasons_page(data, now))
    (out / "report.html").write_text(report_page(data, results.stem, now))
    kept = [x for p in (results, *beside(results)) for x in (p, p.with_suffix(".traces.jsonl"))]
    for made in (*kept, results.with_suffix(".drill.json"), results.with_suffix(".repeat.json")):
        if made.exists():
            shutil.copy(made, out / made.name)
    called = {r["lead"]: r["facts"]["recipient"] for r in data["leads"]}
    for lead in now["leads"]:
        (out / "lead" / f"{lead['lead']}.html").write_text(lead_page(lead, now["quittances"], now["refused"], [rows[i] for i in lead["row_ids"]], called))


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
