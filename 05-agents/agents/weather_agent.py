"""Weather agent: knows which weather tool to call and with what arguments."""

from agents.base import AgentResult, fetch

SERVER = "weather"
TTL = 600  # weather is cached for 10 minutes


def run(city: str, day_offset: int, days: int, trace: list[str]) -> AgentResult:
    """day_offset: 0 = now, 1 = tomorrow. days > 1 = forecast for several days."""
    if day_offset == 0 and days == 1:
        result = fetch(SERVER, "get_current_weather", {"city": city}, TTL, trace)
        if result.data:
            result.data = {"kind": "current", **result.data}
        return result

    # forecast: ask for enough days to cover the day the user wants
    needed = max(days, day_offset + 1)
    result = fetch(SERVER, "get_forecast", {"city": city, "days": needed}, TTL, trace)
    if result.data:
        all_days = result.data["days"]
        chosen = all_days[day_offset:] if days > 1 else all_days[day_offset:day_offset + 1]
        result.data = {"kind": "forecast", **result.data, "days": chosen}
    return result