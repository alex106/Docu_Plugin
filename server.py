"""Docu MCP server. The plugin starts this over stdio."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mcp.server.fastmcp import FastMCP

from paths import project_root
from render import docu_convert_pdf as docu_convert_pdf_render
from render import docu_convert_wrd as docu_convert_wrd_render
from render import docu_create_pdf as docu_create_pdf_render
from render import docu_create_wrd as docu_create_wrd_render

mcp = FastMCP("docu")


def docu_create_pdf(markdown: str, insertions: list | None = None, title: str | None = None, direction: str = "auto", output_path: str | None = None) -> dict:
    return docu_create_pdf_render(project_root(), markdown=markdown, insertions=insertions, title=title, direction=direction, output_path=output_path)


def docu_convert_pdf(source_path: str, insertions: list | None = None, title: str | None = None, direction: str = "auto", output_path: str | None = None) -> dict:
    return docu_convert_pdf_render(project_root(), source_path=source_path, insertions=insertions, title=title, direction=direction, output_path=output_path)


def docu_create_wrd(markdown: str, insertions: list | None = None, title: str | None = None, direction: str = "auto", output_path: str | None = None) -> dict:
    return docu_create_wrd_render(project_root(), markdown=markdown, insertions=insertions, title=title, direction=direction, output_path=output_path)


def docu_convert_wrd(source_path: str, insertions: list | None = None, title: str | None = None, direction: str = "auto", output_path: str | None = None) -> dict:
    return docu_convert_wrd_render(project_root(), source_path=source_path, insertions=insertions, title=title, direction=direction, output_path=output_path)


def serve() -> None:
    mcp.tool(name="docu_create_pdf")(docu_create_pdf)
    mcp.tool(name="docu_convert_pdf")(docu_convert_pdf)
    mcp.tool(name="docu_create_wrd")(docu_create_wrd)
    mcp.tool(name="docu_convert_wrd")(docu_convert_wrd)
    mcp.run(transport="stdio")


if __name__ == "__main__":
    serve()
