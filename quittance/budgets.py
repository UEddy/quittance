"""The second shelf of the Canadian library: what each federal budget and economic update since 2016 gives money to.

A minister's note often says what a program does and not why it carries on. A budget says who gets how much more, and for how many
years. This reads the chapters from budget.canada.ca and keeps each measure, a heading and what stands under it, as one document.
Tables and annexes are left out, because they repeat the measures in fewer words.

The library puts them beside the notes:  python -m quittance.library data/notes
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
OWNER = "fin"
YEARS = 2           # A house rule: a budget can explain an agreement amended in the two years after it, and none amended before it.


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
            until = dt.date.fromisoformat(day) + dt.timedelta(days=365 * YEARS + 1)
            notes.append({"reference_number": f"{name} {len(notes) + 1}", "title_en": f"{name}: {heading}", "date_received": day, "question_en": "",
                          "response_en": whole, "background_en": "", "owner_org": OWNER, "address": chapter,
                          "opens": f"What the {name} says, tabled on {day}", "reach": {"amended_from": day, "amended_to": until.isoformat()}})
    out.mkdir(parents=True, exist_ok=True)
    kept.write_text(json.dumps(notes, ensure_ascii=False), encoding="utf-8")
    return notes
