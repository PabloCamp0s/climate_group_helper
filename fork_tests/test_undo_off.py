"""A group turned off during a block can be turned on again during it."""
import asyncio

import pytest
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

G = "climate.room"
M = ("climate.t1", "climate.t2")


async def settle(hass):
    for _ in range(4):
        await hass.async_block_till_done(wait_background_tasks=True)
        await asyncio.sleep(0.2)


async def setup(hass, **opts):
    for n in ("presence", "window"):
        hass.states.async_set(f"binary_sensor.{n}", "on" if n == "presence" else "off")
    assert await async_setup_component(hass, "homeassistant", {})
    assert await async_setup_component(hass, "input_boolean", {"input_boolean": {"h1": None, "h2": None}})
    hass.states.async_set("sensor.t", "18", {"unit_of_measurement": "°C"})
    assert await async_setup_component(hass, "climate", {"climate": [
        {"platform": "generic_thermostat", "name": f"t{i}", "heater": f"input_boolean.h{i}",
         "target_sensor": "sensor.t", "target_temp": 21.5, "initial_hvac_mode": "heat",
         "min_temp": 5, "max_temp": 30} for i in (1, 2)]})
    await hass.async_block_till_done()
    entry = MockConfigEntry(domain="climate_group_helper", title="Room", unique_id="room", options={
        "name": "Room", "entities": list(M), "advanced_mode": True, "sync_mode": "mirror",
        "debounce_delay": 0, "retry_attempts": 0,
        "presence_mode": "enabled", "presence_sensor": ["binary_sensor.presence"],
        "presence_action": "away_temperature_limit", "presence_away_temperature": 19,
        "presence_away_delay": 0, "presence_return_delay": 0, **opts})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await settle(hass)
    await call(hass, "set_temperature", temperature=21.5, hvac_mode="heat")
    assert_members(hass, "heat", 21.5)


async def call(hass, service, wait=True, entity=G, **data):
    await hass.services.async_call("climate", service, {"entity_id": entity, **data}, blocking=True)
    if wait:
        await settle(hass)


async def sensor(hass, name, state):
    hass.states.async_set(f"binary_sensor.{name}", state)
    await settle(hass)


def members(hass):
    return [(hass.states.get(m).state, hass.states.get(m).attributes["temperature"]) for m in M]


def assert_members(hass, mode, temp=None):
    for m, t in members(hass):
        assert m == mode, members(hass)
        assert temp is None or t == temp, members(hass)


async def test_presence_undo(hass):
    await setup(hass)
    await sensor(hass, "presence", "off")
    assert_members(hass, "heat", 19)
    await call(hass, "set_hvac_mode", hvac_mode="off")
    assert_members(hass, "off")
    await call(hass, "set_hvac_mode", hvac_mode="heat")
    assert_members(hass, "heat", 19)
    await sensor(hass, "presence", "on")
    assert_members(hass, "heat", 21.5)


async def test_off_before_leaving(hass):
    await setup(hass)
    await call(hass, "set_hvac_mode", hvac_mode="off")
    await sensor(hass, "presence", "off")
    await call(hass, "turn_on")
    assert_members(hass, "heat", 19)
    await sensor(hass, "presence", "on")
    assert_members(hass, "heat", 21.5)


@pytest.mark.parametrize("respect", ["away", "home", "both"])
async def test_respect_off_does_not_hold_back_the_command(hass, respect):
    await setup(hass, ignore_off_members_presence=respect)
    await sensor(hass, "presence", "off")
    await call(hass, "set_hvac_mode", hvac_mode="off")
    await call(hass, "turn_on")
    assert_members(hass, "heat", 19)
    await sensor(hass, "presence", "on")
    assert_members(hass, "heat", 21.5)


async def test_combined_setpoint_stays_blocked(hass):
    await setup(hass)
    await sensor(hass, "presence", "off")
    await call(hass, "set_hvac_mode", hvac_mode="off")
    await call(hass, "set_temperature", temperature=25, hvac_mode="heat")
    assert_members(hass, "heat", 19)
    await sensor(hass, "presence", "on")
    assert_members(hass, "heat", 21.5)


async def test_away_action_off(hass):
    await setup(hass, presence_action="off")
    await sensor(hass, "presence", "off")
    await call(hass, "set_hvac_mode", hvac_mode="off")
    await call(hass, "set_hvac_mode", hvac_mode="heat")
    assert_members(hass, "off")
    await sensor(hass, "presence", "on")
    assert_members(hass, "heat", 21.5)


