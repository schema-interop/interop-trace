"""Keep graph selection and aggregation faithful to frozen evidence."""

import json
from pathlib import Path

import pytest
import yaml

pytest.importorskip("pydantic")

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
  selected:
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
