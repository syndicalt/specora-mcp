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


def _validate(domain_path: str) -> str:
    """Validate all contracts in a domain."""
    from forge.parser.loader import load_all_contracts
    from forge.parser.validator import validate_all

    p = Path(domain_path)
    if not p.exists():
        return f"Domain path not found: {domain_path}"
    contracts = load_all_contracts(p)
    errors = validate_all(contracts)
    real_errors = [e for e in errors if e.severity == "error"]
    warnings = [e for e in errors if e.severity != "error"]

    if not errors:
        return f"All {len(contracts)} contracts are valid."
    parts = []
    if real_errors:
        parts.append(f"{len(real_errors)} error(s):\n{format_errors(real_errors)}")
    if warnings:
        parts.append(f"{len(warnings)} warning(s):\n{format_errors(warnings)}")
    return "\n\n".join(parts)


def _compile(domain_path: str) -> str:
    """Compile contracts and return IR summary."""
    from forge.ir.compiler import Compiler, CompilationError

    try:
        compiler = Compiler(contract_root=Path(domain_path))
        ir = compiler.compile()
        return ir.summary()
    except CompilationError as e:
        return "Compilation failed:\n" + "\n".join(str(err) for err in e.errors)
    except Exception as e:
        return f"Error: {e}"


def _generate(domain_path: str, output_path: str, targets: list[str] | None = None) -> str:
    """Compile and generate code."""
    from forge.ir.compiler import Compiler, CompilationError

    if targets is None:
        targets = ["fastapi-prod", "postgres", "docker", "tests", "nextjs", "migrations"]

    try:
        compiler = Compiler(contract_root=Path(domain_path))
        ir = compiler.compile()
    except CompilationError as e:
        return "Compilation failed:\n" + "\n".join(str(err) for err in e.errors)
    except Exception as e:
        return f"Error: {e}"

    from forge.targets.typescript.gen_types import TypeScriptGenerator
    from forge.targets.fastapi.gen_routes import FastAPIGenerator
    from forge.targets.postgres.gen_ddl import PostgresGenerator
    from forge.targets.fastapi_prod.generator import (
        FastAPIProductionGenerator, DockerGenerator, TestSuiteGenerator,
    )
    from forge.targets.nextjs.generator import NextJSGenerator

    registry = {
        "typescript": TypeScriptGenerator,
        "fastapi": FastAPIGenerator,
        "postgres": PostgresGenerator,
        "fastapi-prod": FastAPIProductionGenerator,
        "docker": DockerGenerator,
        "tests": TestSuiteGenerator,
        "nextjs": NextJSGenerator,
    }

    out = Path(output_path)
    total = 0
    generated_names = []

    for name in targets:
        cls = registry.get(name)
        if not cls:
            continue
        gen = cls()
        try:
            files = gen.generate(ir)
            for f in files:
                p = out / f.path
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(f.content, encoding="utf-8")
                total += 1
            generated_names.append(gen.name())
        except Exception as e:
            generated_names.append(f"{name} (error: {e})")

    # Auto-create .env
    env_example = out / ".env.example"
    env_file = out / ".env"
    if env_example.exists() and not env_file.exists():
        import shutil
        shutil.copy2(env_example, env_file)

    return f"Generated {total} files in {output_path} using: {', '.join(generated_names)}"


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


def _explain_contract(fqn: str, contract: dict) -> str:
    """Build a plain-language explanation of a single contract."""
    kind = contract.get("kind", "?")
    meta = contract.get("metadata", {})
    spec = contract.get("spec", {})
    desc = meta.get("description", "")
    lines = [f"**{fqn}** ({kind})"]
    if desc:
        lines.append(f"  {desc}")
    if kind == "Entity":
        fields = spec.get("fields", {})
        lines.append(f"  Fields: {', '.join(fields.keys())}")
        refs = [f for f, d in fields.items() if isinstance(d, dict) and "references" in d]
        if refs:
            lines.append(f"  References: {', '.join(refs)}")
        if spec.get("state_machine"):
            lines.append(f"  State machine: {spec['state_machine']}")
    elif kind == "Workflow":
        lines.append(f"  Initial state: {spec.get('initial', '?')}")
        states = spec.get("states", {})
        lines.append(f"  States: {', '.join(states.keys())}")
        transitions = spec.get("transitions", {})
        for src, tgts in transitions.items():
            lines.append(f"    {src} -> {', '.join(tgts)}")
    elif kind == "Route":
        endpoints = spec.get("endpoints", [])
        lines.append(f"  Base path: {spec.get('base_path', '/')}")
        for ep in endpoints:
            lines.append(f"    {ep.get('method', '?')} {ep.get('path', '/')} — {ep.get('summary', '')}")
    return "\n".join(lines)


