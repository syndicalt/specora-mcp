"""Shared utilities for the MCP server."""
from __future__ import annotations

from pathlib import Path


def format_errors(errors: list) -> str:
    """Format validation errors into a readable string."""
    if not errors:
        return "No errors."
    lines = []
    for e in errors:
        severity = getattr(e, "severity", "error")
        fqn = getattr(e, "contract_fqn", "?")
        msg = getattr(e, "message", str(e))
        lines.append(f"[{severity}] {fqn}: {msg}")
    return "\n".join(lines)


def list_domains(domains_dir: Path) -> list[str]:
    """List available domain names."""
    if not domains_dir.is_dir():
        return []
    return [
        d.name for d in sorted(domains_dir.iterdir())
        if d.is_dir() and not d.name.startswith(".")
    ]


def resolve_domain_path(domains_dir: Path, domain: str) -> Path:
    """Resolve a domain name to its full path."""
    return domains_dir / domain
