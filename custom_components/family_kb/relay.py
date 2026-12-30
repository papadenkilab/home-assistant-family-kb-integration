"""Relay core for the Family KB integration.

Pure logic with no Home Assistant imports so it can be unit tested
standalone. The HTTP view in __init__.py is a thin wrapper around
handle_relay().
"""

from __future__ import annotations

import json
from typing import Any, Awaitable, Callable

from .const import ALLOWED_OPS, INTEGRATION_VERSION, MAX_BODY_BYTES

# client(url, headers, body_bytes) -> (status, body_bytes)
UpstreamClient = Callable[[str, dict[str, str], bytes], Awaitable[tuple[int, bytes]]]


def _error(status: int, message: str) -> tuple[int, bytes]:
    return status, json.dumps({"error": message}, ensure_ascii=False).encode()


def resolve_actor(actors: list[dict[str, Any]], ha_user_id: str | None) -> dict | None:
    """Return the actor mapping for a Home Assistant user id, if any."""
    if not ha_user_id:
        return None
    for actor in actors or []:
        if actor.get("ha_user_id") == ha_user_id:
            return actor
    return None


def upstream_request(
    addon_url: str, op: str, kb_key: str, body: bytes
) -> tuple[str, dict[str, str], bytes]:
    """Build the upstream request.

    Only the actor's Family KB key is sent. The caller's Home Assistant
    token is never forwarded to the add-on.
    """
    url = addon_url.rstrip("/") + "/api/" + op
    headers = {
        "Authorization": f"Bearer {kb_key}",
        "Content-Type": "application/json",
    }
    return url, headers, body


async def handle_relay(
    *,
    op: str,
    ha_user_id: str | None,
    body: bytes,
    addon_url: str,
    actors: list[dict[str, Any]],
    client: UpstreamClient,
) -> tuple[int, bytes]:
    """Validate and relay one operation. Returns (status, json_bytes)."""
    if op not in ALLOWED_OPS:
        return _error(404, f"404: operation not relayed: {op}")
    actor = resolve_actor(actors, ha_user_id)
    if actor is None:
        return _error(
            403, "403: this Home Assistant user is not mapped to a Family KB actor"
        )
    if len(body) > MAX_BODY_BYTES:
        return _error(413, "413: request body too large")
    if body:
        try:
            parsed = json.loads(body)
        except ValueError:
            return _error(400, "400: request body must be JSON")
        if not isinstance(parsed, dict):
            return _error(400, "400: request body must be a JSON object")
    else:
        body = b"{}"
    url, headers, payload = upstream_request(
        addon_url, op, actor.get("kb_key", ""), body
    )
    try:
        status, response_body = await client(url, headers, payload)
    except Exception as e:  # noqa: BLE001 - only connection failures are 502;
        # upstream HTTP errors (400 etc.) pass through above untouched.
        return _error(502, f"502: Family KB add-on unreachable ({type(e).__name__})")
    if not response_body:
        response_body = b"{}"
    if op == "kb_status" and status == 200:
        # Let clients check whether the running integration is current.
        try:
            parsed = json.loads(response_body)
        except ValueError:
            parsed = None
        if isinstance(parsed, dict):
            parsed["integration_version"] = INTEGRATION_VERSION
            response_body = json.dumps(parsed, ensure_ascii=False).encode()
    return status, response_body
