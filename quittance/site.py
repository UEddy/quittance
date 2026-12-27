"""Build the pages from a finished comparison, with every lead's own rows behind it.

  python -m quittance.site out/compare.json site/
"""
import argparse
import json
import os
import re
import shutil
from html import escape
from pathlib import Path
from urllib.parse import quote, urlparse

import psycopg

from .checks import CHECKS, REFUSED
from .people import is_person, withheld
from .reasons import NAME_RULES
from .tally import mark, small, tally

SITE = "https://quittance-liard.vercel.app"
WEB = Path(__file__).parent.parent / "web"
OPEN = {"grew_by_amendment": "Grew by amendment", "went_quiet": "Went quiet"}


def money(value, short=True) -> str:
    if value is None:
        return "no value given"
    for size, word in ((1e9, " billion"), (1e6, " million")):
        if short and abs(value) >= size:
            return f"${value / size:,.{2 if size == 1e9 else 1}f}{word}".replace(".0 million", " million")
    return f"${value:,.0f}"


def day(iso: str | None) -> str:
    if not iso:
        return "no date given"
    y, m, d = iso[:10].split("-")
    return f"{int(d)} {'January February March April May June July August September October November December'.split()[int(m) - 1]} {y}"


def dated(text: str) -> str:
    return re.sub(r"\b\d{4}-\d\d-\d\d\b", lambda m: day(m[0]), text)


def page(title: str, body: str, depth=0, kind="plain") -> str:
    up = "../" * depth
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<meta name="description" content="Public grants, audited by agents that remember what has already been explained.">
<meta property="og:title" content="{escape(title)}">
<meta property="og:image" content="{SITE}/share.png">
<link rel="icon" href="{up}mark.svg">
<link rel="stylesheet" href="{up}style.css">
</head>
<body class="{kind}">
<a class="skip" href="#main">Skip to the page</a>
<header class="bar">
<a class="home" href="{up}index.html">{mark(44, cut="#23405a")}<span>Quittance</span></a>
<nav><a href="{up}index.html#leads">Leads</a><a href="{up}reasons.html">Reasons</a><a href="{up}index.html#limits">Limits</a></nav>
</header>
<main id="main">
{body}
</main>
<footer>
<p>Built on the Government of Canada’s published grants and contributions, read on 25 December 2026. A lead is something
to look into. It is never a claim of wrongdoing.</p>
<p>The reasons here were written for this entry from public sources. No real auditor made them.</p>
</footer>
<script src="{up}app.js"></script>
</body>
</html>"""


def says(lead: dict) -> str:
    """The lead in one sentence, from its own facts."""
    f = lead["facts"]
    if lead["check"] == "grew_by_amendment":
        return (f"This agreement was first published at {money(f['first_value'])}. After {f['amendments']} "
                f"amendment{'s' if f['amendments'] != 1 else ''} it stands at {money(f['current_value'])}, "
                f"{f['times_larger']:g} times as much.")
    since = "then" if f["last_seen"] == f["last_start"] else day(f["last_seen"])
    return (f"{f['agreements']} agreements worth {'at least ' if f['floors'] else ''}{money(f['current_value'])}, started in "
            f"{f['years']} different years. The last one started on {day(f['last_start'])}, and nothing has been published since {since}.")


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


def covers(q: dict) -> str:
    if q.get("program"):
        span = (f", for agreements that started from {day(q['started_from'])}" if q.get("started_from") else "") + (
            f", for agreements that started by {day(q['started_to'])}" if q.get("started_to") else "")
        return (f"Every agreement in {escape(q['program'])}{span}, as long as it pays no more than "
                f"{q['max_yearly_times']:g} times as much per year as at first.")
    if q.get("department"):
        return f"{escape(q['department'])}, wherever the newer name is still being funded. {escape(NAME_RULES[q['name_rule']])}"
    if q.get("continues_as"):
        return "This one organization, as long as the name it points to is still being funded."
    return "This one case."


def source(text: str) -> str:
    if text.startswith("https://"):
        host = urlparse(text).netloc.removeprefix("www.")
        tail = text.rstrip("/").rsplit("/", 1)[-1].split("?")[0]
        tail = "" if "%" in tail else tail.removesuffix(".html").removesuffix(".article").replace("-", " ")
        return f'<a href="{escape(text)}">{escape(host)}</a>{", " + escape(tail) if tail and not tail.isdigit() else ""}'
    return escape(text)


def rows_table(rows: list[dict]) -> str:
    out = []
    for r in rows:
        link = f"https://search.open.canada.ca/grants/record/{quote(r['owner_org'])}%2C{quote(r['ref_number'])}%2Ccurrent"
        out.append(f"<tr><td><a href=\"{link}\">{escape(r['ref_number'])}</a></td><td>{escape(r['recipient'] or '')}</td>"
                   f"<td class=\"n\">{'First' if not r['amendment'] else r['amendment']}</td>"
                   f"<td class=\"n\">{day(r['starts_on'])}</td><td class=\"n\">{day(r['ends_on'])}</td>"
                   f"<td class=\"n\">{money(r['value'], short=False)}</td></tr>")
    return ("<div class=\"scroll\"><table><thead><tr><th>Record</th><th>Name as published</th><th class=\"n\">Amendment</th>"
            "<th class=\"n\">Starts</th><th class=\"n\">Ends</th><th class=\"n\">Total value</th></tr></thead><tbody>"
            + "".join(out) + "</tbody></table></div>")


def lead_page(lead: dict, quittances: dict, rows: list[dict]) -> str:
    f, check = lead["facts"], CHECKS[lead["check"]]
    where = escape(f["department"] or "an unnamed department") + (f", {escape(f['program'])}" if f.get("program") else "")
    shown = (f"The first and latest published versions of one agreement with {where}." if lead["check"] == "grew_by_amendment"
             else f"Its {'20 largest agreements' if f['agreements'] > 20 else 'agreements'}, most of the money coming from {where}.")
    doubt = "".join(f"<p>{escape(d)}</p>" for d in doubts(f))
    q, whole = quittances.get(lead["quittance"]), not lead["raised_shared"]
    name = f["recipient"]
    verdict = "Left alone, because a reason fits" if whole else "Still open"
    if whole:
        reason = f"""<section class="reason"><h2>The reason</h2>
