"""Bounded file previews and downloads shared by the NiceGUI graph page."""

from html import escape
from pathlib import Path
from urllib.parse import quote

from fastapi import HTTPException
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse, Response
from nicegui import app

from interop_trace.interfaces.web.runs import file_preview


def add_file_routes(root: Path) -> None:
    @app.get("/graph/files/", response_model=None)
    @app.get("/graph/files/{relative:path}", response_model=None)
    def browse(relative: str = "", download: bool = False) -> Response:
        path = (root / relative).resolve()
        if not path.is_relative_to(root) or not path.exists():
            raise HTTPException(404)
        if path.is_file():
            return (
                FileResponse(path, filename=path.name)
                if download
                else PlainTextResponse(file_preview(path))
            )
        parent = (
            "/graph/files/" + quote(str(path.parent.relative_to(root)))
            if path != root
            else "/"
        )
        entries = []
        for item in sorted(path.iterdir(), key=lambda p: (not p.is_dir(), p.name)):
            url = "/graph/files/" + quote(str(item.relative_to(root)))
            name = item.name + ("/" if item.is_dir() else "")
            link = f'<li><a href="{url}">{escape(name)}</a>'
            if item.is_file():
                link += f' <a href="{url}?download=true">Download</a>'
            entries.append(link + "</li>")
        return HTMLResponse(
            f"<!doctype html><title>Run evidence</title><h2>{escape(path.name)}</h2>"
            f'<a href="{parent}">Parent</a><ul>{"".join(entries)}</ul>'
        )
