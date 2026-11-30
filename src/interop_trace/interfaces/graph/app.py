"""Local Dash/Cytoscape viewer over renderer-independent graph data."""

import base64
import json
from pathlib import Path
from typing import Any

from dash import Dash, Input, Output, State, ctx, dcc, html, no_update
from dash_cytoscape import Cytoscape
from yaml import YAMLError

from interop_trace.graphs.build import build_graph
from interop_trace.graphs.config import GraphView
from interop_trace.interfaces.graph.evidence import add_file_routes
from interop_trace.interfaces.graph.presentation import edge_details, legend, stylesheet


def elements(graph: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "data": item,
            "classes": "numeric-color"
            if item.get("color_fraction") is not None
            else "",
        }
        for item in [*graph["nodes"], *graph["edges"]]
    ]


def _refine(
    view: GraphView, runs: list[str], experiments: list[str], systems: list[str]
) -> None:
    for field, selected in (("runs", runs), ("experiments", experiments)):
        if selected:
            allowed = getattr(view.select, field)
            setattr(
                view.select,
                field,
                [v for v in selected if allowed is None or v in allowed],
            )
    if systems:
        allowed = view.select.environments.get("operating_system")
        view.select.environments["operating_system"] = [
            v for v in systems if allowed is None or v in allowed
        ]


def _filter(identifier: str, label: str, options: list[str]) -> Any:
    return html.Label(
        [
            label,
            dcc.Dropdown(options, multi=True, id=identifier, placeholder="All in view"),
        ]
    )


def _layout(graph: dict[str, Any], view: GraphView) -> Any:
    return html.Main(
        [
            html.H1("Interoperability graph"),
            html.P(
                "Explore saved evidence. Edge outcomes describe contributing attempts."
            ),
            html.Div(
                [
                    _filter("runs", "Runs", graph["options"]["runs"]),
                    _filter(
                        "experiments", "Experiments", graph["options"]["experiments"]
                    ),
                    _filter(
                        "systems",
                        "Operating systems",
                        graph["options"]["operating_systems"],
                    ),
                ],
                className="filters",
            ),
            html.Details(
                [
                    html.Summary("View configuration"),
                    html.P(
                        "Filters narrow the YAML selection. Apply to refresh evidence."
                    ),
                    dcc.Textarea(
                        id="view-yaml",
                        value=view.to_yaml(),
                        style={"width": "100%", "height": "280px"},
                    ),
                    dcc.Upload(
                        html.Button("Load view YAML"),
                        id="upload",
                        multiple=False,
                        accept=".yaml,.yml",
                    ),
                ]
            ),
            html.Div(
                [
                    html.Button("Apply / Refresh", id="refresh"),
                    html.Button("Download view", id="save-view"),
                    html.Button("Download graph", id="save-graph"),
                ],
                className="actions",
            ),
            html.P(id="status"),
            html.Div(id="legend"),
            html.Div(
                [
                    Cytoscape(
                        id="graph",
                        elements=elements(graph),
                        stylesheet=stylesheet(graph),
                        layout={
                            "name": "breadthfirst",
                            "directed": True,
                            "padding": 30,
                        },
                        style={"height": "70vh", "width": "100%"},
                    ),
                    html.Aside("Click an edge to inspect its evidence.", id="details"),
                ],
                className="workspace",
            ),
            dcc.Store(id="graph-data", data=graph),
            dcc.Download(id="download"),
        ]
    )


def create_app(directory: Path, view: GraphView | None = None) -> Dash:
    """Create a read-only viewer; every refresh rereads saved records."""
    root = directory.resolve()
    view = view or GraphView()
    app = Dash(
        __name__,
        title="Interop Trace · Graph",
        assets_folder=str(Path(__file__).parent / "assets"),
    )
    app.layout = _layout(build_graph(root, view), view)
    _callbacks(app, root)
    add_file_routes(app, root)
    return app


def _callbacks(app: Dash, root: Path) -> None:
    def update(
        _: int | None,
        runs: list[str] | None,
        experiments: list[str] | None,
        systems: list[str] | None,
        text: str,
    ) -> tuple[Any, ...]:
        try:
            view = GraphView.from_yaml(text)
            _refine(view, runs or [], experiments or [], systems or [])
            graph = build_graph(root, view)
        except (OSError, ValueError, KeyError, TypeError, YAMLError) as error:
            return (
                no_update,
                no_update,
                f"Cannot display graph: {error}",
                *[no_update] * 5,
            )
        message = (
            f"{graph['selected_attempts']} of {graph['available_attempts']} attempts · "
            f"{len(graph['nodes'])} nodes · {len(graph['edges'])} edges · "
            f"{graph['unresolved_identities']} incomplete identities "
            "(retained by latest selection)"
        )
        return (
            elements(graph),
            stylesheet(graph),
            message,
            graph,
            legend(graph),
            graph["options"]["runs"],
            graph["options"]["experiments"],
            graph["options"]["operating_systems"],
        )

    app.callback(
        Output("graph", "elements"),
        Output("graph", "stylesheet"),
        Output("status", "children"),
        Output("graph-data", "data"),
        Output("legend", "children"),
        Output("runs", "options"),
        Output("experiments", "options"),
        Output("systems", "options"),
        Input("refresh", "n_clicks"),
        Input("runs", "value"),
        Input("experiments", "value"),
        Input("systems", "value"),
        State("view-yaml", "value"),
    )(update)

    def inspect(edge: dict[str, Any] | None, graph: dict[str, Any]) -> Any:
        return edge_details(graph, edge.get("id", "") if edge else "", root)

    app.callback(
        Output("details", "children"),
        Input("graph", "tapEdgeData"),
        Input("graph-data", "data"),
    )(inspect)

    def upload(contents: str | None) -> Any:
        if contents is None:
            return no_update
        try:
            text = base64.b64decode(contents.split(",", 1)[1], validate=True).decode(
                "utf-8"
            )
            return GraphView.from_yaml(text).to_yaml()
        except (ValueError, IndexError, UnicodeError, YAMLError) as error:
            return f"invalid_view: {json.dumps(str(error))}\n"

    app.callback(
        Output("view-yaml", "value"),
        Input("upload", "contents"),
        prevent_initial_call=True,
    )(upload)

    def download(
        view_clicks: int | None, graph_clicks: int | None, graph: dict[str, Any]
    ) -> dict[str, str]:
        if ctx.triggered_id == "save-view":
            return {
                "content": GraphView.model_validate(graph["view"]).to_yaml(),
                "filename": "graph-view.yaml",
            }
        return {
            "content": json.dumps(graph, indent=2, allow_nan=False) + "\n",
            "filename": "graph.json",
        }

    app.callback(
        Output("download", "data"),
        Input("save-view", "n_clicks"),
        Input("save-graph", "n_clicks"),
        State("graph-data", "data"),
        prevent_initial_call=True,
    )(download)


def serve(directory: Path, view: GraphView, port: int) -> None:
    create_app(directory, view).run(host="127.0.0.1", port=port, debug=False)
