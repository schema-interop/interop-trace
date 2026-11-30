"""Command-line entry point for Interop Trace."""

import json
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

import typer
from yaml import YAMLError

from interop_trace.downloads import DEFAULT_CACHE_DIR, DownloadCache

if TYPE_CHECKING:
    from interop_trace.experiments.runner import RunResult

app = typer.Typer(
    help="Tracing interoperability across bioinformatics databases and workflows.",
    invoke_without_command=True,
    no_args_is_help=True,
)
cache_app = typer.Typer(help="Inspect and clear downloaded files.")
app.add_typer(cache_app, name="cache")
metadata_app = typer.Typer(help="Save public component descriptions.")
app.add_typer(metadata_app, name="metadata")


@app.command("run")
def run(
    experiment_ids: Annotated[
        list[str] | None, typer.Argument(help="Experiment IDs to run, in order.")
    ] = None,
    all_experiments: Annotated[
        bool, typer.Option("--all", help="Run every discovered experiment.")
    ] = False,
    directory: Annotated[
        Path,
        typer.Option(
            exists=True, file_okay=False, help="Folder of experiment YAML files."
        ),
    ] = Path("experiments"),
    output: Annotated[
        Path, typer.Option("--output", help="New directory for this run.")
    ] = Path("results/run-001"),
    cache_directory: Annotated[
        Path, typer.Option("--cache-directory", help="Shared download cache.")
    ] = DEFAULT_CACHE_DIR,
    check: Annotated[
        bool,
        typer.Option(
            "--check", help="Validate configuration without setup or execution."
        ),
    ] = False,
    prepare_only: Annotated[
        bool, typer.Option("--prepare-only", help="Create run files without execution.")
    ] = False,
) -> None:
    """Select experiment IDs across YAML files and execute them sequentially."""
    from interop_trace.experiments import create_run, load_experiments, run_experiments

    if bool(experiment_ids) == all_experiments:
        raise typer.BadParameter("Provide experiment IDs or --all, but not both.")
    if check and prepare_only:
        raise typer.BadParameter("Choose --check or --prepare-only, not both.")
    try:
        configured = load_experiments(directory, experiment_ids)
        if check:
            typer.echo(
                f"Valid configuration: {len(configured.experiments)} experiment(s)."
            )
            return
        if prepare_only:
            created = create_run(
                configured, output_dir=output, cache_dir=cache_directory
            )
            typer.echo(f"Created run: {created}")
            return
        results = run_experiments(
            configured, output_dir=output, cache_dir=cache_directory
        )
    except Exception as error:
        typer.echo(f"Run failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    _report_run(results, output)


@app.command("execute")
def execute(
    directory: Annotated[
        Path,
        typer.Argument(exists=True, file_okay=False, help="Created run directory."),
    ],
) -> None:
    """Execute a created run using its saved experiment selections and YAML."""
    from interop_trace.experiments import execute_run

    try:
        results = execute_run(directory)
    except Exception as error:
        typer.echo(f"Run failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    _report_run(results, directory)


def _report_run(results: "RunResult", output: Path) -> None:
    typer.echo(
        f"Finished {len(results.completed) + len(results.failed)} experiment(s), "
        f"{len(results.failed)} with errors: {output.resolve()}"
    )
    if results.completed:
        typer.echo("Without recorded errors: " + ", ".join(results.completed))
    for name, failure in results.failed.items():
        typer.echo(f"Error {name}: {failure}", err=True)
    if results.failed:
        raise typer.Exit(code=1)


@app.command("predict")
def predict(
    directory: Annotated[
        Path,
        typer.Argument(
            exists=True, file_okay=False, help="Created, unexecuted run directory."
        ),
    ],
) -> None:
    """Compare collected public declarations before execution, without running tools."""
    from interop_trace.experiments.records import save_table
    from interop_trace.prediction import predict_run

    try:
        outputs = predict_run(directory)
        save_table(directory)
    except (OSError, ValueError) as error:
        typer.echo(f"Cannot predict interoperability: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(f"Saved {len(outputs)} prediction(s): {directory.resolve()}")


@app.command("classify")
def classify(
    directory: Annotated[
        Path,
        typer.Argument(
            exists=True,
            file_okay=False,
            help="Run directory or finished experiment output directory.",
        ),
    ],
) -> None:
    """Save post-run assessments using deterministic error rules."""
    from interop_trace.classification import assess_experiment, assess_run

    try:
        outputs = (
            assess_run(directory)
            if (directory / "configuration.json").is_file()
            else [assess_experiment(directory)]
        )
    except (OSError, ValueError) as error:
        typer.echo(f"Cannot classify experiment: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(f"Saved {len(outputs)} assessment(s): {directory.resolve()}")


@app.command("experiments")
def list_experiments(
    directory: Annotated[
        Path,
        typer.Option(
            exists=True, file_okay=False, help="Folder of experiment YAML files."
        ),
    ] = Path("experiments"),
) -> None:
    """List experiment IDs and their source files without setup or downloads."""
    from interop_trace.experiments import load_experiments

    try:
        configuration = load_experiments(directory)
    except Exception as error:
        typer.echo(f"Cannot list experiments: {error}", err=True)
        raise typer.Exit(code=1) from error
    for choice in configuration.snapshot["experiments"]:
        typer.echo(f"{choice['id']} | {Path(choice['source']).name}")


@app.command("components")
def list_components() -> None:
    """List available implementations without downloads or optional scoring imports."""
    from interop_trace.registries import REGISTRIES

    for layer, registry in REGISTRIES.items():
        for name, entry in sorted(registry.items()):
            typer.echo(f"{layer} / {name}: {entry.summary}")


@app.command("ui")
def launch_interface(
    directory: Annotated[
        Path,
        typer.Option(
            "--directory",
            exists=True,
            file_okay=False,
            help="Checkout containing experiments/ and results/.",
        ),
    ] = Path("."),
    port: Annotated[int, typer.Option(min=1, max=65535)] = 8080,
) -> None:
    """Open a local experiment dashboard (requires the ui extra)."""
    try:
        from interop_trace.interfaces.web.app import serve
    except ModuleNotFoundError as error:
        if error.name != "nicegui":
            raise
        typer.echo("Install the interface with: poetry install --extras ui", err=True)
        raise typer.Exit(code=1) from error
    serve(directory.resolve(), port)


@app.command("graph")
def graph(
    directory: Annotated[
        Path,
        typer.Option(
            exists=True, file_okay=False, help="Saved run or results directory."
        ),
    ] = Path("results"),
    view: Annotated[
        Path | None,
        typer.Option(
            exists=True, dir_okay=False, help="Graph-view YAML configuration."
        ),
    ] = None,
    port: Annotated[int, typer.Option(min=1, max=65535)] = 8050,
    export: Annotated[
        Path | None,
        typer.Option(help="Write a new graph JSON file instead of serving the viewer."),
    ] = None,
) -> None:
    """Explore saved evidence with an optional Dash/Cytoscape graph interface."""
    try:
        from interop_trace.graphs.config import load_view

        configured = load_view(view)
        if export is not None:
            from interop_trace.graphs.build import build_graph

            evidence = build_graph(directory, configured)
            with export.open("x", encoding="utf-8") as stream:
                stream.write(json.dumps(evidence, indent=2, allow_nan=False) + "\n")
            typer.echo(f"Saved graph: {export.resolve()}")
            return
        from interop_trace.interfaces.graph.app import serve

        serve(directory, configured, port)
    except ModuleNotFoundError as error:
        if error.name not in {"dash", "dash_cytoscape", "pydantic"}:
            raise
        typer.echo("Install graphs with: poetry install --extras graph", err=True)
        raise typer.Exit(code=1) from error
    except (OSError, ValueError, KeyError, YAMLError) as error:
        typer.echo(f"Cannot open graph: {error}", err=True)
        raise typer.Exit(code=1) from error


@metadata_app.command("biotools")
def collect_biotools(
    biotools_id: Annotated[str, typer.Argument(help="Exact bio.tools entry ID.")],
    output: Annotated[Path, typer.Option(help="New snapshot directory.")],
    cache_directory: Annotated[
        Path, typer.Option("--cache-directory", help="Download cache directory.")
    ] = DEFAULT_CACHE_DIR,
) -> None:
    """Save the original bio.tools response and retrieval provenance."""
    from interop_trace.metadata import snapshot_biotools

    try:
        directory = snapshot_biotools(
            biotools_id, output_dir=output, cache=DownloadCache(cache_directory)
        )
    except Exception as error:
        typer.echo(f"Metadata collection failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(f"Saved bio.tools snapshot: {directory}")


@metadata_app.command("collect")
def collect_metadata(
    directory: Annotated[
        Path,
        typer.Argument(exists=True, file_okay=False, help="Created run directory."),
    ],
) -> None:
    """Collect public descriptions selected by a run's saved configuration."""
    from interop_trace.metadata import collect_run_metadata
    from interop_trace.status import MetadataStatus

    try:
        index = collect_run_metadata(directory)
        collected = json.loads(index.read_text())
        statuses = {row["status"] for row in collected["components"]}
        statuses.add(collected["ontology"]["status"])
    except Exception as error:
        typer.echo(f"Metadata collection failed: {error}", err=True)
        raise typer.Exit(code=1) from error
    typer.echo(f"Saved metadata index: {index}")
    if statuses & {MetadataStatus.NOT_FOUND, MetadataStatus.RETRIEVAL_FAILED}:
        typer.echo("Some metadata could not be retrieved; see the index.", err=True)
        raise typer.Exit(code=1)


@cache_app.command("list")
def list_downloads(
    directory: Annotated[
        Path, typer.Option("--directory", help="Cache directory.")
    ] = DEFAULT_CACHE_DIR,
) -> None:
    """Show names, component types, sources, sizes, releases and download times."""
    cache = DownloadCache(directory)
    try:
        entries = cache.entries()
    except (OSError, ValueError) as error:
        raise typer.BadParameter(str(error), param_hint="--directory") from error
    typer.echo(f"Cache: {cache.root}")
    if not entries:
        typer.echo("No registered downloads.")
    for entry in entries:
        status = "ready" if entry.available else "missing/changed"
        version = entry.metadata.get("release") or entry.metadata.get("version")
        typer.echo(
            f"{entry.name or 'unknown'} | type: {entry.kind or 'unknown'} | "
            f"{status} | {_size(entry.size_bytes)} | version: {version or 'unknown'}"
        )
        typer.echo(
            f"  Downloaded: {entry.downloaded_at}\n  {entry.url}\n  {entry.path}"
        )


@cache_app.command("clear")
def clear_downloads(
    directory: Annotated[
        Path, typer.Option("--directory", help="Cache directory.")
    ] = DEFAULT_CACHE_DIR,
    yes: Annotated[
        bool, typer.Option("--yes", "-y", help="Skip confirmation.")
    ] = False,
) -> None:
    """Remove cached downloads and their registry. Run between workflow runs."""
    cache = DownloadCache(directory)
    try:
        cache.entries()  # Validate ownership before asking to remove anything.
        if not yes:
            typer.confirm(f"Remove all cached downloads from {cache.root}?", abort=True)
        cache.clear()
    except (OSError, ValueError) as error:
        raise typer.BadParameter(str(error), param_hint="--directory") from error
    typer.echo(f"Cleared download cache: {cache.root}")


def _size(size_bytes: int) -> str:
    size = float(size_bytes)
    for unit in ("B", "KiB", "MiB", "GiB"):
        if size < 1024 or unit == "GiB":
            return f"{size:.1f} {unit}"
        size /= 1024
    raise AssertionError("Unreachable size unit.")


def main() -> None:
    """Run the command-line application."""
    app()
