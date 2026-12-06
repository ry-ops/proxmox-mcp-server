"""Rebuild the README animations: python3 docs/gen/build.py [OUTDIR] (from the repo root).

Every SVG in docs/ that the README shows is generated here, with its -narrow.svg phone layout
where it has one. Counts come from the tool registry (counts.py), so a rebuild keeps them
current. tests/test_readme_svgs.py fails when a committed SVG differs from a fresh build.
Edit the matching script, rebuild, and check the result in a browser.
"""

import pathlib
import runpy
import sys

HERE = pathlib.Path(__file__).parent
SCRIPTS = [
    ("hero.py", "hero.svg"),
    ("chat.py", "chat.svg"),
    ("howitworks.py", "how-it-works.svg"),
    ("wait.py", "wait.svg"),
    ("http_roles.py", "http-roles.svg"),
    ("prompts.py", "prompts.svg"),
    ("pdm.py", "pdm.svg"),
    ("deploy.py", "deploy.svg"),
    ("highlights.py", "highlights.svg"),  # also writes the phone cards for the one-off scenes
    ("trust.py", "trust.svg"),
    ("a2a.py", "a2a.svg"),
    ("recipes.py", "recipes.svg"),
    ("tools.py", "tools.svg"),
    ("social.py", "social-preview.svg"),
]


def main(outdir: pathlib.Path) -> None:
    sys.path.insert(0, str(HERE))
    argv = sys.argv
    try:
        for script, out in SCRIPTS:
            sys.argv = [script, str(outdir / out)]
            runpy.run_path(str(HERE / script), run_name="__main__")
            print("wrote", out)
    finally:
        sys.argv = argv


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent)