<blockquote>{escape(q['because'])}</blockquote>
<dl><dt>Written by</dt><dd>{escape(q['decided_by'][0].upper() + q['decided_by'][1:])}, {day(q['decided_on'])}</dd>
<dt>Covers</dt><dd>{covers(q)}</dd>
<dt>Sources</dt><dd><ul>{''.join(f'<li>{source(e)}</li>' for e in q['evidence'])}</ul></dd></dl>
<p><a href="../reasons.html#{q['id']}">Every lead this reason explained</a></p></section>"""
        tested = lead["why"].replace(q["because"], "").split(" Cleared by")[0].strip()
        steps = [f"The auditor asked shared memory whether this had been explained before.",
                 f"It found a sealed reason{'' if lead['reviewed'] else ', written while reviewing a different lead'}.",
                 f"It tested the reason against the published rows. {escape(dated(tested))}",
                 "The reason held, so the lead was left alone."]
    else:
        could = "".join(f"<li>{escape(w)}</li>" for w in check.weakened_by)
        reason = f'<section class="reason"><h2>What could explain it</h2><ul>{could}</ul></section>'
        steps = ["The auditor asked shared memory whether this had been explained before.",
                 escape(dated(lead["why"]).replace("Quittance ", "Reason ")),
                 "The lead was raised for a person to look into."]
        if lead["reviewed"]:
            steps.append("The stand-in reviewer read it too, and left it open.")
    return page(f"{name}: {verdict.lower()}", f"""<article class="lead">
