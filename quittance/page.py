"""The frame every page sits in, and how amounts and dates are written."""
import re
from html import escape

from .tally import mark

SITE = "https://quittance-liard.vercel.app"
ROWS = "1,383,317"      # records in the file as loaded on 25 December 2026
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
<nav><a href="{up}follow.html">Follow one</a><a href="{up}index.html#leads">Leads</a><a href="{up}reasons.html">Reasons</a><a href="{up}report.html">Report</a></nav>
</header>
<main id="main">
{body}
</main>
<footer>
<p>Built on the Government of Canada’s published grants and contributions, read on 25 December 2026. A lead is something
to look into. It is never a claim of wrongdoing.</p>
<p>Contains information licensed under the <a href="https://open.canada.ca/en/open-government-licence-canada">Open Government Licence – Canada</a>.</p>
<p>The reasons here were written and sealed by AI agents. No real auditor has checked them.</p>
</footer>
<script src="{up}app.js"></script>
</body>
</html>"""
