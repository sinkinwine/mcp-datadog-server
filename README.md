# Datadog MCP Server

An MCP server that exposes Datadog monitors, metrics, and APM traces as tools for AI assistants like Claude.

## Tools

| Tool | Description |
|------|-------------|
| `get_monitors` | List and filter Datadog monitors by name, tags, or monitor tags |
| `query_metrics` | Query timeseries metrics (e.g. `avg:system.cpu.user{env:prod}`) |
| `query_apm_traces` | Search APM spans/traces with Datadog query syntax |

## Prerequisites

- Python 3.11+
- [Poetry](https://python-poetry.org/docs/#installation)
- Datadog API and Application keys ([create them here](https://app.datadoghq.com/organization-settings/api-keys))

## Installation

```bash
git clone <repo-url>
cd mcp-datadog-server
poetry install
```

## Configuration

Set your Datadog credentials as environment variables:

```bash
export DD_API_KEY="your-api-key"
export DD_APP_KEY="your-app-key"
export DD_SITE="datadoghq.com"  # optional, defaults to datadoghq.com
```

## Usage with Claude Code

Add the server to your `.mcp.json` (project-level or `~/.claude/.mcp.json` for global):

```json
{
  "mcpServers": {
    "datadog": {
      "type": "stdio",
      "command": "poetry",
      "args": [
        "run",
        "--directory", "/absolute/path/to/mcp-datadog-server",
        "python", "server.py"
      ],
      "env": {
        "DD_API_KEY": "${DD_API_KEY}",
        "DD_APP_KEY": "${DD_APP_KEY}",
        "DD_SITE": "datadoghq.com"
      }
    }
  }
}
```

Then restart Claude Code or run `/mcp` to connect.

## Usage with Claude Desktop

Add to your Claude Desktop config (`~/Library/Application Support/Claude/claude_desktop_config.json` on macOS):

```json
{
  "mcpServers": {
    "datadog": {
      "command": "poetry",
      "args": [
        "run",
        "--directory", "/absolute/path/to/mcp-datadog-server",
        "python", "server.py"
      ],
      "env": {
        "DD_API_KEY": "your-api-key",
        "DD_APP_KEY": "your-app-key",
        "DD_SITE": "datadoghq.com"
      }
    }
  }
}
```

Restart Claude Desktop to pick up the new server.

## Example Prompts

Once connected, you can ask:

- "List all monitors tagged with `env:prod`"
- "What is the current value of `system.cpu.user`?"
- "Show me the latest error traces for `service:my-api`"
- "Query `avg:system.mem.used{*}` over the last 6 hours"
