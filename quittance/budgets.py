"""A second shelf for Canada: what each federal budget and economic update since 2016 gives money to.

A minister's note often says what a program does and not why it carries on. A budget says who gets how much more, and for which years.
This reads the chapters from budget.canada.ca and keeps each measure, a heading and what stands under it, as one document. Tables and
annexes are left out, because they repeat the measures in fewer words.

  QUITTANCE_COUNTRY=canada-budgets python -m quittance.library data/budgets
"""
import datetime as dt
import html
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .programs import in_full, sentences
from .reasons import too_late

SITE = "https://www.budget.canada.ca/"
# The day each one was tabled, and where its table of contents is.
TABLED = {
    "2016-03-22": ("Budget 2016", "2016/docs/plan/toc-tdm-en.html"),
    "2016-11-01": ("Fall Economic Statement 2016", "fes-eea/2016/docs/statement-enonce/toc-tdm-en.html"),
    "2017-03-22": ("Budget 2017", "2017/docs/plan/toc-tdm-en.html"),
    "2017-10-24": ("Fall Economic Statement 2017", "fes-eea/2017/docs/statement-enonce/toc-tdm-en.html"),
    "2018-02-27": ("Budget 2018", "2018/docs/plan/toc-tdm-en.html"),
    "2018-11-21": ("Fall Economic Statement 2018", "fes-eea/2018/docs/statement-enonce/toc-tdm-en.html"),
    "2019-03-19": ("Budget 2019", "2019/docs/plan/toc-tdm-en.html"),
    "2020-11-30": ("Fall Economic Statement 2020", "fes-eea/2020/report-rapport/toc-tdm-en.html"),
    "2021-04-19": ("Budget 2021", "2021/report-rapport/toc-tdm-en.html"),
    "2021-12-14": ("Economic and Fiscal Update 2021", "efu-meb/2021/report-rapport/toc-tdm-en.html"),
    "2022-04-07": ("Budget 2022", "2022/report-rapport/toc-tdm-en.html"),
    "2022-11-03": ("Fall Economic Statement 2022", "fes-eea/2022/report-rapport/toc-tdm-en.html"),
    "2023-03-28": ("Budget 2023", "2023/report-rapport/toc-tdm-en.html"),
    "2023-11-21": ("Fall Economic Statement 2023", "fes-eea/2023/report-rapport/toc-tdm-en.html"),
    "2024-04-16": ("Budget 2024", "2024/report-rapport/toc-tdm-en.html"),
    "2024-12-16": ("Fall Economic Statement 2024", "update-miseajour/2024/report-rapport/toc-tdm-en.html"),
    "2025-11-04": ("Budget 2025", "2025/report-rapport/toc-tdm-en.html"),
    "2026-04-28": ("Spring Economic Update 2026", "update-miseajour/2026/report-rapport/toc-tdm-en.html"),
    "2026-11-05": ("Budget 2026", "2026/report-rapport/toc-tdm-en.html"),
}
CHAPTER = re.compile(r'href="([^"#?]*/)?((?:ch|chap|p)-?\d+-en\.html)')
GIVES = re.compile(r"\$\s?[\d,.]+\s*(million|billion)", re.I)
SHELF = "federal-budgets"
YEARS = 2       # A house rule: a budget can explain an agreement amended in the two years after it, and none amended before it.

NUMBERS = dict(zip("one two three four five six seven eight nine ten eleven twelve".split(), range(1, 13)))
OVER = re.compile(rf"\bover (?:the )?(?:next |following |coming )?(\d+|{'|'.join(NUMBERS)})(?:-| )years?\b(?:,? (?:starting|beginning) in (\d{{4}}))?", re.I)
IN_YEAR = re.compile(r"\b(\d{4})[-–](?:\d{4}|\d{2})\b")
FOR_GOOD = re.compile(r"\bongoing\b|\bper year (?:after|there)|\beach year (?:after|there)", re.I)


