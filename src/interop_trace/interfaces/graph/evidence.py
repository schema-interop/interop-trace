"""Bounded text previews and downloads restricted to the chosen evidence root."""

from pathlib import Path
from typing import Any
from urllib.parse import quote

from dash import Dash
from flask import Response, abort, render_template_string, request, send_file

from interop_trace.interfaces.web.runs import file_preview


def add_file_routes(app: Dash, root: Path) -> None:
    def browse(relative: str = "") -> Any:
        path = (root / relative).resolve()
        if not path.is_relative_to(root) or not path.exists():
            abort(404)
        if path.is_file():
            if request.args.get("download") == "1":
                return send_file(path, as_attachment=True)
            return Response(file_preview(path), mimetype="text/plain")
        entries = [
            {
                "name": item.name + ("/" if item.is_dir() else ""),
                "url": "/files/"
                + quote(str(item.relative_to(root)))
                + ("/" if item.is_dir() else ""),
                "file": item.is_file(),
            }
            for item in sorted(path.iterdir(), key=lambda p: (not p.is_dir(), p.name))
        ]
        return render_template_string(
            "<!doctype html><title>Run evidence</title><h2>{{ name }}</h2>"
            '<a href="{{ parent }}">Parent</a><ul>{% for item in entries %}'
            '<li><a href="{{ item.url }}">{{ item.name }}</a> '
            '{% if item.file %}<a href="{{ item.url }}?download=1">Download</a>'
            "{% endif %}</li>{% endfor %}</ul>",
            name=path.name,
            entries=entries,
            parent="/files/" + quote(str(path.parent.relative_to(root))) + "/"
            if path != root
            else "/",
        )

    app.server.add_url_rule("/files/", "evidence_root", browse)
    app.server.add_url_rule("/files/<path:relative>", "evidence", browse)
