"""The two pages told from traces: one decision followed from start to finish, and the report on all of them."""
from collections import Counter
from html import escape

from .page import OPEN, dated, day, money, page
from .tally import tally
from .telling import AGENT, clock, many, steps_of, took

FOLLOWED = "d7ee13cc7e1a"   # the World Trade Organization: everyone knows it didn't disappear


def stage(title: str, picture: str, words: str, trace: dict) -> str:
    kept = "".join(f"<li>{escape(s)}</li>" for s in steps_of(trace, dated))
    spent = took(sum(s["ms"] for s in trace["steps"] if s["kind"] != "query"))
    return f"""<section class="stage">{picture}
<div class="said"><h2>{title}</h2>{words}</div>
<div class="kept"><h3>What it kept, {clock(trace["at"])} UTC</h3><ol>{kept}</ol><p class="quiet">This took it {spent}.</p></div></section>"""


def follow_page(data: dict) -> str:
    lead = next(r for r in data["leads"] if r["lead"] == FOLLOWED)
    f, q = lead["facts"], data["quittances"][lead["quittance"]]
    other = next(r for r in data["leads"] if r["lead"] == q["trace"]["lead"])
    held = next(s for s in lead["traces"][-1]["steps"] if s["kind"] == "test" and s["held"])
    failed = sum(r["raised_shared"] and any(s["kind"] == "test" and s["quittance"] == q["id"] and s["found"].startswith("The records show no")
                                            for s in r["traces"][-1]["steps"]) for r in data["leads"])
    big, others = money(f["current_value"]), money(other["facts"]["current_value"])
    return page("Follow one decision: Quittance", f"""<section class="table-cloth"><h1>Did the World Trade Organization disappear?</h1>
<p class="says">Canada’s grant records say its funding stopped in {f["last_start"][:4]}. One agent asked why. Another had answered a different
question. A third put the two together.</p></section>
<div class="stages">
{stage("An auditor raises it", tally(f["current_value"], lead["lead"], False, title=f"{big}, split"), f'''
<p>The records list {f["agreements"]} agreements with “{escape(f["recipient"])}”, worth {big}. The last one started on {day(f["last_start"])}.</p>
<p>Steady money that stops without a word is worth a question, so the auditor cuts a tally and splits it. It is owed an answer.</p>''', lead["traces"][0])}
{stage("A reviewer explains something else", tally(other["facts"]["current_value"], other["lead"], True, title=f"{others}, joined"), f'''
<p>The reviewer never read that lead. It was reading one about “{escape(other["facts"]["recipient"])}”, worth {others}, and saw why the name had stopped.</p>
<blockquote>{escape(q["because"])}</blockquote>''', q["trace"])}
{stage("A second auditor puts them together", tally(f["current_value"], lead["lead"], True, title=f"{big}, joined"), f'''
<p>A new auditor starts with only the records and the sealed reasons. It meets the same lead and finds the reviewer’s reason.</p>
<p>It doesn’t take the reason on trust. It drops the initials from the name and looks again. {escape(dated(held["found"]))} The halves meet.</p>''', lead["traces"][-1])}
</div>
<div class="sheet"><section><h2>So, did it disappear?</h2><p>No. The department changed how it writes names, and the money carried on under the plain one.</p>
<p>Had no newer row turned up, the reason would have failed and the lead would still be open. That happened with this same reason
on {many(failed, "other lead")}.</p></section>
<section><h2>Check it yourself</h2><p>This page was written from what the agents kept in Meko while they worked. The
<a href="lead/{lead["lead"]}.html">lead’s own page</a> has every step with its time, the published rows and the query.</p>
<p><a href="report.html">Read the report on all {len(data["leads"]):,} leads</a></p></section></div>""", kind="follow")


