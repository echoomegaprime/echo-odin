# OdinThor public connector

The read-only connector shares the public Odin snapshot and USGS catalog with MCP clients. `odin_gods_eye` opens the live God's-eye globe (three.js, served from `/globe/`) in hosts with MCP Apps support and returns timestamps, the model geometry and observations as structured data. The other tools mirror every Odin API endpoint (`odin_status`, `odin_sun`, `odin_flares`, `odin_zones`, `odin_zone`, `odin_predictions`, `odin_usgs`, `odin_score`, `odin_health`) and add `odin_axes` for the Odin and Thor geometry. Odin's watch zones are experimental model outputs. USGS entries are observed earthquakes.

The in-chat app loads `https://odinthor.echo-op.com/globe/odin-globe.js` and its textures (declared as `resourceDomains`) and refreshes from the public snapshot and earthquake feed (declared as `connectDomains`). The site serves those paths with `Access-Control-Allow-Origin: *`; they carry public data only.

## Install

- **Claude web and Desktop.** Open [Customize → Connectors](https://claude.ai/customize/connectors), choose **Add custom connector**, enter `https://odinthor.echo-op.com/mcp`, choose **No sign in**, and add it. Managed workspaces may require an owner to add the connector. [Claude instructions](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp)
- **Claude Desktop local extension.** Download [OdinThor 0.4.0.mcpb](https://odinthor.echo-op.com/downloads/odinthor-0.4.0.mcpb), open the bundle in Claude Desktop, review its details, and install. The bundle forwards MCP messages to the same public HTTPS endpoint. Organization policy may restrict installing unsigned local extensions.
- **ChatGPT.** Open [ChatGPT Plugins](https://chatgpt.com/plugins). Choose **+ → Add custom MCP server**, name it **OdinThor**, and enter `https://odinthor.echo-op.com/mcp`. Choose no authentication. Create the plugin, review the discovered tools, install it, and select it in a chat. Access depends on account and workspace settings. [OpenAI setup](https://developers.openai.com/plugins/deploy/connect-chatgpt)
- **Claude Code.** Run `claude mcp add --transport http odinthor https://odinthor.echo-op.com/mcp`. For a shared project, merge the entry from [claude-code.mcp.json](https://odinthor.echo-op.com/downloads/claude-code.mcp.json) into the project's `.mcp.json`. [Claude Code MCP](https://code.claude.com/docs/en/mcp)
- **Gemini CLI.** Merge the `mcpServers.odinthor` entry from [gemini.settings.json](https://odinthor.echo-op.com/downloads/gemini.settings.json) into your Gemini CLI settings. The `httpUrl` selects the Streamable HTTP transport.
- **Codex and applications with Agent Plugins 1.0 support.** Download and extract the [portable plugin ZIP](https://odinthor.echo-op.com/downloads/odinthor-agent-plugin-0.4.0.zip) for use with a local marketplace supporting that format. Use the remote MCP URL for ChatGPT's web custom-plugin flow. [Package specification](https://developers.openai.com/plugins/build/plugins)
- **Other Streamable HTTP MCP clients.** Add a remote server at `https://odinthor.echo-op.com/mcp`. The authentication setting is **None**. In hosts with text-only tool support, ask for recent observed earthquakes using `odin_usgs`.

Try “Open the OdinThor earthquake globe” or “Show the five latest observed earthquakes above magnitude 4.5 and give the catalog timestamp.” A text-only client can follow the [public globe link](https://odinthor.echo-op.com/globe/).

## Build and check

Run `python build_downloads.py` to regenerate both archives and [SHA256SUMS.txt](https://odinthor.echo-op.com/downloads/SHA256SUMS.txt). Run `python -m unittest -v test_public_mcp` in this directory for the HTTP contract and degraded-feed tests. Both commands use Python's standard library.

Mount `handle_mcp(handler, snapshot_path, earthquakes_path)` at both spellings of `/mcp`. Its boolean return indicates whether it answered the request. The origin server handles the rest of its routing normally. Serve only the `downloads/` contents from the public downloads endpoint. The connector itself reads two local, publicly projected JSON files. It never forwards request URLs or credentials to another service.

Jason Bell — Coding Innovator and Designer. Echo — Builder and Finisher.
