"""The Proxmox VE API check: reading the published schema, comparing it, the pull request."""

import copy
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "pve_api"))

import check  # noqa: E402
import publish  # noqa: E402
import tool_calls  # noqa: E402

DOCS = '<span id="revnumber">version {v},</span>\n<div id="footer-text">\nVersion {v}<br />'


def info(parameters=None, returns=None, **more):
    return {
        "description": "Prose.",
        "parameters": {"additionalProperties": 0, "properties": parameters or {}},
        "returns": returns or {"type": "null"},
        "permissions": {"check": ["perm", "/", ["Sys.Audit"]], "description": "Prose."},
        **more,
    }


NODE = {"type": "string", "format": "pve-node", "description": "The node."}
VMID = {"type": "integer", "minimum": 100, "typetext": "<integer> (100 - N)"}


def api():
    """A small API with the endpoints the check insists on, as {path: {method: info}}."""
    return {
        "/version": {"GET": info(returns={"type": "object", "properties": {"version": {"type": "string"}}})},
        "/nodes": {"GET": info(returns={"type": "array", "items": {"type": "object", "properties": {}}})},
        "/nodes/{node}/status": {"GET": info({"node": NODE}, {"type": "object"})},
        "/cluster/resources": {"GET": info(returns={"type": "array"})},
        "/cluster/unused": {"GET": info()},
        "/nodes/{node}/lxc": {"POST": info({"node": NODE, "vmid": VMID}, {"type": "string"})},
        "/nodes/{node}/qemu/{vmid}/config": {
            "GET": info({"node": NODE, "vmid": VMID}, {"type": "object"}),
            "PUT": info(
                {
                    "node": NODE,
                    "vmid": VMID,
                    "description": {"type": "string", "optional": 1, "description": "Notes."},
                    "bios": {"type": "string", "enum": ["seabios", "ovmf"], "optional": "1"},
                    "net[n]": {
                        "type": "string",
                        "optional": 1,
                        "format": {
                            "bridge": {"type": "string", "optional": 1},
                            "rate": {"type": "number", "minimum": "0", "optional": 1},
                        },
                    },
                }
            ),
        },
    }


def apidoc(paths):
    """apidoc.js for an API: nested the way Proxmox nests it, with the viewer's code after it."""
    leaves = [{"path": p, "text": p.split("/")[-1], "leaf": 1, "info": i} for p, i in paths.items()]
    tree = [{"path": "/", "text": "", "leaf": 0, "children": leaves}]
    return f"const apiSchema = {json.dumps(tree, indent=3)}\n;\n\nExt.onReady(function() {{ evil(); }});\n"


@pytest.fixture(autouse=True)
def small_schema(monkeypatch):
    monkeypatch.setattr(check, "MIN_ENDPOINTS", 5)
    for name in ("GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY"):
        monkeypatch.delenv(name, raising=False)


def snap(paths, version="9.3.1"):
    return check.snapshot(apidoc(paths), DOCS.format(v=version))


def changes(edit):
    """What the check finds after `edit` changes the API."""
    paths = copy.deepcopy(api())
    edit(paths)
    return [(c.kind, c.endpoint, c.text) for c in check.compare(snap(api()), snap(paths))]


CONFIG = "/nodes/{node}/qemu/{vmid}/config"


def config_parameters(paths):
    return paths[CONFIG]["PUT"]["parameters"]["properties"]


# --- comparing ---


def test_an_unchanged_schema_has_no_changes():
    assert changes(lambda paths: None) == []


def test_wording_order_and_quoted_numbers_are_not_changes():
    def edit(paths):
        for methods in paths.values():
            for i in methods.values():
                i["description"] = "Reworded."
                i["permissions"]["description"] = "Reworded."
        p = config_parameters(paths)
        p["bios"]["enum"].reverse()
        p["bios"]["optional"] = 1
        p["net[n]"]["format"]["rate"]["minimum"] = 0
        p["vmid"] = {**VMID, "typetext": "other"}

    assert changes(edit) == []


def test_removed_endpoint_is_breaking():
    assert changes(lambda p: p.pop("/nodes/{node}/status")) == [
        ("breaking", "GET /nodes/{node}/status", "endpoint removed")
    ]


def test_removed_parameter_is_breaking_even_when_named_like_documentation():
    assert changes(lambda p: config_parameters(p).pop("description")) == [
        ("breaking", f"PUT {CONFIG}", "parameter `description` removed")
    ]


