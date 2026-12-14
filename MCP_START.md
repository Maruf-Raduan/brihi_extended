# Brihi MCP: getting started

Connect Claude to Brihi so it can answer rice questions with Brihi's own advice: irrigation, fertilizer, varieties,
weather and agro-ecological zones. You set it up once; after that Claude starts the MCP server itself whenever it needs
it.

What the server is and what each tool does: [`mcp_server/README.md`](mcp_server/README.md).

## 1. What you need (once)

- **uv**, to run Python:

  ```bash
  curl -LsSf https://astral.sh/uv/install.sh | sh
  ```

- **This repository:**

  ```bash
  git clone https://github.com/Maruf-Raduan/brihi_extended.git
  cd brihi_extended
  ```

- **A Brihi account.** The demo account works: `+8801700000000` / `demo-pass-123`. Zone, variety and price lookups work
  without an account; the land tools need one.

## 2. Add it to Claude Code (once)

From the repository root:

```bash
claude mcp add brihi \
  -e BRIHI_PHONE=+8801700000000 -e BRIHI_PASSWORD=demo-pass-123 \
  -- uv run --directory mcp_server brihi-mcp
```

To use your own account, put its phone number and password in place of the demo ones.

Check that it is connected:

```bash
claude mcp list
```

`brihi` should be listed as connected (✓).

## 3. Use it

Open a new Claude Code session and ask in Bangla or English:

- "Show my lands"
- "Should I irrigate the demo plot today?"
- "How much fertilizer for Boro on my land?"
- "Which agro-ecological zone is latitude 24.6, longitude 90.4 in?"

Claude picks the Brihi tool it needs. The first time it calls one it may ask for permission; allow it.

## Claude Desktop

Add this to `claude_desktop_config.json`, put the full path to your copy of the repository in `args`, and restart
Claude Desktop:

```json
{
  "mcpServers": {
    "brihi": {
      "command": "uv",
      "args": ["run", "--directory", "/full/path/to/brihi_extended/mcp_server", "brihi-mcp"],
      "env": { "BRIHI_PHONE": "+8801700000000", "BRIHI_PASSWORD": "demo-pass-123" }
    }
  }
}
```

## Try it without Claude

MCP Inspector lists the tools in a browser page and lets you call them by hand, which is handy for a demo:

```bash
npx @modelcontextprotocol/inspector \
  -e BRIHI_PHONE=+8801700000000 -e BRIHI_PASSWORD=demo-pass-123 \
  uv run --directory mcp_server brihi-mcp
```

## Use a local API

The server calls the live site, `https://extended.brihi.tech/api`, by default. To use an API running on your machine,
add `-e BRIHI_API_URL=http://localhost:8000` to any of the commands above.

## Good to know

- Advice the tools give is saved in the land's advice history, the same as advice asked for in the app.
- The server runs on your own computer. claude.ai on the web and the Claude mobile app cannot use it yet: they only
  connect to MCP servers on the internet.
