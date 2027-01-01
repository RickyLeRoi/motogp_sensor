"""The integration as a whole, on real answers of the API (trimmed)."""
from datetime import timedelta

import pytest
from conftest import TIMEOUT, fixture
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import async_fire_time_changed

RACE_SATURDAY = "2026-11-28 08:00:00+00:00"
SWITCH = "switch.motogp_no_spoiler_mode"
LEADER = "sensor.motogp_leader"


def state(hass, entity_id):
    found = hass.states.get(entity_id)
    return found.state if found else None


def attribute(hass, entity_id, name):
    return hass.states.get(entity_id).attributes[name]


def coordinator(hass, entry, key):
    return hass.data["motogp_sensor"][entry.entry_id][f"{key}_coordinator"]


async def advance(hass, freezer, **delta):
    freezer.tick(timedelta(**delta))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


async def refresh(hass, entry, *keys):
    for key in keys:
        await coordinator(hass, entry, key).async_refresh()
    await hass.async_block_till_done()


@pytest.fixture
def race_saturday(freezer):
    freezer.move_to(RACE_SATURDAY)
    return freezer


async def test_every_enabled_entity_gets_a_state(hass, setup, race_saturday, caplog):
    await setup()
    assert len(hass.states.async_all()) == 23
    assert "Error adding entity" not in caplog.text
    assert state(hass, "sensor.motogp_live_timing_source") == "pulselive"
    assert attribute(hass, "sensor.motogp_live_timing_source", "pulselive_last_update")


async def test_standings_come_from_the_current_endpoint(hass, setup, race_saturday):
    await setup()
    riders = attribute(hass, "sensor.motogp_rider_standings", "rider_standings")
    assert (riders[0]["Rider"]["familyName"], riders[0]["points"], riders[0]["wins"]) == (
        "Marquez", "459", "7",
    )
    assert riders[0]["Constructor"]["name"] == "Ducati"
    teams = attribute(hass, "sensor.motogp_constructor_standings", "standings")
    makers = attribute(hass, "sensor.motogp_constructor_standings", "constructors")
    assert (teams[0]["team_name"], teams[0]["points"]) == ("Aprilia Racing", 835.0)
    assert (makers[0]["bike"], makers[0]["points"]) == ("Aprilia", 635.0)


async def test_the_race_of_this_weekend_is_the_next_one(hass, api, setup, race_saturday):
    # As the API answers during the weekend, when the race is still to come.
    await setup()
    entry = hass.config_entries.async_entries("motogp_sensor")[0]
    season = coordinator(hass, entry, "season")
    for event in season.data["events"]:
        if event["short_name"] == "VAL":
            event["status"] = "CURRENT"
    season.data["next_event_id"] = next(
        e["id"] for e in season.data["events"] if e["short_name"] == "VAL"
    )
    season.data["next_event_sessions"] = fixture("sessions")
    season.async_update_listeners()

    race = hass.states.get("sensor.motogp_next_race")
    assert race.state == "GRAND PRIX OF VALENCIA"
    assert race.attributes["round"] == 22 and race.attributes["country"] == "Spain"
    assert race.attributes["first_practice_start_utc"] == "2026-11-27T10:45:00+00:00"
    assert race.attributes["second_practice_start_utc"] == "2026-11-28T10:10:00+00:00"
    assert race.attributes["practice_start_utc"] == "2026-11-27T15:00:00+00:00"
    assert race.attributes["sprint_start_utc"] == "2026-11-28T15:25:00+00:00"
    assert race.attributes["race_start_utc"] == "2026-11-29T14:00:00+00:00"


async def test_winter_shows_the_last_season_and_no_test_days(hass, api, setup, freezer):
    freezer.move_to("2027-01-01 12:00:00+00:00")
    api.season = 2027
    api.apply()
    await setup()
    assert state(hass, "sensor.motogp_last_race_results") == "GRAND PRIX OF VALENCIA"
    assert attribute(hass, "sensor.motogp_rider_standings", "season") == 2026
    assert state(hass, "sensor.motogp_next_race") == "unknown"

    freezer.move_to("2027-01-31 12:00:00+00:00")  # Sepang test
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert state(hass, "binary_sensor.motogp_race_week") == "off"


async def test_last_race_gaps_are_readable(hass, setup, race_saturday):
    await setup()
    results = attribute(hass, "sensor.motogp_last_race_results", "results")
    assert [r["gap"] for r in results] == ["0.000", "2.200", "22 laps"]


