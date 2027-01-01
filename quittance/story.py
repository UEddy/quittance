"""The two pages told from traces: one decision followed from start to finish, and the report on all of them."""
import re
from collections import Counter
from html import escape

from .country import here
from .page import OPEN, dated, day, money, page
from .tally import tally
from .telling import AGENT, clock, many, steps_of, took

HABITS = {"drop_before_dash": "initials before names", "was_cut_short": "names cut short"}
LATER = {"names": "A second look", "register": "With the lists of charities", "budgets": "With the federal budgets"}
TIMES = {1: "once", 2: "twice"}
FOLLOWED = "d7ee13cc7e1a"   # the World Trade Organization: everyone knows it didn't disappear


def stage(title: str, picture: str, words: str, seen: str, trace: dict) -> str:
    """One agent's part: what it did in words, what it had in front of it, and the steps it kept."""
    steps = steps_of(trace, dated)
    spent = took(sum(s.get("model_ms", s["ms"]) for s in trace["steps"] if s["kind"] != "query"))
    return f"""<section class="stage"><div class="said">{picture}<h2>{title}</h2>{words}</div>
<div class="seen">{seen}
<details class="kept"><summary>The {many(len(steps), "step")} it kept in Meko</summary><ol>{"".join(f"<li>{escape(s)}</li>" for s in steps)}</ol>
<p class="quiet">{clock(trace["at"])} UTC. This took it {spent}.</p></details></div></section>"""


def pairs(evidence: list[str], most: int) -> str:
    """The old and new names the investigator laid side by side."""
    named = [re.fullmatch(r"Published as '(.+)', now as '(.+)'", e) for e in evidence]
    return "".join(f"<tr><td>{escape(m[1])}</td><td>{escape(m[2])}</td></tr>" for m in named[:most] if m)


def follow_page(data: dict, rows: dict) -> str:
    lead = next(r for r in data["leads"] if r["lead"] == FOLLOWED)
    f, q = lead["facts"], data["quittances"][lead["quittance"]]
    other = next(r for r in data["leads"] if r["lead"] == q["trace"]["lead"])
    held = next(s for s in lead["traces"][-1]["steps"] if s["kind"] == "test" and s["held"])
    failed = sum(r["raised_shared"] and any(s["kind"] == "test" and s["quittance"] == q["id"] and s["found"].startswith("The records show no")
                                            for s in r["traces"][-1]["steps"]) for r in data["leads"])
    big, others = money(f["current_value"]), money(other["facts"]["current_value"])
    paid = "".join(f'<tr><td>{day(r["starts_on"])}</td><td class="n">{money(float(r["value"]))}</td></tr>'
                   for r in sorted((rows[i] for i in lead["row_ids"]), key=lambda r: r["starts_on"]))
    return page("Follow one decision: Quittance", f"""<section class="table-cloth"><h1>Did the World Trade Organization disappear?</h1>
<p class="says">Canada’s grant records say its funding stopped in {f["last_start"][:4]}. One agent asked why. Another had answered a different
question. Two more checked it and put them together.</p></section>
<div class="stages">
{stage("An auditor raises it", tally(f["current_value"], lead["lead"], False, title=f"{big}, split", length=620), f'''
<p>The records list {f["agreements"]} agreements with “{escape(f["recipient"])}”, worth {big}. After {day(f["last_start"])} there is nothing.</p>
<p>Steady money that stops without a word is worth a question, so the auditor cuts a tally and splits it. It is owed an answer.</p>''',
f'''<table><thead><tr><th>Agreement started</th><th class="n">Value</th></tr></thead><tbody>{paid}</tbody></table>''', lead["traces"][0])}
{stage("The investigator explains something else", tally(other["facts"]["current_value"], other["lead"], True, title=f"{others}, joined", length=620), f'''
<p>The investigator never read that lead. It was reading one about “{escape(other["facts"]["recipient"])}”, worth {others}. It asked the
language model whether a later name was the same organization, then whether the department wrote other names the same way.</p>
<blockquote>{escape(q["because"])}</blockquote>''',
f'''<table><thead><tr><th>Name the department stopped using</th><th>Later name</th></tr></thead><tbody>{pairs(q["evidence"], 5)}</tbody></table>''', q["trace"])}
{stage("The sealer looks for what is wrong with it", tally(other["facts"]["current_value"], other["lead"], True, title=f"{others}, joined and tied", sealed=True, length=620), f'''
<p>One mistake here would spread to every agent. So the one that wrote the reason can’t share it. Another has to look at the evidence and try to
find how it could be wrong.</p>''', f'''<h3>What it decided</h3><blockquote>{escape(q["seal"]["why"])}</blockquote>''', q["seal"])}
{stage("A second auditor puts them together", tally(f["current_value"], lead["lead"], True, title=f"{big}, joined", length=620), f'''
<p>A new auditor starts with only the records and the sealed reasons. It meets the same lead and finds the investigator’s reason.</p>
<p>It doesn’t take the reason on trust. It drops the initials from the name and looks again. Then it asks the model whether the reason makes
sense here. The halves meet.</p>''', f'''<h3>What it found</h3><p>{escape(dated(held["found"]))}</p>''', lead["traces"][-1])}
</div>
<section class="table-cloth answer"><h2>So, did it disappear? No.</h2>
<p class="says">The department changed how it writes names, and the money carried on under the plain one.</p>
{tally(f["current_value"], lead["lead"], True, title=f"{big}, joined")}</section>
<div class="sheet"><section><h2>When it wouldn’t have worked</h2>
<p>Had no newer row turned up, the reason would have failed and the lead would still be open. That happened with this same reason
on {many(failed, "other lead")}.</p></section>
<section><h2>Check it yourself</h2><p>This page was written from what the agents kept in Meko while they worked. The
<a href="lead/{lead["lead"]}.html">lead’s own page</a> has every step with its time, the published rows and the query.</p>
<p><a href="report.html">Read the report on all {len(data["leads"]):,} leads</a></p></section></div>""", kind="follow")


