"""Rebuild the generated README animations: python3 docs/gen/build.py (from the repo root).

hero, chat and how-it-works are hand-written SVG; these ten are generated so their
timings stay consistent. Edit the matching script, rebuild, and check the result in a browser.
"""

import pathlib
import runpy
import sys

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE))
for script, out in [
    ("wait.py", "wait.svg"),
    ("http_roles.py", "http-roles.svg"),
    ("prompts.py", "prompts.svg"),
    ("pdm.py", "pdm.svg"),
    ("deploy.py", "deploy.svg"),
    ("highlights.py", "highlights.svg"),
    ("guardrails.py", "guardrails.svg"),
    ("a2a.py", "a2a.svg"),
    ("recipes.py", "recipes.svg"),
    ("tools.py", "tools.svg"),
]:
    sys.argv = [script, str(HERE.parent / out)]
    runpy.run_path(str(HERE / script), run_name="__main__")
    print("wrote", out)
