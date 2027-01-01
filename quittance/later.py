"""A second look at what a first run left open, put together with that run.

Nothing the first run decided is changed. Its figures stay its own, and each lead it left open carries what was done about it later, so a
page can say which of the two explained it.
"""
from functools import reduce
from pathlib import Path

from .report import load

# What each kind of second look did, by the name its results are kept under.
WHAT = {
    "names": "Reading {read} leads that nobody had opened explained {explained}.",
    "register": "A new source, the government’s lists of charities, explained {explained} that no search of the grant records had found.",
    "budgets": "Another new source, every federal budget since 2016, explained {explained} of the {read} leads it could be about.",
}
ORDER = list(WHAT)


def beside(results: Path) -> list[Path]:
    """The later runs kept next to a run's results: 2026-12-27.names.json is a second look at 2026-12-27.json."""
    found = [results.with_suffix(f".{name}.json") for name in ORDER]
    return [p for p in found if p.exists()]


def told(look: dict) -> str:
    return WHAT[look["name"]].format(read=look["read"], explained=look["explained"] or "none")


def together(results: Path, first: dict) -> dict:
    """A run's results with every later look at them."""
    return reduce(lambda so_far, p: add(so_far, load(p), p.suffixes[-2][1:]), beside(results), first)


def add(first: dict, later: dict, name: str) -> dict:
    again, leads = {r["lead"]: r for r in later["leads"]}, []
    for r in first["leads"]:
        new = again.get(r["lead"])
        if new and r["raised_shared"]:
            r = {**r, "raised_first": True, "raised_shared": new["raised_shared"], "quittance": new["quittance"], "why": new["why"],
                 "read_later": r.get("read_later", False) or new["investigated"],
                 "later": [*r.get("later", []), *(t for t in new["traces"] if t["agent"] != "auditor-1")]}
        leads.append(r)
    look = {"name": name, "run": later["run"], "diary": later["diary"], "figures": later["figures"], "leads": len(later["leads"]),
            "read": sum(r["investigated"] for r in later["leads"]), "sealed": len(later["quittances"]), "refused": len(later["refused"]),
            "explained": sum(not r["raised_shared"] for r in later["leads"])}
    return {**first, "leads": leads, "quittances": {**first["quittances"], **later["quittances"]},
            "refused": {**first["refused"], **later["refused"]}, "looks": [*first.get("looks", []), look]}