<div class="table-cloth">
<h1>{escape(name)}</h1>
<p class="says">{escape(says(lead))}</p>
{tally(f['current_value'], lead['lead'], whole, title=f"{money(f['current_value'])}, {'joined' if whole else 'split'}")}
<p class="verdict">{verdict}</p>
</div>
<div class="sheet">
<section><h2>How it was decided</h2><ol>{''.join(f'<li>{s}</li>' for s in steps)}</ol></section>
{reason}
</div>
<div class="sheet long">
<section class="wide"><h2>The rows behind it</h2>
<p>{shown}</p>
{doubt}{rows_table(rows)}</section>
<section class="wide"><h2>Run it again</h2>
<p>This is the exact query. It has no model in it, so it gives the same lead every time until the records change.</p>
<details><summary>Show the query</summary><pre><code>{escape(check.sql.strip())}</code></pre></details></section>
</div></article>""", depth=1)


def field(leads: list[dict]) -> str:
    """Every lead as one stick on the counting cloth, largest first."""
    across = 24
    cells = []
    for i, lead in enumerate(leads):
        kind = "shut" if not lead["raised_shared"] else "open"
        label = f"{lead['facts']['recipient']}, {money(lead['facts']['current_value'])}"
        cells.append(f'<a class="{kind}" href="lead/{lead["lead"]}.html"><title>{escape(label)}</title>'
                     f'{small(lead["facts"]["current_value"], kind == "shut", 2 + (i % across) * 40, 5 + (i // across) * 15)}</a>')
    height = 15 * (-(-len(leads) // across)) + 2
    return f'<svg id="field" class="remembering" viewBox="0 0 {across * 40 + 2} {height}" role="img" aria-label="{len(leads)} leads">{"".join(cells)}</svg>'


def index(data: dict) -> str:
    leads = sorted(data["leads"], key=lambda r: -r["facts"]["current_value"])
    alone, shared = sum(r["raised_alone"] for r in leads), sum(r["raised_shared"] for r in leads)
    unseen = sum(not r["raised_shared"] and not r["reviewed"] for r in leads)
    read, sealed = sum(r["reviewed"] for r in leads), len(data["quittances"])
    listing = "".join(
        f'<tr data-check="{r["check"]}" data-state="{"open" if r["raised_shared"] else "shut"}">'
        f'<td class="stick"><svg viewBox="0 0 37 11">{small(r["facts"]["current_value"], not r["raised_shared"], 0, 3)}</svg></td>'
        f'<td><a href="lead/{r["lead"]}.html">{escape(r["facts"]["recipient"])}</a><small>{escape(r["facts"]["department"] or "")}</small></td>'
        f'<td>{OPEN[r["check"]]}</td><td class="n">{money(r["facts"]["current_value"])}</td>'
        f'<td>{"Still open" if r["raised_shared"] else "Explained"}</td></tr>' for r in leads)
    result = "".join(
        f"<tr><th scope=\"row\">{label}</th>" + "".join(f'<td class="n">{v:,}</td>' for v in (
            len(some), sum(r["raised_alone"] for r in some), sum(r["raised_shared"] for r in some))) + "</tr>"
        for label, some in ((f"Leads the reviewer read", [r for r in leads if r["reviewed"]]),
                            ("Leads the reviewer never saw", [r for r in leads if not r["reviewed"]])))
    refused = "".join(f"<dt>{ASKED[k]}</dt><dd>{escape(v)}</dd>" for k, v in REFUSED.items())
    return page("Quittance: public grants, audited once", f"""<section class="table-cloth hero">
