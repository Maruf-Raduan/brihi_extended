"""Brihi as MCP tools.

The tools call Brihi's public REST API over HTTP, so the doses, water levels and variety lists an assistant gets are the
same deterministic, cited answers the app shows; nothing here calculates advice itself.

Settings (environment):
    BRIHI_API_URL     API base, default https://extended.brihi.tech/api
    BRIHI_TOKEN       a bearer token, or
    BRIHI_PHONE / BRIHI_PASSWORD   a Brihi account to sign in with (needed for the land tools)
"""
from __future__ import annotations

import os
import sys
from typing import Any, Literal

import httpx
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

DEFAULT_API = "https://extended.brihi.tech/api"
TIMEOUT_S = 90  # irrigation advice replays the season's weather day by day

Season = Literal["Aus", "Aman", "Boro"]
Need = Literal["salinity", "drought", "flood", "cold", "tidal", "haor", "char"]

LOOKUP = ToolAnnotations(read_only_hint=True, open_world_hint=True)
# advice is stored in the land's history, so these are not read-only, but they change nothing the farmer entered
ADVICE = ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=True)

mcp = MCPServer(
    name="brihi",
    title="Brihi rice advice",
    version="0.1.0",
    website_url="https://extended.brihi.tech/docs",
    instructions=(
        "Rice advice for Bangladesh from Brihi. Irrigation follows FAO-56 and AWD, fertilizer the BARC FRG-2024 guide, "
        "varieties BRRI's profiles. Never change or invent numbers: repeat the doses, depths and dates the tools "
        "return, with their sources. Land tools need a signed-in Brihi account; call list_lands first to get a land_id. "
        "Brihi names no pesticide or dose for diseases; send the farmer to the local agriculture office for those."
    ),
)


class Brihi:
    """A small client for the Brihi API that signs in on first use."""

    def __init__(self, base: str | None = None, token: str | None = None, phone: str | None = None,
                 password: str | None = None, transport: httpx.AsyncBaseTransport | None = None):
        self.base = (base or os.environ.get("BRIHI_API_URL") or DEFAULT_API).rstrip("/")
        self.token = token or os.environ.get("BRIHI_TOKEN") or None
        self.phone = phone or os.environ.get("BRIHI_PHONE") or None
        self.password = password or os.environ.get("BRIHI_PASSWORD") or None
        self.http = httpx.AsyncClient(base_url=self.base, timeout=TIMEOUT_S, transport=transport,
                                      headers={"User-Agent": "brihi-mcp/0.1"})

    async def _sign_in(self) -> str:
        if self.token:
            return self.token
        if not (self.phone and self.password):
            raise ToolError("This tool needs a Brihi account: set BRIHI_TOKEN, or BRIHI_PHONE and BRIHI_PASSWORD.")
        r = await self.http.post("/auth/login", json={"phone": self.phone, "password": self.password})
        if r.status_code == 401:
            raise ToolError("Brihi sign-in failed: wrong phone or password.")
        self._check(r)
        self.token = r.json()["access_token"]
        return self.token

    async def call(self, method: str, path: str, *, auth: bool = False, json: Any = None,
                   params: dict[str, Any] | None = None) -> Any:
        params = {k: v for k, v in (params or {}).items() if v is not None}
        headers = {"Authorization": f"Bearer {await self._sign_in()}"} if auth else {}
        try:
            r = await self.http.request(method, path, json=json, params=params, headers=headers)
            if r.status_code == 401 and auth and self.phone:  # the token ran out: sign in again once
                self.token = None
                headers = {"Authorization": f"Bearer {await self._sign_in()}"}
                r = await self.http.request(method, path, json=json, params=params, headers=headers)
        except httpx.HTTPError as e:
            raise ToolError(f"Brihi API at {self.base} could not be reached ({type(e).__name__}).") from e
        self._check(r)
        return r.json()

    @staticmethod
    def _check(r: httpx.Response) -> None:
        if r.is_success:
            return
        try:
            detail = r.json().get("detail")
        except ValueError:
            detail = r.text[:300]
        raise ToolError(f"Brihi API answered {r.status_code}: {detail}")


brihi = Brihi()


def named(key: str, value: Any) -> dict:
    """A list result is wrapped in an object: returned bare, each item would become a separate content block."""
    return value if isinstance(value, dict) else {key: value}


