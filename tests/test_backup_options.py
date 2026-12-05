"""backup_vm and the backup job tools pass exclude, tmpdir and notification-mode through."""

import pytest

from proxmox_mcp.tools import cluster, storage


class Recorder:
    def __init__(self):
        self.calls = []

    async def post(self, path, data=None):
        self.calls.append(("POST", path, data))
        return {"data": None}

    async def put(self, path, data=None):
        self.calls.append(("PUT", path, data))
        return {"data": None}


def _props(tools, name):
    [tool] = [t for t in tools if t["name"] == name]
    return tool["inputSchema"]["properties"]


@pytest.mark.parametrize(
    "tools,name",
    [
        (storage.TOOLS, "backup_vm"),
        (cluster.TOOLS, "create_backup_job"),
        (cluster.TOOLS, "update_backup_job"),
    ],
)
def test_schema_offers_new_options(tools, name):
    props = _props(tools, name)
    for key in ("all", "exclude", "tmpdir", "notification-mode"):
        assert key in props, f"{name} lacks {key}"


async def test_backup_vm_sends_tmpdir_and_exclude():
    rec = Recorder()
    args = {"node": "pve", "all": True, "exclude": "100", "tmpdir": "/var/tmp", "storage": "nas"}
    await storage.handle("backup_vm", args, rec)
    assert rec.calls == [
        ("POST", "/nodes/pve/vzdump", {"all": True, "exclude": "100", "tmpdir": "/var/tmp", "storage": "nas"})
    ]


async def test_create_backup_job_sends_exclude():
    rec = Recorder()
    args = {"id": "daily", "all": True, "exclude": "100", "notification-mode": "notification-system"}
    await cluster.handle("create_backup_job", args, rec)
    assert rec.calls == [("POST", "/cluster/backup", args)]


async def test_update_backup_job_sends_exclude():
    rec = Recorder()
    await cluster.handle("update_backup_job", {"id": "daily", "exclude": "100,101"}, rec)
    assert rec.calls == [("PUT", "/cluster/backup/daily", {"exclude": "100,101"})]


async def test_update_backup_job_sends_all():
    # Proxmox drops the job's vmid list itself when all is set, so no delete is needed.
    rec = Recorder()
    await cluster.handle("update_backup_job", {"id": "daily", "all": True, "exclude": "101"}, rec)
    assert rec.calls == [("PUT", "/cluster/backup/daily", {"all": True, "exclude": "101"})]


@pytest.mark.parametrize("other", [{"all": True}, {"exclude": "101"}, {"pool": "prod"}])
@pytest.mark.parametrize(
    "module,name,base",
    [
        (storage, "backup_vm", {"node": "pve", "vmid": 100}),
        (cluster, "create_backup_job", {"id": "daily", "vmid": "100"}),
    ],
)
async def test_vmid_with_all_exclude_or_pool_is_refused(module, name, base, other):
    rec = Recorder()
    with pytest.raises(ValueError, match="vmid conflicts with"):
        await module.handle(name, {**base, **other}, rec)
    assert rec.calls == []


async def test_vmid_with_all_false_is_sent():
    rec = Recorder()
    await storage.handle("backup_vm", {"node": "pve", "vmid": 100, "all": False}, rec)
    assert rec.calls == [("POST", "/nodes/pve/vzdump", {"vmid": 100, "all": False})]
