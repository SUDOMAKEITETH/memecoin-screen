"""Fetch a Solana mint and its screening signals from keyless public services."""

import atexit
import base64
import binascii
import json
import math
import time
from collections import Counter, OrderedDict
from dataclasses import dataclass
from functools import cache
from heapq import nlargest
from typing import Any
from urllib.parse import urlsplit

import httpx

RPC_URL = "https://api.mainnet-beta.solana.com"
DEX_URL = "https://api.dexscreener.com/token-pairs/v1/solana"
CREATOR_URL = "https://api.rugcheck.xyz/v1/tokens"
TOKEN_PROGRAM = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
TOKEN_2022_PROGRAM = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"
BASE58 = {
    char: i for i, char in enumerate("123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz")
}
MAX_RESPONSE_BYTES = 32 * 1024 * 1024
CACHE_SECONDS = 60
CACHE_SIZE = 64


class ProviderError(RuntimeError):
    """A public service failed or an address could not be verified as a mint."""


@dataclass(frozen=True, slots=True)
class TokenData:
    """A snapshot of market and mint data, preserving unknown signals."""

    token: str
    liquidity_usd: float | None = None
    top10_share: float | None = None
    deployer_age_hours: float | None = None
    has_social: bool = False
    volume_24h_usd: float | None = None
    active_authorities: tuple[str, ...] | None = None
    notes: tuple[str, ...] = ()


def is_address(address: str) -> bool:
    """Return whether a Base58 string decodes to a 32-byte Solana public key."""
    if not 32 <= len(address) <= 44 or any(char not in BASE58 for char in address):
        return False
    value = 0
    for char in address:
        value = value * 58 + BASE58[char]
    leading_zeroes = len(address) - len(address.lstrip("1"))
    return leading_zeroes + (value.bit_length() + 7) // 8 == 32


def _object(value: object) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _nonnegative(value: object) -> float | None:
    try:
        if type(value) in (int, float) and math.isfinite(value) and value >= 0:
            return float(value)
    except OverflowError:
        pass
    return None


def _has_social(pair: dict[str, Any]) -> bool:
    socials = _object(pair.get("info")).get("socials")
    if not isinstance(socials, list):
        return False
    for item in socials:
        entry = _object(item)
        platform = entry.get("platform", entry.get("type"))
        handle = entry.get("handle")
        if all(isinstance(part, str) and part.strip() for part in (platform, handle)):
            return True
        url = entry.get("url")
        if isinstance(url, str):
            try:
                parsed = urlsplit(url)
                if parsed.scheme == "https" and parsed.hostname:
                    return True
            except ValueError:
                pass
    return False


