"""The frame every page sits in, and how amounts and dates are written."""
import re
from html import escape

from .country import CANADA, here
from .tally import mark

SITE = "https://quittance-liard.vercel.app"
ROWS = CANADA.rows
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


def curl(html: str) -> str:
    """Straight quotes in what a person reads become the ones a printer would set. Tags and code are left alone."""
    out, code = [], False
    for bit in re.split(r"(<[^>]*>)", html):
        if bit.startswith("<"):
            code = bit.startswith("<pre") or (code and not bit.startswith("</pre"))
        elif not code:
            bit = re.sub(r"(^|[\s(\[“])(?:'|&#x27;)", r"\1‘", bit)
            bit = re.sub(r"'|&#x27;", "’", bit)
        out.append(bit)
    return "".join(out)


def page(title: str, body: str, depth=0, kind="plain") -> str:
    up = "../" * (depth + bool(here().folder))      # a second country's pages sit in a folder of their own
    own = "../" * depth
    links = "".join(f'<a href="{to}"{" aria-current=page" if kind == at else ""}>{name}</a>' for at, to, name in (
        (("us", f"{own}index.html", "Overview"), ("lead", f"{own}index.html#leads", "Leads"), ("reasons", f"{own}reasons.html", "Reasons"),
         ("report", f"{own}report.html", "Report"), ("", f"{up}index.html", "Canada")) if here().folder else
        (("follow", f"{up}follow.html", "Follow one"), ("lead", f"{up}index.html#leads", "Leads"), ("reasons", f"{up}reasons.html", "Reasons"),
         ("report", f"{up}report.html", "Report"), ("use", f"{up}index.html#use", "Use it"), ("us", f"{up}us/index.html", "United States"))))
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
<body class="{f"{kind} {here().folder}".strip() if kind != here().folder else kind}">
<a class="skip" href="#main">Skip to the page</a>
<header class="bar">
<a class="home" href="{up}index.html">{mark(44, cut="#23405a")}<span>Quittance</span></a>
<nav>{links}</nav>
</header>
<main id="main">
{curl(body)}
</main>
<footer>
{here().credit}
<p>The reasons here were written and sealed by AI agents. No real auditor has checked them.</p>
</footer>
<script src="{up}app.js"></script>
</body>
</html>"""
