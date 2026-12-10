"""NiceGUI graph page with form-based view configuration."""

import json
from pathlib import Path
from typing import Any

from nicegui import events, run, ui

from interop_trace.graphs.build import build_graph
from interop_trace.graphs.config import GraphView
from interop_trace.interfaces.graph.controls import ViewControls
from interop_trace.interfaces.graph.cytoscape import Cytoscape
from interop_trace.interfaces.graph.evidence import add_file_routes
from interop_trace.interfaces.graph.presentation import edge_details, legend


class GraphPage:
    """One browser tab's controls, applied view and selected evidence."""

    def __init__(self, directory: Path, view: GraphView, graph: dict[str, Any]) -> None:
        self.directory = directory.resolve()
        self.view = view
        self.graph = graph
        self.busy = False
        ui.label("Interoperability graph").classes("text-3xl font-semibold")
        ui.label("Configure the view, then apply it to explore saved evidence.")
        self.form = ui.column().classes("w-full gap-1")
        self._controls(view, graph)
        with ui.row():
            self.apply_button = ui.button("Apply / Refresh", on_click=self.apply).mark(
                "graph-apply"
            )
            ui.button("Save view", on_click=lambda: self.download("view")).mark(
                "graph-save-view"
            )
            ui.upload(
                label="Load view JSON",
                auto_upload=True,
                on_upload=self.upload,
                max_file_size=1_000_000,
            ).props('accept=".json" flat bordered').classes(
                "w-64 [&_.q-uploader__list]:hidden"
            ).mark("graph-load-view")
            ui.button("Export graph", on_click=lambda: self.download("graph")).mark(
                "graph-export"
            )
        self.status = ui.label().mark("graph-status")
        self.legend = ui.row().classes("gap-3")
        with ui.row().classes("w-full items-start flex-nowrap max-md:flex-wrap"):
            self.canvas = (
                Cytoscape().classes("w-3/5 max-md:w-full").mark("graph-canvas")
            )
            self.canvas.on("edge_click", self._click)
            self.details = (
                ui.column()
                .classes("w-2/5 max-md:w-full max-h-[65vh] overflow-auto")
                .mark("graph-details")
            )
        self._display(graph)

    def _controls(self, view: GraphView, graph: dict[str, Any]) -> None:
        previous = getattr(self, "controls", None)
        expanded = (
            {title: panel.value for title, panel in previous.panels.items()}
            if previous
            else {}
        )
        self.form.clear()
        with self.form:
            self.controls = ViewControls(graph, view, expanded)

    def _display(self, graph: dict[str, Any]) -> None:
        self.graph = graph
        self.canvas.set_graph(graph)
        self.status.set_text(
            f"{graph['selected_attempts']} of {graph['available_attempts']} attempts · "
            f"{len(graph['nodes'])} nodes · {len(graph['edges'])} edges"
        )
        self.legend.clear()
        with self.legend:
            legend(graph)
        self.details.clear()
        with self.details:
            ui.label("Click an edge to inspect its summary and source experiments.")

    async def apply(self) -> bool:
        if self.busy:
            return False
        self.busy = True
        self.apply_button.disable()
        try:
            view = self.controls.read()
            graph = await run.io_bound(build_graph, self.directory, view)
            if graph is None:
                return False
            self.view = view
            self._controls(view, graph)
            self._display(graph)
            return True
        except (OSError, ValueError, KeyError, TypeError) as error:
            ui.notify(f"Cannot apply view: {error}", type="negative")
            return False
        finally:
            self.busy = False
            self.apply_button.enable()

    def _click(self, event: events.GenericEventArguments) -> None:
        self.details.clear()
        with self.details:
            edge_details(self.graph, str(event.args), self.directory)

    async def download(self, kind: str) -> None:
        if await self.apply():
            value = self.view.model_dump(mode="json") if kind == "view" else self.graph
            filename = "graph-view.json" if kind == "view" else "graph.json"
            ui.download.content(
                json.dumps(value, indent=2, allow_nan=False) + "\n", filename
            )
            ui.notify(
                "View download started."
                if kind == "view"
                else "Graph download started."
            )

    async def upload(self, event: events.UploadEventArguments) -> None:
        try:
            view = GraphView.model_validate_json(await event.file.text())
            graph = await run.io_bound(build_graph, self.directory, view)
            if graph is not None:
                self.view = view
                self._controls(view, graph)
                self._display(graph)
        except (OSError, ValueError, KeyError, TypeError) as error:
            ui.notify(f"Cannot load view: {error}", type="negative")


async def show_graph(directory: Path, view: GraphView | None = None) -> GraphPage:
    view = view or GraphView()
    graph = await run.io_bound(build_graph, directory.resolve(), view)
    if graph is None:
        raise RuntimeError("Could not read saved graph evidence.")
    return GraphPage(directory, view, graph)


def register_page(
    directory: Path, view: GraphView | None = None, *, path: str = "/graph"
) -> None:
    @ui.page(path)
    async def graph_page() -> None:
        if path != "/":
            ui.link("Runs and results", "/")
        await show_graph(directory, view)

    add_file_routes(directory.resolve())


def serve(directory: Path, view: GraphView, port: int) -> None:
    register_page(directory, view, path="/")
    ui.run(
        host="127.0.0.1",
        port=port,
        title="Interop Trace · Graph",
        reload=False,
        show=False,
    )