@pytest.mark.parametrize(
    ("edit", "kind", "text"),
    [
        (lambda p: p.update(tag={"type": "string", "optional": 1}), "added", "parameter `tag` added"),
        (lambda p: p.update(tag={"type": "string"}), "breaking", "parameter `tag` added, and required"),
        (lambda p: p["bios"].pop("optional"), "breaking", "parameter `bios` is now required"),
        (lambda p: p["bios"].update(enum=["ovmf"]), "breaking", "parameter `bios` no longer has `seabios`"),
        (lambda p: p["bios"]["enum"].append("tdx"), "added", "parameter `bios` also has `tdx`"),
        (lambda p: p["bios"].update(type="boolean"), "breaking",
         "parameter `bios` changed type from `string` to `boolean`"),
        (lambda p: p["bios"].update(default="ovmf"), "changed", "parameter `bios`: default none → `ovmf`"),
        (lambda p: p["net[n]"]["format"].pop("rate"), "breaking", "parameter `net[n].rate` removed"),
    ],
)  # fmt: skip
def test_parameter_changes(edit, kind, text):
    assert changes(lambda paths: edit(config_parameters(paths))) == [(kind, f"PUT {CONFIG}", text)]


def test_return_types_follow_proxmox_rules():
    def edit(paths):
        paths["/version"]["GET"]["returns"] = {"type": "string"}
        paths["/cluster/unused"]["GET"]["returns"] = {"type": "string"}  # from null

    found = {(kind, e) for kind, e, text in changes(edit) if "changed type" in text}
    assert found == {("breaking", "GET /version"), ("changed", "GET /cluster/unused")}


def test_losing_api_token_access_is_breaking():
    assert changes(lambda p: p["/version"]["GET"].update(allowtoken=0)) == [
        ("breaking", "GET /version", "no longer accepts API tokens")
    ]


# --- downloads that must not become a pull request ---


@pytest.mark.parametrize(
    "text",
    ["", "<html>Service unavailable</html>", "const apiSchema = [];", apidoc(api())[:2000],
     apidoc({p: i for p, i in api().items() if p != "/version"})],
)  # fmt: skip
def test_an_incomplete_download_is_an_error(text):
    with pytest.raises(check.CheckError):
        check.snapshot(text, DOCS.format(v="9.3.1"))


def test_a_docs_page_without_a_version_is_an_error():
    with pytest.raises(check.CheckError, match="No version"):
        check.snapshot(apidoc(api()), "<html>version 2.0 of the GPL</html>")


def test_losing_many_endpoints_or_going_back_a_version_is_an_error():
    old = snap(api())
    few = {p: i for p, i in api().items() if p not in ("/cluster/unused", "/nodes/{node}/status")}
    with pytest.raises(check.CheckError, match="lacks 2 of the 8"):
        check.check_plausible(old, snap(few))
    with pytest.raises(check.CheckError, match="went back"):
        check.check_plausible(old, snap(api(), "9.2.9"))
    check.check_plausible(old, snap(api(), "9.10.1"))


# --- the command ---


def run(tmp_path, paths, version="9.3.1", *more):
    (tmp_path / "apidoc.js").write_text(apidoc(paths))
    (tmp_path / "index.html").write_text(DOCS.format(v=version))
    return check.main(
        ["--out", str(tmp_path / "out"), "--snapshot", str(tmp_path / "pve-api.json"),
         "--apidoc", str(tmp_path / "apidoc.js"), "--docs", str(tmp_path / "index.html"), *more]
    )  # fmt: skip


def accept(tmp_path):
    """Merge the pull request: the new copy becomes the one to compare with."""
    (tmp_path / "out" / "pve-api.json").replace(tmp_path / "pve-api.json")