async def test_race_week_ends_on_time(hass, setup, freezer):
    freezer.move_to("2026-11-29 20:30:00+00:00")
    await setup()
    assert state(hass, "binary_sensor.motogp_race_week") == "on"
    freezer.move_to("2026-11-30 03:00:06+00:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert state(hass, "binary_sensor.motogp_race_week") == "off"


async def test_a_start_without_network_recovers_in_minutes(hass, api, setup, race_saturday):
    api.down = True
    api.apply()
    await setup()
    assert state(hass, "sensor.motogp_last_race_results") == "unavailable"

    api.down = False
    api.apply()
    for _ in range(3):
        await advance(hass, race_saturday, minutes=6)
    assert state(hass, "sensor.motogp_last_race_results") == "GRAND PRIX OF VALENCIA"
    assert state(hass, "sensor.motogp_rider_standings") == "2"
    entry = hass.config_entries.async_entries("motogp_sensor")[0]
    assert coordinator(hass, entry, "season").update_interval == timedelta(hours=24)


# -- live timing ----------------------------------------------------------


async def test_a_failed_read_keeps_the_session_pace_for_a_while(hass, api, setup, race_saturday):
    entry = await setup()
    live = coordinator(hass, entry, "pulselive_live")
    assert live.update_interval == timedelta(seconds=10)

    api.live = TIMEOUT
    api.apply()
    await live.async_refresh()
    assert live.update_interval == timedelta(seconds=10)
    for _ in range(30):
        await live.async_refresh()
    assert live.update_interval == timedelta(minutes=5)


async def test_live_online_follows_the_source(hass, api, setup, race_saturday):
    entry = await setup()
    online = "binary_sensor.motogp_live_timing_online"
    assert state(hass, online) == "on"

    for answer, expected in ((TIMEOUT, "off"), (None, "on")):
        api.live = answer
        api.apply()
        await refresh(hass, entry, "pulselive_live")
        assert state(hass, online) == expected


@pytest.mark.parametrize(
    ("source", "leader"),
    [("auto", "Fabio OFFICIAL"), ("official", "Fabio OFFICIAL"), ("pulselive", "unavailable")],
)
async def test_which_source_answers(hass, api, setup, race_saturday, source, leader):
    api.live = TIMEOUT
    api.official = fixture("live")
    api.official["rider"]["1"]["rider_surname"] = "OFFICIAL"
    api.apply()
    await setup(live_source=source)
    assert state(hass, LEADER) == leader


# -- No Spoiler Mode ------------------------------------------------------


async def switch(hass, service):
    await hass.services.async_call("switch", service, {"entity_id": SWITCH}, blocking=True)
    await hass.async_block_till_done()


async def test_no_spoiler_freezes_results_until_it_is_off(hass, api, setup, race_saturday):
    entry = await setup()
    before = hass.states.get(LEADER).state
    await switch(hass, "turn_on")

    api.lead("SPOILER")
    api.live["head"]["session_status_id"] = "F"
    api.apply()
    results = coordinator(hass, entry, "last_race")
    results.async_set_updated_data({**results.data, "event_name": "SPOILER"})
    await refresh(hass, entry, "pulselive_live")

    assert state(hass, LEADER) == state(hass, "sensor.motogp_top_three") == before
    assert state(hass, "sensor.motogp_last_race_results") == "GRAND PRIX OF VALENCIA"
    assert "SPOILER" not in str([s.attributes for s in hass.states.async_all()])
    assert state(hass, "sensor.motogp_session_status") == "Finished"

    await switch(hass, "turn_off")
    assert state(hass, LEADER) == "Fabio SPOILER"
    assert state(hass, "sensor.motogp_last_race_results") == "SPOILER"


async def test_no_spoiler_survives_a_reload_with_its_switch(hass, api, setup, race_saturday):
    entry = await setup()
    before = state(hass, LEADER)
    await switch(hass, "turn_on")
    api.lead("SPOILER")
    api.apply()
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert (state(hass, SWITCH), state(hass, LEADER)) == ("on", before)


async def test_no_spoiler_hides_everything_after_a_restart(
    hass, hass_storage, setup, race_saturday
):
    hass_storage["motogp_sensor_no_spoiler_v1"] = {
        "version": 1, "minor_version": 1,
        "key": "motogp_sensor_no_spoiler_v1", "data": {"active": True},
    }
    await setup()
    assert state(hass, SWITCH) == "on"
    for name in ("leader", "last_race_results", "rider_standings", "constructor_standings"):
        assert state(hass, f"sensor.motogp_{name}") == "unavailable"
    await switch(hass, "turn_off")
    assert state(hass, LEADER).startswith("Fabio")


# -- the rest -------------------------------------------------------------


async def test_all_nine_device_triggers_are_offered(hass, setup, race_saturday):
    from custom_components.motogp_sensor.device_trigger import _TRIGGER_MAP, async_get_triggers

    await setup()
    device = next(iter(dr.async_get(hass).devices.values()))
    offered = {trigger["type"] for trigger in await async_get_triggers(hass, device.id)}
    assert offered == set(_TRIGGER_MAP) and len(offered) == 9


async def test_constructor_standings_work_alone(hass, setup, race_saturday):
    from custom_components.motogp_sensor.const import SUPPORTED_SENSOR_KEYS

    await setup(disabled_sensors=sorted(SUPPORTED_SENSOR_KEYS - {"constructor_standings"}))
    assert state(hass, "sensor.motogp_constructor_standings") == "2"


def test_a_zero_lap_is_not_the_fastest():
    from custom_components.motogp_sensor.helpers import compute_fastest_lap

    riders = {
        "1": {"timing": {"last_lap": "0.000"}}, "2": {"timing": {"last_lap": "1'39.010"}},
    }
    assert compute_fastest_lap(riders) == ("1'39.010", "2")
