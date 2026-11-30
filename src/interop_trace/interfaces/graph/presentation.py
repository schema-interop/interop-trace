"""Display graph summaries and evidence without interpreting scientific logs."""

import json
from pathlib import Path
from typing import Any
from urllib.parse import quote

from dash import html

_BASE_STYLES = json.loads((Path(__file__).parent / "assets/cytoscape.json").read_text())


def stylesheet(graph: dict[str, Any]) -> list[dict[str, Any]]:
    palette = graph["view"]["edges"]["color"]["palette"]
    low, high = palette.get("low", "#cbd5e1"), palette.get("high", "#1d4ed8")
    gradient = f"mapData(color_fraction, 0, 1, {low}, {high})"
    return [
        *_BASE_STYLES,
        {
            "selector": "edge.numeric-color",
            "style": {
                "line-color": gradient,
                "target-arrow-color": gradient,
            },
        },
    ]


def _table(rows: list[list[Any]]) -> Any:
    return html.Table(
        [html.Tbody([html.Tr([html.Td(value) for value in row]) for row in rows])]
    )


def _counts(values: dict[str, int]) -> str:
    return ", ".join(f"{key}: {value}" for key, value in values.items())


def legend(graph: dict[str, Any]) -> Any:
    labels = {
        str(edge["calculations"]["color"]["value"]): edge["color"]
        for edge in graph["edges"]
        if edge["color_fraction"] is None
    }
    return html.Div(
        [
            html.P(
                " · ".join(
                    f"{name.replace('_', ' ').title()}: "
                    f"{encoding['aggregate']}({encoding['field']})"
                    for name, encoding in graph["view"]["edges"].items()
                )
            ),
            html.P(
                [
                    html.Span(f"● {label}  ", style={"color": color})
                    for label, color in labels.items()
                ]
            ),
        ]
    )


def edge_details(graph: dict[str, Any], edge_id: str, root: Path) -> Any:
    edge = next((e for e in graph["edges"] if e["id"] == edge_id), None)
    if edge is None:
        return "Click an edge to inspect its contributing experiments."
    nodes = {node["id"]: node["label"] for node in graph["nodes"]}
    mappings = [
        [
            name.replace("_", " ").title(),
            f"{value['aggregate']}({value['field']})",
            str(value["value"]),
            f"{value['available']}/{value['total']} available",
        ]
        for name, value in edge["calculations"].items()
    ]
    return html.Div(
        [
            html.H3(f"{nodes[edge['source']]} → {nodes[edge['target']]}"),
            html.P(f"{edge['count']} {edge['evidence_kind']} attempts"),
            html.P(graph["scope"]),
            html.H4("Summary"),
            _table(
                [
                    [
                        key.replace("_", " ").title(),
                        _counts(value) if isinstance(value, dict) else value,
                    ]
                    for key, value in edge["summary"].items()
                ]
            ),
            html.H4("Appearance"),
            _table(mappings),
            html.Details(
                [
                    html.Summary("Mapping details and active selection"),
                    html.Pre(
                        json.dumps(
                            {
                                "calculations": edge["calculations"],
                                "view": graph["view"],
                            },
                            indent=2,
                        )
                    ),
                ]
            ),
            html.H4("Contributing attempts"),
            *[
                _attempt(graph["observations"][identifier], root)
                for identifier in edge["observation_ids"]
            ],
        ]
    )


def _attempt(observation: dict[str, Any], root: Path) -> Any:
    folder = Path(observation["directory"])
    environment = observation["environment"]
    workflow = observation["components"]["workflow"]
    links = [
        (folder.parent, "Run files"),
        (folder, "Experiment files"),
        (folder / "experiment.json", "Execution"),
        (folder / "classification.json", "Assessment"),
        (folder / "prediction.json", "Prediction"),
        (folder / "workflow", "Workflow files"),
        (folder / "evaluation", "Evaluation files"),
    ]
    return html.Details(
        [
            html.Summary(
                f"{observation['run']} / {observation['experiment']} — "
                f"{observation['assessment'].get('outcome', 'unassessed')}"
            ),
            html.P(
                f"{environment.get('operating_system', 'Unknown OS')} · "
                f"{environment.get('architecture', 'unknown architecture')} · "
                f"{workflow['adapter']} / {workflow['version'] or 'unknown version'}"
            ),
            html.P(
                f"Stage: {observation['stage']} · Category: "
                f"{observation['assessment'].get('category') or 'none'}"
            ),
            _table(
                [[key, str(value)] for key, value in observation["metrics"].items()]
            ),
            html.Ul(
                [
                    html.Li(
                        html.A(
                            label,
                            href="/files/" + quote(str(path.relative_to(root))),
                            target="_blank",
                        )
                    )
                    for path, label in links
                    if path.exists()
                ]
            ),
        ]
    )
