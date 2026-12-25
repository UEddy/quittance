"""Draws a sum of money the way the Exchequer cut one: notches across a hazel stick, then a split down its length.

The old scale gave a thousand pounds the width of a palm, a hundred a thumb, twenty a little finger and one
a barleycorn. Here the same four widths stand for $1 billion, $100 million, $10 million and $1 million.
A lead nobody has explained is a split stick with its halves apart. A reason that fits puts them together,
and the notches line up again.
"""
import math
import random

CUTS = ((1_000_000_000, 74), (100_000_000, 34), (10_000_000, 17), (1_000_000, 8))
WOOD, FACE, BARK, CUT = "#d9ab6e", "#ecc994", "#65421f", "#432a14"
SPLIT = ' transform="translate(3.6 -2.2)"'


def cuts(dollars: float) -> list[int]:
    """Widths of the notches, widest first."""
    left, widths = round(dollars / 1_000_000), []
    for size, width in CUTS:
        count, left = divmod(left, size // 1_000_000)
        widths += [width] * int(count)
    return widths or [3]


def _edge(rng, x0, x1, y, wobble, step=60):
    """A hand-cut line from x0 to x1, as points."""
    count = max(2, round((x1 - x0) / step))
    return [(x0 + (x1 - x0) * i / count, y + (rng.uniform(-wobble, wobble) if 0 < i < count else 0))
            for i in range(count + 1)]


def _path(points):
    """A smooth line through the points."""
    d = f"{points[0][0]:.1f} {points[0][1]:.1f}"
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        mid = (ax + bx) / 2
        d += f"C{mid:.1f} {ay:.1f} {mid:.1f} {by:.1f} {bx:.1f} {by:.1f}"
    return d


def tally(dollars: float, seed: str, whole: bool, length=1000, thick=76, label="", title="") -> str:
    """An SVG of one tally. The longer half is the stock, the shorter one the foil."""
    rng = random.Random(seed)
    handle, slip, gap = 150, 0 if whole else 46, 0 if whole else 20
    widths = cuts(dollars)
    room = length - handle - 110
    space = min(17, max(3, (room - sum(widths)) / max(1, len(widths))))
    squeeze = min(1, room / (sum(widths) + space * len(widths)))
    split = _edge(rng, handle, length, thick / 2, 3.2)
    top = _edge(rng, handle, length, 2, 1.6, 120)
    base = _edge(rng, 0, length, thick - 2, 1.8, 120)
    foil = f"M{_path(top)}L{_path(split[::-1])}Z"
    stock = f"M4 6L{handle} 3L{_path(split)}L{_path(base[::-1])}Z"
    grain = "".join(
        f'<path d="M{_path(_edge(rng, a, b, y, 1.2, 140))}"/>'
        for a, b, y in ((14, length - 30, thick * .82), (handle + 30, length - 200, thick * .66), (20, handle - 20, thick * .34)))
    x, marks = handle + 46, []
    for w in widths:
        w *= squeeze
        lean = rng.uniform(-1.5, 1.5)
        marks.append((x, w, lean))
        x += w + space * squeeze
    def notch(clip, upper):
        """A cut is widest at the bark and narrows toward the split."""
        near, far = (-4, thick / 2 + 4) if upper else (thick + 8, thick / 2 - 4)
        shapes = ""
        for a, w, k in marks:
            nip = min(w * .24, 7)
            shapes += (f'<path fill="{CUT}" d="M{a:.1f} {near}h{w:.1f}L{a + w - nip + k:.1f} {far:.1f}L{a + nip + k:.1f} {far:.1f}Z"/>')
            if w > 6:
                shapes += (f'<path fill="#8a5d33" d="M{a + w * .7:.1f} {near}h{w * .3:.1f}L{a + w - nip + k:.1f} {far:.1f}'
                           f'L{a + w * .62 + k:.1f} {far:.1f}Z"/>')
        return f'<g clip-path="url(#{clip})">{shapes}</g>'
    uid = "t" + format(abs(hash((seed, whole, length))) % 10**9, "x")
    size = thick * .33
    fits = label and x + 26 + len(label) * size * .5 < length - 20
    text = (f'<text x="{x + 26:.0f}" y="{thick * .84:.1f}" font-family="Junicode" font-style="italic" fill="{CUT}" '
            f'font-size="{size:.0f}">{label}</text>') if fits else ""
    name = f"<title>{title}</title>" if title else ""
    return (f'<svg class="tally" viewBox="-6 -4 {length + 60} {thick + 34}" role="img">{name}'
            f'<defs><clipPath id="{uid}a"><path d="{foil}"/></clipPath><clipPath id="{uid}b"><path d="{stock}"/></clipPath></defs>'
            f'<g transform="translate(0 {gap})"><path d="{stock}" fill="{FACE}" stroke="{BARK}" stroke-width="2.4"/>'
            f'<g stroke="{WOOD}" stroke-width="1.6" fill="none">{grain}</g>{notch(uid + "b", False)}{text}</g>'
            f'<g class="foil" transform="translate({slip} 0)"><path d="{foil}" fill="{WOOD}" stroke="{BARK}" stroke-width="2.4"/>'
            f'{notch(uid + "a", True)}</g></svg>')


def small(dollars: float, whole: bool, x=0.0, y=0.0) -> str:
    """The same stick at the size of a grain of rice, for laying out hundreds."""
    at, marks = 7.5, ""
    for w in (max(.7, w / 11) for w in cuts(dollars)):
        if at + w > 31:
            break
        marks += f"M{at:.1f} 0h{w:.1f}v3.4h{-w:.1f}Z"
        at += w + .8
    return (f'<g transform="translate({x:g} {y:g})"><g class="stock"><path fill="{FACE}" d="M0 0h5v3.4h27v3.4h-32Z"/>'
            f'<path fill="{CUT}" transform="translate(0 3.4)" d="{marks}"/></g>'
            f'<g class="foil"{"" if whole else SPLIT}><path fill="{WOOD}" d="M5.4 0h26.6v3.2h-26.6Z"/><path fill="{CUT}" d="{marks}"/></g></g>')


def mark(size=64, wood=FACE, cut=CUT, back="") -> str:
    """The sign: a stock and its foil, halves met, two cuts running true across the split."""
    ground = f'<rect width="64" height="64" fill="{back}"/>' if back else ""
    return (f'<svg class="mark" width="{size}" height="{size}" viewBox="0 0 64 64" role="img"><title>Quittance</title>{ground}'
            f'<path fill="{wood}" d="M3 17h15v16.500h43v13.500H3Z"/><path fill="{wood}" d="M21 17h40v13.500H21Z"/>'
            f'<path fill="{cut}" d="M27 17h13l-2.500 13.500h-8ZM27 47h13l-2.500 -13.500h-8ZM46.500 17h7l-1.500 13.500h-4ZM46.500 47h7l-1.500 -13.500h-4Z"/></svg>')
