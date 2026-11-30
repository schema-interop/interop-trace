"""Validated, declarative selection, grouping and visual mappings."""

from pathlib import Path
from typing import Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

Role = Literal["datasets", "databases", "workflows"]
Dimension = Literal[
    "resource", "version", "adapter", "configuration", "profile", "environment"
]
Aggregate = Literal["count", "outcome_summary", "mean", "min", "max", "sum"]


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Selection(Settings):
    runs: list[str] | None = None
    experiments: list[str] | None = None
    outcomes: list[str] | None = None
    environments: dict[
        Literal["operating_system", "os_release", "architecture", "python_version"],
        list[str],
    ] = Field(default_factory=dict)


class Attempts(Settings):
    repeated_attempts: Literal["all", "latest_per_configuration"] = "all"


class Grouping(Settings):
    by: list[Dimension] = Field(default=["configuration"], min_length=1)


class Identity(Settings):
    """Explicit labels and frozen settings paths relative to an experiment."""

    resource: str | None = None
    version: str | None = None
    settings: list[str] = Field(default_factory=list)


class Encoding(Settings):
    field: str = Field(min_length=1)
    aggregate: Aggregate = "outcome_summary"
    scale: Literal["linear", "logarithmic"] = "linear"
    range: tuple[float, float] = (1, 8)
    palette: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_mapping(self) -> Self:
        if self.field.split(".")[0] not in {
            "conclusion",
            "assessment",
            "prediction",
            "metrics",
            "environment",
            "components",
            "status",
            "stage",
            "error",
            "evidence_kind",
            "observations",
        }:
            raise ValueError(f"Unknown observation field: {self.field}")
        if not 0 < self.range[0] <= self.range[1]:
            raise ValueError("Visual ranges must be positive and increasing.")
        return self


class Edges(Settings):
    color: Encoding = Field(default_factory=lambda: Encoding(field="conclusion"))
    thickness: Encoding = Field(
        default_factory=lambda: Encoding(field="observations", aggregate="count")
    )
    line_style: Encoding = Field(
        default_factory=lambda: Encoding(field="evidence_kind")
    )

    @model_validator(mode="after")
    def numeric_width(self) -> Self:
        if self.thickness.aggregate == "outcome_summary":
            raise ValueError("Edge thickness requires a numeric aggregation.")
        if set(self.line_style.palette.values()) - {"solid", "dashed", "dotted"}:
            raise ValueError("Line styles must be solid, dashed or dotted.")
        return self


class GraphView(Settings):
    """A reproducible view recipe; exact selected observations live in its export."""

    select: Selection = Field(default_factory=Selection)
    observations: Attempts = Field(default_factory=Attempts)
    grouping: dict[Role, Grouping] = Field(default_factory=dict)
    identities: dict[str, Identity] = Field(default_factory=dict)
    evidence: list[Literal["observed", "predicted"]] = Field(
        default=["observed", "predicted"], min_length=1
    )
    edges: Edges = Field(default_factory=Edges)

    @classmethod
    def from_yaml(cls, text: str) -> Self:
        """Read safe YAML and reject unknown options instead of ignoring typos."""
        value = yaml.safe_load(text)
        return cls.model_validate({} if value is None else value)

    def to_yaml(self) -> str:
        return yaml.safe_dump(self.model_dump(mode="json"), sort_keys=False)


def load_view(path: Path | None = None) -> GraphView:
    return (
        GraphView.from_yaml(path.read_text(encoding="utf-8")) if path else GraphView()
    )
