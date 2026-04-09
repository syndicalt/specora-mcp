"""Specora MCP Server — exposes specora-core as MCP tools."""
from mcp.server.fastmcp import FastMCP

mcp = FastMCP(name="specora")


def main():
    """Entry point for the MCP server."""
    mcp.run()


if __name__ == "__main__":
    main()
