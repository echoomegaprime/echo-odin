# Install — Claude (Claude Code, Cowork, claude.ai)

The root of this `plugin/` folder **is** the Claude plugin, laid out per
Anthropic's plugin structure reference
(https://claude.com/docs/plugins/build — "Plugin structure and testing",
read 2026-12-03): the manifest lives at `.claude-plugin/plugin.json`
(only file in that folder), the MCP wiring at `.mcp.json` in the plugin
root, and the companion skill at `skills/odin-scpn/SKILL.md`.

## What loads where (per Anthropic's reference)

- **Claude Code** — loads everything: the local stdio MCP server starts
  with the plugin, and the skill appears as `/odin-scpm:odin-scpn`.
- **Cowork on your own computer** — loads the skill and the local MCP
  server (it runs on your machine).
- **claude.ai chat** — loads the skill, but does **not** start local
  command-based MCP servers (by design on that surface). For chat, Odin
  needs a remotely reachable MCP endpoint: either the Echo SDK route
  (the `echo.odin.*` capabilities, once the caller's key holds the
  `odin.read` scope) or a future hosted HTTP bridge in front of the Odin
  API. This is marked honestly rather than papered over.

## Claude Code (verified format)

1. Clone the repo (or use a local checkout).
2. Start a session with the plugin loaded from the working copy:

       claude --plugin-dir ./plugin

3. Run `/mcp` in the session — the `odin` server should show connected,
   with 10 tools.
4. Ask: "What is the Sun doing right now?" — Claude should call
   `odin_sun`.

## In-chat UI on Claude surfaces

The server ships an MCP Apps view (see the package README's "In-chat
UI" section): `ui://odin/gods-eye`, linked from `odin_status`,
`odin_zones` and `odin_gods_eye`. On Claude surfaces that implement
the MCP Apps extension and load this local server (Claude Code /
Desktop-class surfaces), calling one of those tools renders the
God's Eye dashboard inside the chat, with Inline / Widescreen /
Fullscreen controls. On surfaces without MCP Apps support — and on
claude.ai chat, which does not start local command-based servers at
all — the same tools return plain text results and nothing breaks.

Validate the package any time with:

    claude plugin validate ./plugin

## Requirements

- Python 3.10+ on PATH as `python3` (on Windows, point the `.mcp.json`
  `command` at your Python executable if `python3` is not on PATH).
- Network reach to the Odin API: the machine must be on Bob's LAN or
  tailnet (default `ODIN_API_BASE` is the Tailscale address). On QUENCH
  itself, set `ODIN_API_BASE=http://127.0.0.1:8977`.
- No API key is needed today. If the API is ever key-gated, add
  `"ODIN_API_KEY": "..."` to the `env` block in `.mcp.json` — never
  commit a real key; the file ships to every installer.

## Marketplace route (later)

The repo can act as its own marketplace by adding
`.claude-plugin/marketplace.json` at the repo root; that step is left
until the plugin is installed across the fleet and proven in daily use.
