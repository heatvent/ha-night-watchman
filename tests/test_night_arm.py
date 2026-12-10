"""Optional night arm after a still, secure night round."""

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
    CONF_ACTIVITY_MOTION,
    CONF_AWAY_ALARM,
    CONF_AWAY_PEOPLE,
    CONF_END,
    CONF_INTERVAL,
    CONF_NIGHT_ALARM,
    CONF_NIGHT_ARM,
    CONF_NIGHT_ARM_MODE,
    CONF_NOTIFY_SERVICE,
    CONF_START,
    DOMAIN,
)

ALARM = "alarm_control_panel.house"
MOTION = "binary_sensor.hall_motion"


def _data(night_arm: bool) -> dict:
    return {
        CONF_START: "23:00:00",
        CONF_END: "05:00:00",
        CONF_INTERVAL: 60,
        CONF_NOTIFY_SERVICE: "phones_group",
        CONF_ACTIVITY_MOTION: [MOTION],
        CONF_AWAY_PEOPLE: ["person.someone"],
        "when_everyone_away": {CONF_AWAY_ALARM: ALARM, CONF_AWAY_PEOPLE: ["person.someone"]},
        CONF_NIGHT_ALARM: {CONF_NIGHT_ARM: night_arm, CONF_NIGHT_ARM_MODE: "home"},
    }


async def _setup(hass: HomeAssistant, freezer: FrozenDateTimeFactory, night_arm: bool) -> list:
    start = dt_util.as_local(dt_util.utcnow()).replace(hour=21, minute=0, second=0, microsecond=0)
    freezer.move_to(start)
    hass.states.async_set(ALARM, "disarmed")
    hass.states.async_set(MOTION, "off")
    hass.states.async_set("person.someone", "home")
    armed: list[str] = []

    async def _arm_home(call):
        armed.append(call.data["entity_id"])
        hass.states.async_set(ALARM, "armed_home")

    hass.services.async_register("alarm_control_panel", "alarm_arm_home", _arm_home)
    async_mock_service(hass, "notify", "phones_group")
    entry = MockConfigEntry(domain=DOMAIN, title="Night Watchman", data=_data(night_arm), unique_id=DOMAIN)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return armed


async def _night_round(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    at = dt_util.as_local(dt_util.utcnow()).replace(hour=23, minute=0, second=10, microsecond=0)
    freezer.move_to(at)
    async_fire_time_changed(hass, at)
    await hass.async_block_till_done()


async def test_night_arm_when_still(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    armed = await _setup(hass, freezer, True)
    await _night_round(hass, freezer)
    assert armed == [ALARM]
    assert hass.states.get(ALARM).state == "armed_home"


async def test_no_night_arm_after_recent_motion(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    armed = await _setup(hass, freezer, True)
    freezer.tick(timedelta(minutes=110))
    hass.states.async_set(MOTION, "on")
    await hass.async_block_till_done()
    await _night_round(hass, freezer)
    assert armed == []
    assert hass.states.get(ALARM).state == "disarmed"


async def test_no_night_arm_when_option_off(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    armed = await _setup(hass, freezer, False)
    await _night_round(hass, freezer)
    assert armed == []


async def test_no_night_arm_while_triggered(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    armed = await _setup(hass, freezer, True)
    hass.states.async_set(ALARM, "triggered")
    await _night_round(hass, freezer)
    assert armed == []
