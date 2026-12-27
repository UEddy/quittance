"""Names still being funded that look like a name that stopped. It only proposes; it never decides."""
import math
import re
import unicodedata
from collections import Counter, defaultdict

LATER = """
select l.recipient, l.recipient_key, count(*) as agreements, coalesce(sum(l.value), 0)::bigint as value,
       min(l.starts_on) as first_start, max(l.starts_on) as last_start,
       (array_agg(distinct l.department))[1:3] as departments, (array_agg(distinct l.program))[1:3] as programs
from grants.latest_version l
where l.recipient_type is distinct from 'I' and l.last_seen >= %s and not l.unjoined and l.recipient is not null
group by l.recipient, l.recipient_key
"""


def words(name: str) -> list[str]:
    plain = "".join(c for c in unicodedata.normalize("NFKD", name.lower()) if not unicodedata.combining(c))
    return re.findall(r"[a-z0-9]+", plain)


def alike(a: str, b: str) -> bool:
    """The same word, one cut short, or one letter apart in a long word."""
    if a == b:
        return True
    short, long = sorted((a, b), key=len)
    if len(short) >= 5 and long.startswith(short):
        return True
    if len(short) >= 8 and abs(len(a) - len(b)) <= 1:
        return sum(x != y for x, y in zip(a, b)) <= 1
    return False


class LaterNames:
    def __init__(self, db, cutoff):
        cursor = db.execute(LATER, (cutoff,))
        fields = [c.name for c in cursor.description]
        self.rows = [dict(zip(fields, r)) for r in cursor.fetchall()]
        self.has = [set(words(r["recipient"])) for r in self.rows]
        seen = Counter(w for ws in self.has for w in ws)
        self.weight = {w: math.log(1 + len(self.rows) / n) for w, n in seen.items()}
        self.at = defaultdict(set)
        for i, ws in enumerate(self.has):
            for w in ws:
                self.at[w[:5]].add(i)
        self.rare = math.log(1 + len(self.rows))

    def like(self, name: str, department: str, after: str, limit: int = 8) -> list[dict]:
        """The closest later names, by how much of the rare part of the name they share."""
        mine = [w for w in dict.fromkeys(words(name)) if len(w) > 1]
        near = set().union(*(self.at.get(w[:5], set()) for w in mine)) if mine else set()
        whole = sum(self.weight.get(w, self.rare) for w in mine) or 1
        scored = []
        for i in near:
            row = self.rows[i]
            if str(row["last_start"]) <= after:
                continue
            shared = sum(self.weight.get(w, self.rare) for w in mine if any(alike(w, o) for o in self.has[i]))
            extra = sum(self.weight[o] for o in self.has[i] if not any(alike(w, o) for w in mine))
            score = shared / (whole + 0.25 * extra) + (0.1 if department in row["departments"] else 0)
            scored.append((round(score, 3), row["agreements"], i))
        best, names = [], set()
        for score, _, i in sorted(scored, reverse=True):
            row = self.rows[i]
            if score < 0.35 or len(best) == limit:
                break
            if row["recipient_key"] not in names:
                names.add(row["recipient_key"])
                best.append({**row, "score": score})
        return best
