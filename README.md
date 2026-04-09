# specora-mcp

MCP server for conversational domain building with [Specora Core](https://github.com/syndicalt/specora-core).

Talk to Claude naturally — "build me a helpdesk app" — and the MCP tools handle contracts, validation, generation, and healing behind the scenes.

## Install

```bash
pip install specora-mcp
```

Or from source:

```bash
git clone https://github.com/syndicalt/specora-mcp
cd specora-mcp
pip install -e ".[dev]"
```

## Configure Claude Code

Add to `~/.claude.json` (global) or `.mcp.json` (per-project):

**Global** (`~/.claude.json` — add the `mcpServers` key):

```json
{
  "mcpServers": {
    "specora": {
      "command": "python",
      "args": ["-m", "specora_mcp.server"],
      "env": {}
    }
  }
}
```

**Per-project** (`.mcp.json` in your project root):

```json
{
  "mcpServers": {
    "specora": {
      "command": "python",
      "args": ["-m", "specora_mcp.server"],
      "env": {}
    }
  }
}
```

With a custom contracts directory:

```json
{
  "mcpServers": {
    "specora": {
      "command": "python",
      "args": ["-m", "specora_mcp.server"],
      "env": {
        "SPECORA_CONTRACTS_DIR": "/path/to/your/contracts"
      }
    }
  }
}
```

## Auto-Discovery

The server automatically finds your project's `domains/` directory by walking up from Claude Code's working directory. No configuration needed for standard project layouts.

Override with `SPECORA_CONTRACTS_DIR` environment variable for non-standard layouts.

## Available Tools

| Tool | What it does |
|------|-------------|
| `list_domains_tool` | List all domains in the project |
| `list_contracts` | List contracts in a domain |
| `read_contract` | Read a contract's YAML |
| `add_entity` | Create entity + route + page contracts |
| `add_workflow` | Create a workflow (state machine) contract |
| `validate` | Validate contracts against meta-schemas |
| `compile_domain` | Compile to IR and show summary |
| `generate` | Generate full production app |
| `healer_status` | Check healer queue |
| `healer_approve` | Approve a proposed fix |
| `healer_reject` | Reject a proposed fix |
| `explain` | Explain a domain or contract in plain language |

## Example Conversation

```
You: "I need a helpdesk app with tickets, customers, and agents"

Claude: [calls add_entity x3, add_workflow for ticket lifecycle]
        Created 3 entities with routes and pages. All valid.
        Want me to generate the app?

You: "Yes, output to ~/projects/helpdesk"

Claude: [calls generate]
        Generated 45 files. Run:
          docker compose up -d --build
          cd frontend && npm install && npm run dev

You: "Add a priority field to tickets — critical, high, medium, low"

Claude: [calls read_contract, updates entity, calls validate, calls generate]
        Done. Ticket updated with priority enum. App regenerated.
```

## Development

```bash
pip install -e ".[dev]"
pytest
```

## License

Apache 2.0
