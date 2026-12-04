# Install — Grok (xAI)

Grok's agent surfaces (the Grok CLI / Grok Build) accept MCP servers in
the ecosystem-standard `mcpServers` JSON shape. The snippet in
`grok/mcp-config.json` in this folder wires the Odin stdio server into
any such client:

1. Clone the repo and note the absolute path to
   `plugin/server/odin_mcp_server.py`.
2. Open your Grok client's MCP configuration (for the Grok CLI this is
   its user config file; Grok Build surfaces expose the same
   `mcpServers` block in settings) and merge in the contents of
   `mcp-config.json`, replacing `/ABSOLUTE/PATH/TO/...` with the real
   path.
3. Set `ODIN_API_BASE` for your network position:
   - On the tailnet: `http://100.74.111.86:8977` (default in the snippet)
   - On Bob's LAN: `http://192.168.1.211:8977`
   - On QUENCH itself: `http://127.0.0.1:8977`
4. Restart the Grok client and confirm the `odin` server lists 10 tools.

   Note on UI: the server also ships an MCP Apps in-chat view (`ui://odin/gods-eye`). Grok's surfaces do not document MCP Apps support today, so expect the tools' plain text results — the data is identical, only the rendering is absent..
5. Ask: "What is Odin's current score?" — Grok should call `odin_score`.

Honest status: this snippet follows the standard `mcpServers` shape
that Grok's CLI/Build tooling documents for MCP servers, and the server
itself is protocol-verified (see `../README.md`, Test proof). The
snippet was **not** run inside a live Grok client during this build —
the fleet's Grok seat is driven under Bob's standing orders and plugin
installation is scheduled with the rest of the fleet rollout. If a
specific Grok surface wants the block under a different top-level key,
the server command, args and env carry over unchanged.

No xAI API key is needed for Odin itself — the key (if any) belongs to
the Grok client, never to this package. If the Odin API is ever
key-gated, add `"ODIN_API_KEY": "${ODIN_API_KEY}"`-style indirection
through your client's own secret handling; never write a real key into
the config file.
