"""A small NiceGUI bridge to the locally bundled Cytoscape.js renderer."""

import json
from pathlib import Path
from typing import Any

from nicegui import ui

_STYLES = json.loads((Path(__file__).parent / "assets/cytoscape.json").read_text())


class Cytoscape(
    ui.element,
    component="cytoscape.js",
    dependencies=["assets/cytoscape.esm.min.mjs"],
):
    """Receive graph updates and emit ``edge_click`` with the selected edge ID."""

    def __init__(self) -> None:
        super().__init__()
        self._props.update(elements=[], stylesheet=_STYLES)

    def set_graph(self, graph: dict[str, Any]) -> None:
        palette = graph["view"]["edges"]["color"]["palette"]
        low, high = palette.get("low", "#cbd5e1"), palette.get("high", "#1d4ed8")
        gradient = f"mapData(color_fraction, 0, 1, {low}, {high})"
        self._props["elements"] = [
            {
                "data": item,
                "classes": "numeric-color"
                if item.get("color_fraction") is not None
                else "",
            }
            for item in [*graph["nodes"], *graph["edges"]]
        ]
        self._props["stylesheet"] = [
            *_STYLES,
            {
                "selector": "edge.numeric-color",
                "style": {"line-color": gradient, "target-arrow-color": gradient},
            },
        ]
        self.update()
