"""The Pages site builds, and what it tells search and answer engines matches the repository."""

import json
import pathlib
import re
import runpy
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_site_builds_with_matching_metadata(tmp_path, monkeypatch):
    monkeypatch.setenv("PROXMOX_DOTENV", "0")
    site = runpy.run_path(str(ROOT / "site" / "build.py"))
    site["build"](tmp_path)
    page = (tmp_path / "index.html").read_text()
    readme = (ROOT / "README.md").read_text()

    blocks = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)]
    by_type = {b["@type"]: b for b in blocks}
    app, faq = by_type["SoftwareApplication"], by_type["FAQPage"]
    assert app["softwareVersion"] == site["version"]()
    assert app["description"] == site["summary"](readme)
    questions = re.findall(r"^### (.+)$", site["section"](readme, "FAQ"), re.M)
    assert [q["name"] for q in faq["mainEntity"]] == questions
    assert all(q["acceptedAnswer"]["text"] for q in faq["mainEntity"])

    # Every image the page shows was copied, and every relative link resolves.
    for src in re.findall(r'(?:src|srcset)="(img/[^"]+)"', page):
        assert (tmp_path / src).exists(), src
    for anchor in re.findall(r'href="#([^"]+)"', page):
        assert f'id="{anchor}"' in page, anchor

    og = re.search(r'<meta property="og:image" content="([^"]+)">', page).group(1)
    assert (tmp_path / og.rsplit("/", 1)[1]).exists()
    ET.fromstring((tmp_path / "sitemap.xml").read_text())
    llms = (tmp_path / "llms.txt").read_text()
    assert llms.startswith("# proxmox-mcp-server\n\n> ")
    assert "unrelated project" in llms
