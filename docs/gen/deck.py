"""Animated slide decks for the README: a slide per point, each with its own animated visual.

A deck script calls reset(), defines slides with @slide(...), then calls render(...). Visuals use
the module's current Anim as deck.A, so import the module (import deck as dk) rather than A itself.
"""

from __future__ import annotations

from html import escape

from common import (
    CARD,
    GREEN,
    LINE,
    ORANGE,
    PANEL,
    PURPLE,
    RED,
    Anim,
    svg,
)

W, H = 960, 440
SECS = 4.5  # seconds per slide
PX, PY, PW, PH = 496, 92, 424, 286  # visual panel

AMBER_T = "#ffd48a"


def wrap(s: str, n: int) -> list[str]:
    lines, cur = [], ""
    for word in s.split():
        if cur and len(cur) + 1 + len(word) > n:
            lines.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}" if cur else word
    if cur:
        lines.append(cur)
    return lines


def t(x, y, s, size=13, col=None, cls="", anchor="start", weight=None, extra=""):
    st = f' style="fill:{col}"' if col else ""
    if "  " in s:
        extra += ' xml:space="preserve"'
    c = f' class="{cls}"' if cls else ""
    a = f' text-anchor="{anchor}"' if anchor != "start" else ""
    wgt = f' font-weight="{weight}"' if weight else ""
    return f'<text x="{x}" y="{y}" font-size="{size}"{a}{wgt}{c}{st}{extra}>{escape(s)}</text>'


def box(x, y, w, h, fill=CARD, stroke=LINE, rx=10, sw=1.5, extra=""):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{extra}/>'


def chip(x, y, s, col, tcol, mono=True, size=12):
    w = round(len(s) * size * (0.61 if mono else 0.56)) + 18
    cls = "mono" if mono else ""
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="24" rx="12" fill="{col}" fill-opacity=".14" stroke="{col}" stroke-opacity=".6"/>'
        + t(x + 9, y + 16.5, s, size, tcol, cls)
    ), w


def check(x, y, col=GREEN):
    return f'<path d="M{x} {y} l4 4 l8 -9" fill="none" stroke="{col}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>'


def cross(x, y, col=RED):
    return f'<path d="M{x} {y - 4} l8 8 M{x + 8} {y - 4} l-8 8" fill="none" stroke="{col}" stroke-width="2.4" stroke-linecap="round"/>'


A = Anim(0)  # duration set by render() once the slide count is known
SLIDES: list = []


def reset() -> None:
    global A, SLIDES
    A = Anim(0)
    SLIDES = []


def slide(kicker, col, tcol, title, body):
    def deco(fn):
        SLIDES.append((kicker, col, tcol, title, body, fn))
        return fn

    return deco


def shrink(t0, t1, w0, w1):
    """Class that animates a rect's width from w0 to w1 between t0 and t1, then holds."""
    A.n += 1
    c = f"a{A.n}"
    A.rules.append(
        f"@keyframes {c} {{ 0%,{A.pct(t0)} {{ width: {w0}px; }} {A.pct(t1)},100% {{ width: {w1}px; }} }} "
        f".{c} {{ animation: {c} {A.dur}s infinite; }}"
    )
    return c


def keyframes(body: str) -> str:
    """Class for a custom keyframe body, e.g. "0%,10% { opacity: 1; } 20%,100% { opacity: .3; }"."""
    A.n += 1
    c = f"a{A.n}"
    A.rules.append(f"@keyframes {c} {{ {body} }} .{c} {{ animation: {c} {A.dur}s infinite; }}")
    return c


