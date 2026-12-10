"""Raw public response fixtures exercise the provider without real sockets."""

import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from memecoin_screen import provider

FixtureReader = Callable[[str], Any]


def handler(
    fixture: dict[str, Any], calls: list[str], *, rate_limit: bool = False
) -> Callable[[httpx.Request], httpx.Response]:
    """Serve the recorded API shapes and optionally return a single 429."""

    def respond(request: httpx.Request) -> httpx.Response:
        assert "Authorization" not in request.headers
        if request.url.host == "api.dexscreener.com":
            assert request.url.path.endswith(fixture["mint"])
            calls.append("market")
            if rate_limit and calls.count("market") == 1:
                return httpx.Response(429, headers={"Retry-After": "0"})
            return httpx.Response(200, json=fixture["market"])
        if request.url.host == "api.rugcheck.xyz":
            assert request.url.path.endswith(f"{fixture['mint']}/score")
            calls.append("creator")
            return httpx.Response(200, json=fixture["creator"])
        assert request.url.host == "api.mainnet-beta.solana.com"
        body = json.loads(request.content)
        method = body["method"]
        calls.append(method)
        if method == "getProgramAccounts":
            assert body["params"][1]["filters"][1]["memcmp"]["bytes"] == fixture["mint"]
        if method == "getSignaturesForAddress":
            assert body["params"][0] == fixture["creator"]["creator"]
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": fixture[method]})

    return respond


def test_public_snapshot_retries_aggregates_and_caches(
    fixture_json: FixtureReader, monkeypatch: pytest.MonkeyPatch
) -> None:
    fixture = fixture_json("public_responses")
    calls: list[str] = []
    delays: list[float] = []
    monkeypatch.setattr(provider.time, "time", lambda: 2_000_000_000)
    monkeypatch.setattr(provider.time, "sleep", delays.append)

    with httpx.Client(
        transport=httpx.MockTransport(handler(fixture, calls, rate_limit=True))
    ) as client:
        source = provider.PublicProvider(client)
        monkeypatch.setattr(provider, "_default_provider", lambda: source)
        snapshot = provider.fetch(fixture["mint"])
        assert provider.fetch(fixture["mint"]) is snapshot

    assert calls == [
        "getAccountInfo",
        "market",
        "market",
        "getProgramAccounts",
        "creator",
        "getSignaturesForAddress",
    ]
    assert delays == [0.25]
    assert snapshot.top10_share == pytest.approx(0.84)
    assert snapshot.deployer_age_hours == 100
    assert snapshot.liquidity_usd == 40_000
    assert snapshot.volume_24h_usd == 8_000
    assert snapshot.has_social
    assert snapshot.active_authorities == ()
    assert snapshot.notes == ()


def test_partial_holder_data_cannot_pass(fixture_json: FixtureReader) -> None:
    fixture = fixture_json("public_responses")
    fixture["getProgramAccounts"].pop()
    fixture["getAccountInfo"]["value"]["data"]["parsed"]["info"].pop("freezeAuthority")

    with httpx.Client(transport=httpx.MockTransport(handler(fixture, []))) as client:
        snapshot = provider.PublicProvider(client).fetch(fixture["mint"])

    assert snapshot.top10_share is None
    assert snapshot.active_authorities is None
    assert any("supply" in note for note in snapshot.notes)
    assert snapshot.liquidity_usd == 40_000


@pytest.mark.parametrize("address", ["bad", "2" * 32, "1" * 33, "O" * 42, "z" * 44])
def test_wrong_address_format(address: str) -> None:
    assert not provider.is_address(address)


def test_non_mint_fails_clearly(fixture_json: FixtureReader) -> None:
    fixture = fixture_json("public_responses")
    fixture["getAccountInfo"]["value"] = None
    calls: list[str] = []

    with httpx.Client(transport=httpx.MockTransport(handler(fixture, calls))) as client:
        with pytest.raises(provider.ProviderError, match="not a supported SPL token mint"):
            provider.PublicProvider(client).fetch(fixture["mint"])

    assert calls == ["getAccountInfo"]
