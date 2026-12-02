"""Group evidence into connections without inferring which component caused failure."""

import math
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from statistics import mean
from typing import Any

from interop_trace.graphs.config import Encoding, GraphView, Grouping
from interop_trace.graphs.observations import (
    LAYERS,
    digest,
    load_observations,
    select_observations,
)
from interop_trace.prediction import summarize_checks

COLORS = {
    "success": "#218739",
    "support": "#2563eb",
    "failure": "#c73535",
    "conflict": "#9333ea",
    "mixed": "#b67b00",
    "unknown": "#687582",
    "unassessed": "#b8bec7",
}
REDUCERS: dict[str, Callable[[list[float]], float]] = {
    "mean": mean,
    "min": min,
    "max": max,
    "sum": sum,
}


def connection_prediction(
    prediction: dict[str, Any], producer: str | None
) -> dict[str, Any]:
    """Project only saved data/format checks for this producer-to-workflow link."""
    available = prediction.get("checks", {})
    checks = {
        name: available[name]
        for name in (f"{producer}_data", f"{producer}_format")
        if name in available
    }
    return {**summarize_checks(list(checks.values())), "checks": checks}


def observation_value(
    observation: dict[str, Any], field: str, kind: str, producer: str | None = None
) -> Any:
    """Resolve the same evidence field for calculations and visual controls."""
    if field == "observations":
        return 1
    if field == "evidence_kind":
        return kind
    if field == "conclusion":
        return (
            observation["assessment"].get("outcome", "unassessed")
            if kind == "observed"
            else connection_prediction(observation["prediction"], producer)[
                "conclusion"
            ]
        )
    value: Any = observation
    for part in field.split("."):
        value = value.get(part) if isinstance(value, dict) else None
    return value


def _calculate(
    observations: list[dict[str, Any]], encoding: Encoding, kind: str, producer: str
) -> dict[str, Any]:
    values = [
        observation_value(o, encoding.field, kind, producer) for o in observations
    ]
    present = [v for v in values if v is not None]
    value: Any = None
    comparable = (
        not encoding.field.startswith("metrics.")
        or len({digest(o["benchmark"]) for o in observations}) == 1
    )
    if encoding.aggregate == "count":
        value = len(present)
    elif encoding.aggregate == "outcome_summary":
        labels = {str(v) if v is not None else "unknown" for v in values}
        value = next(iter(labels)) if len(labels) == 1 else "mixed"
    else:
        present = [v for v in values if type(v) in {int, float} and math.isfinite(v)]
        if present and comparable:
            value = REDUCERS[encoding.aggregate](present)
            if not math.isfinite(value):
                value = None
    return {
        "field": encoding.field,
        "aggregate": encoding.aggregate,
        "value": value,
        "available": len(present),
        "total": len(values),
        "comparable": comparable,
    }


def _node(component: dict[str, Any], role: str, grouping: Grouping) -> dict[str, Any]:
    attributes: dict[str, Any] = {
        dimension: component[dimension] for dimension in grouping.by
    }
    if any(value is None for value in attributes.values()):
        attributes["unresolved_configuration"] = component["configuration"]
    key = f"{role}:{digest(attributes)}"
    label = str(component["resource"])
    if "version" in grouping.by or "configuration" in grouping.by:
        label += f"\n{component['version'] or 'version unknown'}"
    if "adapter" in grouping.by or "configuration" in grouping.by:
        label += f"\n{component['adapter']}"
    if "environment" in grouping.by:
        host = component["environment"]
        system = host.get("operating_system", "unknown OS")
        label += f"\n{system} / {host.get('architecture', '?')}"
    return {"id": key, "label": label, "role": role, "grouping": attributes}


def _summary(observations: list[dict[str, Any]], producer: str) -> dict[str, Any]:
    return {
        "outcomes": dict(
            Counter(o["assessment"].get("outcome", "unassessed") for o in observations)
        ),
        "categories": dict(
            Counter(o["assessment"].get("category") or "none" for o in observations)
        ),
        "detected_stages": dict(
            Counter(
                o["assessment"].get("detected_stage") or "none" for o in observations
            )
        ),
        "predictions": dict(
            Counter(
                connection_prediction(o["prediction"], producer)["conclusion"]
                for o in observations
            )
        ),
        "experiment_predictions": dict(
            Counter(o["prediction"].get("conclusion", "unknown") for o in observations)
        ),
        "benchmark_contexts": len({digest(o["benchmark"]) for o in observations}),
    }


