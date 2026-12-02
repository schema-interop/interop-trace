"""NiceGUI summaries and links to the evidence behind each graph connection."""

import json
from pathlib import Path
from typing import Any
from urllib.parse import quote

from nicegui import ui

from interop_trace.interfaces.graph.controls import AGGREGATES, field_options


def legend(graph: dict[str, Any]) -> None:
    names = field_options(graph)
    color = graph["view"]["edges"]["color"]
    with ui.column().classes("w-full gap-1 text-sm"):
        ui.label(
            f"Color: {names.get(color['field'], color['field'])} · "
            f"{AGGREGATES[color['aggregate']]}"
        )
        for kind, title in (
            ("observed", "Observed experiments"),
            ("predicted", "Metadata predictions"),
        ):
            edges = [e for e in graph["edges"] if e["evidence_kind"] == kind]
            if not edges:
                continue
            with ui.row().classes("items-center gap-3"):
                ui.label(title).classes("font-medium")
                keys = {
                    (
                        "numeric color"
                        if e["color_fraction"] is not None
                        else str(e["calculations"]["color"]["value"] or "unavailable"),
                        "#334155" if e["color_fraction"] is not None else e["color"],
                        e["line_style"],
                    )
                    for e in edges
                }
                for label, hue, style in sorted(keys):
                    with ui.row().classes("items-center gap-1"):
                        ui.element("span").style(
                            f"width: 2rem; border-top: 3px {style} {hue}"
                        )
                        ui.label(label)
        _numeric_legend(graph)
        line = graph["view"]["edges"]["line_style"]
        width = graph["view"]["edges"]["thickness"]
        ui.label(
            f"Line: {names.get(line['field'], line['field'])} · "
            f"{AGGREGATES[line['aggregate']]}"
            f"; Width: {names.get(width['field'], width['field'])} · "
            f"{AGGREGATES[width['aggregate']]}"
            f" ({width['scale']}, {width['range'][0]:g}–{width['range'][1]:g} px). "
            "Numbers on edges count attempts."
        ).classes("text-gray-600")


def _numeric_legend(graph: dict[str, Any]) -> None:
    numeric = [e for e in graph["edges"] if e["color_fraction"] is not None]
    if not numeric:
        return
    encoding = graph["view"]["edges"]["color"]
    low, high = numeric[0]["calculations"]["color"]["domain"]
    palette = encoding["palette"]
    start, end = palette.get("low", "#cbd5e1"), palette.get("high", "#1d4ed8")
    background = (
        f"linear-gradient(to right, {start}, {end})"
        if low != high
        else f"color-mix(in srgb, {start}, {end})"
    )
    with ui.row().classes("items-center gap-2"):
        ui.label(f"Color scale: {low:g} to {high:g} ({encoding['scale']})")
        ui.element("span").style(
            f"width: 10rem; height: 0.6rem; background: {background}"
        )


def edge_details(graph: dict[str, Any], edge_id: str, root: Path) -> None:
    edge = next((edge for edge in graph["edges"] if edge["id"] == edge_id), None)
    if edge is None:
        ui.label("Select an edge in the current graph.")
        return
    nodes = {node["id"]: node["label"].replace("\n", " · ") for node in graph["nodes"]}
    ui.label(f"{nodes[edge['source']]} → {nodes[edge['target']]}").classes(
        "text-lg font-medium"
    )
    ui.label(f"{edge['count']} {edge['evidence_kind']} attempts")
    ui.label(graph["scope"]).classes("text-sm text-gray-600")
    rows = [
        {
            "item": {
                "outcomes": "Whole-experiment outcomes",
                "categories": "Experiment categories",
                "predictions": "Connection predictions",
                "experiment_predictions": "Experiment predictions, including host",
            }.get(key, key.replace("_", " ").title()),
            "value": ", ".join(f"{k}: {v}" for k, v in value.items())
            if isinstance(value, dict)
            else str(value),
        }
        for key, value in edge["summary"].items()
    ]
    _table(rows, ("item", "value"))
    names = field_options(graph)
    mappings = [
        {
            "property": key.replace("_", " ").title(),
            "value": str(value["value"]),
            "calculation": f"{AGGREGATES[value['aggregate']]}: "
            f"{names.get(value['field'], value['field'])}",
            "available": f"{value['available']}/{value['total']}",
        }
        for key, value in edge["calculations"].items()
    ]
    _table(mappings, ("property", "calculation", "value", "available"))
    with ui.expansion("Mapping details and applied view").classes("w-full"):
        ui.code(
            json.dumps(
                {
                    "calculations": edge["calculations"],
                    "connection_predictions": edge["connection_predictions"],
                    "view": graph["view"],
                },
                indent=2,
            ),
            language="json",
        ).classes("w-full")
    ui.label("Contributing attempts").classes("font-medium")
    for identifier in edge["observation_ids"]:
        _attempt(
            graph["observations"][identifier],
            root,
            edge["connection_predictions"].get(identifier),
        )


def _table(rows: list[dict[str, Any]], fields: tuple[str, ...]) -> None:
    ui.table(
        columns=[{"name": key, "label": key.title(), "field": key} for key in fields],
        rows=rows,
    ).props("dense flat").classes("w-full")


def _attempt(
    observation: dict[str, Any], root: Path, prediction: dict[str, Any] | None = None
) -> None:
    folder = Path(observation["directory"])
    outcome = observation["assessment"].get("outcome", "unassessed")
    with ui.expansion(
        f"{observation['run']} / {observation['experiment']} · {outcome}"
    ).classes("w-full"):
        host = observation["environment"]
        workflow = observation["components"]["workflow"]
        ui.label(
            f"{host.get('operating_system', 'unknown OS')} / "
            f"{host.get('architecture', '?')} · "
            f"{workflow['adapter']} / {workflow['version'] or 'unknown version'}"
        )
        ui.label(
            f"Stage: {observation['stage']} · "
            f"Category: {observation['assessment'].get('category') or 'none'}"
        )
        if prediction is not None:
            ui.label(f"Connection prediction: {prediction['conclusion']}")
            _table(
                [
                    {
                        "check": name,
                        "applicable": check["applicable"],
                        "conclusion": check["conclusion"],
                        "reason": check.get("reason", ""),
                    }
                    for name, check in prediction["checks"].items()
                ],
                ("check", "applicable", "conclusion", "reason"),
            )
        _table(
            [
                {"metric": key, "value": str(value)}
                for key, value in observation["metrics"].items()
            ],
            ("metric", "value"),
        )
        for path, label in [
            (folder.parent, "Run files"),
            (folder, "Experiment files"),
            (folder / "experiment.json", "Execution"),
            (folder / "classification.json", "Assessment"),
            (folder / "prediction.json", "Prediction"),
            (folder / "workflow", "Workflow files"),
            (folder / "evaluation", "Evaluation files"),
        ]:
            if path.exists():
                ui.link(
                    label,
                    "/graph/files/" + quote(str(path.relative_to(root))),
                    new_tab=True,
                )