def test_first_run_then_unchanged_then_changed(tmp_path, monkeypatch):
    output = tmp_path / "output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    result = tmp_path / "out" / "result.json"

    assert run(tmp_path, api()) == 0
    assert json.loads(result.read_text())["title"] == "Proxmox VE API: first copy, from the 9.3.1 docs"
    accept(tmp_path)
    result.unlink()

    assert run(tmp_path, api(), "9.3.2") == 0  # a patch release with the same API
    assert not result.exists()

    assert run(tmp_path, api(), "9.4.1") == 0  # a new release, even with the same API
    assert json.loads(result.read_text())["title"] == "Proxmox VE API 9.3 → 9.4: 0 changes"

    paths = api()
    del paths["/nodes/{node}/status"]
    del config_parameters(paths)["description"]
    config_parameters(paths)["tag"] = {"type": "string", "optional": 1}
    assert run(tmp_path, paths, "9.4.1") == 0
    assert json.loads(result.read_text())["title"] == "Proxmox VE API 9.3 → 9.4: 3 changes, 2 breaking"
    assert output.read_text().split() == ["changed=true", "changed=false", "changed=true", "changed=true"]

    report = (tmp_path / "out" / "report.md").read_text()
    breaking, added = report.index("### Breaking, and called"), report.index("### Added")
    assert breaking < report.index("GET /nodes/{node}/status`: endpoint removed") < added
    assert "`get_node_status`" in report
    removed = next(line for line in report.splitlines() if "`description` removed" in line)
    assert "an input of" in removed and "`set_vm_config`" in removed
    assert added < report.index("parameter `tag` added")


def test_a_failed_check_writes_nothing(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "output"))
    assert run(tmp_path, {"/version": api()["/version"]}) == 1
    assert "::error" in capsys.readouterr().out
    assert not (tmp_path / "out").exists() and not (tmp_path / "output").exists()


def test_accept_large_change(tmp_path):
    run(tmp_path, api())
    accept(tmp_path)
    few = {p: i for p, i in api().items() if p not in ("/cluster/unused", "/nodes/{node}/status")}
    assert run(tmp_path, few) == 1
    assert run(tmp_path, few, "9.3.1", "--accept-large-change") == 0


def test_the_schema_cannot_write_markdown_or_commands(tmp_path, monkeypatch, capsys):
    summary = tmp_path / "summary"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    run(tmp_path, api())
    accept(tmp_path)
    paths = api()
    config_parameters(paths)["x`\n::set-output name=a::b\n@ry-ops <img src=x>"] = {"type": "string"}
    assert run(tmp_path, paths) == 0
    report = (tmp_path / "out" / "report.md").read_text()
    assert "- parameter `x' ::set-output name=a::b @ry-ops <img src=x>` added, and required" in report
    assert "set-output" not in capsys.readouterr().out


def test_the_kept_copy_has_one_line_per_parameter():
    text = check.dump(snap(api()))
    assert json.loads(text) == snap(api())
    assert sum('"bios": {' in line for line in text.splitlines()) == 1


def test_a_long_report_is_cut_at_a_line():
    text = check.shorten("- line\n" * 100, 50, "See the run.")
    assert text.startswith("- line\n") and "- li\n" not in text and text.endswith("See the run.\n")


def test_the_committed_copy_is_readable():
    """Absent until the first pull request from the check is merged."""
    if check.SNAPSHOT.exists():
        old = json.loads(check.SNAPSHOT.read_text())
        check.check_plausible(old, old)
        assert check.SNAPSHOT.read_text() == check.dump(old) + "\n"


# --- what the tools call ---


def test_every_tool_has_calls_the_reader_understands():
    calls = tool_calls.calls()
    assert [tool for tool, found in calls.items() if not found] == []
    assert not [c for found in calls.values() for c in found if "}{" in c[1]]


@pytest.mark.parametrize(
    ("tool", "call"),
    [
        ("get_node_status", ("GET", "/nodes/{}/status")),
        ("add_vm_firewall_rule", ("PUT", "/nodes/{}/qemu/{}/firewall/rules/0")),  # in a helper
        ("relocate_ha_resource", ("POST", "/cluster/ha/resources/{}/relocate")),  # shared branch
        ("get_cluster_topology", ("GET", "/nodes/{}/{}/{}/config")),  # in a nested function
        ("deploy_ubuntu_vm", ("GET", "/nodes/{}/tasks/{}/status")),  # imported in a function
        ("proxmox://nodes", ("GET", "/nodes")),
        ("get_cluster_firewall_log", ("GET", "/nodes/{}/firewall/log")),  # passed to a helper
        ("list_node_sdn_vnets", ("GET", "/nodes/{}/sdn/zones/{}/content")),
    ],
)
def test_tool_calls(tool, call):
    assert call in tool_calls.calls()[tool]