def build_graph(directory: Path, view: GraphView) -> dict[str, Any]:
    """Create a renderer-independent graph and exact evidence manifest from disk."""
    available = load_observations(directory, view)
    selected = select_observations(available, view)
    nodes: dict[str, dict[str, Any]] = {}
    buckets: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    for observation in selected:
        kinds = [
            kind
            for kind in dict.fromkeys(view.evidence)
            if (kind == "observed" and observation["status"] == "finished")
            or (kind == "predicted" and observation["prediction"])
        ]
        if not kinds:
            continue
        keys = {}
        for role, layer in LAYERS.items():
            node = _node(
                {
                    **observation["components"][role],
                    "environment": observation["environment"],
                },
                role,
                view.grouping.get(layer, Grouping()),
            )
            nodes[node["id"]] = node
            keys[role] = node["id"]
        for kind in kinds:
            for producer in ("dataset", "database"):
                buckets.setdefault((keys[producer], keys["workflow"], kind), []).append(
                    observation
                )
    edges = [
        _edge(source, target, kind, nodes[source]["role"], observations, view)
        for (source, target, kind), observations in buckets.items()
    ]
    labels = Counter(node["label"] for node in nodes.values())
    for node in nodes.values():
        if labels[node["label"]] > 1:
            node["label"] += f"\n[{node['id'].split(':')[1][:8]}]"
    _style(edges, view)
    return {
        "scope": (
            "Observed edges show whole-experiment outcomes, not pairwise causes. "
            "Predicted edges summarize saved data/format checks for this connection; "
            "host and whole-experiment predictions remain separate."
        ),
        "view": view.model_dump(mode="json"),
        "available_attempts": len(available),
        "options": {
            "environments": {
                field: sorted(
                    {
                        str(o["environment"][field])
                        for o in available
                        if o["environment"].get(field)
                    }
                )
                for field in (
                    "operating_system",
                    "os_release",
                    "architecture",
                    "python_version",
                )
            },
            "metrics": sorted({key for o in available for key in o["metrics"]}),
            "profiles": sorted(
                {
                    f"{role}:{component['profile']}"
                    for o in available
                    for role, component in o["components"].items()
                }
            ),
            "runs": sorted({o["run"] for o in available}),
            "experiments": sorted({o["experiment"] for o in available}),
            "operating_systems": sorted(
                {
                    o["environment"]["operating_system"]
                    for o in available
                    if o["environment"].get("operating_system")
                }
            ),
        },
        "selected_attempts": len(selected),
        "unresolved_identities": sum(not o["identity_complete"] for o in selected),
        "nodes": list(nodes.values()),
        "edges": edges,
        "observations": {o["id"]: o for o in selected},
    }


def _edge(
    source: str,
    target: str,
    kind: str,
    producer: str,
    observations: list[dict[str, Any]],
    view: GraphView,
) -> dict[str, Any]:
    return {
        "id": "edge:" + digest([source, target, kind]),
        "source": source,
        "target": target,
        "evidence_kind": kind,
        "count": len(observations),
        "observation_ids": [o["id"] for o in observations],
        "summary": _summary(observations, producer),
        "connection_predictions": {
            o["id"]: connection_prediction(o["prediction"], producer)
            for o in observations
            if kind == "predicted"
        },
        "calculations": {
            dimension: _calculate(observations, encoding, kind, producer)
            for dimension, encoding in (
                ("color", view.edges.color),
                ("thickness", view.edges.thickness),
                ("line_style", view.edges.line_style),
            )
        },
    }


def _fraction(value: float, domain: list[float], encoding: Encoding) -> float:
    lower, upper = min(domain), max(domain)
    if encoding.scale == "logarithmic":
        if lower < 0:
            raise ValueError("Logarithmic visual mappings require nonnegative values.")
        value, lower, upper = (math.log1p(v) for v in (value, lower, upper))
    return (value - lower) / (upper - lower) if upper != lower else 0.5


def _style(edges: list[dict[str, Any]], view: GraphView) -> None:
    encodings = {"color": view.edges.color, "thickness": view.edges.thickness}
    for dimension, encoding in encodings.items():
        domain = [
            e["calculations"][dimension]["value"]
            for e in edges
            if type(e["calculations"][dimension]["value"]) in {int, float}
        ]
        for edge in edges:
            calculation = edge["calculations"][dimension]
            value = calculation["value"]
            fraction = (
                _fraction(value, domain, encoding)
                if type(value) in {int, float}
                else None
            )
            calculation.update(
                scale=encoding.scale,
                domain=[min(domain), max(domain)] if domain else None,
            )
            if dimension == "color":
                edge["color"] = {**COLORS, **encoding.palette}.get(
                    str(value), COLORS["unknown"]
                )
                edge["color_fraction"] = fraction
            else:
                low, high = encoding.range
                edge["width"] = (
                    low + (high - low) * fraction if fraction is not None else low
                )
                calculation["range"] = [low, high]
    for edge in edges:
        mapping = {
            "observed": "solid",
            "predicted": "dashed",
            **view.edges.line_style.palette,
        }
        edge["line_style"] = mapping.get(
            str(edge["calculations"]["line_style"]["value"]), "dotted"
        )
