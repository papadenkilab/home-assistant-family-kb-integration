"""Config flow for the Family KB integration.

Initial setup: add-on URL plus the first actor mapping
(HA user -> codename + Family KB API key). Further actors are managed
in the options flow. Keys are stored in the config entry (.storage)
and never logged.
"""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.helpers import selector

from .const import (
    CONF_ACTORS,
    CONF_ADDON_URL,
    CONF_CODENAME,
    CONF_HA_USER_ID,
    CONF_KB_KEY,
    DEFAULT_ADDON_URL,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)


async def _user_options(hass) -> list[selector.SelectOptionDict]:
    users = await hass.auth.async_get_users()
    return [
        selector.SelectOptionDict(
            value=user.id, label=user.name or user.id
        )
        for user in users
        if not user.system_generated
    ]


def _actor_schema(options: list[selector.SelectOptionDict]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_HA_USER_ID): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=options, mode=selector.SelectSelectorMode.DROPDOWN
                )
            ),
            vol.Required(CONF_CODENAME): str,
            vol.Required(CONF_KB_KEY): selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
            ),
        }
    )


class FamilyKbConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Family KB."""

    VERSION = 1

    @staticmethod
    def async_get_options_flow(config_entry):
        return FamilyKbOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        if self.hass.config_entries.async_entries(DOMAIN):
            return self.async_abort(reason="single_instance_allowed")
        errors: dict[str, str] = {}
        if user_input is not None:
            codename = (user_input.get(CONF_CODENAME) or "").strip()
            kb_key = (user_input.get(CONF_KB_KEY) or "").strip()
            if not codename or not kb_key:
                errors["base"] = "actor_required"
            if not errors:
                actor = {
                    CONF_HA_USER_ID: user_input[CONF_HA_USER_ID],
                    CONF_CODENAME: codename,
                    CONF_KB_KEY: kb_key,
                }
                return self.async_create_entry(
                    title="Family KB",
                    data={
                        CONF_ADDON_URL: (
                            user_input.get(CONF_ADDON_URL) or DEFAULT_ADDON_URL
                        ).rstrip("/"),
                    },
                    options={CONF_ACTORS: [actor]},
                )
        options = await _user_options(self.hass)
        schema = vol.Schema(
            {
                vol.Optional(CONF_ADDON_URL, default=DEFAULT_ADDON_URL): str,
            }
        ).extend(_actor_schema(options).schema)
        return self.async_show_form(
            step_id="user", data_schema=schema, errors=errors
        )


class FamilyKbOptionsFlow(config_entries.OptionsFlow):
    """Manage the add-on URL and the actor mapping table."""

    @property
    def _actors(self) -> list[dict[str, Any]]:
        return list(self.config_entry.options.get(CONF_ACTORS) or [])

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        return self.async_show_menu(
            step_id="init",
            menu_options=["add_actor", "remove_actor", "addon_url"],
        )

    async def async_step_add_actor(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            codename = (user_input.get(CONF_CODENAME) or "").strip()
            kb_key = (user_input.get(CONF_KB_KEY) or "").strip()
            actors = self._actors
            if any(a[CONF_HA_USER_ID] == user_input[CONF_HA_USER_ID] for a in actors):
                errors["base"] = "user_already_mapped"
            elif not codename or not kb_key:
                errors["base"] = "actor_required"
            if not errors:
                actors.append(
                    {
                        CONF_HA_USER_ID: user_input[CONF_HA_USER_ID],
                        CONF_CODENAME: codename,
                        CONF_KB_KEY: kb_key,
                    }
                )
                return self.async_create_entry(
                    title="", data={**self.config_entry.options, CONF_ACTORS: actors}
                )
        options = await _user_options(self.hass)
        return self.async_show_form(
            step_id="add_actor",
            data_schema=_actor_schema(options),
            errors=errors,
        )

    async def async_step_remove_actor(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        actors = self._actors
        if user_input is not None:
            actors = [
                a for a in actors if a[CONF_HA_USER_ID] != user_input[CONF_HA_USER_ID]
            ]
            return self.async_create_entry(
                title="", data={**self.config_entry.options, CONF_ACTORS: actors}
            )
        options = [
            selector.SelectOptionDict(
                value=a[CONF_HA_USER_ID],
                label=a.get(CONF_CODENAME) or a[CONF_HA_USER_ID],
            )
            for a in actors
        ]
        schema = vol.Schema(
            {
                vol.Required(CONF_HA_USER_ID): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=options, mode=selector.SelectSelectorMode.DROPDOWN
                    )
                )
            }
        )
        return self.async_show_form(step_id="remove_actor", data_schema=schema)

    async def async_step_addon_url(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        current = (
            self.config_entry.options.get(CONF_ADDON_URL)
            or self.config_entry.data.get(CONF_ADDON_URL)
            or DEFAULT_ADDON_URL
        )
        if user_input is not None:
            return self.async_create_entry(
                title="",
                data={
                    **self.config_entry.options,
                    CONF_ADDON_URL: (
                        user_input.get(CONF_ADDON_URL) or DEFAULT_ADDON_URL
                    ).rstrip("/"),
                },
            )
        schema = vol.Schema(
            {vol.Optional(CONF_ADDON_URL, default=current): str}
        )
        return self.async_show_form(step_id="addon_url", data_schema=schema)
