"""NiceGUI controls for the shared graph-view model."""

from typing import Any, Literal

from nicegui import ui

from interop_trace.graphs.build import COLORS, observation_value
from interop_trace.graphs.config import GraphView, Grouping, Identity

DIMENSIONS = {
    "resource": "Resource",
    "version": "Version",
    "adapter": "Adapter",
    "configuration": "Recorded configuration",
    "profile": "Profile",
    "environment": "Environment",
}
AGGREGATES = {
    "outcome_summary": "Combined categories",
    "count": "Count available values",
    "mean": "Average",
    "min": "Minimum",
    "max": "Maximum",
    "sum": "Sum",
}
ENVIRONMENT: dict[
    Literal["operating_system", "architecture", "os_release", "python_version"], str
] = {
    "operating_system": "Operating systems",
    "architecture": "Architectures",
    "os_release": "OS releases",
    "python_version": "Python versions",
}


def field_options(graph: dict[str, Any]) -> dict[str, str]:
    options = {
        "conclusion": "Experiment outcome / connection prediction",
        "observations": "Attempt count",
        "assessment.outcome": "Assessment outcome",
        "assessment.category": "Failure category",
        "assessment.detected_stage": "Detected stage",
        "evidence_kind": "Observed / predicted",
        "prediction.conclusion": "Whole-experiment prediction (includes host)",
        "prediction.evidence_coverage": "Prediction coverage",
    }
    for aspect in ("technical", "semantic", "host"):
        options[f"prediction.aspects.{aspect}.conclusion"] = (
            f"Whole-experiment {aspect} prediction"
        )
        options[f"prediction.aspects.{aspect}.evidence_coverage"] = (
            f"Whole-experiment {aspect} coverage"
        )
    for metric in graph["options"]["metrics"]:
        options[f"metrics.{metric}"] = f"Metric: {metric.replace('_', ' ')}"
    return options


