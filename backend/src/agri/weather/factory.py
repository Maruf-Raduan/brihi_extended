"""Pick the weather provider from settings: live Open-Meteo for the app, stored 2015-2025 data for research."""
from agri.config import get_settings
from agri.weather.openmeteo import OpenMeteo, WeatherProvider
from agri.weather.stored import StoredWeather


def make_provider() -> WeatherProvider:
    s = get_settings()
    if s.weather_source == "stored":
        return StoredWeather(s.stored_weather_max_km)
    if s.weather_source == "openmeteo":
        return OpenMeteo()
    raise ValueError(f"WEATHER_SOURCE must be 'openmeteo' or 'stored', got {s.weather_source!r}")
