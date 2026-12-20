"""MCP server for weather. Wraps the free Open-Meteo API (no API key needed).

Run by the app as a subprocess; talks MCP over stdin/stdout.
Tools: get_current_weather, get_forecast.
"""

import httpx
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
TIMEOUT = 10  # seconds

# WMO weather codes that Open-Meteo returns -> human text
WEATHER_CODES = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Rime fog",
    51: "Light drizzle", 53: "Drizzle", 55: "Dense drizzle",
    56: "Freezing drizzle", 57: "Dense freezing drizzle",
    61: "Light rain", 63: "Rain", 65: "Heavy rain",
    66: "Freezing rain", 67: "Heavy freezing rain",
    71: "Light snow", 73: "Snow", 75: "Heavy snow", 77: "Snow grains",
    80: "Light rain showers", 81: "Rain showers", 82: "Violent rain showers",
    85: "Light snow showers", 86: "Heavy snow showers",
    95: "Thunderstorm", 96: "Thunderstorm with hail", 99: "Thunderstorm with heavy hail",
}

server = MCPServer("open-meteo-weather", log_level="WARNING")


def describe(code) -> str:
    return WEATHER_CODES.get(code, f"Unknown (code {code})")


def fetch_json(url: str, params: dict) -> dict:
    """GET request with one clear error message instead of a raw traceback.

    ToolError is the MCP way to say "expected failure": the client gets
    is_error=True and this text, so the app can show it to the user.
    """
    try:
        response = httpx.get(url, params=params, timeout=TIMEOUT)
        response.raise_for_status()
        return response.json()
    except httpx.HTTPError as error:
        raise ToolError(f"Open-Meteo is unavailable ({type(error).__name__})")


def find_city(city: str) -> dict:
    """Turn a city name into coordinates. Open-Meteo forecast needs lat/lon."""
    data = fetch_json(GEOCODING_URL, {"name": city, "count": 1, "language": "en", "format": "json"})
    results = data.get("results")
    if not results:
        raise ToolError(f"City not found: {city}")
    place = results[0]
    return {
        "name": place["name"],
        "country": place.get("country", ""),
        "latitude": place["latitude"],
        "longitude": place["longitude"],
    }


@server.tool()
def get_current_weather(city: str) -> dict:
    """Current weather in a city: temperature, feels-like, humidity, wind, conditions."""
    place = find_city(city)
    data = fetch_json(FORECAST_URL, {
        "latitude": place["latitude"],
        "longitude": place["longitude"],
        "current": "temperature_2m,apparent_temperature,relative_humidity_2m,"
                   "precipitation,weather_code,wind_speed_10m",
        "timezone": "auto",
    })
    current = data["current"]
    return {
        "city": place["name"],
        "country": place["country"],
        "time": current["time"],
        "temperature_c": current["temperature_2m"],
        "feels_like_c": current["apparent_temperature"],
        "humidity_percent": current["relative_humidity_2m"],
        "precipitation_mm": current["precipitation"],
        "wind_kmh": current["wind_speed_10m"],
        "conditions": describe(current["weather_code"]),
    }


@server.tool()
def get_forecast(city: str, days: int = 3) -> dict:
    """Daily forecast for a city for 1-7 days (day 0 is today)."""
    days = max(1, min(days, 7))
    place = find_city(city)
    data = fetch_json(FORECAST_URL, {
        "latitude": place["latitude"],
        "longitude": place["longitude"],
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,"
                 "precipitation_probability_max,precipitation_sum",
        "forecast_days": days,
        "timezone": "auto",
    })
    daily = data["daily"]
    forecast = []
    for i, date in enumerate(daily["time"]):
        forecast.append({
            "date": date,
            "conditions": describe(daily["weather_code"][i]),
            "temp_max_c": daily["temperature_2m_max"][i],
            "temp_min_c": daily["temperature_2m_min"][i],
            "rain_chance_percent": daily["precipitation_probability_max"][i],
            "precipitation_mm": daily["precipitation_sum"][i],
        })
    return {"city": place["name"], "country": place["country"], "days": forecast}


if __name__ == "__main__":
    server.run()  # stdio transport by default