def report_page(data: dict, name: str) -> str:
    leads, fig = data["leads"], data["figures"]
    still, shut = [r for r in leads if r["raised_shared"]], [r for r in leads if not r["raised_shared"]]
    places = {int(k): v for k, v in fig["place_of_used_reason"].items()}
    who = []
    for agent in AGENT:
        turns = {t["case"]: t for r in leads for t in r["traces"] if t["agent"] == agent}
        if agent == "reviewer":
            turns |= {q["trace"]["case"]: q["trace"] for q in data["quittances"].values()}
        kinds, at = Counter(s["kind"] for t in turns.values() for s in t["steps"]), sorted(t["at"] for t in turns.values())
        cells = (len(turns), kinds["search"] + kinds["withdrawn"], kinds["test"], kinds["seal"])
        who.append(f'<tr><th scope="row">{AGENT[agent]}</th>' + "".join(f'<td class="n">{c:,}</td>' for c in cells)
                   + f'<td class="n">{clock(at[0])}</td><td class="n">{clock(at[-1])}</td></tr>')
    called = {q["id"]: q.get("program") or q.get("department") or next(r["facts"]["recipient"] for r in shut if r["quittance"] == q["id"])
              for q in data["quittances"].values()}
    worked = "".join(f'<li><a href="reasons.html#{i}">{escape(called[i])}</a>, {many(n, "lead")}</li>'
                     for i, n in Counter(r["quittance"] for r in shut).most_common(6))
    where = "".join(f'<li>{escape(d or "No department given")}, {many(n, "lead")}</li>'
                    for d, n in Counter(r["facts"]["department"] for r in still).most_common(6))
    largest = "".join(f'<tr><td><a href="lead/{r["lead"]}.html">{escape(r["facts"]["recipient"])}</a></td><td>{escape(r["facts"]["department"] or "")}</td>'
                      f'<td>{OPEN[r["check"]]}</td><td class="n">{money(r["facts"]["current_value"])}</td></tr>'
                      for r in sorted(still, key=lambda r: -r["facts"]["current_value"])[:8])
    paused = "".join(f"<p>The run was stopped on purpose and started again at {clock(d['at'])} UTC. It read {d['cases_done']:,} finished cases back "
                     f"from their traces and carried on with the rest. Nothing was decided twice.</p>"
                     for d in data["diary"] if d["what"].startswith("Carried on"))
    drill = data.get("drill")
    drilled = (f"<p>In a separate copy of this audit, one reason was withdrawn to see what would follow. The traces named the {drill['rested_on_it']} "
               f"decisions that rested on it. Only those were made again, and {drill['raised_again']} came back as open leads.</p>") if drill else ""
    missed = len(fig["fitting_reasons_the_search_missed"]) or "none"
    return page("Audit report: Quittance", f"""<section class="table-cloth"><h1>Audit report, {day(name).replace(" ", "&nbsp;")}</h1>
<p class="says">{len(still):,} leads are open and {len(shut)} are explained. Every number here was counted from the traces three agents left in
Meko while they checked 1,383,317 published records.</p></section>
<div class="sheet report">
<section class="wide"><h2>What each agent did</h2>
<div class="scroll"><table class="who"><thead><tr><td></td><th class="n">Cases</th><th class="n">Searches</th><th class="n">Tests</th><th class="n">Reasons sealed</th><th class="n">First, UTC</th><th class="n">Last, UTC</th></tr></thead><tbody>{''.join(who)}</tbody></table></div>
{paused}</section>
<section class="wide"><h2>The largest leads still open</h2>
<div class="scroll"><table class="largest"><thead><tr><th>Recipient</th><th>Department</th><th>Check</th><th class="n">Value</th></tr></thead><tbody>{largest}</tbody></table></div>
<p>An open lead is something to look into. Nobody has shown that any of these is a problem.</p></section>
<section><h2>Reasons that explained the most</h2><ol>{worked}</ol></section>
<section><h2>Where the open leads are</h2><ol>{where}</ol></section>
<section><h2>Did memory find the right reason?</h2>
<p>The reason that held was the first result for {places.get(1, 0)} of the {len(shut)} explained leads, and never lower than place {max(places)}.</p>
<p>Afterwards each open lead was tested against all {len(data["quittances"])} reasons, not only the ones its search returned. The searches had missed {missed}.</p>
<p>{fig["tests_held"]} of {fig["tests"]:,} tests held. The rest failed, which is what keeps a reason from covering a lead it wasn’t written for.</p></section>
<section><h2>Do the traces hold up?</h2>
<p>Each of the {fig["replayed"]:,} decisions was made again from its trace alone, without asking memory. {fig["replayed_the_same"]:,} gave the same answer.</p>
{drilled}</section>
<section class="wide"><h2>What this report rests on</h2>
<p>A stand-in reviewer read {sum(r["reviewed"] for r in leads)} leads and left {data["read_and_left_open"]} of them open. No real auditor made these
decisions, and no organization named here was contacted.</p>
<p>Take the <a href="{name}.json">results</a> or <a href="{name}.traces.jsonl">every trace, one to a line</a>.</p></section>
</div>""")
