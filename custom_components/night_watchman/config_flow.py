"""Config flow for Night Watchman."""

from __future__ import annotations

import re
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.data_entry_flow import section
from homeassistant.helpers import selector

from .const import (
    AWAY_ALARM_MODES,
    CONF_ACTIVITY_DOORS,
    CONF_ACTIVITY_LIGHTS,
    CONF_ACTIVITY_MOTION,
    CONF_ADDITIONAL_DEVICES,
    CONF_AWAY_ALARM,
    CONF_AWAY_ALARM_MODE,
    CONF_AWAY_ENABLED,
    CONF_AWAY_PEOPLE,
    CONF_DOORS_TO_LOCK,
    CONF_END,
    CONF_INCLUDE_ACTIVITY_LIGHTS,
    CONF_INTERVAL,
    CONF_KEEP_ON_LIGHTS,
    CONF_LEAVE_ON_WHEN_AWAY,
    CONF_MONITOR_ALL,
    CONF_NIGHT_ALARM,
    CONF_NIGHT_ARM,
    CONF_NIGHT_ARM_MODE,
    CONF_NOTIFY_SERVICE,
    CONF_PRESENCE_SIMULATION,
    CONF_QUIET_MINUTES,
    CONF_START,
    CONF_TURN_OFF_ADDITIONAL_DEVICES,
    CONF_TURN_OFF_AT_NIGHT,
    DEFAULT_AWAY_ALARM_MODE,
    DEFAULT_NIGHT_ARM_MODE,
    DOMAIN,
    LEGACY_AWAY_KEEP_ON_LIGHTS,
    LEGACY_INCLUDE_HOME_MODE_ONLY_LIGHTS,
    LEGACY_INCLUDE_MONITORED_DEVICES,
    LEGACY_TURN_OFF_ENTITIES,
    LOCK_SLOTS,
    NIGHT_ARM_MODES,
)

_NOTIFY_SERVICE = re.compile(r"[a-z0-9_]+")


def _slot_default(defaults: dict[str, Any], key: str) -> str | None:
    section = defaults.get(CONF_DOORS_TO_LOCK)
    if isinstance(section, dict):
        nested = section.get(key)
        if isinstance(nested, str) and nested:
            return nested
    value = defaults.get(key)
    return value if isinstance(value, str) and value else None


def _lock_slot_fields(defaults: dict[str, Any]) -> dict[Any, Any]:
    """Optional lock and contact pairs. A door is locked only when its contact is closed."""
    fields: dict[Any, Any] = {}
    for slot in range(1, LOCK_SLOTS + 1):
        lock_key = f"lock_entity_{slot}"
        contact_key = f"contact_entity_{slot}"
        lock_default = _slot_default(defaults, lock_key)
        contact_default = _slot_default(defaults, contact_key)
        lock_field = vol.Optional(lock_key, default=lock_default) if lock_default else vol.Optional(lock_key)
        contact_field = (
            vol.Optional(contact_key, default=contact_default) if contact_default else vol.Optional(contact_key)
        )
        fields[lock_field] = selector.EntitySelector(selector.EntitySelectorConfig(domain="lock"))
        fields[contact_field] = selector.EntitySelector(
            selector.EntitySelectorConfig(domain="binary_sensor")
        )
    return fields


