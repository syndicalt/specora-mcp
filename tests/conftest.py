"""Shared test fixtures for specora-mcp."""
import pytest
from pathlib import Path


@pytest.fixture
def tmp_project(tmp_path):
    """Create a temporary project with a domains/ directory."""
    domains = tmp_path / "domains" / "test"
    domains.mkdir(parents=True)
    return tmp_path


@pytest.fixture
def tmp_domain(tmp_project):
    """Return the test domain path."""
    return tmp_project / "domains" / "test"