def funded_years(sentence: str, tabled: str) -> tuple[str, str] | None:
    """The first and last day of the fiscal years a sentence gives money for, or None if it names none.

    A fiscal year runs from April to March. "Over two years", with no start, is counted from the year the budget was tabled in.
    """
    spans = [(int(start or tabled[:4]), int(NUMBERS.get(n.lower(), n) if not n.isdigit() else n)) for n, start in OVER.findall(sentence)]
    years = [first + more for first, n in spans for more in (0, n - 1)] or [int(y) for y in IN_YEAR.findall(sentence)]
    if not years:
        return None
    return f"{min(years)}-04-01", "2100-03-31" if FOR_GOOD.search(sentence) else f"{max(years) + 1}-03-31"


def pays_for(sentence: str, tabled: str) -> dict:
    """The part of a reason that says which agreements a budget's sentence can explain. Empty if the sentence gives no years."""
    years = funded_years(sentence, tabled)
    until = (dt.date.fromisoformat(tabled) + dt.timedelta(days=365 * YEARS + 1)).isoformat()
    return {"amended_from": tabled, "amended_to": until, "funded_from": years[0], "funded_to": years[1]} if years else {}


def suits(measure: dict, facts: dict) -> bool:
    """Could this measure be why an agreement grew? The program is named, and the time that was added is time the budget paid for."""
    if not facts.get("program") or not in_full(facts["program"], text(measure)):
        return False
    spans = [pays_for(s, measure["date_received"]) for s in sentences(measure["response_en"]) if GIVES.search(s)]
    return any(span and not too_late(span, facts) for span in spans)


def page(address: str) -> str:
    request = urllib.request.Request(address, headers={"User-Agent": "quittance (public grants audit)"})
    try:
        with urllib.request.urlopen(request, timeout=60) as reply:
            return reply.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        if error.code == 404:       # the contents of Budget 2021 link to a chapter that isn't there
            return ""
        raise


def chapters(contents: str, address: str) -> list[str]:
    return list(dict.fromkeys(urllib.parse.urljoin(address, (folder or "") + name) for folder, name in CHAPTER.findall(contents)))


def measures(source: str) -> list[tuple[str, str]]:
    """Every heading of a chapter with the paragraphs under it, where they say how much money something gets."""
    body = re.search(r"(?is)<main.*?</main>", source)
    body = re.sub(r"(?is)<(script|style|table|figure|nav|details)\b.*?</\1>", " ", body[0] if body else source)
    found, heading, said = [], "", []

    def keep():
        whole = "\n\n".join(said)
        if heading and GIVES.search(whole):
            found.append((heading, whole))
    for tag, inside in re.findall(r"(?is)<(h[1-6]|p|li)\b[^>]*>(.*?)(?=</?(?:h[1-6]|p|li|ul|ol|div|section)\b)", body):
        words = " ".join(html.unescape(re.sub(r"<[^>]+>", "", inside)).split())
        if tag[0] in "hH":
            if words:
                keep()
                heading, said = words, []
        elif len(words.split()) > 3 and words not in said:
            said.append(words)
    keep()
    return found


def fetch(out: Path) -> list[dict]:
    kept = out / "budgets.json"
    if kept.exists():
        return json.loads(kept.read_text(encoding="utf-8"))
    wanted = [(day, name, chapter) for day, (name, contents) in TABLED.items() for chapter in chapters(page(SITE + contents), SITE + contents)]
    with ThreadPoolExecutor(4) as pool:
        pages = list(pool.map(lambda w: page(w[2]), wanted))
    notes = []
    for (day, name, chapter), source in zip(wanted, pages):
        for heading, whole in measures(source):
            notes.append({"number": f"{len(notes) + 1:04}", "title_en": f"{name}: {heading}", "date_received": day, "response_en": whole,
                          "address": chapter})
    out.mkdir(parents=True, exist_ok=True)
    kept.write_text(json.dumps(notes, ensure_ascii=False), encoding="utf-8")
    return notes


def key(measure: dict) -> str:
    return f"{measure['number']}_{measure['date_received']}"


def worth_reading(measure: dict) -> bool:
    return bool(measure["response_en"])


def text(measure: dict) -> str:
    return f"# {measure['title_en']} ({measure['date_received']})\n\n{measure['response_en']}"


def address(measure: dict) -> str:
    return measure["address"]
