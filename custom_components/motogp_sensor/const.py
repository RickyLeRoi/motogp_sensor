from __future__ import annotations

from homeassistant.const import Platform

DOMAIN = "motogp_sensor"
PLATFORMS: list[Platform] = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.CALENDAR,
    Platform.SWITCH,
    Platform.SELECT,
]

# ── Live source options ──────────────────────────────────────────────────────
LIVE_SOURCE_PULSELIVE = "pulselive"
LIVE_SOURCE_OFFICIAL = "official"
LIVE_SOURCE_AUTO = "auto"

# ── Polling intervals (seconds) ──────────────────────────────────────────────
LIVE_POLLING_ACTIVE_SEC = 10   # session in progress
LIVE_POLLING_IDLE_SEC = 300    # no active session
# 20270101 ++ RG #live_retry failures in a row that still get the session pace (5 minutes)
LIVE_MAX_FAST_RETRIES = 30
# 20270101 ++ RG #daily_retry data read once a day must not wait a day after an error
DAILY_POLLING_HOURS = 24
DAILY_RETRY_SEC = 300

# ── HTTP request timeout (seconds) ──────────────────────────────────────────
REQUEST_TIMEOUT = 10

# ── Pulselive REST API ───────────────────────────────────────────────────────
# 20270101 ** RG #api_host the old host sits under pulselive.com, which ad blockers refuse
PULSELIVE_ROOT_URL = "https://api.pulselive.motogp.com/motogp"
PULSELIVE_BASE_URL = f"{PULSELIVE_ROOT_URL}/v1"

PULSELIVE_LIVE_TIMING_URL = f"{PULSELIVE_BASE_URL}/timing-gateway/livetiming-lite"
PULSELIVE_SEASONS_URL = f"{PULSELIVE_BASE_URL}/results/seasons"
PULSELIVE_EVENTS_URL = f"{PULSELIVE_BASE_URL}/results/events"
PULSELIVE_CATEGORIES_URL = f"{PULSELIVE_BASE_URL}/results/categories"
PULSELIVE_SESSIONS_URL = f"{PULSELIVE_BASE_URL}/results/sessions"

# Format with .format(uuid=<session_uuid>)
PULSELIVE_SESSION_CLASSIFICATION_URL = (
    f"{PULSELIVE_BASE_URL}/results/session/{{uuid}}/classification"
)

# 20270101 ** RG #standings_v2 v1 answers 410 "deprecated"
# Format with .format(season_uuid=..., category_uuid=..., kind="rider" | "team" | "constructor")
PULSELIVE_STANDINGS_URL = (
    f"{PULSELIVE_ROOT_URL}/v2/results/world-standings"
    "?season={season_uuid}&category={category_uuid}&type={kind}"
)

# ── Official / experimental source ──────────────────────────────────────────
OFFICIAL_LIVE_TIMING_URL = "https://www.motogp.com/en/json/live_timing"

# ── Open-Meteo free weather API (no API key required) ───────────────────────
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

# ── MotoGP category identifier ───────────────────────────────────────────────
MOTOGP_CATEGORY_NAME = "MotoGP"

# ── Session status ID → human-readable string (Pulselive) ───────────────────
SESSION_STATUS_MAP: dict[str, str] = {
    "C": "Cancelled",
    "D": "Delayed",
    "F": "Finished",
    "I": "In Progress",
    "N": "Not Started",
    "R": "Red Flag",
}

# ── Config entry data keys ───────────────────────────────────────────────────
CONF_LIVE_SOURCE = "live_source"
CONF_SENSOR_NAME = "sensor_name"

# Race week window configuration
CONF_RACE_WEEK_START_DAY = "race_week_start_day"
RACE_WEEK_START_MONDAY = "monday"
RACE_WEEK_START_SATURDAY = "saturday"
RACE_WEEK_START_SUNDAY = "sunday"
DEFAULT_RACE_WEEK_START_DAY = RACE_WEEK_START_MONDAY

# Entity localized naming
CONF_ENTITY_NAME_MODE = "entity_name_mode"
CONF_ENTITY_NAME_LANGUAGE = "entity_name_language"
ENTITY_NAME_MODE_LEGACY = "legacy"
ENTITY_NAME_MODE_LOCALIZED = "localized"
DEFAULT_ENTITY_NAME_LANGUAGE = "en"

# ── hass.data storage keys ───────────────────────────────────────────────────
KEY_SEASON_COORDINATOR = "season_coordinator"
KEY_STANDINGS_COORDINATOR = "standings_coordinator"
KEY_CONSTRUCTOR_STANDINGS_COORDINATOR = "constructor_standings_coordinator"
KEY_LAST_RACE_COORDINATOR = "last_race_coordinator"
KEY_WEATHER_COORDINATOR = "weather_coordinator"
KEY_PULSELIVE_LIVE_COORDINATOR = "pulselive_live_coordinator"
KEY_OFFICIAL_LIVE_COORDINATOR = "official_live_coordinator"
KEY_ACTIVE_LIVE_SOURCE = "active_live_source"
KEY_ENABLED_SENSORS = "enabled_sensors"
KEY_NO_SPOILER_MANAGER = "no_spoiler_manager"

# ── All supported sensor keys ────────────────────────────────────────────────
SUPPORTED_SENSOR_KEYS: frozenset[str] = frozenset(
    {
        # Static / REST sensors
        "next_race",
        "current_season",
        "rider_standings",
        "last_race_results",
        # Live timing sensors
        "session_status",
        "current_session",
        "race_lap_count",
        "rider_list",
        "rider_positions",
        "top_three",
        "leader",
        "fastest_lap",
        "session_time_remaining",
        # Diagnostic sensors
        "live_timing_source",
        "official_live_diagnostic",
        # Binary sensors
        "race_week",
        "live_timing_online",
        # Calendar entity
        "calendar",
        # Constructor standings
        "constructor_standings",
        # New live sensors
        "track_weather",
        "pit_stops",
    }
)