def since(now: dict | None, name: str) -> str:
    """The later runs on what this one left open, each with its own figures."""
    out = ""
    for look in (now or {}).get("looks", []):
        fig, how = look["figures"], next((d["how_chosen"] for d in look["diary"] if d.get("how_chosen")), "")
        out += f"""<section class="wide"><h2>{LATER[look["name"]]}, {day(fig["began"])}</h2>
<p>The agents took up {look["leads"]:,} leads left open. What they were and which had been read came out of Meko, and so did every reason sealed
before. They read these {look["read"]}: {how[:1].lower() + how[1:]}</p>
<p>They explained {look["explained"] or "none"}. The sealer passed {many(look["sealed"], "new reason")} and refused {look["refused"] or "none"}. All {fig["replayed_the_same"]:,} decisions came out the same when replayed.</p></section>"""
    return out


def report_page(data: dict, name: str, now: dict | None = None) -> str:
    leads, fig = data["leads"], data["figures"]
    still, shut = [r for r in leads if r["raised_shared"]], [r for r in leads if not r["raised_shared"]]
    places = {int(k): v for k, v in fig["place_of_used_reason"].items()}
    who = []
    for agent in AGENT:
        turns = {t["case"]: t for r in leads for t in r["traces"] if t["agent"] == agent}
        if agent == "sealer":
            turns = {q["seal"]["case"]: q["seal"] for some in (data["quittances"], data["refused"]) for q in some.values()}
        kinds, at = Counter(s["kind"] for t in turns.values() for s in t["steps"]), sorted(t["at"] for t in turns.values())
        cells = (len(turns), kinds["search"] + kinds["withdrawn"] + kinds["look_up"], kinds["think"], kinds["test"], kinds["seal"])
        who.append(f'<tr><th scope="row">{AGENT[agent]}</th>' + "".join(f'<td class="n">{c:,}</td>' for c in cells)
                   + f'<td class="n">{clock(at[0])}</td><td class="n">{clock(at[-1])}</td></tr>')
    called = {q["id"]: q.get("program") or (f"{q['department']}, {HABITS[q['name_rule']]}" if q.get("department") else None) or next(r["facts"]["recipient"] for r in shut if r["quittance"] == q["id"])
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
    how = next((d["how_chosen"] for d in data["diary"] if d.get("how_chosen")), "")
    drill = data.get("drill")
    drilled = (f"<p>In a separate copy of this audit, one reason was withdrawn to see what would follow. The traces named the {drill['rested_on_it']} "
               f"decisions that rested on it. Only those were made again, and {drill['raised_again']} came back as open leads. "
               f"<a href=\"{name}.drill.json\">Both answers are kept, before and after</a>.</p>") if drill else ""
    again = data.get("repeat")
    same = again and {r["lead"] for r in again["explained"]} == {r["lead"] for r in shut}
    repeated = (f"<p>The whole audit was also run again from an empty memory. It explained the same {len(shut)} leads. "
                f"<a href=\"{name}.repeat.json\">Its reasons are kept too</a>.</p>") if same else ""
    each, reuse = fig["per_investigation"], fig["per_reuse"]
    spared = sum(bool(t.get("covered_by")) for r in leads for t in r["traces"])
    n = fig["passed_the_records_and_judged_wrong"]
    judged = (f"{TIMES.get(n, f'{n} times').capitalize()} a reason passed its test on the records, but the second auditor still judged it wrong for its lead."
              if n else "")
    first = (f"all {len(shut)} explained leads" if set(places) == {1} else
             f"{places.get(1, 0)} of the {len(shut)} explained leads, and never lower than place {max(places)}")
    missed = len(fig["fitting_reasons_the_search_missed"]) or "none"
    return page("Audit report: Quittance", f"""<section class="table-cloth"><h1>Audit report, {day(name[-10:])}</h1>
<p class="says">Every number here was counted from the traces four agents left in Meko while they checked {here().rows} published records.</p>
<dl class="figures"><div><dt>{len(shut)} of {len(leads):,}</dt><dd>leads have an ordinary explanation. The rest are still open.</dd></div>
<div><dt>{reuse["seconds"]:.0f} seconds</dt><dd>to settle a lead with a sealed reason, down from {each["seconds"]} to work one out.</dd></div>
<div><dt>{fig["replayed_the_same"]:,} of {fig["replayed"]:,}</dt><dd>decisions came out the same when replayed step by step.</dd></div></dl></section>
<div class="sheet report">
<section class="wide"><h2>What each agent did</h2>
<div class="scroll"><table class="who"><thead><tr><td></td><th class="n">Cases</th><th class="n">Searches</th><th class="n">Model questions</th><th class="n">Tests</th><th class="n">Reasons sealed</th><th class="n">First, UTC</th><th class="n">Last, UTC</th></tr></thead><tbody>{''.join(who)}</tbody></table></div>
{paused}</section>
<section class="wide"><h2>The largest leads still open</h2>
<div class="scroll"><table class="largest"><thead><tr><th>Recipient</th><th>Department</th><th>Check</th><th class="n">Value</th></tr></thead><tbody>{largest}</tbody></table></div>
<p>An open lead is something to look into. Nobody has shown that any of these is a problem.</p></section>
<section><h2>Reasons that explained the most</h2><ol>{worked}</ol></section>
<section><h2>Where the open leads are</h2><ol>{where}</ol></section>
<section><h2>What thinking once saves</h2>
<p>Working out one lead took the model {each["seconds"]} seconds and {each["tokens"]:,} tokens, on average. Using a reason that was already
sealed took {reuse["seconds"]:.0f} seconds and {reuse["tokens"]:,} tokens.</p>
<p>The investigator asks shared memory first, so it was spared {many(spared, "investigation")} by reasons it had written earlier in the same run.</p>
<p>Questions already answered in an earlier try of this run were not asked again, so the clock times above are short. The seconds here are what
each answer first took.</p></section>
<section><h2>What stopped a wrong reason</h2>
<p>The sealer refused {many(len(data["refused"]), "reason")}. Code dropped {many(fig["quotes_not_in_the_source"], "quote")} that didn’t hold up in
the source. {judged}</p>
<p>{fig["tests_held"]} of {fig["tests"]:,} tests held. Most of the others were reasons about another program, department or case.</p></section>
<section><h2>Did memory find the right reason?</h2>
<p>The reason that held was the first result for {first}.</p>
<p>Afterwards each open lead was tested against all {len(data["quittances"])} reasons, not only the ones its search returned. The searches had missed {missed}.</p></section>
<section><h2>Do the traces hold up?</h2>
<p>Each of the second auditor’s {fig["replayed"]:,} decisions was made again by following its recorded steps, with every test repeated on the
records. {fig["replayed_the_same"]:,} came out the same.</p>
{repeated}{drilled}</section>
{since(now, name)}
<section class="wide"><h2>What this report rests on</h2>
<p>The investigator read {sum(r["investigated"] for r in leads)} leads, chosen by rule: {how[:1].lower() + how[1:]} It thinks with Gemma 4 12B, a language model running on the same
computer. No real auditor made or checked these decisions, and no organization named here was contacted.</p>
<p>Take the <a href="{name}.json">results</a> or <a href="{name}.traces.jsonl">every trace, one to a line</a>.</p></section>
</div>""", kind="report")
