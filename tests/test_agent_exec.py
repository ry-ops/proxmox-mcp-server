"""vm_agent_exec refuses calls Proxmox VE would garble or fail, with a message that says how to fix them.

Found from issue #165 and checked on a PVE 9.3 lab node: an unsplit command ("docker ps") makes the
guest agent fail with an error in curly quotes, which pvedaemon can't send back (596 Broken pipe);
non-ASCII text in command or args stalls the guest agent until its parser is reset.
"""

import httpx
import pytest

from proxmox_mcp.tools import qemu

VM = {"node": "pve01", "vmid": 108}


class FakeClient:
    def __init__(self, fail_with=None):
        self.calls = []
        self.fail_with = fail_with

    async def post(self, path, data=None):
        self.calls.append((path, data))
        if self.fail_with:
            request = httpx.Request("POST", f"https://pve/api2/json{path}")
            response = httpx.Response(self.fail_with, request=request)
            raise httpx.HTTPStatusError(f"{self.fail_with} for POST {path}", request=request, response=response)
        return {"data": {"pid": 42}}


async def run(args, client=None):
    client = client or FakeClient()
    result = await qemu.handle("vm_agent_exec", {**VM, **args}, client)
    return result, client


async def test_program_and_args_are_sent_as_a_list():
    _, client = await run({"command": "df", "args": ["-h", "/"]})
    assert client.calls == [("/nodes/pve01/qemu/108/agent/exec", {"command": ["df", "-h", "/"]})]


async def test_shell_form_is_passed_through():
    _, client = await run({"command": "/bin/sh", "args": ["-c", "docker ps | head -n 5"]})
    assert client.calls[0][1]["command"] == ["/bin/sh", "-c", "docker ps | head -n 5"]


async def test_ascii_input_data_is_sent():
    _, client = await run({"command": "cat", "input-data": "hello world"})
    assert client.calls[0][1] == {"command": ["cat"], "input-data": "hello world"}


async def test_unsplit_command_is_refused_with_the_split_form():
    with pytest.raises(ValueError) as e:
        await run({"command": "docker ps"})
    message = str(e.value)
    assert "command 'docker', args ['ps']" in message
    assert "args ['-c', 'docker ps']" in message


async def test_unsplit_command_is_never_sent():
    client = FakeClient()
    with pytest.raises(ValueError):
        await run({"command": "df -h /"}, client)
    assert client.calls == []


@pytest.mark.parametrize("program", [r"C:\Program Files\PowerShell\7\pwsh.exe", r"\\fs01\tools\run me.exe"])
async def test_windows_path_with_spaces_is_allowed(program):
    _, client = await run({"command": program})
    assert client.calls[0][1]["command"] == [program]


async def test_spaces_in_command_are_allowed_when_args_are_given():
    _, client = await run({"command": "/opt/My App/bin/tool", "args": ["--version"]})
    assert client.calls[0][1]["command"] == ["/opt/My App/bin/tool", "--version"]


async def test_empty_command_is_refused():
    with pytest.raises(ValueError, match="command is empty"):
        await run({"command": "  "})


@pytest.mark.parametrize(
    "args,field",
    [
        ({"command": "echo\u2014x"}, "command"),
        ({"command": "echo", "args": ["ok", "a\u2014b"]}, "args\\[1\\]"),
        ({"command": "echo", "args": ["\u201cquoted\u201d"]}, "args\\[0\\]"),
        ({"command": "cat", "input-data": "h\u00e9llo"}, "input-data"),
    ],
)
async def test_non_ascii_is_refused_and_never_sent(args, field):
    client = FakeClient()
    with pytest.raises(ValueError, match=f"{field} has a non-ASCII character"):
        await run(args, client)
    assert client.calls == []


async def test_596_explains_what_probably_happened():
    with pytest.raises(RuntimeError, match="couldn't start the program"):
        await run({"command": "dockr", "args": ["ps"]}, FakeClient(fail_with=596))


async def test_other_http_errors_pass_through():
    with pytest.raises(httpx.HTTPStatusError):
        await run({"command": "df"}, FakeClient(fail_with=500))
