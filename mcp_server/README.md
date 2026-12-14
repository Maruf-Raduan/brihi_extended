# Brihi MCP server

Gives Brihi's rice advice to AI assistants (Claude, or any MCP client) as tools. The tools call Brihi's REST API, so an
assistant gets the same deterministic, cited answers the app shows: irrigation from FAO-56 and AWD, fertilizer from the
BARC FRG-2024 guide, varieties from BRRI. The server calculates nothing itself.

## Tools

| Tool | Account | What it returns |
|---|---|---|
| `lookup_zone` | – | BARC agro-ecological zone of a point, with boundary warnings |
| `list_varieties` | – | BRRI varieties, optionally for one season |
| `rice_prices` | – | WFP retail coarse-rice prices and their usual movement |
| `list_lands` | yes | The farmer's lands; gives the `land_id` the other tools take |
| `irrigation_advice` | yes | Irrigate today or not, and how much (water balance + AWD) |
| `fertilizer_advice` | yes | Doses and split applications from FRG-2024, with page numbers |
| `variety_advice` | yes | Shortlist of varieties for the land's zone and season |
| `land_weather` | yes | Seven-day weather with Brihi's warnings |
| `crop_calendar` | yes | Crop stages and upcoming tasks |

Advice tools are stored in the land's history, like advice asked for in the app.

## Settings

| Variable | Default | |
|---|---|---|
| `BRIHI_API_URL` | `https://extended.brihi.tech/api` | Another Brihi API, e.g. `http://localhost/api` |
| `BRIHI_TOKEN` | – | A bearer token, or: |
| `BRIHI_PHONE`, `BRIHI_PASSWORD` | – | A Brihi account to sign in with; a token that runs out is renewed |

The demo account is `+8801700000000` / `demo-pass-123`.

## Use it

Step by step, with checks and examples: [`MCP_START.md`](../MCP_START.md).


Claude Code, from the repository root:

```bash
claude mcp add brihi \
  -e BRIHI_PHONE=+8801700000000 -e BRIHI_PASSWORD=demo-pass-123 \
  -- uv run --directory mcp_server brihi-mcp
```

Claude Desktop (`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "brihi": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/brihi_extended/mcp_server", "brihi-mcp"],
      "env": { "BRIHI_PHONE": "+8801700000000", "BRIHI_PASSWORD": "demo-pass-123" }
    }
  }
}
```

Then ask, for example: "Should I irrigate my demo plot today?" or "Which Boro varieties suit my land?"

`brihi-mcp --http` serves the same tools over streamable HTTP instead of stdio.

## Develop

```bash
cd mcp_server
uv sync
uv run pytest      # offline; the API is faked
```