def test_match_prefers_the_closest_endpoint():
    endpoints = ["GET /nodes/{node}/scan", "GET /nodes/{node}/scan/nfs", "GET /nodes/{node}/scan/lvm",
                 "GET /pools/{poolid}", "GET /pools/all", "PUT /pools/{poolid}"]  # fmt: skip
    assert tool_calls.match(("GET", "/nodes/{}/scan/{}"), endpoints) == set(endpoints[1:3])
    assert tool_calls.match(("GET", "/pools/{}"), endpoints) == {"GET /pools/{poolid}"}
    assert tool_calls.match(("DELETE", "/pools/{}"), endpoints) == set()


# --- the pull request ---


class FakeGitHub:
    repo = "ry-ops/proxmox-mcp-server"

    def __init__(self, pulls=(), fail=None):
        self.pulls, self.fail, self.sent = list(pulls), fail or {}, []

    def call(self, method, path, body=None):
        if (method, path) in self.fail:
            raise self.fail[method, path]
        if method == "GET" and path.startswith("/pulls?"):
            return self.pulls
        if method == "GET":
            return {"tree": {"sha": "tree-of-" + path.rsplit("/", 1)[1]}}
        self.sent.append((method, path, body))
        return {"sha": f"sha{len(self.sent)}", "number": 7}

    def paths(self):
        return [f"{method} {path}" for method, path, _ in self.sent]


DIGEST = "ab" * 32


@pytest.fixture
def change(tmp_path):
    (tmp_path / "result.json").write_text(json.dumps({"title": "API changed", "digest": DIGEST}))
    (tmp_path / "report.md").write_text("The report.\n")
    (tmp_path / "pve-api.json").write_text("{}\n")
    return tmp_path


def pull(state="open", digest=DIGEST, merged=None, ref="automation/pve-api-old", repo=FakeGitHub.repo):
    return {"number": 5, "state": state, "merged_at": merged,
            "body": f"x\n<!-- pve-api-digest: {digest} -->\n",
            "head": {"ref": ref, "sha": "head5", "repo": {"full_name": repo}}}  # fmt: skip


COMMIT = ["POST /git/blobs", "POST /git/trees", "POST /git/commits"]


def test_opens_a_pull_request(change):
    github = FakeGitHub([pull(ref="someone/else"), pull(repo="fork/proxmox-mcp-server")])
    assert publish.publish(github, change, "main1", "https://run") == "Opened #7"
    assert github.paths() == [*COMMIT, "POST /git/refs", "POST /pulls"]
    assert github.sent[2][2]["parents"] == ["main1"] and "author" not in github.sent[2][2]
    opened = github.sent[-1][2]
    assert opened["head"] == f"automation/pve-api-{DIGEST[:12]}" and opened["base"] == "main"
    assert opened["body"].startswith("The report.") and DIGEST in opened["body"]


def test_updates_the_open_one_on_top_of_its_commits(change):
    github = FakeGitHub([pull(digest="cd" * 32)])
    assert publish.publish(github, change, "main1", "https://run") == "Updated #5"
    assert github.paths() == [*COMMIT, "PATCH /git/refs/heads/automation/pve-api-old", "PATCH /pulls/5"]
    assert github.sent[2][2]["parents"] == ["head5"]
    assert github.sent[3][2]["force"] is False


@pytest.mark.parametrize("existing", [pull(), pull("closed")])
def test_leaves_the_same_change_alone(change, existing):
    github = FakeGitHub([existing])
    assert publish.publish(github, change, "main1", "https://run").startswith("#5 ")
    assert github.sent == []


def test_a_merged_one_does_not_block_the_same_api_coming_back(change):
    github = FakeGitHub([pull("closed", merged="2026-12-01T00:00:00Z")])
    assert publish.publish(github, change, "main1", "https://run") == "Opened #7"


def test_says_which_setting_is_off_and_recovers_after(change):
    refused = publish.ApiError(403, "GitHub Actions is not permitted to create or approve pull requests.")
    with pytest.raises(PermissionError, match="Allow GitHub Actions to create"):
        publish.publish(FakeGitHub(fail={("POST", "/pulls"): refused}), change, "main1", "https://run")
    exists = publish.ApiError(422, "Reference already exists")
    github = FakeGitHub(fail={("POST", "/git/refs"): exists})  # the branch the refused run left
    assert publish.publish(github, change, "main1", "https://run") == "Opened #7"
