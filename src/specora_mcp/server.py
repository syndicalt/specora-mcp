"""Specora MCP Server — exposes specora-core as MCP tools."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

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


# ---------------------------------------------------------------------------
# Kind → subdirectory mapping
# ---------------------------------------------------------------------------
KIND_TO_DIR = {
    "entity": "entities",
    "workflow": "workflows",
    "route": "routes",
    "page": "pages",
    "agent": "agents",
    "mixin": "mixins",
    "infra": "infra",
}


# ---------------------------------------------------------------------------
# Internal (testable) functions
# ---------------------------------------------------------------------------


def _list_contracts(domain_path: str) -> str:
    """Load contracts in *domain_path* and return a formatted summary."""
    from forge.parser.loader import load_all_contracts

    contracts = load_all_contracts(Path(domain_path), include_stdlib=False)
    if not contracts:
        return "No contracts found."

    lines: list[str] = []
    for fqn, contract in sorted(contracts.items()):
        kind = contract.get("kind", "?")
        desc = (contract.get("metadata") or {}).get("description", "")
        lines.append(f"- {fqn}  ({kind})  {desc}")
    return "\n".join(lines)


def _read_contract(domain_path: str, kind: str, name: str) -> str:
    """Read a single contract YAML file and return its contents."""
    subdir = KIND_TO_DIR.get(kind.lower())
    if subdir is None:
        return f"Unknown contract kind: {kind}"

    path = Path(domain_path) / subdir / f"{name}.contract.yaml"
    if not path.exists():
        return f"Contract not found: {path}"

    return path.read_text(encoding="utf-8")


def _add_entity(
    domain_path: str,
    name: str,
    domain: str,
    description: str,
    fields: dict,
    mixins: Optional[list[str]] = None,
    state_machine: Optional[str] = None,
) -> str:
    """Create entity + route + page contracts and write them to disk."""
    from factory.emitters.entity_emitter import emit_entity
    from factory.emitters.page_emitter import emit_page
    from factory.emitters.route_emitter import emit_route
    from forge.normalize import normalize_name

    name = normalize_name(name)
    base = Path(domain_path)

    if mixins is None:
        mixins = ["mixin/stdlib/timestamped", "mixin/stdlib/identifiable"]

    data: dict = {
        "description": description,
        "fields": fields,
        "mixins": mixins,
    }
    if state_machine:
        data["state_machine"] = state_machine

    entity_yaml = emit_entity(name, domain, data)
    entities_dir = base / "entities"
    entities_dir.mkdir(parents=True, exist_ok=True)
    (entities_dir / f"{name}.contract.yaml").write_text(entity_yaml, encoding="utf-8")

    # Pluralised name for route / page
    plural = name + "s"
    entity_fqn = f"entity/{domain}/{name}"

    route_yaml = emit_route(plural, domain, entity_fqn)
    routes_dir = base / "routes"
    routes_dir.mkdir(parents=True, exist_ok=True)
    (routes_dir / f"{plural}.contract.yaml").write_text(route_yaml, encoding="utf-8")

    field_names = list(fields.keys())
    page_yaml = emit_page(plural, domain, entity_fqn, field_names)
    pages_dir = base / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    (pages_dir / f"{plural}.contract.yaml").write_text(page_yaml, encoding="utf-8")

    return (
        f"Created entity '{name}' with route and page contracts in {base}.\n"
        f"  - entities/{name}.contract.yaml\n"
        f"  - routes/{plural}.contract.yaml\n"
        f"  - pages/{plural}.contract.yaml"
    )


def _add_workflow(
    domain_path: str,
    name: str,
    domain: str,
    data: dict,
) -> str:
    """Create a workflow contract and write it to disk."""
    from factory.emitters.workflow_emitter import emit_workflow
    from forge.normalize import normalize_name

    name = normalize_name(name)
    base = Path(domain_path)

    workflow_yaml = emit_workflow(name, domain, data)
    workflows_dir = base / "workflows"
    workflows_dir.mkdir(parents=True, exist_ok=True)
    (workflows_dir / f"{name}.contract.yaml").write_text(
        workflow_yaml, encoding="utf-8"
    )

    return f"Created workflow '{name}' at workflows/{name}.contract.yaml"


# ---------------------------------------------------------------------------
# MCP tool wrappers
# ---------------------------------------------------------------------------


@mcp.tool()
def list_domains_tool() -> str:
    """List all available domains in the project."""
    domains = list_domains(_get_domains_dir())
    if not domains:
        return "No domains found."
    return "\n".join(f"- {d}" for d in domains)


@mcp.tool()
def list_contracts(domain: str) -> str:
    """List all contracts in a domain."""
    path = resolve_domain_path(_get_domains_dir(), domain)
    return _list_contracts(str(path))


@mcp.tool()
def read_contract(domain: str, kind: str, name: str) -> str:
    """Read a contract YAML file.

    Args:
        domain: Domain name (e.g. 'helpdesk').
        kind: Contract kind — entity, workflow, route, page, agent, mixin, or infra.
        name: Contract name (snake_case, without extension).
    """
    path = resolve_domain_path(_get_domains_dir(), domain)
    return _read_contract(str(path), kind, name)


@mcp.tool()
def add_entity(
    domain: str,
    name: str,
    description: str,
    fields: dict,
    mixins: Optional[list[str]] = None,
    state_machine: Optional[str] = None,
) -> str:
    """Create an entity with its route and page contracts.

    Args:
        domain: Domain name.
        name: Entity name (snake_case).
        description: Human-readable description.
        fields: Field definitions dict.
        mixins: Optional list of mixin FQNs. Defaults to timestamped + identifiable.
        state_machine: Optional workflow FQN for state machine.
    """
    path = resolve_domain_path(_get_domains_dir(), domain)
    return _add_entity(str(path), name, domain, description, fields, mixins, state_machine)


@mcp.tool()
def add_workflow(
    domain: str,
    name: str,
    initial: str,
    states: dict,
    transitions: dict,
    description: str = "",
) -> str:
    """Create a workflow contract.

    Args:
        domain: Domain name.
        name: Workflow name (snake_case).
        initial: Initial state name.
        states: Dict of state definitions.
        transitions: Dict of source_state -> [target_states].
        description: Optional human-readable description.
    """
    path = resolve_domain_path(_get_domains_dir(), domain)
    data = {
        "initial": initial,
        "states": states,
        "transitions": transitions,
    }
    if description:
        data["description"] = description
    return _add_workflow(str(path), name, domain, data)


# ---------------------------------------------------------------------------
# Prompt and entry point
# ---------------------------------------------------------------------------


@mcp.prompt()
def specora_guide() -> str:
    """System prompt defining Specora MCP capabilities and boundaries."""
    return SYSTEM_PROMPT


def main():
    """Entry point for the MCP server."""
    mcp.run()


if __name__ == "__main__":
    main()
