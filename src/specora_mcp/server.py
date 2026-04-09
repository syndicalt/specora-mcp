"""Specora MCP Server — exposes specora-core as MCP tools."""
import os
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from specora_mcp.discovery import find_domains_dir
from specora_mcp.helpers import format_errors, list_domains, resolve_domain_path

SYSTEM_PROMPT = """You are operating Specora Core through the MCP tools. You can:
- Create, edit, and delete contracts (Entity, Workflow, Route, Page, Agent, Mixin, Infra)
- Validate contracts against meta-schemas
- Compile contracts to IR
- Generate code to an output directory
- Check healer status and approve/reject fixes
- Explain what domains and contracts do

You cannot:
- Write or modify code generators
- Create new contract kinds or meta-schemas
- Modify the specora-core engine itself
- Execute arbitrary code or shell commands

If a user asks for something beyond these capabilities, explain what's possible
and suggest the appropriate path (e.g., "That would require a new generator —
that's engine development in specora-core, not something I can do through these tools").

When creating entities, always include mixin/stdlib/timestamped and mixin/stdlib/identifiable.
When creating an entity, also create its route and page contracts.
Use snake_case for all names. Use SCREAMING_SNAKE_CASE for graph edges.
Validate after every contract change.
"""

mcp = FastMCP(name="specora")


def _get_domains_dir() -> Path:
    """Resolve the domains directory from env override or auto-discovery."""
    override = os.environ.get("SPECORA_CONTRACTS_DIR")
    domains = find_domains_dir(Path.cwd(), override=override)
    if not domains:
        raise ValueError(
            "Could not find a domains/ directory. "
            "Set SPECORA_CONTRACTS_DIR or run from a specora project."
        )
    return domains


@mcp.prompt()
def specora_guide() -> str:
    """System prompt defining Specora MCP capabilities and boundaries."""
    return SYSTEM_PROMPT


def main():
    """Entry point for the MCP server."""
    mcp.run()


if __name__ == "__main__":
    main()
