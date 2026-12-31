"""Whether a text names a program. The records shorten names, and a source often spells them another way."""
import re

from .country import here
from .thinking import squeezed

COMMON = {"program", "programme", "contribution", "contributions", "funding", "project", "projects", "support", "initiative", "stream",
          "grants", "for", "and", "the", "with", "from", "in", "of", "to", "la", "le", "des", "de"}


def names(passage: str, recorded: str, in_full: str = "", share: float = 0.75) -> bool:
    """Does the passage name the program? Its recorded name counts, or that name with its initials spelled out."""
    said, recorded = set(squeezed(passage).split()), re.sub(here().code, "", recorded)
    recorded, in_full = ([w for w in squeezed(name).split() if w not in COMMON and len(w) > 1] for name in (recorded, in_full))
    for own in (recorded, in_full if set(recorded) & set(in_full) else []):
        if len(own) < 3:        # "Future Skills" has to stand there as a name, not as two words that happen to be in the text
            if own and f" {' '.join(own)} " in f" {squeezed(passage)} ":
                return True
        elif sum(w in said for w in own) >= share * len(own):
            return True
    return False


def sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.;!?])\s+|\n+", text) if s]


def in_full(program: str, text: str) -> bool:
    """Is the program named here, and not only talked around? A long name needs its own words in one sentence, a short one its whole name."""
    code = re.sub(r"\([A-Z]{3,}\)", " ", program)
    own = [w for w in squeezed(code).split() if w not in COMMON and len(w) > 1]
    if len(own) >= 3:
        return any(names(s, code) for s in sentences(text))
    whole = squeezed(code)
    if len(whole.split()) < 2:
        whole += " program"
    return bool(own) and f" {whole} " in f" {squeezed(text)} "
