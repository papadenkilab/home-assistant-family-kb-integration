"""Family KB integration: authenticated relay to the Family KB add-on.

Registers POST /api/family_kb/{op} behind Home Assistant authentication.
The calling HA user is mapped to an actor (codename + Family KB API key)
in the integration options; the request is relayed to the add-on with
that actor's key. The HA token itself is never forwarded. Approval
operations are not relayed; they stay in the add-on Ingress UI.
"""

from __future__ import annotations

import logging

import aiohttp
from aiohttp import web

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.http import HomeAssistantView

from .const import (
    CONF_ACTORS,
    CONF_ADDON_URL,
    DEFAULT_ADDON_URL,
    DOMAIN,
    MAX_BODY_BYTES,
    UPSTREAM_TIMEOUT_SECONDS,
)
from .relay import handle_relay

_LOGGER = logging.getLogger(__name__)


def _entry_config(entry: ConfigEntry) -> tuple[str, list[dict]]:
    addon_url = (
        entry.options.get(CONF_ADDON_URL)
        or entry.data.get(CONF_ADDON_URL)
        or DEFAULT_ADDON_URL
    )
    actors = entry.options.get(CONF_ACTORS) or entry.data.get(CONF_ACTORS) or []
    return addon_url, actors


class FamilyKbRelayView(HomeAssistantView):
    """Relay allowlisted Family KB operations for mapped HA users."""

    url = "/api/family_kb/{op}"
    name = "api:family_kb:relay"
    requires_auth = True

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self._hass = hass
        self._entry = entry

    async def post(self, request: web.Request, op: str) -> web.Response:
        user = request.get("hass_user")
        ha_user_id = getattr(user, "id", None)
        # Read at most MAX_BODY_BYTES + 1 so oversize is detected without
        # buffering an unbounded body.
        body = await request.content.read(MAX_BODY_BYTES + 1)
        addon_url, actors = _entry_config(self._entry)
        session = async_get_clientsession(self._hass)

        async def client(url: str, headers: dict, payload: bytes):
            timeout = aiohttp.ClientTimeout(total=UPSTREAM_TIMEOUT_SECONDS)
            async with session.post(
                url, headers=headers, data=payload, timeout=timeout
            ) as response:
                return response.status, await response.read()

        status, response_body = await handle_relay(
            op=op,
            ha_user_id=ha_user_id,
            body=body,
            addon_url=addon_url,
            actors=actors,
            client=client,
        )
        return web.Response(
            status=status,
            body=response_body,
            content_type="application/json",
            charset="utf-8",
        )


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Family KB from a config entry."""
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = entry
    hass.http.register_view(FamilyKbRelayView(hass, entry))
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    return True


async def _async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry.

    The view stays registered (HA views cannot be unregistered); it reads
    the entry options on every request, so option changes take effect
    without re-registering.
    """
    hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    return True