def _schedule_schema(defaults: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_START, default=defaults.get(CONF_START, "01:00:00")): selector.TimeSelector(),
            vol.Required(CONF_END, default=defaults.get(CONF_END, "05:00:00")): selector.TimeSelector(),
            vol.Required(CONF_INTERVAL, default=defaults.get(CONF_INTERVAL, 60)): selector.NumberSelector(
                selector.NumberSelectorConfig(min=15, max=180, step=15, mode="box", unit_of_measurement="min")
            ),
            vol.Required(
                CONF_QUIET_MINUTES, default=defaults.get(CONF_QUIET_MINUTES, 45)
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=5, max=180, step=5, mode="box", unit_of_measurement="min")
            ),
            vol.Required(
                CONF_NOTIFY_SERVICE, default=defaults.get(CONF_NOTIFY_SERVICE, "phones_group")
            ): selector.TextSelector(),
            vol.Optional(
                CONF_ACTIVITY_LIGHTS, default=defaults.get(CONF_ACTIVITY_LIGHTS, [])
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="light", multiple=True)
            ),
            vol.Required(
                CONF_INCLUDE_ACTIVITY_LIGHTS,
                default=defaults.get(CONF_INCLUDE_ACTIVITY_LIGHTS, True),
            ): selector.BooleanSelector(),
            vol.Optional(
                CONF_KEEP_ON_LIGHTS, default=defaults.get(CONF_KEEP_ON_LIGHTS, [])
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="light", multiple=True)
            ),
            vol.Required(
                CONF_TURN_OFF_AT_NIGHT,
                default=_bool_default(
                    defaults,
                    CONF_TURN_OFF_AT_NIGHT,
                    LEGACY_INCLUDE_HOME_MODE_ONLY_LIGHTS,
                ),
            ): selector.BooleanSelector(),
            vol.Optional(
                CONF_ADDITIONAL_DEVICES, default=_monitored_devices_default(defaults)
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="switch", multiple=True)
            ),
            vol.Required(
                CONF_TURN_OFF_ADDITIONAL_DEVICES,
                default=_bool_default(
                    defaults,
                    CONF_TURN_OFF_ADDITIONAL_DEVICES,
                    LEGACY_INCLUDE_MONITORED_DEVICES,
                ),
            ): selector.BooleanSelector(),
            vol.Optional(
                CONF_ACTIVITY_MOTION, default=defaults.get(CONF_ACTIVITY_MOTION, [])
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(
                    domain="binary_sensor", device_class="motion", multiple=True
                )
            ),
            vol.Optional(
                CONF_ACTIVITY_DOORS, default=defaults.get(CONF_ACTIVITY_DOORS, [])
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(
                    domain="binary_sensor",
                    device_class=["door", "garage_door", "opening", "window"],
                    multiple=True,
                )
            ),
            vol.Required(CONF_DOORS_TO_LOCK): section(
                vol.Schema(_lock_slot_fields(defaults)),
                {"collapsed": False},
            ),
            vol.Required(CONF_NIGHT_ALARM): section(
                vol.Schema(_night_fields(defaults)),
                {"collapsed": False},
            ),
            vol.Required("when_everyone_away"): section(
                vol.Schema(_away_fields(defaults)),
                {"collapsed": False},
            ),
        }
    )


def _nested_away(defaults: dict[str, Any]) -> dict[str, Any]:
    nested = defaults.get("when_everyone_away")
    return nested if isinstance(nested, dict) else {}


def _first_present(defaults: dict[str, Any], *keys: str, default: Any = None) -> Any:
    nested = _nested_away(defaults)
    for key in keys:
        if key in defaults:
            return defaults.get(key)
        if key in nested:
            return nested.get(key)
    return default


def _bool_default(
    defaults: dict[str, Any], *keys: str, fallback: bool = True
) -> bool:
    value = _first_present(defaults, *keys, default=fallback)
    return bool(value)


def _home_mode_only_default(defaults: dict[str, Any]) -> list[str]:
    value = _first_present(
        defaults, CONF_LEAVE_ON_WHEN_AWAY, LEGACY_AWAY_KEEP_ON_LIGHTS, default=[]
    )
    return value if isinstance(value, list) else []


def _monitored_devices_default(defaults: dict[str, Any]) -> list[str]:
    """Keep switches only. Older installs may still have lights in this list."""
    value = _first_present(
        defaults, CONF_ADDITIONAL_DEVICES, LEGACY_TURN_OFF_ENTITIES, default=[]
    )
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str) and item.startswith("switch.")]


def _away_fields(defaults: dict[str, Any]) -> dict[Any, Any]:
    """Optional away path: people who must leave, alarm, and Presence Simulation handoff."""
    nested = defaults.get("when_everyone_away") if isinstance(defaults.get("when_everyone_away"), dict) else {}
    enabled_default = nested.get(CONF_AWAY_ENABLED, defaults.get(CONF_AWAY_ENABLED, False))
    people_default = nested.get(CONF_AWAY_PEOPLE, defaults.get(CONF_AWAY_PEOPLE, []))
    presence_default = nested.get(CONF_PRESENCE_SIMULATION, defaults.get(CONF_PRESENCE_SIMULATION))
    alarm_default = nested.get(CONF_AWAY_ALARM, defaults.get(CONF_AWAY_ALARM))
    mode_default = nested.get(CONF_AWAY_ALARM_MODE, defaults.get(CONF_AWAY_ALARM_MODE, DEFAULT_AWAY_ALARM_MODE))
    if mode_default not in AWAY_ALARM_MODES:
        mode_default = DEFAULT_AWAY_ALARM_MODE
    presence_field = (
        vol.Optional(CONF_PRESENCE_SIMULATION, default=presence_default)
        if isinstance(presence_default, str) and presence_default
        else vol.Optional(CONF_PRESENCE_SIMULATION)
    )
    alarm_field = (
        vol.Optional(CONF_AWAY_ALARM, default=alarm_default)
        if isinstance(alarm_default, str) and alarm_default
        else vol.Optional(CONF_AWAY_ALARM)
    )
    return {
        vol.Required(CONF_AWAY_ENABLED, default=bool(enabled_default)): selector.BooleanSelector(),
        vol.Optional(CONF_AWAY_PEOPLE, default=people_default or []): selector.EntitySelector(
            selector.EntitySelectorConfig(domain="person", multiple=True)
        ),
        vol.Optional(
            CONF_LEAVE_ON_WHEN_AWAY,
            default=_home_mode_only_default(defaults),
        ): selector.EntitySelector(
            selector.EntitySelectorConfig(domain="light", multiple=True)
        ),
        alarm_field: selector.EntitySelector(
            selector.EntitySelectorConfig(domain="alarm_control_panel")
        ),
        vol.Required(CONF_AWAY_ALARM_MODE, default=mode_default): selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=list(AWAY_ALARM_MODES),
                mode=selector.SelectSelectorMode.DROPDOWN,
                translation_key=CONF_AWAY_ALARM_MODE,
            )
        ),
        presence_field: selector.EntitySelector(selector.EntitySelectorConfig(domain="switch")),
    }


