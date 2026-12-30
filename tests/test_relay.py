"""Relay core tests (no Home Assistant required)."""

import asyncio
import json
import os
import sys
import types

# Load const/relay as a package without importing the HA-dependent
# __init__.py.
ROOT = os.path.join(os.path.dirname(__file__), "..", "custom_components")
pkg = types.ModuleType("family_kb")
pkg.__path__ = [os.path.join(ROOT, "family_kb")]
sys.modules["family_kb"] = pkg

from family_kb.const import ALLOWED_OPS, MAX_BODY_BYTES  # noqa: E402
from family_kb.relay import handle_relay, resolve_actor, upstream_request  # noqa: E402

ACTORS = [
    {"ha_user_id": "user-a", "codename": "agent-a", "kb_key": "kb_test_a"},
    {"ha_user_id": "user-b", "codename": "agent-b", "kb_key": "kb_test_b"},
]
ADDON = "http://127.0.0.1:8768"


def run(coro):
    return asyncio.get_event_loop_policy().new_event_loop().run_until_complete(coro)


class FakeClient:
    def __init__(self, status=200, body=b'{"ok": true}'):
        self.status = status
        self.body = body
        self.calls = []

    async def __call__(self, url, headers, payload):
        self.calls.append((url, headers, payload))
        return self.status, self.body


def relay(op="kb_search", user="user-a", body=b'{"query": "x"}', client=None):
    client = client or FakeClient()
    status, resp = run(
        handle_relay(
            op=op,
            ha_user_id=user,
            body=body,
            addon_url=ADDON,
            actors=ACTORS,
            client=client,
        )
    )
    return status, resp, client


def test_allowlist_ops():
    assert len(ALLOWED_OPS) == 17
    assert {"kb_attach", "kb_attachments", "kb_fetch"} <= ALLOWED_OPS
    # approval substitution is relayed; the add-on enforces kb:approve
    assert {"kb_proposals_pending", "kb_approve", "kb_reject",
            "kb_deprecate"} <= ALLOWED_OPS
    assert "kb_attachment_delete" not in ALLOWED_OPS
    # permission changes are never relayed (Ingress admin only)
    assert "kb_set_key_scopes" not in ALLOWED_OPS
    assert "kb_set_actor_status" not in ALLOWED_OPS
    assert not any(op.startswith("kb_sync_") for op in ALLOWED_OPS)


def test_relay_success_and_key_selection():
    status, resp, client = relay()
    assert status == 200
    assert json.loads(resp) == {"ok": True}
    url, headers, payload = client.calls[0]
    assert url == "http://127.0.0.1:8768/api/kb_search"
    assert headers["Authorization"] == "Bearer kb_test_a"
    assert payload == b'{"query": "x"}'
    # Second actor gets its own key.
    _, _, client_b = relay(user="user-b")
    assert client_b.calls[0][1]["Authorization"] == "Bearer kb_test_b"


def test_ha_token_never_forwarded():
    # upstream_request only ever builds headers from the KB key.
    _, headers, _ = upstream_request(ADDON, "kb_status", "kb_test_a", b"{}")
    assert set(headers) == {"Authorization", "Content-Type"}
    assert "ha-token" not in json.dumps(headers)


def test_unmapped_user_403():
    status, resp, client = relay(user="user-unknown")
    assert status == 403
    assert client.calls == []
    status, _, _ = relay(user=None)
    assert status == 403


def test_non_allowlisted_ops_404():
    for op in ("kb_sync_pull", "kb_attachment_delete", "kb_project_delete",
               "kb_set_key_scopes", "kb_set_actor_status", "x"):
        status, _, client = relay(op=op)
        assert status == 404, op
        assert client.calls == []


def test_body_validation():
    assert relay(body=b"not json")[0] == 400
    assert relay(body=b"[1,2]")[0] == 400
    assert relay(body=b"x" * (MAX_BODY_BYTES + 1))[0] == 413
    status, _, client = relay(body=b"")
    assert status == 200
    assert client.calls[0][2] == b"{}"


def test_upstream_status_passthrough():
    # upstream HTTP errors pass through untouched, never become 502
    for code in (400, 403, 404, 409, 500):
        status, resp, _ = relay(
            client=FakeClient(code, b'{"error": "reason here"}'))
        assert status == code
        assert json.loads(resp)["error"] == "reason here"


def test_upstream_failure_502():
    async def boom(url, headers, payload):
        raise ConnectionError("refused")

    status, resp, _ = relay(client=boom)
    assert status == 502
    assert b"ConnectionError" in resp
    assert b"kb_test" not in resp


def test_resolve_actor():
    assert resolve_actor(ACTORS, "user-b")["codename"] == "agent-b"
    assert resolve_actor(ACTORS, "nobody") is None
    assert resolve_actor([], "user-a") is None
    assert resolve_actor(ACTORS, None) is None


def test_status_carries_integration_version():
    from family_kb.const import INTEGRATION_VERSION
    status, resp, _ = relay(op="kb_status",
                            client=FakeClient(200, b'{"version": "1.0.7"}'))
    assert status == 200
    data = json.loads(resp)
    assert data["version"] == "1.0.7"
    assert data["integration_version"] == INTEGRATION_VERSION
    # constant must match manifest.json
    manifest = os.path.join(ROOT, "family_kb", "manifest.json")
    with open(manifest, encoding="utf-8") as f:
        assert json.load(f)["version"] == INTEGRATION_VERSION
    # other ops are passed through untouched
    status, resp, _ = relay(op="kb_search",
                            client=FakeClient(200, b'{"results": []}'))
    assert "integration_version" not in json.loads(resp)


def test_approval_ops_relayed_with_actor_key():
    # kb_approve reaches the add-on with the mapped actor's key; whether
    # it succeeds depends on that key's kb:approve scope (add-on side).
    for op in ("kb_proposals_pending", "kb_approve", "kb_reject"):
        status, _, client = relay(op=op, body=b'{"proposal_id": "p1"}')
        assert status == 200, op
        assert client.calls[0][0].endswith("/api/" + op)
        assert client.calls[0][1]["Authorization"] == "Bearer kb_test_a"
    # a 403 from the add-on (no kb:approve scope) passes through as 403
    status, resp, _ = relay(
        op="kb_approve",
        client=FakeClient(403, b'{"error": "403: scope missing"}'))
    assert status == 403
