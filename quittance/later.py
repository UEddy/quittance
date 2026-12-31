"""A second look at what a first run left open, put together with that run.

Nothing the first run decided is changed. Its figures stay its own, and each lead it left open carries what was done about it later, so a
page can say which of the two explained it.
"""
from pathlib import Path


def beside(results: Path) -> list[Path]:
    """The later runs kept next to a run's results: 2026-12-27.second.json is a second look at 2026-12-27.json."""
    return sorted(p for p in results.parent.glob(f"{results.stem}.*.json") if p.with_suffix(".traces.jsonl").exists())


def add(first: dict, later: dict) -> dict:
    again, leads = {r["lead"]: r for r in later["leads"]}, []
    for r in first["leads"]:
        new = again.get(r["lead"])
        if new and r["raised_shared"]:
            r = {**r, "raised_first": True, "raised_shared": new["raised_shared"], "quittance": new["quittance"], "why": new["why"],
                 "read_later": r.get("read_later", False) or new["investigated"],
                 "later": [*r.get("later", []), *(t for t in new["traces"] if t["agent"] != "auditor-1")]}
        leads.append(r)
    look = {"run": later["run"], "diary": later["diary"], "figures": later["figures"], "leads": len(later["leads"]),
            "read": sum(r["investigated"] for r in later["leads"]), "sealed": len(later["quittances"]), "refused": len(later["refused"]),
            "explained": sum(not r["raised_shared"] for r in later["leads"])}
    return {**first, "leads": leads, "quittances": {**first["quittances"], **later["quittances"]},
            "refused": {**first["refused"], **later["refused"]}, "looks": [*first.get("looks", []), look]}
