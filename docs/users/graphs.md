# Explore interoperability graphs

The graph viewer reads saved runs, independently of the experiment dashboard:

```bash
poetry install --extras graph
poetry run interop-trace graph
```

Open `http://127.0.0.1:8050`. Use `--directory` to select another results folder
or a single run, and `--port` to change the port. Run and experiment filters narrow
the YAML selection. **Apply / Refresh** rereads saved records. Click an edge for
counts, categories, visual calculations and contributing attempts, with links to
their assessments, predictions, logs and other files.

Edges summarize **attempts involving a connection**, not a diagnosis that either
component caused a failure. Observed edges include finished attempts; predicted
edges require saved predictions. Unassessed attempts remain distinct from assessed
unknown outcomes. An absent edge does not establish incompatibility.

## View configuration

The default includes all saved experiments and every dataset, database and workflow
they use, with observed and predicted evidence. `graph_views/default.yaml` is an
unfiltered starting recipe. Use `--view graph_views/default.yaml`, edit it or load
another YAML through **View configuration** to change grouping and visual mappings.

| Setting | Meaning |
| --- | --- |
| `select.runs`, `select.experiments`, `select.outcomes` | Exact run names, experiment IDs and assessment outcomes; omitted means all, `[]` means none |
| `select.environments` | Lists for `operating_system`, `os_release`, `architecture` or `python_version` |
| `observations.repeated_attempts` | `all` (default) or `latest_per_configuration` |
| `grouping.datasets`, `.databases`, `.workflows` | `by` lists using `resource`, `version`, `adapter`, `configuration`, `profile` or `environment` |
| `identities` | Optional labels and frozen settings paths, keyed by `role:profile` |
| `evidence` | `[observed]`, `[predicted]` or both |
| `edges.color`, `.thickness`, `.line_style` | A field, aggregation and visual mapping |

For example, grouping workflows by `[resource, version]` combines adapters;
adding `adapter` separates them. Grouping by `[resource]` also combines versions.
The default grouping is `[configuration]`, preserving recorded settings and
resource selections. Missing grouping values stay separate by configuration.
Environment filters use execution evidence, or the planned host for an unexecuted
prediction. Both host snapshots remain linked through the run files.

## Edge mappings

```yaml
edges:
  color:
    field: prediction.aspects.semantic.conclusion
    aggregate: outcome_summary
    palette: {support: green, conflict: red, unknown: gray, mixed: orange}
  thickness:
    field: observations
    aggregate: count
    scale: logarithmic
    range: [1, 8]
```

Fields can address `assessment`, `prediction`, `metrics`, `environment`,
`components`, `status`, `stage` and `error`. `observations` counts attempts;
`conclusion` selects the assessment outcome for observed edges and the prediction
conclusion for predicted edges. `evidence_kind` distinguishes the two.

Aggregations are `count`, `outcome_summary`, `mean`, `min`, `max` and `sum`.
Numeric mappings support `linear` or nonnegative `logarithmic` scales. Numeric
colors use `palette.low` and `palette.high`; categorical colors use label keys.
Line-style palettes map labels to `solid`, `dashed` or `dotted`. Edge labels always
show contributing attempt counts, independently of the selected thickness field.

Missing/nonfinite numbers stay unavailable rather than becoming zero. Numeric
benchmark metrics are aggregated only when benchmark definitions match. Different
categorical values produce `mixed`, including mixtures with unknown outcomes.
Counts and averages describe selected evidence, not calibrated probabilities.

## Identity and repeat selection

Views read frozen component definitions and saved provider provenance. Version
labels use requested versions/releases or explicit view labels; executable logs
are not parsed to infer versions. Explicit labels remain visible in the export.

For latest selection, list all relevant saved workflow settings, scripts and
environment declarations in `identities.<role:profile>.settings`, relative to the
experiment folder. Files are hashed; current source files are never substituted.
Missing files, workflow versions, provider provenance or host fields keep attempts
separate. No workflow-specific identities are assumed by the default view.

Latest selection compares recorded component configurations, settings hashes,
environment, benchmark definition and acceptance criteria, using execution start
times. It happens before display grouping; merging adapter nodes does not itself
discard attempts. These checks establish identity within recorded evidence,
not completeness of the original run's provenance.

## Save and export

**Download view** saves the effective YAML, including filters. **Download graph**
saves the selected observation IDs, source paths, summaries and visual calculations.
Reapplying a latest-selection recipe later may select newer attempts; the graph
export records the exact selection used.

For a graph export without starting the viewer:

```bash
poetry run interop-trace graph --export graph.json
```

Existing export files are preserved; choose a new filename to export again.
