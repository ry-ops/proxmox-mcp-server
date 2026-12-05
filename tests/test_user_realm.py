"""A user without a realm, or a whole token ID as the token name, stops the server with a clear error."""

from proxmox_mcp.client import user_problems


def test_good():
    assert user_problems("root@pam", "mcp") == []
    assert user_problems("mcp@pve", "") == []


def test_user_without_realm():
    [problem] = user_problems("root", "claude-desktop")
    assert "PROXMOX_USER='root' has no realm" in problem and "root@pam" in problem


def test_whole_token_id_as_name():
    [problem] = user_problems("root@pam", "root@pam!mcp")
    assert "PROXMOX_TOKEN_NAME='root@pam!mcp'" in problem and "only the part after the !" in problem


def test_both():
    assert len(user_problems("root", "root!mcp")) == 2
