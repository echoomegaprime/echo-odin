# Install — any other MCP client (Gemini, Codex, Qwen Code, Claude Desktop, Cursor, …)

`generic/mcpServers.json` is the standard MCP client block. Merge the
`odin` entry into your client's MCP configuration, replacing
`/ABSOLUTE/PATH/TO/...` with the real path to
`plugin/server/odin_mcp_server.py` from your clone of the repo.

Where the block goes, by client:

- **Gemini CLI / Antigravity** — `mcpServers` in `~/.gemini/settings.json`
  (project: `.gemini/settings.json`).
- **Qwen Code (QCoder)** — `mcpServers` in `~/.qwen/settings.json`.
- **Claude Desktop** — `mcpServers` in `claude_desktop_config.json`
  (Windows: `%APPDATA%\Claude\claude_desktop_config.json`).
- **Cursor / Cline / similar editors** — their MCP settings accept the
  same `mcpServers` block.
- **Codex** — Codex takes MCP servers in `~/.codex/config.toml` under
  `[mcp_servers.odin]` instead of JSON; translate the same three values:

      [mcp_servers.odin]
      command = "python3"
      args = ["/ABSOLUTE/PATH/TO/echo-odin/plugin/server/odin_mcp_server.py"]

      [mcp_servers.odin.env]
      ODIN_API_BASE = "http://100.74.111.86:8977"

Environment for every client:

- `ODIN_API_BASE` — tailnet `http://100.74.111.86:8977` (default),
  LAN `http://192.168.1.211:8977`, or `http://127.0.0.1:8977` on QUENCH.
- `ODIN_API_KEY` — optional, unset today; sent as a Bearer header if set.
- `ODIN_TIMEOUT_S` — optional HTTP timeout, default 20.

Requirements: Python 3.10+ available as `python3` (or set `command` to
your Python executable's full path — on QUENCH that is
`C:\Program Files\Python314\python.exe`; do not use the `py` launcher
there, it is broken). No third-party packages: the server is standard
library only.

After configuring, restart the client and check the server lists
exactly 9 tools, all read-only: odin_health, odin_status, odin_sun,
odin_zones, odin_zone, odin_flares, odin_usgs, odin_predictions,
odin_score.