def _night_values(data: dict[str, Any]) -> tuple[bool, str]:
    nested = data.get(CONF_NIGHT_ALARM) if isinstance(data.get(CONF_NIGHT_ALARM), dict) else {}
    enabled = bool(nested.get(CONF_NIGHT_ARM, data.get(CONF_NIGHT_ARM, False)))
    mode = nested.get(CONF_NIGHT_ARM_MODE, data.get(CONF_NIGHT_ARM_MODE, DEFAULT_NIGHT_ARM_MODE))
    return enabled, mode if mode in NIGHT_ARM_MODES else DEFAULT_NIGHT_ARM_MODE


def _night_fields(defaults: dict[str, Any]) -> dict[Any, Any]:
    """Optional night arm: the Alarm Panel (chosen under When Everyone Is Away) once the house is still."""
    enabled, mode = _night_values(defaults)
    return {
        vol.Required(CONF_NIGHT_ARM, default=enabled): selector.BooleanSelector(),
        vol.Required(CONF_NIGHT_ARM_MODE, default=mode): selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=list(NIGHT_ARM_MODES),
                mode=selector.SelectSelectorMode.DROPDOWN,
                translation_key=CONF_NIGHT_ARM_MODE,
            )
        ),
    }


def _clean_notify(value: Any) -> str | None:
    """Accept one service or a comma-separated list. Store a cleaned list string."""
    if not isinstance(value, str):
        return None
    names: list[str] = []
    for part in value.split(","):
        name = part.strip().removeprefix("notify.").strip()
        if not name:
            continue
        if not _NOTIFY_SERVICE.fullmatch(name):
            return None
        if name not in names:
            names.append(name)
    return ", ".join(names) if names else None


