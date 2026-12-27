"""Draws the share image and the video's title card as SVG. Run: python brand/draw.py"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from quittance.tally import cuts, mark, tally  # noqa: E402,F401

CLOTH, FACE, CHALK = "#23405a", "#ecc994", "#dfe8ec"


def cloth(width, height, step):
    lines = "".join(f"M{x} 0V{height}" for x in range(step, width, step)) + "".join(f"M0 {y}H{width}" for y in range(step, height, step))
    return f'<rect width="{width}" height="{height}" fill="{CLOTH}"/><path d="{lines}" stroke="#2b4a66" stroke-width="2" fill="none"/>'


def stick(x, y, width, *args, **kw):
    drawn = tally(*args, **kw)
    _, _, wide, high = map(float, re.search(r'viewBox="([^"]+)"', drawn)[1].split())
    return drawn.replace('class="tally"', f'x="{x}" y="{y}" width="{width}" height="{width * high / wide:.0f}"', 1)


def words(x, y, size, text, fill="#fff", weight=600, style="normal"):
    return (f'<text x="{x}" y="{y}" font-family="Junicode" font-size="{size}" font-weight="{weight}" '
            f'font-style="{style}" fill="{fill}">{text}</text>')


def svg(width, height, body):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">{body}</svg>'


share = svg(1200, 630, cloth(1200, 630, 150) + words(70, 190, 150, "Quittance")
            + words(76, 262, 40, "Explain a false alarm once, and the next auditor won’t chase it", CHALK, 400)
            + stick(70, 330, 1060, 28_600_000, "d7ee13cc7e1a", False) + stick(70, 480, 1060, 28_600_000, "d7ee13cc7e1a", True))
title = svg(1920, 1080, cloth(1920, 1080, 270) + stick(-160, 150, 2240, 1_894_400_000, "title", True)
            + words(128, 690, 300, "Quittance") + words(142, 800, 62, "Public grants, audited by agents that remember", CHALK, 400)
            + words(142, 876, 62, "what has already been explained", CHALK, 400))
(ROOT / "brand/share.svg").write_text(share)
(ROOT / "brand/title-card.svg").write_text(title)
(ROOT / "brand/mark.svg").write_text(mark(512, cut=CLOTH, back=CLOTH).replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1))