def _explain_domain(domain: str, contracts: dict) -> str:
    """Build a plain-language explanation of a whole domain."""
    by_kind: dict[str, list] = {}
    for fqn, c in contracts.items():
        kind = c.get("kind", "?")
        if c.get("metadata", {}).get("domain") == "stdlib":
            continue
        by_kind.setdefault(kind, []).append((fqn, c))
    lines = [f"**Domain: {domain}** — {len(contracts)} contracts\n"]
    for kind in ["Entity", "Workflow", "Route", "Page", "Agent", "Infra", "Mixin"]:
        items = by_kind.get(kind, [])
        if not items:
            continue
        lines.append(f"  {kind}s ({len(items)}):")
        for fqn, c in items:
            desc = c.get("metadata", {}).get("description", "")
            lines.append(f"    {fqn} — {desc}")
    return "\n".join(lines)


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


@mcp.tool()
def validate(domain: str) -> str:
    """Validate all contracts in a domain against meta-schemas.
    Args:
        domain: Domain name (e.g., "helpdesk")
    """
    domains_dir = _get_domains_dir()
    domain_path = resolve_domain_path(domains_dir, domain)
    return _validate(str(domain_path))


@mcp.tool()
def compile_domain(domain: str) -> str:
    """Compile contracts into IR and return a summary.
    Args:
        domain: Domain name (e.g., "helpdesk")
    """
    domains_dir = _get_domains_dir()
    domain_path = resolve_domain_path(domains_dir, domain)
    return _compile(str(domain_path))


@mcp.tool()
def generate(domain: str, output: str = "", targets: list[str] | None = None) -> str:
    """Compile contracts and generate a full production app.
    Args:
        domain: Domain name (e.g., "helpdesk")
        output: Output directory path (defaults to ./runtime/)
        targets: List of generators (defaults to prod stack)
    """
    domains_dir = _get_domains_dir()
    domain_path = resolve_domain_path(domains_dir, domain)
    output_path = output or str(domains_dir.parent / "runtime")
    return _generate(str(domain_path), output_path, targets)


@mcp.tool()
def healer_status(domain: str = "") -> str:
    """Check the healer queue status.
    Args:
        domain: Domain name (optional, for context)
    """
    try:
        from healer.queue import HealerQueue
        queue = HealerQueue()
        stats = queue.stats()
        tickets = queue.list_tickets()

        lines = [f"Healer Queue: {stats.get('total', 0)} tickets"]
        for status, count in stats.get("by_status", {}).items():
            lines.append(f"  {status}: {count}")
        if tickets:
            lines.append("\nRecent tickets:")
            for t in tickets[:5]:
                lines.append(f"  [{t.status.value}] {t.id[:8]}: {t.error[:80]}")
        return "\n".join(lines)
    except Exception as e:
        return f"Healer not available: {e}"


@mcp.tool()
def healer_approve(ticket_id: str) -> str:
    """Approve a proposed healer fix and apply it.
    Args:
        ticket_id: The ticket UUID to approve
    """
    try:
        from healer.queue import HealerQueue
        from healer.pipeline import HealerPipeline
        domains_dir = _get_domains_dir()
        queue = HealerQueue()
        pipeline = HealerPipeline(queue=queue, domains_root=domains_dir)
        success = pipeline.approve_ticket(ticket_id)
        if success:
            return f"Approved and applied fix for ticket {ticket_id[:8]}."
        return f"Could not approve ticket {ticket_id[:8]} — check status."
    except Exception as e:
        return f"Error: {e}"


@mcp.tool()
def healer_reject(ticket_id: str, reason: str = "") -> str:
    """Reject a proposed healer fix.
    Args:
        ticket_id: The ticket UUID to reject
        reason: Why the fix was rejected
    """
    try:
        from healer.queue import HealerQueue, TicketStatus
        queue = HealerQueue()
        queue.update_status(ticket_id, TicketStatus.REJECTED, resolution_note=reason)
        return f"Rejected ticket {ticket_id[:8]}."
    except Exception as e:
        return f"Error: {e}"


@mcp.tool()
def explain(domain: str, contract_fqn: str = "") -> str:
    """Explain what a domain or specific contract does, in plain language.
    Args:
        domain: Domain name (e.g., "helpdesk")
        contract_fqn: Optional specific contract FQN (e.g., "entity/helpdesk/ticket")
    """
    domains_dir = _get_domains_dir()
    domain_path = resolve_domain_path(domains_dir, domain)
    from forge.parser.loader import load_all_contracts
    contracts = load_all_contracts(domain_path)
    if not contracts:
        return f"Domain '{domain}' has no contracts."
    if contract_fqn:
        contract = contracts.get(contract_fqn)
        if not contract:
            return f"Contract not found: {contract_fqn}"
        return _explain_contract(contract_fqn, contract)
    return _explain_domain(domain, contracts)


# ---------------------------------------------------------------------------
# Prompt and entry point
# ---------------------------------------------------------------------------


@mcp.prompt()
def specora_guide() -> str:
    """System prompt defining Specora MCP capabilities and boundaries."""
    return SYSTEM_PROMPT


def main():
    """Entry point for the MCP server."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
