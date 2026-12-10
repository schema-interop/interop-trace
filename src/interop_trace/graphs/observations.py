"""Read frozen run evidence without constructing components or using live YAML."""

import hashlib
import json
import math
import ntpath
import posixpath
from datetime import datetime
from pathlib import Path, PureWindowsPath
from typing import Any

import yaml

from interop_trace.experiments.records import read_record
from interop_trace.graphs.config import GraphView, Identity, Role

LAYERS: dict[str, Role] = {
    "dataset": "datasets",
    "database": "databases",
    "workflow": "workflows",
}


def digest(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, default=str).encode()
    ).hexdigest()


def _definition(
    snapshot: dict[str, Any], choice: dict[str, Any], layer: str
) -> dict[str, Any]:
    source = choice.get("source") or snapshot.get("source") or snapshot["sources"][0]
    files = snapshot["files"]
    document = yaml.safe_load(files[source])
    paths = ntpath if PureWindowsPath(source).drive else posixpath
    component_file = paths.normpath(
        paths.join(paths.dirname(source), document["components"][layer])
    )
    return dict(yaml.safe_load(files[component_file])[choice[layer.removesuffix("s")]])


def _settings(folder: Path, identity: Identity) -> tuple[dict[str, str], bool]:
    fingerprints: dict[str, str] = {}
    for relative in identity.settings:
        path = (folder / relative).resolve()
        if not path.is_relative_to(folder) or not path.is_file():
            return fingerprints, False
        with path.open("rb") as stream:
            fingerprints[relative] = hashlib.file_digest(stream, "sha256").hexdigest()
    return fingerprints, bool(fingerprints)


def _component(
    role: str,
    profile: str,
    definition: dict[str, Any],
    folder: Path,
    record: dict[str, Any],
    identity: Identity,
) -> dict[str, Any]:
    parameters = definition.get("parameters", {})
    provenance = {
        path.name: read_record(path)
        for path in sorted((folder / role).glob("*.json"))
        if path.stat().st_size <= 262_144
    }
    settings, frozen = _settings(folder, identity)
    version = (
        identity.version
        or parameters.get("version")
        or next(
            (value["release"] for value in provenance.values() if value.get("release")),
            None,
        )
    )
    complete = (
        (frozen and version is not None)
        if role == "workflow"
        else bool(provenance and all(provenance.values()) and record.get(role))
    )
    return {
        "profile": profile,
        "resource": identity.resource
        or definition.get("metadata", {}).get("biotools")
        or definition["type"],
        "version": version,
        "adapter": definition["type"],
        "parameters": parameters,
        "provenance": provenance,
        "settings": settings,
        "identity_complete": complete,
        "configuration": digest(
            {
                "definition": definition,
                "prepared": record.get(role) if role != "workflow" else None,
                "provenance": provenance,
                "settings": settings,
                "version": version,
            }
        ),
    }


def load_observations(directory: Path, view: GraphView) -> list[dict[str, Any]]:
    """Discover saved attempts once; all paths and evidence remain tied to a run."""
    directory = directory.resolve()
    paths = (
        [directory / "configuration.json"]
        if (directory / "configuration.json").is_file()
        else sorted(directory.glob("*/configuration.json"))
    )
    return [
        _observation(path, snapshot, choice, view)
        for path in paths
        if (snapshot := read_record(path))
        for choice in snapshot.get("experiments", [])
    ]


def _observation(
    path: Path, snapshot: dict[str, Any], choice: dict[str, Any], view: GraphView
) -> dict[str, Any]:
    environment = read_record(path.parent / "environment.json")
    planned = read_record(path.parent / "prediction_environment.json")
    folder = (path.parent / choice["id"]).resolve()
    if folder.parent != path.parent:
        raise ValueError("Experiment paths must remain inside their run.")
    record = read_record(folder / "experiment.json")
    components = {
        role: _component(
            role,
            choice[role],
            _definition(snapshot, choice, layer),
            folder,
            record,
            view.identities.get(
                f"{role}:{choice[role]}", view.identities.get(choice[role], Identity())
            ),
        )
        for role, layer in LAYERS.items()
    }
    benchmark = _definition(snapshot, choice, "benchmarks")
    observation = {
        "id": str(folder),
        "run": path.parent.name,
        "experiment": choice["id"],
        "directory": str(folder),
        "environment": environment or planned,
        "environment_source": "execution" if environment else "prediction",
        "prediction_environment": planned,
        "components": components,
        "benchmark": benchmark,
        "acceptance": record.get("acceptance", choice.get("acceptance", {})),
        "assessment": read_record(folder / "classification.json"),
        "prediction": read_record(folder / "prediction.json"),
        "metrics": {
            key: None
            if isinstance(value, float) and not math.isfinite(value)
            else value
            for key, value in record.get("evaluation", {}).get("metrics", {}).items()
        },
        "status": record.get("status"),
        "stage": record.get("stage"),
        "error": record.get("error"),
        "timestamp": record.get("started_at"),
        "identity_complete": all(
            environment.get(key)
            for key in (
                "operating_system",
                "os_release",
                "architecture",
                "python_version",
            )
        )
        and all(c["identity_complete"] for c in components.values()),
        "evidence": [
            str(path),
            *[str(p) for p in sorted(folder.glob("*.json"))],
        ],
    }
    observation["configuration"] = digest(
        {
            "components": {role: c["configuration"] for role, c in components.items()},
            "benchmark": benchmark,
            "acceptance": observation["acceptance"],
            "environment": environment,
            "runner_version": snapshot.get("interop_trace_version"),
        }
    )
    return observation


def select_observations(
    observations: list[dict[str, Any]], view: GraphView
) -> list[dict[str, Any]]:
    selection = view.select
    selected: dict[str, dict[str, Any]] = {}
    for observation in observations:
        if any(
            allowed is not None and observation[field] not in allowed
            for field, allowed in (
                ("run", selection.runs),
                ("experiment", selection.experiments),
            )
        ):
            continue
        if (
            selection.outcomes is not None
            and observation["assessment"].get("outcome", "unassessed")
            not in selection.outcomes
        ):
            continue
        if any(
            observation["environment"].get(field) not in allowed
            for field, allowed in selection.environments.items()
        ):
            continue
        key = observation["id"]
        if (
            view.observations.repeated_attempts == "latest_per_configuration"
            and observation["identity_complete"]
            and observation["status"] == "finished"
        ):
            try:
                timestamp = datetime.fromisoformat(observation["timestamp"]).timestamp()
            except (ValueError, TypeError):
                pass
            else:
                key = observation["configuration"]
                previous = selected.get(key)
                if (
                    previous
                    and datetime.fromisoformat(previous["timestamp"]).timestamp()
                    >= timestamp
                ):
                    continue
        selected[key] = observation
    return sorted(selected.values(), key=lambda o: o["id"])