@pytest.mark.parametrize("retries", [0, 2])
async def test_last_command_wins(hass, retries):
    await setup(hass, retry_attempts=retries, retry_delay=0.1, force_retry=True)
    await sensor(hass, "presence", "off")
    await call(hass, "set_hvac_mode", hvac_mode="off")
    await call(hass, "set_hvac_mode", wait=False, hvac_mode="heat")
    await call(hass, "set_hvac_mode", hvac_mode="off")
    await settle(hass)
    assert_members(hass, "off")
    await sensor(hass, "presence", "on")
    assert_members(hass, "off")


async def test_return_during_retries(hass):
    await setup(hass, retry_attempts=3, retry_delay=0.2, force_retry=True)
    await sensor(hass, "presence", "off")
    await call(hass, "set_hvac_mode", hvac_mode="off")
    await call(hass, "set_hvac_mode", wait=False, hvac_mode="heat")
    await asyncio.sleep(0.05)
    await sensor(hass, "presence", "on")
    await settle(hass)
    assert_members(hass, "heat", 21.5)


WINDOW = {"window_mode": "enabled", "window_sensors": ["binary_sensor.window"],
          "room_sensor": "binary_sensor.window", "room_open_delay": 0, "close_delay": 0}


@pytest.mark.parametrize("scope", ["full", "action"])
@pytest.mark.parametrize("action", ["off", "temperature"])
async def test_window(hass, action, scope):
    await setup(hass, presence_mode="disabled", window_action=action, window_temperature=12,
                window_restore_scope=scope, **WINDOW)
    await sensor(hass, "window", "on")
    if action == "off":
        assert_members(hass, "off")
    else:
        assert_members(hass, "heat", 12)
    await call(hass, "set_hvac_mode", hvac_mode="off")
    await call(hass, "set_hvac_mode", hvac_mode="heat")
    assert_members(hass, "off")
    await sensor(hass, "window", "off")
    assert_members(hass, "heat", 21.5)


async def test_window_over_presence(hass):
    await setup(hass, window_action="off", **WINDOW)
    await sensor(hass, "presence", "off")
    await sensor(hass, "window", "on")
    await call(hass, "set_hvac_mode", hvac_mode="off")
    await call(hass, "set_hvac_mode", hvac_mode="heat")
    assert_members(hass, "off")
    await sensor(hass, "window", "off")
    await asyncio.sleep(0.7)
    await settle(hass)
    assert_members(hass, "heat", 19)
    await sensor(hass, "presence", "on")
    assert_members(hass, "heat", 21.5)


async def test_unchanged_mode_and_setpoint_stay_blocked(hass):
    await setup(hass)
    await sensor(hass, "presence", "off")
    await call(hass, "set_temperature", temperature=25)
    assert_members(hass, "heat", 19)
    await sensor(hass, "presence", "on")
    assert_members(hass, "heat", 21.5)


async def test_off_stays_off(hass):
    await setup(hass)
    await sensor(hass, "presence", "off")
    await call(hass, "set_hvac_mode", hvac_mode="off")
    await sensor(hass, "presence", "on")
    assert_members(hass, "off")


@pytest.mark.parametrize("action", ["off", "temperature", "release"])
async def test_main_switch(hass, action):
    await setup(hass, presence_mode="disabled", switch_action=action, switch_temperature=10)
    switch = next(s.entity_id for s in hass.states.async_all("switch"))
    await hass.services.async_call("switch", "turn_off", {"entity_id": switch}, blocking=True)
    await settle(hass)
    await call(hass, "set_hvac_mode", hvac_mode="off")
    await call(hass, "set_hvac_mode", hvac_mode="heat")
    assert_members(hass, "off")
    await hass.services.async_call("switch", "turn_on", {"entity_id": switch}, blocking=True)
    await settle(hass)
    assert_members(hass, "heat", 21.5)


@pytest.mark.parametrize("action,expected", [
    ({"presence_action": "away_offset", "presence_away_offset": -3}, 18.5),
    ({"presence_action": "away_temperature"}, 19),
])
async def test_other_away_actions(hass, action, expected):
    await setup(hass, **action)
    await sensor(hass, "presence", "off")
    await call(hass, "set_hvac_mode", hvac_mode="off")
    await call(hass, "set_hvac_mode", hvac_mode="heat")
    assert_members(hass, "heat", expected)
    await sensor(hass, "presence", "on")
    assert_members(hass, "heat", 21.5)


async def test_window_opens_during_retries(hass):
    await setup(hass, window_action="off", retry_attempts=4, retry_delay=0.2, force_retry=True, **WINDOW)
    await sensor(hass, "presence", "off")
    await call(hass, "set_hvac_mode", hvac_mode="off")
    await call(hass, "set_hvac_mode", wait=False, hvac_mode="heat")
    await asyncio.sleep(0.05)
    hass.states.async_set("binary_sensor.window", "on")
    await asyncio.sleep(1.5)
    await settle(hass)
    assert_members(hass, "off")
