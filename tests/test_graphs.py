"""Keep graph selection and aggregation faithful to frozen evidence."""

import json
from pathlib import Path

import pytest
import yaml

pytest.importorskip("pydantic")

from interop_trace.graphs.build import build_graph
from interop_trace.graphs.config import GraphView
from interop_trace.graphs.observations import load_observations, select_observations


@pytest.fixture
def evidence(configuration: Path, tmp_path: Path) -> tuple[Path, GraphView]:
    document = yaml.safe_load(configuration.read_text())
    snapshot = {
        "source": str(configuration),
        "experiments": document["experiments"],
        "files": {
            str(path): path.read_text() for path in configuration.parent.rglob("*.yaml")
        },
    }
    results = tmp_path / "results"
    for run, day, system, outcome in (
        ("older", 1, "Linux", "failure"),
        ("newer", 2, "Linux", "success"),
        ("mac", 3, "Darwin", "success"),
    ):
        root = results / run
        folder = root / "first"
        for role in ("workflow", "dataset", "database"):
            (folder / role).mkdir(parents=True, exist_ok=True)
        (root / "configuration.json").write_text(json.dumps(snapshot))
        (root / "environment.json").write_text(
            json.dumps({"operating_system": system, "architecture": "arm64"})
        )
        (folder / "workflow/settings.json").write_text('{"cutoff": 1}')
        for role in ("dataset", "database"):
            (folder / role / "source.json").write_text('{"release": "r1"}')
        record = {
            "status": "finished",
            "stage": "evaluation",
            "started_at": f"2026-11-0{day}T12:00:00+00:00",
            "dataset": {"files": ["/cache/sample"]},
            "database": {"path": "/cache/fasta"},
            "evaluation": {"metrics": {"recovery": 0 if outcome == "failure" else 1}},
            "acceptance": {"recovery": {"min": 1}},
        }
        (folder / "experiment.json").write_text(json.dumps(record))
        (folder / "classification.json").write_text(
            json.dumps(
                {
                    "outcome": outcome,
                    "category": None
                    if outcome == "success"
                    else "acceptance_criterion_not_met",
                }
            )
        )
        (folder / "prediction.json").write_text(
            '{"conclusion": "support", "evidence_coverage": 0.5}'
        )
    view = GraphView.from_yaml("""
identities:
  workflow:selected:
    resource: Sage-proteomics
    version: "0.14.7"
    settings: [workflow/settings.json]
""")
    return results, view


def test_selection_uses_snapshots_and_preserves_distinct_settings_and_hosts(
    evidence: tuple[Path, GraphView], configuration: Path
) -> None:
    results, view = evidence
    configuration.write_text("invalid live configuration")
    view.observations.repeated_attempts = "latest_per_configuration"
    selected = select_observations(load_observations(results, view), view)
    assert {o["run"] for o in selected} == {"newer", "mac"}
    (results / "newer/first/workflow/settings.json").write_text('{"cutoff": 2}')
    assert len(select_observations(load_observations(results, view), view)) == 3
    view.identities.clear()
    assert len(select_observations(load_observations(results, view), view)) == 3


def test_view_round_trip_and_invalid_options() -> None:
    view = GraphView.from_yaml("grouping: {workflows: {by: [resource, version]}}")
    assert GraphView.from_yaml(view.to_yaml()) == view
    with pytest.raises(ValueError):
        GraphView.from_yaml("edges: {colour: {field: conclusion}}")
    with pytest.raises(ValueError):
        GraphView.from_yaml(
            "edges: {thickness: {field: conclusion, aggregate: outcome_summary}}"
        )


def test_grouping_keeps_adapter_evidence_and_configurable_edge_calculations(
    evidence: tuple[Path, GraphView],
) -> None:
    results, view = evidence
    path = results / "newer/configuration.json"
    snapshot = json.loads(path.read_text())
    key = next(key for key in snapshot["files"] if key.endswith("workflows.yaml"))
    definitions = yaml.safe_load(snapshot["files"][key])
    definitions["selected"]["type"] = "another_adapter"
    snapshot["files"][key] = yaml.safe_dump(definitions)
    path.write_text(json.dumps(snapshot))
    view = GraphView.model_validate(
        {
            **view.model_dump(),
            "evidence": ["observed", "predicted"],
            "grouping": {
                layer: {"by": ["resource", "version"]}
                for layer in ("datasets", "databases", "workflows")
            },
        }
    )
    graph = build_graph(results, view)
    assert len(graph["nodes"]) == 3
    assert len(graph["edges"]) == 4
    for edge in graph["edges"]:
        assert len(set(edge["observation_ids"])) == edge["count"] == 3
        assert edge["summary"]["outcomes"] == {"success": 2, "failure": 1}
        assert edge["calculations"]["color"]["value"] == (
            "mixed" if edge["evidence_kind"] == "observed" else "support"
        )
        assert edge["line_style"] == (
            "solid" if edge["evidence_kind"] == "observed" else "dashed"
        )
    view.edges.color.field = "metrics.recovery"
    view.edges.color.aggregate = "mean"
    graph = build_graph(results, view)
    assert graph["edges"][0]["calculations"]["color"]["value"] == pytest.approx(2 / 3)
    assert graph["edges"][0]["color_fraction"] == 0.5