class ViewControls:
    """Construct a validated view from visible controls, preserving loaded options."""

    def __init__(
        self,
        graph: dict[str, Any],
        view: GraphView,
        expanded: dict[str, bool] | None = None,
    ) -> None:
        self.base = view
        self.expanded = expanded or {}
        self.panels: dict[str, ui.expansion] = {}
        self.filters: dict[str, ui.select] = {}
        self.groups: dict[str, ui.select] = {}
        self.encodings: dict[str, dict[str, Any]] = {}
        self.identities = dict(view.identities)
        self._selection(graph, view)
        with self._panel("Grouping and repeated attempts"):
            self.attempts = (
                ui.select(
                    {
                        "all": "All attempts",
                        "latest_per_configuration": "Latest matching configuration",
                    },
                    label="Repeated attempts",
                    value=view.observations.repeated_attempts,
                )
                .classes("w-full")
                .mark("graph-attempts")
            )
            ui.label(
                "Latest selection retains attempts with incomplete identity evidence."
            ).classes("text-sm text-gray-600")
            with ui.row().classes("w-full"):
                for layer in ("datasets", "databases", "workflows"):
                    self.groups[layer] = (
                        ui.select(
                            DIMENSIONS,
                            multiple=True,
                            label=f"Group {layer} by",
                            value=view.grouping.get(layer, Grouping()).by,
                        )
                        .classes("flex-1")
                        .mark(f"graph-group-{layer}")
                    )
        with self._panel("Edge appearance"):
            for name in ("color", "thickness", "line_style"):
                self._encoding(name, graph, view)
        self._identity_editor(graph)

    def _panel(self, title: str) -> ui.expansion:
        panel = ui.expansion(title, value=self.expanded.get(title, False)).classes(
            "w-full"
        )
        self.panels[title] = panel
        return panel

    def _filter(
        self, name: str, label: str, options: list[str], selected: list[str] | None
    ) -> None:
        choices = sorted(set(options) | set(selected or []))
        control = (
            ui.select(
                choices,
                label=label,
                multiple=True,
                value=choices if selected is None else selected,
            )
            .classes("flex-1 min-w-48")
            .mark(f"graph-{name}")
        )
        control.on_value_change(lambda: self._filter_label(control))
        self._filter_label(control)
        self.filters[name] = control

    @staticmethod
    def _filter_label(control: ui.select) -> None:
        selected = control.value or []
        control.props["display-value"] = (
            "All"
            if set(selected) == set(control.options)
            else f"{len(selected)} selected"
        )
        control.update()

    def _selection(self, graph: dict[str, Any], view: GraphView) -> None:
        with ui.row().classes("w-full"):
            self._filter("runs", "Runs", graph["options"]["runs"], view.select.runs)
            self._filter(
                "experiments",
                "Experiments",
                graph["options"]["experiments"],
                view.select.experiments,
            )
            self._filter(
                "outcomes",
                "Assessment outcomes",
                ["success", "failure", "unknown", "unassessed"],
                view.select.outcomes,
            )
        with self._panel("Environment and evidence"):
            with ui.row().classes("w-full"):
                for key, label in ENVIRONMENT.items():
                    options = graph["options"]["environments"][key]
                    self._filter(key, label, options, view.select.environments.get(key))
            self.evidence = ui.select(
                {"observed": "Observed results", "predicted": "Predictions"},
                label="Evidence",
                multiple=True,
                value=view.evidence,
            ).mark("graph-evidence")

    def _encoding(self, name: str, graph: dict[str, Any], view: GraphView) -> None:
        encoding = getattr(view.edges, name)
        controls: dict[str, Any] = {"palette": dict(encoding.palette)}
        with ui.card().classes("w-full"):
            ui.label(name.replace("_", " ").title()).classes("font-medium")
            with ui.row().classes("w-full"):
                controls["field"] = (
                    ui.select(
                        {
                            **field_options(graph),
                            encoding.field: field_options(graph).get(
                                encoding.field, encoding.field
                            ),
                        },
                        value=encoding.field,
                        label="Value",
                        with_input=True,
                        new_value_mode="add-unique",
                    )
                    .classes("flex-1")
                    .mark(f"graph-{name}-field")
                )
                aggregates = {
                    key: label
                    for key, label in AGGREGATES.items()
                    if name != "thickness" or key != "outcome_summary"
                }
                controls["aggregate"] = ui.select(
                    aggregates, value=encoding.aggregate, label="Summarize using"
                ).mark(f"graph-{name}-aggregate")
                if name != "line_style":
                    controls["scale"] = ui.select(
                        {"linear": "Linear", "logarithmic": "Logarithmic"},
                        value=encoding.scale,
                        label="Numeric scale",
                    ).mark(f"graph-{name}-scale")
            if name == "thickness":
                with ui.row():
                    for key, value in zip(
                        ("minimum", "maximum"), encoding.range, strict=True
                    ):
                        controls[key] = ui.number(
                            f"{key.title()} width (px)", value=value, min=0.1
                        ).mark(f"graph-width-{key}")
            else:
                self._palette(name, controls, graph)
            if name == "color":
                with ui.row():
                    controls["low"] = ui.color_input(
                        "Numeric gradient: low",
                        value=encoding.palette.get("low", "#cbd5e1"),
                    )
                    controls["high"] = ui.color_input(
                        "Numeric gradient: high",
                        value=encoding.palette.get("high", "#1d4ed8"),
                    )
        self.encodings[name] = controls

    @staticmethod
    def _palette(name: str, controls: dict[str, Any], graph: dict[str, Any]) -> None:
        defaults = (
            COLORS
            if name == "color"
            else {
                "observed": "solid",
                "predicted": "dashed",
                "mixed": "dotted",
                "unknown": "dotted",
            }
        )
        mapping = controls["palette"]

        def options() -> list[str]:
            values = {
                str(observation_value(o, controls["field"].value, kind, producer))
                for o in graph["observations"].values()
                for kind in graph["view"]["evidence"]
                for producer in ("dataset", "database")
            }
            return sorted(
                set(defaults) | (set(mapping) - {"low", "high"}) | (values - {"None"})
            )

        with ui.row():
            category = ui.select(
                options(),
                label="Category",
                value=options()[0],
                with_input=True,
                new_value_mode="add-unique",
            ).mark(f"graph-{name}-category")
            value = mapping.get(category.value, defaults.get(category.value))
            editor = (
                ui.color_input("Color", value=value)
                if name == "color"
                else ui.select(
                    ["solid", "dashed", "dotted"], label="Line style", value=value
                )
            )
            editor.mark(f"graph-{name}-mapping")
            category.on_value_change(
                lambda: editor.set_value(
                    mapping.get(
                        category.value,
                        defaults.get(
                            category.value, "#687582" if name == "color" else "dotted"
                        ),
                    )
                )
            )
            editor.on_value_change(
                lambda: (
                    mapping.update({category.value: editor.value})
                    if editor.value
                    else None
                )
            )
            controls["field"].on_value_change(lambda: category.set_options(options()))

    def _identity_editor(self, graph: dict[str, Any]) -> None:
        profiles = sorted(set(self.identities) | set(graph["options"]["profiles"]))
        with self._panel("Component identity overrides"):
            ui.label(
                "Optional labels and saved settings for identifying repeated attempts."
            ).classes("text-sm")
            self.identity_key = ui.select(
                profiles,
                label="Component profile",
                value=profiles[0] if profiles else None,
            ).classes("w-full")
            with ui.row().classes("w-full"):
                self.resource = ui.input("Resource label").classes("flex-1")
                self.version = ui.input("Requested version / release label").classes(
                    "flex-1"
                )
            self.paths = ui.textarea(
                "Saved settings paths (one per line, relative to the experiment)"
            ).classes("w-full")
            self.current_identity: str | None = None
            self.identity_key.on_value_change(self._change_identity)
            self._change_identity()

    def _stash_identity(self) -> None:
        if self.current_identity:
            identity = Identity(
                resource=self.resource.value.strip() or None,
                version=self.version.value.strip() or None,
                settings=[
                    p.strip() for p in self.paths.value.splitlines() if p.strip()
                ],
            )
            if identity == Identity():
                self.identities.pop(self.current_identity, None)
            else:
                self.identities[self.current_identity] = identity

    def _change_identity(self) -> None:
        self._stash_identity()
        self.current_identity = self.identity_key.value
        identity = self.identities.get(self.current_identity or "", Identity())
        self.resource.set_value(identity.resource or "")
        self.version.set_value(identity.version or "")
        self.paths.set_value("\n".join(identity.settings))

    def read(self) -> GraphView:
        self._stash_identity()
        data = self.base.model_dump(mode="json")
        data["select"] = {"environments": {}}
        for name, control in self.filters.items():
            value = (
                None
                if set(control.value or []) == set(control.options)
                else (control.value or [])
            )
            if name in ENVIRONMENT:
                if value is not None:
                    data["select"]["environments"][name] = value
            else:
                data["select"][name] = value
        data["observations"] = {"repeated_attempts": self.attempts.value}
        data["grouping"] = {
            layer: {"by": control.value} for layer, control in self.groups.items()
        }
        data["evidence"] = self.evidence.value
        data["identities"] = {
            key: identity.model_dump() for key, identity in self.identities.items()
        }
        for name, controls in self.encodings.items():
            encoding = data["edges"][name]
            for key in ("field", "aggregate", "scale"):
                if key in controls:
                    encoding[key] = controls[key].value
            encoding["palette"] = controls["palette"]
            if name == "thickness":
                encoding["range"] = [
                    controls["minimum"].value,
                    controls["maximum"].value,
                ]
            if name == "color":
                encoding["palette"].update(
                    {key: controls[key].value for key in ("low", "high")}
                )
        return GraphView.model_validate(data)