# ---- public lookups ---------------------------------------------------------------------------------------------
@mcp.tool(annotations=LOOKUP)
async def lookup_zone(latitude: float, longitude: float) -> dict:
    """Agro-ecological zone (BARC AEZ) of a point in Bangladesh, from the official zone polygons, with a warning when
    the point is near a zone boundary."""
    return await brihi.call("GET", "/reference/aez", params={"lat": latitude, "lon": longitude})


@mcp.tool(annotations=LOOKUP)
async def list_varieties(season: Season | None = None) -> dict:
    """BRRI rice varieties with duration, printed average yield and stress tolerance; filter by season."""
    return named("varieties", await brihi.call("GET", "/reference/varieties", params={"season": season}))


@mcp.tool(annotations=LOOKUP)
async def rice_prices() -> dict:
    """Recent Bangladesh retail coarse-rice prices (WFP) and how far they tend to move. Retail rice, not paddy."""
    return await brihi.call("GET", "/market/rice")


# ---- the signed-in farmer's lands -----------------------------------------------------------------------------
@mcp.tool(annotations=LOOKUP)
async def list_lands() -> dict:
    """The signed-in farmer's lands with id, location, area, zone and soil. Use an id from here as land_id."""
    return named("lands", await brihi.call("GET", "/lands", auth=True))


@mcp.tool(annotations=ADVICE)
async def irrigation_advice(land_id: str, on: str | None = None, flowering: bool = False,
                            percolation_scenario: Literal["low", "typical", "high"] = "typical") -> dict:
    """Whether to irrigate a land today and how much water, from a FAO-56 water balance of the active crop cycle and
    the AWD rule (irrigate when the water falls 150 mm below the surface, keep ponded around flowering).

    on: date YYYY-MM-DD, default today. flowering: true when the crop is flowering.
    percolation_scenario: which sourced soil value to use when the land has no measured percolation."""
    body = {"on": on, "flowering": flowering, "percolation_scenario": percolation_scenario}
    return await brihi.call("POST", f"/lands/{land_id}/advice/irrigation", auth=True, json=body)


@mcp.tool(annotations=ADVICE)
async def fertilizer_advice(land_id: str, season: Season, yield_goal_t_ha: float | None = None,
                            aman_type: Literal["T.Aman", "B.Aman"] = "T.Aman") -> dict:
    """Urea, TSP, MoP, gypsum and zinc doses for a land and season from the BARC Fertilizer Recommendation Guide 2024
    for its zone, split into applications, with the guide's page for every number."""
    body = {"season": season, "yield_goal_t_ha": yield_goal_t_ha, "aman_type": aman_type}
    return await brihi.call("POST", f"/lands/{land_id}/advice/fertilizer", auth=True, json=body)


@mcp.tool(annotations=ADVICE)
async def variety_advice(land_id: str, season: Season, on: str | None = None, needs: list[Need] | None = None,
                         max_duration_days: int | None = None, limit: int = 5) -> dict:
    """A shortlist of BRRI varieties suited to a land's zone and season, with reasons. Ranked by BRRI's printed average
    yield; not a yield forecast.

    on: planned transplanting date YYYY-MM-DD. needs: stresses the variety must tolerate."""
    body = {"season": season, "on": on, "needs": needs or [], "max_duration_days": max_duration_days, "limit": limit}
    return await brihi.call("POST", f"/lands/{land_id}/advice/variety", auth=True, json=body)


@mcp.tool(annotations=LOOKUP)
async def land_weather(land_id: str) -> dict:
    """Today and the next six days at a land (Open-Meteo) with Brihi's own warnings for storm, heavy rain, wind, heat
    and cold. Not an official warning service."""
    return await brihi.call("GET", f"/lands/{land_id}/weather", auth=True)


@mcp.tool(annotations=LOOKUP)
async def crop_calendar(land_id: str) -> dict:
    """The land's crop calendar: stages of the active cycle and upcoming field tasks and reminders."""
    return named("events", await brihi.call("GET", f"/lands/{land_id}/calendar", auth=True))


def main() -> None:
    """`brihi-mcp` runs over stdio; `brihi-mcp --http` serves streamable HTTP for remote clients."""
    mcp.run("streamable-http" if "--http" in sys.argv[1:] else "stdio")


if __name__ == "__main__":
    main()
