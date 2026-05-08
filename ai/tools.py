from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import datetime
import json
import re
import urllib.request
from zoneinfo import ZoneInfo

from langchain_core.tools import StructuredTool


def _normalize_lookup_key(value: str) -> str:
    return value.strip().lower().replace("-", "_").replace(" ", "_")


def get_weather(location: str) -> str:
    """Return a mocked weather report for a location."""
    weather_by_location = {
        "paris": "Paris is 21C with clear skies.",
        "san_francisco": "San Francisco is 16C with coastal fog.",
        "new_york": "New York is 24C with scattered clouds.",
    }
    return weather_by_location.get(
        _normalize_lookup_key(location),
        f"Mock weather for {location}: 20C and mild.",
    )


def search_docs(topic: str) -> str:
    """Return mocked documentation search results for a topic."""
    return json.dumps(
        {"topic": topic, "results": ["todo: implement real seach"]},
        indent=2,
    )


def horaire_bus(line: str) -> str:
    """Fetch the EduLab Rennes agenda page and return raw HTML without scripts or images."""
    url = f"https://data.rennesmetropole.fr/api/records/1.0/search/?dataset=prochains-passages-des-lignes-de-bus-du-reseau-star-en-temps-reel&q=&facet=idligne&facet=nomcourtligne&facet=sens&facet=destination&facet=numerobuskr&facet=precision&facet=visibilite&facet=idarret&refine.nomcourtligne={line}&refine.idarret=1308"
    headers = {
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request) as response:
        reply = json.loads(
            response.read().decode(
                response.headers.get_content_charset("utf-8"), errors="replace"
            )
        )

    if reply.get("nhits", 0) == 0:
        return f"Le bus {line} ne passe pas à cet arrêt."

    local_timezone = ZoneInfo("Europe/Paris")
    now = datetime.datetime.now(local_timezone)
    latest_past_departure: datetime.datetime | None = None

    for record in reply.get("records", []):
        depart_theorique = record.get("fields", {}).get("departtheorique")
        if not depart_theorique:
            continue

        if depart_theorique.endswith("Z"):
            depart_theorique = depart_theorique[:-1] + "+00:00"

        dt = datetime.datetime.fromisoformat(depart_theorique)
        local_dt = dt.astimezone(local_timezone)

        if local_dt < now:
            latest_past_departure = local_dt

    if latest_past_departure is None:
        # Fallback to the first available departure if no past timestamp exists.
        first_record = (
            reply.get("records", [])[0].get("fields", {})
            if reply.get("records")
            else {}
        )
        depart_theorique = first_record.get("departtheorique")
        if depart_theorique and depart_theorique.endswith("Z"):
            depart_theorique = depart_theorique[:-1] + "+00:00"
        if depart_theorique:
            dt = datetime.datetime.fromisoformat(depart_theorique)
            latest_past_departure = dt.astimezone(local_timezone)
        else:
            latest_past_departure = now

    return latest_past_departure.strftime("%d/%m/%Y %H:%M")


@dataclass(frozen=True, slots=True)
class ToolSpec:
    name: str
    description: str
    implementation: Callable[..., str]

    def to_structured_tool(self) -> StructuredTool:
        return StructuredTool.from_function(
            func=self.implementation,
            name=self.name,
            description=self.description,
        )


TOOL_SPECS: tuple[ToolSpec, ...] = (
    ToolSpec(
        name="get_weather",
        description="Look up mocked current weather for a city or region.",
        implementation=get_weather,
    ),
    ToolSpec(
        name="search_docs",
        description="Search mocked internal documentation for a topic.",
        implementation=search_docs,
    ),
    ToolSpec(
        name="horaire_bus",
        description="horaire bus C4",
        implementation=horaire_bus,
    ),
)


def build_tool_registry() -> dict[str, StructuredTool]:
    return {spec.name: spec.to_structured_tool() for spec in TOOL_SPECS}


if __name__ == "__main__":
    print(horaire_bus("10"))