class PublicProvider:
    """Reuse one HTTP client and cache successful token snapshots for one minute."""

    def __init__(self, client: httpx.Client) -> None:
        self._client = client
        self._cache: OrderedDict[str, tuple[float, TokenData]] = OrderedDict()

    def fetch(self, token: str) -> TokenData:
        """Return a snapshot, rejecting invalid mints and retaining partial results."""
        if not is_address(token):
            raise ProviderError("Invalid Solana address")
        cached = self._cache.pop(token, None)
        if cached is not None and time.monotonic() - cached[0] < CACHE_SECONDS:
            self._cache[token] = cached
            return cached[1]

        snapshot = self._fetch_uncached(token)
        if not snapshot.notes:
            self._cache[token] = (time.monotonic(), snapshot)
            if len(self._cache) > CACHE_SIZE:
                self._cache.popitem(last=False)
        return snapshot

    def _fetch_uncached(self, token: str) -> TokenData:
        result = _object(self._rpc("getAccountInfo", [token, {"encoding": "jsonParsed"}]))
        account = _object(result.get("value"))
        program = account.get("owner")
        parsed = _object(_object(account.get("data")).get("parsed"))
        if program not in (TOKEN_PROGRAM, TOKEN_2022_PROGRAM) or parsed.get("type") != "mint":
            raise ProviderError("Address is not a supported SPL token mint")
        info = _object(parsed.get("info"))
        if not info:
            raise ProviderError("Solana RPC did not return parsed mint details")

        notes: list[str] = []
        depth, volume, social = None, None, False
        try:
            depth, volume, social = self._market(token)
        except ProviderError as exc:
            notes.append(str(exc))

        share = age = None
        try:
            share = self._holder_share(token, program, info.get("supply"))
        except ProviderError as exc:
            notes.append(str(exc))

        try:
            age = self._deployer_age(token)
        except ProviderError as exc:
            notes.append(str(exc))

        fields = ("mintAuthority", "freezeAuthority")
        authorities = None
        if all(key in info and (info[key] is None or isinstance(info[key], str)) for key in fields):
            authorities = tuple(
                label
                for key, label in zip(fields, ("mint", "freeze"), strict=True)
                if info[key] is not None
            )
        return TokenData(
            token=token,
            liquidity_usd=depth,
            top10_share=share,
            deployer_age_hours=age,
            has_social=social,
            volume_24h_usd=volume,
            active_authorities=authorities,
            notes=tuple(notes),
        )

    def _market(self, token: str) -> tuple[float | None, float | None, bool]:
        pairs = self._request("DEX Screener", f"{DEX_URL}/{token}")
        if not isinstance(pairs, list):
            raise ProviderError("DEX Screener did not return a pair list")
        matching = [
            pair
            for pair in map(_object, pairs)
            if pair.get("chainId") == "solana"
            and _object(pair.get("baseToken")).get("address") == token
        ]
        deepest = max(
            matching,
            key=lambda pair: _nonnegative(_object(pair.get("liquidity")).get("usd")) or 0,
            default={},
        )
        return (
            _nonnegative(_object(deepest.get("liquidity")).get("usd")),
            _nonnegative(_object(deepest.get("volume")).get("h24")),
            any(map(_has_social, matching)),
        )

    def _holder_share(self, token: str, program: str, supply_text: object) -> float:
        if not (
            isinstance(supply_text, str)
            and 1 <= len(supply_text) <= 20
            and supply_text.isascii()
            and supply_text.isdecimal()
            and int(supply_text) > 0
        ):
            raise ProviderError("Solana RPC did not report a positive mint supply")
        supply = int(supply_text)
        account_filter = {"dataSize": 165} if program == TOKEN_PROGRAM else "tokenAccountState"
        result = self._rpc(
            "getProgramAccounts",
            [
                program,
                {
                    "encoding": "base64",
                    "dataSlice": {"offset": 32, "length": 40},
                    "filters": [account_filter, {"memcmp": {"offset": 0, "bytes": token}}],
                },
            ],
        )
        if not isinstance(result, list):
            raise ProviderError("Solana RPC did not return a holder account list")
        balances: Counter[bytes] = Counter()
        account_keys: set[str] = set()
        for row in map(_object, result):
            account = _object(row.get("account"))
            encoded = account.get("data")
            key = row.get("pubkey")
            if (
                account.get("owner") != program
                or not isinstance(key, str)
                or key in account_keys
                or not isinstance(encoded, list)
                or len(encoded) != 2
                or not isinstance(encoded[0], str)
                or encoded[1] != "base64"
            ):
                raise ProviderError("Solana RPC returned an invalid holder account")
            try:
                record = base64.b64decode(encoded[0], validate=True)
            except (ValueError, binascii.Error) as exc:
                raise ProviderError("Solana RPC returned invalid holder data") from exc
            if len(record) != 40:
                raise ProviderError("Solana RPC returned an incomplete holder account")
            account_keys.add(key)
            amount = int.from_bytes(record[32:], "little")
            if amount:
                balances[record[:32]] += amount
        if balances.total() != supply:
            raise ProviderError("Holder balances did not reconcile with the mint supply")
        return sum(nlargest(10, balances.values())) / supply

    def _deployer_age(self, token: str) -> float:
        report = _object(self._request("RugCheck", f"{CREATOR_URL}/{token}/score"))
        creator = report.get("creator")
        if not isinstance(creator, str) or not is_address(creator) or creator == "1" * 32:
            raise ProviderError("RugCheck did not identify the mint creator")
        now = time.time()
        oldest: float | None = None
        options: dict[str, str | int] = {"limit": 1_000}
        for _ in range(3):
            page = self._rpc("getSignaturesForAddress", [creator, options])
            if not isinstance(page, list):
                raise ProviderError("Solana RPC did not return creator history")
            for item in map(_object, page):
                timestamp = _nonnegative(item.get("blockTime"))
                if timestamp and timestamp <= now and "err" in item and item["err"] is None:
                    oldest = timestamp if oldest is None else min(oldest, timestamp)
            if len(page) < 1_000:
                break
            before = _object(page[-1]).get("signature")
            if not isinstance(before, str) or not before or before == options.get("before"):
                break
            options["before"] = before
        if oldest is None:
            raise ProviderError("No dated, successful transaction found for the creator")
        return (now - oldest) / 3_600

    def _rpc(self, method: str, params: list[Any]) -> Any:
        payload = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
        source = f"Solana RPC ({method})"
        data = _object(self._request(source, RPC_URL, payload))
        if "result" not in data or data.get("error") is not None:
            code = _object(data.get("error")).get("code")
            detail = f" (code {code})" if type(code) is int else ""
            raise ProviderError(f"{source} did not return a result{detail}")
        return data["result"]

    def _request(self, source: str, url: str, payload: dict[str, Any] | None = None) -> Any:
        delay = 0.25
        for attempt in range(3):
            try:
                with self._client.stream("POST" if payload else "GET", url, json=payload) as resp:
                    if resp.is_success:
                        body = bytearray()
                        for chunk in resp.iter_bytes(chunk_size=65_536):
                            body.extend(chunk)
                            if len(body) > MAX_RESPONSE_BYTES:
                                raise ProviderError(f"{source} exceeded the 32 MiB response limit")
                        try:
                            return json.loads(body)
                        except (ValueError, RecursionError) as exc:
                            raise ProviderError(f"{source} returned invalid JSON") from exc
                    status = resp.status_code
                    message = f"{source} returned HTTP {status}"
                    if status not in (408, 429) and status < 500:
                        raise ProviderError(message)
                    retry_after = resp.headers.get("Retry-After", "")
                    if len(retry_after) <= 4 and retry_after.isascii() and retry_after.isdigit():
                        delay = max(delay, min(int(retry_after), 5))
            except httpx.TransportError as exc:
                message = f"{source} request failed ({type(exc).__name__})"
            if attempt < 2:
                time.sleep(delay)
                delay = min(delay * 2, 5)
        raise ProviderError(message)


@cache
def _default_provider() -> PublicProvider:
    client = httpx.Client(
        timeout=httpx.Timeout(12, connect=4), headers={"Accept": "application/json"}
    )
    atexit.register(client.close)
    return PublicProvider(client)


def fetch(token: str) -> TokenData:
    """Fetch a Solana mint using the shared HTTP client and snapshot cache."""
    return _default_provider().fetch(token)
