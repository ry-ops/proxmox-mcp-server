"""The README's SVGs are generated: a committed one that differs from a fresh build is stale.

Counts in them come from the tool registry, so adding a tool without rebuilding fails here.
Rebuild with: python3 docs/gen/build.py
"""

import pathlib
import runpy

DOCS = pathlib.Path(__file__).resolve().parent.parent / "docs"


def test_generated_svgs_are_current(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("PROXMOX_DOTENV", "0")
    build = runpy.run_path(str(DOCS / "gen" / "build.py"))
    build["main"](tmp_path)
    fresh = sorted(p.name for p in tmp_path.glob("*.svg"))
    assert fresh, "build.py wrote nothing"
    stale = [n for n in fresh if not (DOCS / n).exists() or (DOCS / n).read_text() != (tmp_path / n).read_text()]
    assert not stale, f"stale or missing in docs/: {stale}. Run python3 docs/gen/build.py and commit the result."
