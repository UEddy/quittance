"""The front page of a second country's audit. The rest of its pages are built the same way as the first country's."""
from .checks import REFUSED
from .country import here
from .page import page


# Read by hand on 29 December 2026: first due to end in June 2016, and extended then under an earlier notice than the one their reason cites.
PARTLY = ("DETROIT COMMUNITY HEALTH CONNECTION", "FAMILY HEALTH CENTER OF WORCESTER INC", "HARBOR HEALTH SERVICES, INC.")


def front(data: dict, wall: str, leads: str) -> str:
    place, rows = here(), data["leads"]
    explained, unseen = sum(not r["raised_shared"] for r in rows), sum(not r["raised_shared"] and not r["investigated"] for r in rows)
    own = sum(q["reason"] == "explained_once" for q in data["quittances"].values())
    refused = len(data["refused"])
    partly = sum(not r["raised_shared"] and r["facts"]["first_end"] == "2016-06-30" and r["facts"]["recipient"] in PARTLY for r in rows)
    return page("The United States: Quittance", f"""<section class="table-cloth"><h1>The same agents on a second country’s records</h1>
<p class="says">A United States health agency publishes every change to its grants. The four agents checked {place.rows} of those changes
against the agency’s summaries of {place.shelf}. They explained {explained} of {len(rows):,} leads.</p></section>
{wall}
<div class="sheet">
<section><h2>What had to be new</h2>
<ul><li><b>The records.</b> USAspending, not Canada’s file. Each row holds only the money it added, so the total on any day is worked out.</li>
<li><b>The question.</b> American grants are paid a year at a time, as planned from the start. So the check asks which grants were kept going
after the day they were first due to end, and how much more they were given.</li>
<li><b>The sources.</b> The agency’s summaries of its notices in the Federal Register, in place of notes to a minister.</li>
<li><b>The words</b> the agents are given about all three.</li></ul></section>
<section><h2>What stayed as it was</h2>
<p>The agents, the language model and the shared memory. A reason is still proposed by one agent, attacked by another, sealed in Meko and
tested again on every lead that wants to use it. It can be withdrawn and replayed in the same way.</p>
<p>The two countries don’t share reasons. A sealed reason names a program, and it means nothing in another country, so each has a
memory of its own.</p>
<p>{unseen} of the leads explained here were never read by the investigator. {f"{'One of the reasons covers' if own == 1 else f'{own} of the reasons cover'} a single grant, because the notice named who it was for. " if own else ""}The sealer refused
{"none of the reasons" if not refused else "one more reason" if refused == 1 else f"{refused} more reasons"}.</p></section>
{leads}
<section class="wide"><h2>What this can’t show</h2>
<p>This is one agency, so an organization that disappears from its list may have moved to another agency’s. Quittance refuses to say who
went quiet here, and only one of its two checks was run.</p>
<p>{REFUSED["sole_source"].replace("The file", "The file loaded here")}</p>
<p>The agents read the agency’s own summary of each notice, not the full notice, which can list the grants it covers. When the summary
gives neither a number nor a length of time, there is nothing to hold against the records, and the lead stays open.</p>
{f"<p>{partly} of the {explained} explained leads are explained only in part. These clinics’ grants were first due to end in June 2016, and the notice covers the money they were given in 2017, not their first extension.</p>" if partly else ""}</section>
</div>""", kind="us")
