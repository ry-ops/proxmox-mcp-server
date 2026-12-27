"""One read per node, zone, ... when Proxmox has no endpoint that answers for all of them."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Mapping
from typing import Any

# At most this many requests at once, so a large cluster isn't hit with one per node.
LIMIT = 8


async def read_each(reads: Mapping[str, Awaitable[Any]]) -> tuple[dict[str, Any], dict[str, str]]:
    """Await every read: the `data` of those that worked and the error of those that didn't.

    One node being unreachable shouldn't hide what the others say, so its error is returned for
    the caller to report. When every read failed there is nothing to report and the first error
    is raised.
    """
    sem = asyncio.Semaphore(LIMIT)

    async def limited(read: Awaitable[Any]) -> Any:
        async with sem:
            return await read

    results = await asyncio.gather(*(limited(r) for r in reads.values()), return_exceptions=True)
    found: dict[str, Any] = {}
    failed: dict[str, BaseException] = {}
    for key, result in zip(reads, results, strict=True):
        if isinstance(result, BaseException):
            failed[key] = result
        else:
            found[key] = result.get("data") or []
    if failed and not found:
        raise next(iter(failed.values()))
    return found, {key: str(error) for key, error in failed.items()}