def render(label: str, deck_title: str, desc_intro: str, path: str) -> None:
    """Lay out every slide with crossfades, page dots and a progress bar, and write the SVG."""
    N = len(SLIDES)
    DUR = N * SECS
    A.dur = DUR

    body = []
    body.append(
        f'<defs><marker id="arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0 L10 5 L0 10 z" fill="{GREEN}"/></marker>'
        f'<linearGradient id="hl" x1="0" x2="1"><stop offset="0" stop-color="{ORANGE}"/><stop offset=".55" stop-color="#ff5c8a"/><stop offset="1" stop-color="{PURPLE}"/></linearGradient></defs>'
    )
    body.append(f'  <line x1="48" y1="66" x2="{W - 40}" y2="66" stroke="{LINE}"/>')
    body.append(
        f'  <rect x="{PX}" y="{PY}" width="{PW}" height="{PH}" rx="16" fill="{PANEL}" stroke="{LINE}"/>'
    )
    # progress track + dots
    DOT0 = W / 2 - (N - 1) * 9
    for i in range(N):
        body.append(f'  <circle cx="{DOT0 + i * 18:.1f}" cy="{H - 28}" r="3.5" fill="{LINE}"/>')
    A.n += 1
    pc = f"a{A.n}"
    A.rules.append(
        f"@keyframes {pc} {{ 0% {{ width: 0; }} 100% {{ width: {W - 88}px; }} }} .{pc} {{ animation: {pc} {DUR}s linear infinite; }}"
    )
    body.append(f'  <rect x="44" y="{H - 6}" width="{W - 88}" height="3" rx="1.5" fill="#1d2536"/>')
    body.append(
        f'  <rect class="{pc}" x="44" y="{H - 6}" width="0" height="3" rx="1.5" fill="url(#hl)"/>'
    )

    for i, (kicker, col, tcol, title, text, fn) in enumerate(SLIDES):
        s, e = i * SECS, (i + 1) * SECS - 0.45
        A.n += 1
        sc = f"a{A.n}"
        first = i == 0
        if first:
            A.rules.append(
                f"@keyframes {sc} {{ 0% {{ opacity: 0; transform: translateX(24px); }} {A.pct(0.4)},{A.pct(e)} {{ opacity: 1; transform: translateX(0); }} "
                f"{A.pct(e + 0.4)},100% {{ opacity: 0; transform: translateX(-24px); }} }} .{sc} {{ animation: {sc} {DUR}s infinite; }}"
            )
        else:
            A.rules.append(
                f"@keyframes {sc} {{ 0%,{A.pct(s - 0.3)} {{ opacity: 0; transform: translateX(24px); }} {A.pct(s + 0.1)},{A.pct(e)} {{ opacity: 1; transform: translateX(0); }} "
                f"{A.pct(e + 0.4)},100% {{ opacity: 0; transform: translateX(-24px); }} }} .{sc} {{ animation: {sc} {DUR}s infinite; }}"
            )

        def f(dt, until=None, _s=s, _e=e):
            return A.fade(_s + dt, _s + until if until is not None else _e - 0.05, rise=6, ease=0.3)

        g = [f'  <g class="{sc}" opacity="{1 if first else 0}">']
        g.append(
            f'    <text x="{W - 40}" y="50" font-size="13" text-anchor="end" class="mono muted">{i + 1:02d} / {N}</text>'
        )
        g.append(
            f'    <rect x="48" y="{PY + 6}" width="{len(kicker) * 9.2 + 26:.0f}" height="26" rx="13" fill="{col}" fill-opacity=".15" stroke="{col}" stroke-opacity=".7"/>'
        )
        g.append(
            f'    <text x="61" y="{PY + 23.5}" font-size="12" font-weight="800" letter-spacing=".1em" style="fill:{tcol}">{escape(kicker)}</text>'
        )
        ty = PY + 76
        tl = wrap(title, 22)
        for j, ln in enumerate(tl):
            g.append(
                f'    <text x="48" y="{ty + j * 36}" font-size="30" font-weight="800">{escape(ln)}</text>'
            )
        by = ty + (len(tl) - 1) * 36 + 40
        for j, ln in enumerate(wrap(text, 50)):
            g.append(
                f'    <text x="48" y="{by + j * 23}" font-size="15.5" class="muted">{escape(ln)}</text>'
            )
        g.append(f'    <circle cx="{DOT0 + i * 18:.1f}" cy="{H - 28}" r="5" fill="{col}"/>')
        for el in fn(s, e, f):
            g.append("    " + el)
        g.append("  </g>")
        body.append("\n".join(g))

    hx = 48 + len(label) * 10.6 + 22
    body.insert(
        2,
        f'  <text x="48" y="50" font-size="13" font-weight="800" letter-spacing=".14em" fill="url(#hl)" style="fill:url(#hl)">{escape(label)}</text>'
        f'<text x="{hx:.0f}" y="50" font-size="13" class="muted">proxmox-mcp-server</text>',
    )
    desc = escape(
        desc_intro + " " + "; ".join(f"{i + 1}. {s[3]}" for i, s in enumerate(SLIDES)) + "."
    )
    with open(path, "w") as fh:
        fh.write(svg(W, H, deck_title, desc, A.style(), "\n".join(body)))
