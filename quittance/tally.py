"""Draws a sum of money the way the Exchequer cut one: notches across a hazel stick, then a split down its length.

The old scale gave a thousand pounds the width of a palm, a hundred a thumb, twenty a little finger and one
a barleycorn. Here the same four widths stand for $1 billion, $100 million, $10 million and $1 million.
A lead nobody has explained is a split stick with its halves apart. A reason that fits puts them together,
and the notches line up again.
"""
import math
import random
import zlib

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


def tally(dollars: float, seed: str, whole: bool, length=1000, thick=84, title="", sealed=False, grained=True, gap=22, handle=150, tail=110) -> str:
    """An SVG of one tally. The longer half is the stock, the shorter one the foil. A sealed one is bound with a cord."""
    rng = random.Random(seed)
    slip, gap = 0 if whole else 46, 0 if whole else gap
    widths = cuts(dollars)
    room = length - handle - tail
    space = min(17, max(3, (room - sum(widths)) / max(1, len(widths))))
    squeeze = min(1, room / (sum(widths) + space * len(widths)))
    split = _edge(rng, handle, length, thick / 2, 3.2)
    top = _edge(rng, handle, length, 2, 2, 90)
    base = _edge(rng, 2, length, thick - 2, 2.2, 90)
    foil = f"M{_path(top)}L{length - 1} {thick * .27:.1f}L{_path(split[::-1])}Z"
    stock = f"M9 9L{handle * .5:.0f} 5L{handle} 6L{_path(split)}L{length - 2} {thick * .76:.1f}L{_path(base[::-1])}L4 {thick * .5:.0f}Z"
    # Bark was left on the outside of the stick. The split shows the pale wood.
    skin = [(x, y + rng.uniform(4.5, 8)) for x, y in _edge(rng, handle, length, 2, 1, 55)]
    under = [(x, y - rng.uniform(5, 9)) for x, y in _edge(rng, 2, length, thick - 2, 1, 55)]
    bark_up, bark_down = f"M{_path(top)}L{_path(skin[::-1])}Z", f"M{_path(base)}L{_path(under[::-1])}Z"

    def grain(rows):
        lines = ""
        for y in rows:
            x = rng.uniform(8, 60) if y > thick / 2 else handle + rng.uniform(6, 60)
            while x < length - 60:
                end = min(length - 8, x + rng.uniform(110, 420))
                lines += f'<path stroke-width="{rng.uniform(.6, 1.7):.1f}" d="M{_path(_edge(rng, x, end, y, 1.1, 130))}"/>'
                x = end + rng.uniform(15, 130)
        return lines
    fine = [grain([thick * k for k in (.18, .25, .32, .39)]), grain([thick * k for k in (.58, .65, .72, .79)])]
    fine[1] += "".join(f'<path stroke-width="1" d="M{_path(_edge(rng, 14, handle - 8, thick * k, 1, 60))}"/>' for k in (.2, .29, .38, .47))
    fine = fine if grained else ["", ""]
    x, marks = handle + min(46, tail), []
    for w in widths:
        w *= squeeze
        marks.append((x, w, rng.uniform(-1.5, 1.5)))
        x += w + space * squeeze
    uid = f"t{zlib.crc32(f'{seed} {whole} {length} {sealed}'.encode()):x}"

    def notches(clip, upper):
        """A cut is widest at the bark and narrows toward the split. One wall is in shade, the other catches the light."""
        near, far = (-4, thick / 2 + 4) if upper else (thick + 8, thick / 2 - 4)
        shapes = ""
        for a, w, k in marks:
            nip = min(w * .26, 8)
            deep = a + w * .56 + k
            shapes += (f'<path fill="{CUT}" d="M{a:.1f} {near}h{w:.1f}L{a + w - nip + k:.1f} {far:.1f}L{a + nip + k:.1f} {far:.1f}Z"/>')
            if w > 5:
                shapes += (f'<path fill="#a8733f" d="M{a + w:.1f} {near}L{deep:.1f} {near}L{deep:.1f} {far:.1f}L{a + w - nip + k:.1f} {far:.1f}Z"/>')
        return f'<g clip-path="url(#{clip})">{shapes}</g>'

    def half(shape, bark, lines, upper):
        clip = uid + ("a" if upper else "b")
        return (f'<path d="{shape}" fill="url(#{clip}g)"/><g clip-path="url(#{clip})"><g stroke="#b07f47" stroke-opacity=".55" fill="none">{lines}</g>'
                f'<path d="{bark}" fill="{BARK}"/></g>{notches(clip, upper)}')
    cord = ""
    if sealed:
        for at, turns in ((handle * .56, 4), (length - 88, 5)):
            cord += "".join(f'<path d="M{at + i * 6.4:.1f} {.5 if at > handle else 4.5}q4 {thick / 2:.0f} -3 {thick - (1 if at > handle else 5)}" '
                            f'stroke="{c}" stroke-width="{w}"/>' for i in range(turns) for c, w in (("#5f281f", 6.4), ("#b4533f", 3.6)))
        cord = f'<g fill="none" stroke-linecap="round">{cord}</g>'
    name = f"<title>{title}</title>" if title else ""

    def shade(which, up, down):
        return (f'<linearGradient id="{uid}{which}g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{up}"/>'
                f'<stop offset="1" stop-color="{down}"/></linearGradient>')
    edge = f'stroke="{BARK}" stroke-width="1.6" fill="none"'
    return (f'<svg class="tally" viewBox="0 -4 {length if whole else length + slip} {thick + 8 + gap}" role="img">{name}'
            f'<defs><clipPath id="{uid}a"><path d="{foil}"/></clipPath><clipPath id="{uid}b"><path d="{stock}"/></clipPath>'
            f'{shade("a", "#c99455", "#e3ba80")}{shade("b", "#f3d6a8", "#dcae70")}</defs>'
            f'<g transform="translate(0 {gap})">{half(stock, bark_down, fine[1], False)}<path {edge} d="{stock}"/></g>'
            f'<g class="foil" transform="translate({slip} 0)">{half(foil, bark_up, fine[0], True)}<path {edge} d="{foil}"/></g>{cord}</svg>')