<div class="lede"><h1>Explain a false alarm once, and the next auditor won’t chase it</h1>
<p class="says">Quittance checks Canada’s 1,383,317 published grant records and raises leads. When a reviewer explains one, the
reason is sealed in Meko. The next auditor finds it, tests it against the records, and leaves the lead alone only if it still fits.</p></div>
<div class="count"><p id="tell" data-alone="{alone:,} leads raised when each auditor works alone." data-shared="{shared:,} leads raised when sealed reasons are shared. The {alone - shared} whole sticks are explained.">{shared:,} leads raised when sealed reasons are shared. The {alone - shared} whole sticks are explained.</p>
<div class="switch" role="group" aria-label="Shared memory"><button type="button" data-set="alone" aria-pressed="false">Working alone</button><button type="button" data-set="remembering" aria-pressed="true">Sharing reasons</button></div></div>
{field(leads)}
<p class="key">Each stick is one lead, largest first. A split stick is still open.<span> Choose one to see how it was decided.</span></p>
</section>
<div class="sheet">
<section><h2>{unseen} leads explained by reasons written about other leads</h2>
<p>A stand-in reviewer read {read} leads and sealed {sealed} reasons. A second auditor then ran the same two checks over the whole file.</p>
<div class="scroll"><table class="result"><thead><tr><td></td><th class="n">Leads</th><th class="n">Raised working alone</th><th class="n">Raised sharing reasons</th></tr></thead><tbody>{result}</tbody></table></div></section>
<section class="named"><h2>Named after a receipt</h2>
<p>The medieval Exchequer recorded a payment by cutting notches across a hazel stick and splitting it down its length. The payer kept one half
and the Exchequer the other. When the halves were brought together and the notches met, the account was settled.</p>
<p>Here a lead is one half and a reviewer’s reason is the other. The notches are the lead’s real value, on the Exchequer’s own scale of widths:
a palm is $1 billion, a thumb $100 million, a little finger $10 million and a barleycorn $1 million.</p></section>
<section class="wide" id="leads"><h2>All {len(leads):,} leads</h2>
<form id="find" class="find"><label>Find an organization or department<input type="search" name="q" autocomplete="off"></label>
<label>Check<select name="check"><option value="">Both</option><option value="grew_by_amendment">Grew by amendment</option><option value="went_quiet">Went quiet</option></select></label>
<label>State<select name="state"><option value="">Any</option><option value="open">Still open</option><option value="shut">Explained</option></select></label></form>
<div class="scroll"><table class="list"><thead><tr><td></td><th>Recipient</th><th>Check</th><th class="n">Value</th><th>State</th></tr></thead><tbody>{listing}</tbody></table></div>
<button type="button" id="more" hidden>Show more leads</button></section>
<section class="wide" id="limits"><h2>What these records can’t answer</h2>
<p>Ask Quittance one of these and it says no, because the file holds nothing that could settle it.</p><dl class="refused">{refused}</dl>
<p>Some grants are published under the name of the researcher who holds them. Those names are left out here: a lead is about the agreement,
and its number leads to the published record.</p></section>
</div>""", kind="front")


ASKED = {"sole_source": "Was this awarded without a competition?", "shared_directors": "Do these organizations share directors?",
         "money_loops": "Did the money come back around?", "results_delivered": "Did the project deliver?"}


def reasons_page(data: dict) -> str:
    items = []
    for q in data["quittances"].values():
        used = [r for r in data["leads"] if r["quittance"] == q["id"]]
        biggest = max(used, key=lambda r: r["facts"]["current_value"])
        what = q.get("program") or q.get("department") or biggest["facts"]["recipient"]
        new = [r for r in used if not r["reviewed"]]
        items.append((len(used), f"""<article id="{q['id']}"><h2>{escape(what)}</h2>
{tally(sum(r['facts']['current_value'] for r in used), q['id'], True, title=f"{len(used)} leads explained")}
<blockquote>{escape(q['because'])}</blockquote>
<dl><dt>Covers</dt><dd>{covers(q)}</dd><dt>Sources</dt><dd><ul>{''.join(f'<li>{source(e)}</li>' for e in q['evidence'])}</ul></dd></dl>
<details><summary>{len(used)} lead{'s' if len(used) != 1 else ''} explained{f', {len(new)} of them never read by the reviewer' if new else ''}</summary>
<ul class="used">{''.join(f'<li><a href="lead/{r["lead"]}.html">{escape(r["facts"]["recipient"])}</a> {money(r["facts"]["current_value"])}</li>' for r in used)}</ul></details></article>"""))
    items.sort(key=lambda x: -x[0])
    return page("Sealed reasons: Quittance", f"""<section class="table-cloth"><h1>{len(items)} sealed reasons</h1>
<p class="says">Each one was written by a stand-in reviewer from public sources, then sealed so every auditor can use it. A reason never
silences a lead by itself. It is tested against the records each time.</p></section>
<div class="sheet reasons">{''.join(i for _, i in items)}</div>""")


def build(data: dict, db, out: Path):
    out.mkdir(parents=True, exist_ok=True)
    (out / "lead").mkdir(exist_ok=True)
    for old in (out / "lead").glob("*.html"):
        old.unlink()
    for name in ("style.css", "app.js"):
        shutil.copy(WEB / name, out / name)
    shutil.copytree(WEB / "fonts", out / "fonts", dirs_exist_ok=True)
    if (WEB / "share.png").exists():
        shutil.copy(WEB / "share.png", out / "share.png")
    (out / "mark.svg").write_text(mark(64, cut="#23405a", back="#23405a").replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1))
    wanted = sorted({i for r in data["leads"] for i in r["row_ids"]})
    names = ("row_id", "owner_org", "ref_number", "recipient", "amendment", "starts_on", "ends_on", "value", "recipient_type", "program")
    rows = {v[0]: {**dict(zip(names, v)), "starts_on": v[5] and v[5].isoformat(), "ends_on": v[6] and v[6].isoformat(),
                    "recipient": withheld(v[9]) if is_person(v[3], v[8], v[1]) else v[3]}
            for v in db.execute(f"select {', '.join(names)} from grants.rows where row_id = any(%s)", (wanted,))}
    (out / "index.html").write_text(index(data))
    (out / "reasons.html").write_text(reasons_page(data))
    for lead in data["leads"]:
        (out / "lead" / f"{lead['lead']}.html").write_text(lead_page(lead, data["quittances"], [rows[i] for i in lead["row_ids"]]))


def main():
    p = argparse.ArgumentParser(prog="quittance.site", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("compare", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        build(json.loads(a.compare.read_text()), db, a.out)
    print(f"Built {a.out}/index.html")


if __name__ == "__main__":
    main()
