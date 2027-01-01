"""A Home Assistant with the integration in it, and the MotoGP API answering from files."""
import asyncio
import json
import re
from pathlib import Path

import aiohttp
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

ROOT = Path(__file__).parents[1]
API = "https://api.pulselive.motogp.com/motogp"
LIVE = f"{API}/v1/timing-gateway/livetiming-lite"
OFFICIAL = "https://www.motogp.com/en/json/live_timing"


def fixture(name: str):
    return json.loads((ROOT / "tests" / "fixtures" / f"{name}.json").read_text(encoding="utf-8"))


class Api:
    """Answers of the remote services; set an attribute, then `apply()`."""

    def __init__(self, mocker) -> None:
        self._mocker = mocker
        self.season = 2026
        self.live = fixture("live")
        self.official = None
        self.down = False
        self.apply()

    def lead(self, surname: str) -> None:
        """Change who leads the live session and who won the last race."""
        self.live["rider"]["1"]["rider_surname"] = surname

    def apply(self) -> None:
        mocker = self._mocker
        mocker.clear_requests()
        if self.down:
            mocker.get(re.compile(".*"), exc=aiohttp.ClientError("down"))
            return

        seasons = [{**s, "current": s["year"] == self.season} for s in fixture("seasons")]
        mocker.get(f"{API}/v1/results/seasons", json=seasons)
        for season in seasons[:2]:
            mocker.get(
                f"{API}/v1/results/events?seasonUuid={season['id']}",
                json=fixture(f"events_{season['year']}"),
            )
        for path, name in (
            ("v1/results/categories", "categories"),
            ("v1/results/sessions", "sessions"),
            ("v1/results/session/", "classification"),
        ):
            mocker.get(re.compile(re.escape(f"{API}/{path}") + r"[?\w-].*"), json=fixture(name))
        for kind in ("rider", "team", "constructor"):
            url = re.escape(f"{API}/v2/results/world-standings") + f".*type={kind}$"
            mocker.get(re.compile(url), json=fixture(f"standings_{kind}"))
        mocker.get(re.compile(r"https://api\.open-meteo\.com/.*"), json={"current": {}})

        for url, answer in ((LIVE, self.live), (OFFICIAL, self.official)):
            if isinstance(answer, type) and issubclass(answer, Exception):
                mocker.get(url, exc=answer())
            elif answer is None:
                mocker.get(url, status=204 if url == LIVE else 404)
            else:
                mocker.get(url, json=answer)


@pytest.fixture(autouse=True)
def integration_path(hass, enable_custom_integrations):
    """The test package ships its own `custom_components`: add ours to it."""
    import custom_components

    ours = str(ROOT / "custom_components")
    if ours not in list(custom_components.__path__):
        custom_components.__path__ = [*custom_components.__path__, ours]


@pytest.fixture
def api(aioclient_mock):
    return Api(aioclient_mock)


@pytest.fixture
def setup(hass, api):
    async def _setup(**data) -> MockConfigEntry:
        await hass.config.async_set_time_zone("UTC")
        entry = MockConfigEntry(
            domain="motogp_sensor",
            data={"sensor_name": "MotoGP", "live_source": "pulselive", **data},
        )
        entry.add_to_hass(hass)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        return entry

    return _setup


TIMEOUT = asyncio.TimeoutError
