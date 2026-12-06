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


NW = 480  # narrow (phone) layout width
NX = 28  # narrow left margin


def _layout(narrow: bool):
    """Geometry for one layout: text column, title/body wrap and sizes, visual panel origin."""
    if not narrow:
        return {
            "W": W, "H": H, "tx": 48, "title_wrap": 22, "title_size": 30, "title_lh": 36,
            "body_wrap": 50, "body_size": 15.5, "body_lh": 23, "vx": PX, "vy": PY, "line_y": 66,
            "kicker_y": PY + 6,
        }  # fmt: skip
    # Narrow: text on top, the visual panel below it at a fixed height for every slide.
    title_wrap, body_wrap = 24, 40
    tallest = max(len(wrap(s[3], title_wrap)) * 34 + len(wrap(s[4], body_wrap)) * 24 for s in SLIDES)
    vy = 96 + 60 + tallest + 12
    return {
        "W": NW, "H": vy + PH + 64, "tx": NX, "title_wrap": title_wrap, "title_size": 28,
        "title_lh": 34, "body_wrap": body_wrap, "body_size": 17, "body_lh": 24, "vx": NX, "vy": vy,
        "line_y": 60, "kicker_y": 78,
    }  # fmt: skip


def _render_one(
    label: str, deck_title: str, desc_intro: str, path: str, narrow: bool, secs: float = SECS
) -> None:
    global A
    N = len(SLIDES)
    DUR = N * secs
    A = Anim(DUR)
    L = _layout(narrow)
    w, h, tx = L["W"], L["H"], L["tx"]
    dx, dy = L["vx"] - PX, L["vy"] - PY

    body = []
    body.append(
        f'<defs><marker id="arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0 L10 5 L0 10 z" fill="{GREEN}"/></marker>'
        f'<linearGradient id="hl" x1="0" x2="1"><stop offset="0" stop-color="{ORANGE}"/><stop offset=".55" stop-color="#ff5c8a"/><stop offset="1" stop-color="{PURPLE}"/></linearGradient></defs>'
    )
    body.append(f'  <line x1="{tx}" y1="{L["line_y"]}" x2="{w - tx}" y2="{L["line_y"]}" stroke="{LINE}"/>')
    body.append(
        f'  <rect x="{L["vx"]}" y="{L["vy"]}" width="{PW}" height="{PH}" rx="16" fill="{PANEL}" stroke="{LINE}"/>'
    )
    dot_y = h - 28
    DOT0 = w / 2 - (N - 1) * 9
    for i in range(N if N > 1 else 0):
        body.append(f'  <circle cx="{DOT0 + i * 18:.1f}" cy="{dot_y}" r="3.5" fill="{LINE}"/>')
    A.n += 1
    pc = f"a{A.n}"
    track = w - 2 * (tx - 4)
    A.rules.append(
        f"@keyframes {pc} {{ 0% {{ width: 0; }} 100% {{ width: {track}px; }} }} .{pc} {{ animation: {pc} {DUR}s linear infinite; }}"
    )
    body.append(f'  <rect x="{tx - 4}" y="{h - 6}" width="{track}" height="3" rx="1.5" fill="#1d2536"/>')
    body.append(f'  <rect class="{pc}" x="{tx - 4}" y="{h - 6}" width="0" height="3" rx="1.5" fill="url(#hl)"/>')

    for i, (kicker, col, tcol, title, text, fn) in enumerate(SLIDES):
        s, e = i * secs, (i + 1) * secs - 0.45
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

        g = [f'  <g class="{sc}" opacity="{1 if first else 0}">' if N > 1 else "  <g>"]
        if N > 1:
            g.append(
                f'    <text x="{w - tx}" y="{L["line_y"] - 16}" font-size="13" text-anchor="end" class="mono muted">{i + 1:02d} / {N}</text>'
            )
        ky = L["kicker_y"]
        g.append(
            f'    <rect x="{tx}" y="{ky}" width="{len(kicker) * 9.2 + 26:.0f}" height="26" rx="13" fill="{col}" fill-opacity=".15" stroke="{col}" stroke-opacity=".7"/>'
        )
        g.append(
            f'    <text x="{tx + 13}" y="{ky + 17.5}" font-size="12" font-weight="800" letter-spacing=".1em" style="fill:{tcol}">{escape(kicker)}</text>'
        )
        ty = ky + 70
        tl = wrap(title, L["title_wrap"])
        for j, ln in enumerate(tl):
            g.append(
                f'    <text x="{tx}" y="{ty + j * L["title_lh"]}" font-size="{L["title_size"]}" font-weight="800">{escape(ln)}</text>'
            )
        by = ty + (len(tl) - 1) * L["title_lh"] + 38
        for j, ln in enumerate(wrap(text, L["body_wrap"])):
            g.append(
                f'    <text x="{tx}" y="{by + j * L["body_lh"]}" font-size="{L["body_size"]}" class="muted">{escape(ln)}</text>'
            )
        if N > 1:
            g.append(f'    <circle cx="{DOT0 + i * 18:.1f}" cy="{dot_y}" r="5" fill="{col}"/>')
        vis = fn(s, e, f)
        g.append(f'    <g transform="translate({dx} {dy})">' if (dx or dy) else "    <g>")
        for el in vis:
            g.append("      " + el)
        g.append("    </g>")
        g.append("  </g>")
        body.append("\n".join(g))

    hx = tx + len(label) * 10.6 + 22
    head = f'  <text x="{tx}" y="{L["line_y"] - 16}" font-size="13" font-weight="800" letter-spacing=".14em" fill="url(#hl)" style="fill:url(#hl)">{escape(label)}</text>'
    if not narrow:
        head += f'<text x="{hx:.0f}" y="{L["line_y"] - 16}" font-size="13" class="muted">proxmox-mcp-server</text>'
    body.insert(2, head)
    if N == 1:
        desc = escape(f"{SLIDES[0][3]}. {SLIDES[0][4]}")
    else:
        desc = escape(
            desc_intro + " " + "; ".join(f"{i + 1}. {s[3]}" for i, s in enumerate(SLIDES)) + "."
        )
    with open(path, "w") as fh:
        fh.write(svg(w, h, deck_title, desc, A.style(), "\n".join(body)))


def render(label: str, deck_title: str, desc_intro: str, path: str) -> None:
    """Write the deck twice: path (960 wide) and path with -narrow (480 wide, for phones).

    Each slide crossfades in turn, with page dots and a progress bar. The narrow layout stacks
    the text above the slide's visual, which is the same drawing moved with a translate.
    """
    _render_one(label, deck_title, desc_intro, path, narrow=False)
    _render_one(label, deck_title, desc_intro, path.removesuffix(".svg") + "-narrow.svg", narrow=True)


def render_cards(cards: dict[str, str], outdir: str, label: str = "PROXMOX MCP") -> None:
    """Write single slides as narrow cards: {kicker: filename}.

    The README shows a card to phones in place of a wide scene that has no narrow layout of its
    own (the deploy, PDM or HTTP scenes): the same story, drawn at a size a phone can read.
    """
    global SLIDES
    saved = SLIDES
    by_kicker = {s[0]: s for s in saved}
    try:
        for kicker, filename in cards.items():
            SLIDES = [by_kicker[kicker]]
            _render_one(label, by_kicker[kicker][3], "", f"{outdir}/{filename}", narrow=True, secs=10.0)
    finally:
        SLIDES = saved
