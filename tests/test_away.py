"""Away round when someone else already armed the alarm."""

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
    async_mock_service,
)

from custom_components.night_watchman.const import (
    CONF_ACTIVITY_LIGHTS,
    CONF_AWAY_ALARM,
    CONF_AWAY_ENABLED,
    CONF_AWAY_PEOPLE,
    CONF_END,
    CONF_INTERVAL,
    CONF_NOTIFY_SERVICE,
    CONF_PRESENCE_SIMULATION,
    CONF_START,
    DOMAIN,
)

ALARM = "alarm_control_panel.house"
LIGHT = "light.kitchen"
PRESENCE = "switch.presence_simulation"
PERSON = "person.someone"


async def test_away_round_runs_when_alarm_already_armed(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, monkeypatch
) -> None:
    # Frozen test time never lets the short confirm sleeps finish; make them instant.
    monkeypatch.setattr("custom_components.night_watchman.actions._LOCK_CONFIRM_DELAY", 0)
    monkeypatch.setattr("custom_components.night_watchman.actions._ALARM_CONFIRM_DELAY", 0)
    freezer.move_to(dt_util.as_local(dt_util.utcnow()).replace(hour=10, minute=0, second=0, microsecond=0))
    hass.states.async_set(ALARM, "disarmed")
    hass.states.async_set(LIGHT, "on")
    hass.states.async_set(PRESENCE, "off")
    hass.states.async_set(PERSON, "home")
    calls: list[str] = []

    async def _light_off(call):
        calls.append("light_off")
        hass.states.async_set(LIGHT, "off")

    async def _presence_on(call):
        calls.append("presence_on")
        hass.states.async_set(PRESENCE, "on")

    async def _arm(call):
        calls.append(call.service)

    hass.services.async_register("light", "turn_off", _light_off)
    for service in ("alarm_arm_away", "alarm_disarm"):
        hass.services.async_register("alarm_control_panel", service, _arm)
    async_mock_service(hass, "notify", "phones_group")

    away = {
        CONF_AWAY_ENABLED: True,
        CONF_AWAY_PEOPLE: [PERSON],
        CONF_AWAY_ALARM: ALARM,
        CONF_PRESENCE_SIMULATION: PRESENCE,
    }
    data = {
        CONF_START: "01:00:00",
        CONF_END: "05:00:00",
        CONF_INTERVAL: 60,
        CONF_NOTIFY_SERVICE: "phones_group",
        CONF_ACTIVITY_LIGHTS: [LIGHT],
        **away,
        "when_everyone_away": away,
    }
    entry = MockConfigEntry(domain=DOMAIN, title="Night Watchman", data=data, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    # Night Watchman's own switch platform loads the switch domain; register the mock after it.
    hass.services.async_register("switch", "turn_on", _presence_on)

    # Everyone leaves; another automation arms Away 10 minutes later.
    hass.states.async_set(PERSON, "not_home")
    await hass.async_block_till_done()
    freezer.tick(timedelta(minutes=10))
    hass.states.async_set(ALARM, "armed_away")
    await hass.async_block_till_done()

    later = dt_util.utcnow() + timedelta(minutes=50)
    freezer.move_to(later)
    async_fire_time_changed(hass, later)
    await hass.async_block_till_done()

    assert "light_off" in calls
    assert "presence_on" in calls, (calls, entry.runtime_data.last_round_summary, entry.runtime_data.away_secured, hass.states.get(PRESENCE))
    assert "alarm_arm_away" not in calls
    assert entry.runtime_data.away_alarm_managed is False

    # Coming home: Night Watchman does not disarm an alarm it did not arm.
    hass.states.async_set(PERSON, "home")
    await hass.async_block_till_done()
    assert "alarm_disarm" not in calls
