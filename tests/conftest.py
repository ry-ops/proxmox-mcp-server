"""Tests configure the server through the environment only.

The server loads a `.env` from the repository root at import time. A developer's real one (with a
host, a token and switches like PROXMOX_READ_ONLY) would otherwise change what the tests see.
"""

import os

os.environ["PROXMOX_DOTENV"] = "0"
