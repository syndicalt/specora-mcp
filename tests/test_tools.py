"""Tests for contract CRUD tools."""
import pytest
import yaml
from pathlib import Path


class TestListContracts:
    def test_lists_contracts_in_domain(self, tmp_domain):
        entities = tmp_domain / "entities"
        entities.mkdir()
        contract = {
            "apiVersion": "specora.dev/v1",
            "kind": "Entity",
            "metadata": {"name": "task", "domain": "test", "description": "A task"},
            "requires": [],
            "spec": {"fields": {"title": {"type": "string", "required": True}}},
        }
        (entities / "task.contract.yaml").write_text(
            yaml.dump(contract, default_flow_style=False), encoding="utf-8"
        )
        from specora_mcp.server import _list_contracts
        result = _list_contracts(str(tmp_domain))
        assert "task" in result
        assert "Entity" in result


class TestReadContract:
    def test_reads_existing_contract(self, tmp_domain):
        entities = tmp_domain / "entities"
        entities.mkdir()
        (entities / "task.contract.yaml").write_text(
            "apiVersion: specora.dev/v1\nkind: Entity\n", encoding="utf-8"
        )
        from specora_mcp.server import _read_contract
        result = _read_contract(str(tmp_domain), "entity", "task")
        assert "specora.dev/v1" in result

    def test_read_missing_contract(self, tmp_domain):
        from specora_mcp.server import _read_contract
        result = _read_contract(str(tmp_domain), "entity", "missing")
        assert "not found" in result.lower()


class TestAddEntity:
    def test_creates_entity_route_page(self, tmp_domain):
        from specora_mcp.server import _add_entity
        result = _add_entity(
            domain_path=str(tmp_domain),
            name="customer",
            domain="test",
            description="A customer",
            fields={"name": {"type": "string", "required": True}, "email": {"type": "email"}},
        )
        assert "customer" in result.lower()
        assert (tmp_domain / "entities" / "customer.contract.yaml").exists()
        assert (tmp_domain / "routes" / "customers.contract.yaml").exists()
        assert (tmp_domain / "pages" / "customers.contract.yaml").exists()


class TestValidate:
    def test_validate_valid_domain(self, tmp_domain):
        from specora_mcp.server import _add_entity, _validate
        _add_entity(str(tmp_domain), "task", "test", "A task",
                     {"title": {"type": "string", "required": True}})
        result = _validate(str(tmp_domain))
        assert "valid" in result.lower() or "0 errors" in result.lower()


class TestCompile:
    def test_compile_returns_summary(self, tmp_domain):
        from specora_mcp.server import _add_entity, _compile
        _add_entity(str(tmp_domain), "task", "test", "A task",
                     {"title": {"type": "string", "required": True}})
        result = _compile(str(tmp_domain))
        assert "task" in result.lower()


class TestGenerate:
    def test_generate_creates_output(self, tmp_domain, tmp_path):
        from specora_mcp.server import _add_entity, _generate
        _add_entity(str(tmp_domain), "task", "test", "A task",
                     {"title": {"type": "string", "required": True}})
        output = tmp_path / "output"
        output.mkdir()
        result = _generate(str(tmp_domain), str(output), ["fastapi-prod"])
        assert "generated" in result.lower()
        assert any(output.rglob("*.py"))


class TestAddWorkflow:
    def test_creates_workflow(self, tmp_domain):
        from specora_mcp.server import _add_workflow
        result = _add_workflow(
            domain_path=str(tmp_domain),
            name="task_lifecycle",
            domain="test",
            data={
                "initial": "open",
                "states": {
                    "open": {"label": "Open"},
                    "closed": {"label": "Closed", "terminal": True},
                },
                "transitions": {"open": ["closed"]},
                "description": "Task lifecycle",
            },
        )
        assert "task_lifecycle" in result
        assert (tmp_domain / "workflows" / "task_lifecycle.contract.yaml").exists()


class TestEndToEnd:
    def test_full_workflow(self, tmp_domain, tmp_path):
        """Create domain, validate, compile, generate — full loop."""
        from specora_mcp.server import (
            _add_entity, _add_workflow, _validate, _compile, _generate,
        )

        # Create workflow
        _add_workflow(
            str(tmp_domain), "task_lifecycle", "test",
            {
                "description": "Task lifecycle",
                "initial": "open",
                "states": {
                    "open": {"label": "Open", "category": "open"},
                    "done": {"label": "Done", "category": "closed", "terminal": True},
                },
                "transitions": {"open": ["done"]},
            },
        )

        # Create entity with state machine
        _add_entity(
            str(tmp_domain), "task", "test", "A task",
            fields={
                "title": {"type": "string", "required": True},
                "priority": {"type": "string", "enum": ["high", "medium", "low"]},
            },
            state_machine="workflow/test/task_lifecycle",
        )

        # Validate
        result = _validate(str(tmp_domain))
        assert "error" not in result.lower() or "0 error" in result.lower()

        # Compile
        result = _compile(str(tmp_domain))
        assert "task" in result.lower()

        # Generate
        output = tmp_path / "output"
        output.mkdir()
        result = _generate(str(tmp_domain), str(output), ["fastapi-prod"])
        assert "generated" in result.lower()
        assert (output / "backend" / "app.py").exists()
