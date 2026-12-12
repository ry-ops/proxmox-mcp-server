"""The Pages site builds, and what it tells people, search engines and answer engines matches the
repository: version, summary, FAQ, quick-start steps and tool counts."""

import html
import json
import pathlib
import re
import runpy
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _graph(page: str) -> dict:
    blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)
    assert len(blocks) == 1, "one JSON-LD graph per page"
    return {node["@type"]: node for node in json.loads(blocks[0])["@graph"]}


def _links_resolve(page: str, out: pathlib.Path, here: pathlib.Path) -> None:
    for anchor in re.findall(r'href="#([^"]+)"', page):
        assert f'id="{anchor}"' in page, anchor
    for ref in re.findall(r'(?:href|src)="((?!https?:|#|mailto:)[^"]+)"', page):
        target = (here / ref.split("#")[0]).resolve()
        assert target == out.resolve() or target.is_relative_to(out.resolve()), ref
        assert target.exists(), ref


def test_site_builds_with_matching_metadata(tmp_path, monkeypatch):
    monkeypatch.setenv("PROXMOX_DOTENV", "0")
    site = runpy.run_path(str(ROOT / "site" / "build.py"))
    site["build"](tmp_path)
    page = (tmp_path / "index.html").read_text()
    readme = (ROOT / "README.md").read_text()

    g = _graph(page)
    app, faq, howto, org = g["SoftwareApplication"], g["FAQPage"], g["HowTo"], g["Organization"]
    assert app["softwareVersion"] == site["version"]()
    assert app["description"] == site["summary"](readme)
    assert org["url"] == "https://ry-ops.dev" and app["author"] == {"@id": org["@id"]}
    questions = re.findall(r"^### (.+)$", site["section"](readme, "FAQ"), re.M)
    assert [q["name"] for q in faq["mainEntity"]] == questions
    assert all(q["acceptedAnswer"]["text"] for q in faq["mainEntity"])
    # Every FAQ answer and quick-start step that engines read is also on the page for people.
    for q in questions:
        assert f"<h3>{q}</h3>" in page.replace("&#x27;", "'"), q
    assert [s["url"].split("#")[1] for s in howto["step"]] == [
        f"step-{i}" for i in range(1, len(howto["step"]) + 1)
    ]
    for s in howto["step"]:
        assert f'id="{s["url"].split("#")[1]}"' in page

    og = re.search(r'<meta property="og:image" content="([^"]+)">', page).group(1)
    assert (tmp_path / og.rsplit("/", 1)[1]).exists()
    assert 'href="https://ry-ops.dev"' in page
    _links_resolve(page, tmp_path, tmp_path)

    tools_page = (tmp_path / "tools" / "index.html").read_text()
    _graph(tools_page)
    _links_resolve(tools_page, tmp_path, tmp_path / "tools")
    data = json.loads((tmp_path / "tools.json").read_text())
    names = [t["name"] for t in data["tools"]]
    assert len(names) == len(set(names))
    for name in names:
        assert f'<tr id="{name}"' in tools_page, name

    urls = [
        u.text
        for u in ET.fromstring((tmp_path / "sitemap.xml").read_text()).iter()
        if u.tag.endswith("loc")
    ]
    assert urls == [site["SITE"], site["SITE"] + "tools/"]
    llms = (tmp_path / "llms.txt").read_text()
    assert llms.startswith("# proxmox-mcp-server\n\n> ")
    assert "unrelated project" in llms
    full = (tmp_path / "llms-full.txt").read_text()
    assert all(f"- {n} (" in full for n in names)


def test_social_card_shows_current_counts(monkeypatch):
    """site/og.png is drawn once and committed; its stamp says which counts it shows.
    If this fails, run: uv run python site/build.py --og (needs rsvg-convert)."""
    monkeypatch.setenv("PROXMOX_DOTENV", "0")
    site = runpy.run_path(str(ROOT / "site" / "build.py"))
    stamp = json.loads((ROOT / "site" / "og.json").read_text())
    assert stamp == site["og_stamp"]()


def test_footer_about_is_plain(tmp_path, monkeypatch):
    """The footer's about text names Ryan and reads for people who don't write code."""
    monkeypatch.setenv("PROXMOX_DOTENV", "0")
    runpy.run_path(str(ROOT / "site" / "build.py"))["build"](tmp_path)
    about = (tmp_path / "index.html").read_text().split('<div class="me">', 1)[1].split("</div>", 1)[0]
    text = html.unescape(re.sub(r"<[^>]+>", "", about))
    assert "Hi, I'm Ryan" in text
    assert "ry-ops.dev" in text
    assert "free for anyone to use under the MIT license" in text
    for word in ("push", "main", "drift", "repository", "repo", "README", "firmware", "commit", "deploy", "in the open", "registry", "fork"):
        assert not re.search(rf"\b{re.escape(word)}\b", text), f"footer about uses jargon: {word!r}"
