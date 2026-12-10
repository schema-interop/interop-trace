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
            json.dumps(
                {
                    "operating_system": system,
                    "architecture": "arm64",
                    "os_release": "test",
                    "python_version": "3.12.0",
                }
            )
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
            json.dumps(
                {
                    "conclusion": "support",
                    "evidence_coverage": 0.5,
                    "checks": {
                        f"{role}_{axis}": {"conclusion": "support", "applicable": True}
                        for role in ("dataset", "database")
                        for axis in ("data", "format")
                    },
                }
            )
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
    labels = [node["label"] for node in build_graph(results, view)["nodes"]]
    assert len(labels) == len(set(labels))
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
    unfiltered = build_graph(results, GraphView())
    assert unfiltered["selected_attempts"] == 3
    assert {
        o["components"]["workflow"]["adapter"]
        for o in unfiltered["observations"].values()
    } == {"sage", "another_adapter"}
    assert {edge["evidence_kind"] for edge in unfiltered["edges"]} == {
        "observed",
        "predicted",
    }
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
    separated = view.model_copy(deep=True)
    separated.grouping["workflows"].by.append("environment")
    assert len(build_graph(results, separated)["nodes"]) == 4
    record_path = results / "newer/first/experiment.json"
    record = json.loads(record_path.read_text())
    record["evaluation"]["metrics"]["recovery"] = float("nan")
    record_path.write_text(json.dumps(record))
    graph = build_graph(results, view)
    assert graph["edges"][0]["calculations"]["color"]["available"] == 2
    json.dumps(graph, allow_nan=False)


def test_predicted_edges_use_only_their_own_connection_checks(evidence) -> None:
    root, view = evidence
    view.select.runs = ["newer"]
    view.evidence = ["predicted"]
    path = root / "newer/first/prediction.json"
    path.write_text(
        json.dumps(
            {
                "conclusion": "support",
                "checks": {
                    "workflow_platform": {"conclusion": "support", "applicable": True},
                    "dataset_format": {"conclusion": "conflict", "applicable": True},
                    "database_format": {"conclusion": "support", "applicable": False},
                },
            }
        )
    )
    graph = build_graph(root, view)
    edges = {e["source"].split(":")[0]: e for e in graph["edges"]}
    assert edges["dataset"]["calculations"]["color"]["value"] == "conflict"
    assert edges["database"]["calculations"]["color"]["value"] == "unknown"
    assert edges["database"]["summary"]["experiment_predictions"] == {"support": 1}
    assert next(iter(edges["dataset"]["connection_predictions"].values()))[
        "checks"
    ].keys() == {"dataset_format"}
    path.write_text('{"conclusion": "support"}')
    assert {
        e["calculations"]["color"]["value"] for e in build_graph(root, view)["edges"]
    } == {"unknown"}
    view.edges.color.field = "prediction.conclusion"
    assert {
        e["calculations"]["color"]["value"] for e in build_graph(root, view)["edges"]
    } == {"support"}


def test_graph_cli_export_preserves_existing_files(evidence, tmp_path: Path) -> None:
    from typer.testing import CliRunner

    from interop_trace.interfaces.cli import app

    root, _ = evidence
    output = tmp_path / "graph.json"
    args = ["graph", "--directory", str(root), "--export", str(output)]
    assert CliRunner().invoke(app, args).exit_code == 0
    original = output.read_bytes()
    assert json.loads(original)["selected_attempts"] == 3
    assert CliRunner().invoke(app, args).exit_code == 1
    assert output.read_bytes() == original


async def test_graph_viewer_controls_edge_click_and_evidence_links(
    evidence, monkeypatch
) -> None:
    pytest.importorskip("nicegui")
    import httpx
    from nicegui import app, ui
    from nicegui.testing.user_simulation import user_simulation

    from interop_trace.interfaces.graph.app import show_graph
    from interop_trace.interfaces.graph.evidence import add_file_routes

    root, view = evidence
    pages = []
    downloads = []
    async with user_simulation() as user:
        monkeypatch.setattr(
            user.download,
            "content",
            lambda value, filename: downloads.append((filename, json.loads(value))),
        )

        @ui.page("/")
        async def index():
            pages.append(await show_graph(root, view))

        add_file_routes(root)
        await user.open("/")
        await user.should_see("3 of 3 attempts", retries=20)
        await user.should_see("Observed experiments")
        await user.should_see("Metadata predictions")

        def choose(marker, values):
            control = user.find(marker=marker).elements.copy().pop()
            options = list(control.options)
            args = [{"value": options.index(value)} for value in values]
            user.find(marker=marker).trigger(
                "update:modelValue", args if control.multiple else args[0]
            )

        choose("graph-runs", ["newer"])
        choose("graph-group-workflows", ["resource", "version"])
        choose("graph-evidence", ["observed"])
        choose("graph-color-field", ["metrics.recovery"])
        choose("graph-color-aggregate", ["mean"])
        user.find(marker="graph-apply").click()
        await user.should_see("1 of 3 attempts", retries=20)
        await user.should_see("Color scale: 1 to 1 (linear)")
        page = pages[0]
        assert page.view.grouping["workflows"].by == ["resource", "version"]
        edge = page.graph["edges"][0]
        assert edge["calculations"]["color"]["value"] == 1
        user.find(marker="graph-canvas").trigger("edge_click", edge["id"])
        await user.should_see("Contributing attempts")
        user.find(marker="graph-save-view").click()
        await user.should_see("View download started.", retries=20)
        assert downloads[0][0] == "graph-view.json"
        saved = GraphView.model_validate(downloads[0][1])
        assert saved.select.runs == ["newer"]
        assert saved.evidence == ["observed"]
        assert saved.edges.color.field == "metrics.recovery"
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            choose("graph-runs", [])
            user.find(marker="graph-apply").click()
            await user.should_see("0 of 3 attempts", retries=20)
            upload = user.find(marker="graph-load-view").elements.copy().pop()
            response = await client.post(
                upload.props["url"],
                files={"file": ("view.json", saved.model_dump_json())},
            )
            assert response.status_code == 200
            await user.should_see("1 of 3 attempts", retries=20)
            assert page.view == saved
            assert (
                await client.get("/graph/files/newer/first/classification.json")
            ).status_code == 200
            assert (
                await client.get(
                    "/graph/files/newer/first/workflow/settings.json?download=true"
                )
            ).status_code == 200
            assert (await client.get("/graph/files/%2e%2e/outside")).status_code == 404
