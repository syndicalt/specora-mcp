"""Tests for project auto-discovery."""
import pytest
from pathlib import Path
from specora_mcp.discovery import find_project_root, find_domains_dir


class TestFindProjectRoot:
    def test_finds_domains_in_cwd(self, tmp_project):
        root = find_project_root(tmp_project)
        assert root == tmp_project

    def test_finds_domains_in_parent(self, tmp_project):
        subdir = tmp_project / "some" / "nested" / "dir"
        subdir.mkdir(parents=True)
        root = find_project_root(subdir)
        assert root == tmp_project

    def test_returns_none_when_no_domains(self, tmp_path):
        root = find_project_root(tmp_path)
        assert root is None

    def test_stops_at_filesystem_root(self, tmp_path):
        empty = tmp_path / "empty"
        empty.mkdir()
        root = find_project_root(empty)
        assert root is None


class TestFindDomainsDir:
    def test_finds_domains(self, tmp_project):
        domains = find_domains_dir(tmp_project)
        assert domains == tmp_project / "domains"

    def test_override_path(self, tmp_path):
        custom = tmp_path / "my_contracts"
        custom.mkdir()
        domains = find_domains_dir(tmp_path, override=str(custom))
        assert domains == custom

    def test_override_missing_returns_none(self, tmp_path):
        domains = find_domains_dir(tmp_path, override="/nonexistent/path")
        assert domains is None