def scale(names=("a palm", "a thumb", "a little finger", "a barleycorn")) -> str:
    """The key: one notch of each width, cut at the size the wall shows it."""
    worth = ("$1 billion", "$100 million", "$10 million", "$1 million")
    out = ""
    for (_, w), name, amount in zip(CUTS, names, worth):
        nip, wide = min(w * .26, 8), w + 36
        lit = f'<path fill="#a8733f" d="M{18 + w} 0H{18 + w * .56:.1f}V84H{18 + w}l{-nip:.1f} -42Z"/>' if w > 5 else ""
        out += (f'<li><svg viewBox="0 0 {wide} 84" width="{wide * .3:.0f}" height="25" aria-hidden="true"><path fill="{WOOD}" d="M0 0h{wide}v84H0Z"/>'
                f'<path fill="{BARK}" d="M0 0h{wide}v7H0ZM0 77h{wide}v7H0Z"/>'
                f'<path fill="{CUT}" d="M18 0h{w}l{-nip:.1f} 42l{nip:.1f} 42h{-w}l{nip:.1f} -42Z"/>{lit}</svg><span><b>{amount}</b> {name}</span></li>')
    return f'<ul class="scale">{out}</ul>'


def small(dollars: float, whole: bool, x=0.0, y=0.0) -> str:
    """The same stick at the size of a grain of rice, for laying out hundreds."""
    at, marks = 6.4, ""
    for w in cuts(dollars):
        marks += f"M{at:.2f} 0h{w / 26:.2f}v3.4h{-w / 26:.2f}Z"
        at += w / 26 + .14
    return (f'<g transform="translate({x:g} {y:g})"><g class="stock"><path fill="{FACE}" d="M0 0h5v3.4h27v3.4h-32Z"/>'
            f'<path fill="{CUT}" transform="translate(0 3.4)" d="{marks}"/></g>'
            f'<g class="foil"{"" if whole else SPLIT}><path fill="{WOOD}" d="M5.4 0h26.6v3.2h-26.6Z"/><path fill="{CUT}" d="{marks}"/></g></g>')


def mark(size=64, wood=FACE, cut=CUT, back="") -> str:
    """The sign: a stock and its foil, halves met, two cuts running true across the split."""
    ground = f'<rect width="64" height="64" fill="{back}"/>' if back else ""
    return (f'<svg class="mark" width="{size}" height="{size}" viewBox="0 0 64 64" role="img"><title>Quittance</title>{ground}'
            f'<path fill="{wood}" d="M3 17h15v16.500h43v13.500H3Z"/><path fill="{wood}" d="M21 17h40v13.500H21Z"/>'
            f'<path fill="{cut}" d="M27 17h13l-2.500 13.500h-8ZM27 47h13l-2.500 -13.500h-8ZM46.500 17h7l-1.500 13.500h-4ZM46.500 47h7l-1.500 -13.500h-4Z"/></svg>')