def _normalize_submission(user_input: dict[str, Any]) -> dict[str, Any]:
    """Store lock pairs in one place and never fall back to monitoring every device."""
    data = dict(user_input)
    section = data.get(CONF_DOORS_TO_LOCK)
    if not isinstance(section, dict):
        section = {}
    stored_section: dict[str, str | None] = {}
    for slot in range(1, LOCK_SLOTS + 1):
        for key in (f"lock_entity_{slot}", f"contact_entity_{slot}"):
            value = section.get(key) or data.get(key)
            stored = value if isinstance(value, str) and value else None
            stored_section[key] = stored
            data[key] = stored
    away = data.get("when_everyone_away")
    if not isinstance(away, dict):
        away = {}
    enabled = bool(away.get(CONF_AWAY_ENABLED, data.get(CONF_AWAY_ENABLED, False)))
    people = away.get(CONF_AWAY_PEOPLE, data.get(CONF_AWAY_PEOPLE, []))
    if not isinstance(people, list):
        people = []
    keep_away = away.get(
        CONF_LEAVE_ON_WHEN_AWAY,
        data.get(
            CONF_LEAVE_ON_WHEN_AWAY,
            data.get(
                LEGACY_AWAY_KEEP_ON_LIGHTS,
                away.get(LEGACY_AWAY_KEEP_ON_LIGHTS, []),
            ),
        ),
    )
    if not isinstance(keep_away, list):
        keep_away = []
    devices = data.get(
        CONF_ADDITIONAL_DEVICES, data.get(LEGACY_TURN_OFF_ENTITIES, [])
    )
    if not isinstance(devices, list):
        devices = []
    presence = away.get(CONF_PRESENCE_SIMULATION) or data.get(CONF_PRESENCE_SIMULATION)
    presence = presence if isinstance(presence, str) and presence.startswith("switch.") else None
    alarm = away.get(CONF_AWAY_ALARM) or data.get(CONF_AWAY_ALARM)
    alarm = alarm if isinstance(alarm, str) and alarm.startswith("alarm_control_panel.") else None
    mode = away.get(CONF_AWAY_ALARM_MODE, data.get(CONF_AWAY_ALARM_MODE, DEFAULT_AWAY_ALARM_MODE))
    mode = mode if mode in AWAY_ALARM_MODES else DEFAULT_AWAY_ALARM_MODE
    data[CONF_AWAY_ENABLED] = enabled
    data[CONF_AWAY_PEOPLE] = [item for item in people if isinstance(item, str) and item]
    data[CONF_LEAVE_ON_WHEN_AWAY] = [
        item for item in keep_away if isinstance(item, str) and item.startswith("light.")
    ]
    data[CONF_ADDITIONAL_DEVICES] = [
        item for item in devices if isinstance(item, str) and item.startswith("switch.")
    ]
    if CONF_TURN_OFF_AT_NIGHT not in data and LEGACY_INCLUDE_HOME_MODE_ONLY_LIGHTS in data:
        data[CONF_TURN_OFF_AT_NIGHT] = bool(data[LEGACY_INCLUDE_HOME_MODE_ONLY_LIGHTS])
    if (
        CONF_TURN_OFF_ADDITIONAL_DEVICES not in data
        and LEGACY_INCLUDE_MONITORED_DEVICES in data
    ):
        data[CONF_TURN_OFF_ADDITIONAL_DEVICES] = bool(
            data[LEGACY_INCLUDE_MONITORED_DEVICES]
        )
    for legacy in (
        LEGACY_AWAY_KEEP_ON_LIGHTS,
        LEGACY_INCLUDE_HOME_MODE_ONLY_LIGHTS,
        LEGACY_TURN_OFF_ENTITIES,
        LEGACY_INCLUDE_MONITORED_DEVICES,
    ):
        data.pop(legacy, None)
    data[CONF_PRESENCE_SIMULATION] = presence
    data[CONF_AWAY_ALARM] = alarm
    data[CONF_AWAY_ALARM_MODE] = mode
    data["when_everyone_away"] = {
        CONF_AWAY_ENABLED: enabled,
        CONF_AWAY_PEOPLE: data[CONF_AWAY_PEOPLE],
        CONF_LEAVE_ON_WHEN_AWAY: data[CONF_LEAVE_ON_WHEN_AWAY],
        CONF_AWAY_ALARM: alarm,
        CONF_AWAY_ALARM_MODE: mode,
        CONF_PRESENCE_SIMULATION: presence,
    }
    night_enabled, night_mode = _night_values(data)
    data[CONF_NIGHT_ARM] = night_enabled
    data[CONF_NIGHT_ARM_MODE] = night_mode
    data[CONF_NIGHT_ALARM] = {CONF_NIGHT_ARM: night_enabled, CONF_NIGHT_ARM_MODE: night_mode}
    service = _clean_notify(data.get(CONF_NOTIFY_SERVICE))
    data[CONF_NOTIFY_SERVICE] = service or "phones_group"
    data[CONF_DOORS_TO_LOCK] = stored_section
    data[CONF_MONITOR_ALL] = False
    return data


class NightWatchmanConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the Night Watchman config flow."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Create the entry."""
        errors: dict[str, str] = {}
        if user_input is not None:
            if _clean_notify(user_input.get(CONF_NOTIFY_SERVICE)) is None:
                errors[CONF_NOTIFY_SERVICE] = "invalid_notify_service"
            else:
                await self.async_set_unique_id(DOMAIN)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title="Night Watchman", data=_normalize_submission(user_input))
        return self.async_show_form(
            step_id="user",
            data_schema=_schedule_schema(user_input or {}),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return NightWatchmanOptionsFlow()

class NightWatchmanOptionsFlow(OptionsFlow):
    """Edit schedule, activity devices, and lights to turn off."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Edit the main settings."""
        errors: dict[str, str] = {}
        current = {**self.config_entry.data, **self.config_entry.options}
        if user_input is not None:
            if _clean_notify(user_input.get(CONF_NOTIFY_SERVICE)) is None:
                errors[CONF_NOTIFY_SERVICE] = "invalid_notify_service"
                current = {**current, **user_input}
            else:
                return self.async_create_entry(data=_normalize_submission(user_input))
        return self.async_show_form(
            step_id="init",
            data_schema=_schedule_schema(current),
            errors=errors,
        )
