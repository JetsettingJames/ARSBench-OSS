"""Tests verifying MCP server has been completely removed.

The benchmark now runs entirely in-process with the World layer.
MCP server adds unnecessary complexity for a measurement instrument.
"""

import pytest
from importlib import import_module


def test_mcp_server_module_does_not_exist():
    """MCP server module should be completely removed."""
    with pytest.raises(ImportError):
        import_module("arsbench.mcp_server")


def test_no_mcp_server_in_cli():
    """CLI should not have 'serve' command for MCP server if a CLI is shipped."""
    import importlib.util

    if importlib.util.find_spec("arsbench.cli") is None:
        return

    from arsbench.cli import app
    
    # Get list of commands
    commands = [cmd.name for cmd in app.registered_commands]
    
    # Should not have 'serve' command
    assert "serve" not in commands


def test_world_does_not_import_mcp():
    """World layer should not import anything from mcp_server."""
    import arsbench.world.world as world_module
    import inspect
    
    source = inspect.getsource(world_module)
    
    # Should have no MCP imports
    assert "mcp_server" not in source.lower()
    assert "fastmcp" not in source.lower()


def test_no_mcp_dependencies_in_pyproject():
    """pyproject.toml should not list MCP-specific dependencies."""
    import tomli
    from pathlib import Path
    
    pyproject_path = Path(__file__).parent.parent.parent / "pyproject.toml"
    with open(pyproject_path, "rb") as f:
        pyproject = tomli.load(f)
    
    deps = pyproject.get("project", {}).get("dependencies", [])
    deps_str = " ".join(deps).lower()
    
    # Should not have fastmcp or mcp-related dependencies
    assert "fastmcp" not in deps_str
    assert "mcp-server" not in deps_str


def test_no_serve_command_in_readme():
    """README should not reference 'serve' command."""
    from pathlib import Path
    
    readme_path = Path(__file__).parent.parent.parent / "README.md"
    readme_text = readme_path.read_text().lower()
    
    # Should not have serve command examples
    assert "arsbench serve" not in readme_text


def test_world_is_only_execution_mode():
    """World should be the only execution mode, no MCP server option."""
    from arsbench.world import World
    
    # World should be directly importable
    assert World is not None
    
    # Should not have server-related methods
    assert not hasattr(World, "start_server")
    assert not hasattr(World, "as_mcp_server")


def test_no_mcp_server_directory():
    """src/arsbench/mcp_server directory should not exist."""
    from pathlib import Path
    
    mcp_server_dir = Path(__file__).parent.parent.parent / "src" / "arsbench" / "mcp_server"
    
    # Directory should be deleted
    assert not mcp_server_dir.exists(), "MCP server directory should be removed"


def test_simplified_architecture_no_mcp():
    """Architecture should be Harness → World → Eval, no MCP layer."""
    # The three layers that should exist
    
    # No MCP server layer
    with pytest.raises(ImportError):
        import_module("arsbench.mcp_server")


def test_no_fastmcp_imports_anywhere():
    """No part of the codebase should import fastmcp."""
    from pathlib import Path
    
    src_dir = Path(__file__).parent.parent.parent / "src" / "arsbench"
    
    for py_file in src_dir.rglob("*.py"):
        if "__pycache__" in str(py_file):
            continue
        
        content = py_file.read_text()
        
        # Should not import fastmcp
        assert "from fastmcp" not in content.lower()
        assert "import fastmcp" not in content.lower()
