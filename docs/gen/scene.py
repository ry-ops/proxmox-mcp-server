"""Kit for the one-off README scenes, each drawn twice: wide (desktop) and narrow (phones).

A scene script defines build(narrow) -> (w, h, title, desc, style, body) and calls write_pair().
GitHub shows the narrow file to screens up to 640 px wide through a <picture> source in the
README, so text stays readable on a phone instead of shrinking to a third of its size.

Reduced motion: every animated element says what a reader who has turned animation off should
see. rm="show" keeps it in its final state, rm="hide" hides it. So a scene that plays several
beats in turn shows one clean frame, not every beat drawn on top of each other.
"""

from __future__ import annotations

import sys
from html import escape

from common import BG, CARD, GREEN, LINE, MUTED, ORANGE, PURPLE, RED, TEXT, Anim

SANS = 0.56  # average glyph width / font size, for sizing boxes around text
MONO = 0.61


class SceneAnim(Anim):
    """Anim whose classes also carry a reduced-motion state (rm-show or rm-hide)."""

    def fade(self, t_in, t_out=None, rise=6, ease=0.35, rm="show"):  # type: ignore[override]
        return f"{super().fade(t_in, t_out, rise, ease)} rm-{rm}"

    def grow(self, t0, t1, width, t_out=None, rm="show"):  # type: ignore[override]
        """Grow a rect's width. Give the rect its final width in markup: reduced motion keeps it."""
        return f"{super().grow(t0, t1, width, t_out)} rm-{rm}"

    def move(self, t0, t1, dx, dy=0, hide_after=0.3):  # type: ignore[override]
        return f"{super().move(t0, t1, dx, dy, hide_after)} rm-hide"

    def pulse(self, t, prop="stroke-width", lo="2", hi="5"):  # type: ignore[override]
        return super().pulse(t, prop, lo, hi)

    def travel(self, t0, t1, dx, dy, t_out, rm="hide"):
        """Appear at t0, slide by (dx, dy) until t1, hold there, fade out at t_out."""
        self.n += 1
        c = f"a{self.n}"
        self.rules.append(
            f"@keyframes {c} {{ 0%,{self.pct(t0)} {{ opacity: 0; transform: translate(0,0); }} "
            f"{self.pct(t0 + 0.25)} {{ opacity: 1; transform: translate(0,0); }} "
            f"{self.pct(t1)},{self.pct(t_out)} {{ opacity: 1; transform: translate({dx:g}px,{dy:g}px); }} "
            f"{self.pct(t_out + 0.3)},100% {{ opacity: 0; transform: translate({dx:g}px,{dy:g}px); }} }} "
            f".{c} {{ animation: {c} {self.dur}s infinite; }}"
        )
        return f"{c} rm-{rm}"

    def style(self, extra: str = "") -> str:
        rm = (
            "@media (prefers-reduced-motion: reduce) { .rm-hide { opacity: 0 !important; } "
            ".rm-show { opacity: 1 !important; transform: none !important; } }"
        )
        return super().style(extra + "\n    " + rm)


def tw(s: str, size: float, mono: bool = False) -> float:
    """Approximate rendered width of s in px."""
    return len(s) * size * (MONO if mono else SANS)


def t(x, y, s, size=14, col=None, cls="", anchor="start", weight=None, extra=""):
    st = f' style="fill:{col}"' if col else ""
    if "  " in s:
        extra += ' xml:space="preserve"'
    c = f' class="{cls}"' if cls else ""
    a = f' text-anchor="{anchor}"' if anchor != "start" else ""
    wgt = f' font-weight="{weight}"' if weight else ""
    return f'<text x="{x:g}" y="{y:g}" font-size="{size:g}"{a}{wgt}{c}{st}{extra}>{escape(s)}</text>'


def box(x, y, w, h, fill=CARD, stroke=LINE, rx=12, sw=1.5, extra=""):
    return f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{rx:g}" fill="{fill}" stroke="{stroke}" stroke-width="{sw:g}"{extra}/>'


def pill(x, y, s, col, tcol, size=13, mono=False, h=28, fill_op=".14", weight=700, icon=None):
    """A rounded label, with an optional check (icon="check") before the text; returns (svg, width)."""
    pad = 20 if icon else 0
    w = round(tw(s, size, mono)) + 24 + pad
    cls = "mono" if mono else ""
    mark = check(x + 11, y + h / 2 - 2, col, 0.85) if icon == "check" else ""
    return (
        f'<rect x="{x:g}" y="{y:g}" width="{w}" height="{h}" rx="{h / 2:g}" fill="{col}" fill-opacity="{fill_op}" stroke="{col}" stroke-opacity=".65"/>'
        + mark
        + t(x + 12 + pad, y + h / 2 + size * 0.36, s, size, tcol, cls, weight=weight)
    ), w


def check(x, y, col=GREEN, s=1.0):
    return f'<path d="M{x:g} {y:g} l{4 * s:g} {4 * s:g} l{8 * s:g} {-9 * s:g}" fill="none" stroke="{col}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>'


def cross(x, y, col=RED):
    return f'<path d="M{x:g} {y - 4:g} l8 8 M{x + 8:g} {y - 4:g} l-8 8" fill="none" stroke="{col}" stroke-width="2.4" stroke-linecap="round"/>'


def g(cls: str, *parts: str) -> str:
    return f'<g class="{cls}">' + "".join(parts) + "</g>"


def gradient_defs() -> str:
    return (
        f'<defs><linearGradient id="hl" x1="0" x2="1"><stop offset="0" stop-color="{ORANGE}"/>'
        f'<stop offset=".55" stop-color="#ff5c8a"/><stop offset="1" stop-color="{PURPLE}"/></linearGradient></defs>'
    )


def doc(w: int, h: int, title: str, desc: str, style: str, body: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-labelledby="t d">
  <title id="t">{escape(title)}</title>
  <desc id="d">{escape(desc)}</desc>
  {style}
  {gradient_defs()}
  <rect width="{w}" height="{h}" rx="20" fill="{BG}"/>
{body}
</svg>
"""


def write_pair(build, path: str | None = None) -> None:
    """Write build(False) to path and build(True) to path with -narrow."""
    path = path or (sys.argv[1] if len(sys.argv) > 1 else "scene.svg")
    for narrow, p in ((False, path), (True, path.removesuffix(".svg") + "-narrow.svg")):
        with open(p, "w") as fh:
            fh.write(doc(*build(narrow)))


__all__ = ["SceneAnim", "t", "box", "pill", "check", "cross", "g", "tw", "write_pair", "TEXT", "MUTED"]
