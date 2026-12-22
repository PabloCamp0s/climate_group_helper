"""A member turned on during a block (not through the group) is not undone when the block ends."""
from test_undo_off import M, assert_members, call, sensor, setup, settle


async def test_member_on_during_presence_block(hass):
    await setup(hass)
    await sensor(hass, "presence", "off")
    await call(hass, "set_hvac_mode", hvac_mode="off")
    assert_members(hass, "off")
    await call(hass, "set_hvac_mode", entity=M[0], hvac_mode="heat")
    await sensor(hass, "presence", "on")
    assert_members(hass, "heat", 21.5)


async def test_member_on_during_presence_block_then_off_again(hass):
    await setup(hass)
    await sensor(hass, "presence", "off")
    await call(hass, "set_hvac_mode", hvac_mode="off")
    await call(hass, "set_hvac_mode", entity=M[0], hvac_mode="heat")
    await call(hass, "set_hvac_mode", hvac_mode="off")
    await sensor(hass, "presence", "on")
    assert_members(hass, "off")


async def test_member_setpoint_stays_blocked(hass):
    await setup(hass)
    await sensor(hass, "presence", "off")
    await call(hass, "set_temperature", entity=M[0], temperature=25)
    await sensor(hass, "presence", "on")
    assert_members(hass, "heat", 21.5)


async def test_member_on_during_open_window(hass):
    await setup(hass, window_mode="area_based", window_sensor="binary_sensor.window",
                window_open_delay=0, window_close_delay=0, window_action="off")
    await call(hass, "set_hvac_mode", hvac_mode="off")
    await sensor(hass, "window", "on")
    await call(hass, "set_hvac_mode", entity=M[0], hvac_mode="heat")
    await sensor(hass, "window", "off")
    assert_members(hass, "heat", 21.5)
