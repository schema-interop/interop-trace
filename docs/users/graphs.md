# Explore interoperability graphs

```bash
poetry install --extras ui
poetry run interop-trace ui
```

Open <http://127.0.0.1:8080/> and choose **Explore interoperability graph**.
For the graph alone, use `poetry run interop-trace graph` and open
<http://127.0.0.1:8050/>. Its `--directory` option selects another results folder
or a single run; `--port` changes the port.

## Configure the view

The default includes all saved experiments and their datasets, databases and
workflows. Use the controls, then click **Apply / Refresh** to reread saved records.

| Controls | Purpose |
| --- | --- |
| Runs, experiments, outcomes | Select attempts; all options are initially selected, clearing them selects none |
| Environment and evidence | Filter operating systems, architectures, OS/Python versions; show observed results, predictions or both |
| Grouping and repeated attempts | Group each component layer by resource, version, adapter, configuration, profile or environment; optionally select latest matching attempts |
| Edge appearance | Choose values and aggregation for color, thickness and line style; customize category mappings, gradients and widths |
| Component identity overrides | Supply resource/version labels and paths to frozen settings when needed |

Grouping workflows by **Resource + Version** combines adapters for the same tool
version; adding **Adapter** separates them. Grouping by **Resource** also combines
versions. The default **Recorded configuration** preserves settings and resource
selections. Missing grouping values stay separate by configuration. Distinct nodes
with identical labels get a short ID suffix so their connections can be distinguished.

Click an edge for its summary, visual calculations and contributing attempts,
with links to assessments, predictions, logs and other saved files.

## Interpret the evidence

Observed edges summarize **whole-experiment outcomes involving a connection**,
not a diagnosis that either component caused a failure. They include finished
attempts. Predicted edges use only the saved data/format checks for that particular
dataset/database-to-workflow connection. Host support alone does not establish
connection support; absent connection checks remain unknown. Unassessed attempts
remain distinct from assessed unknown outcomes. An absent edge does not establish
incompatibility.

Color defaults to experiment outcome or connection prediction; thickness counts
attempts; solid/dashed lines distinguish observed/predicted evidence. Numeric
mappings support linear or logarithmic scales. Different categorical values produce
`mixed`; missing/nonfinite numbers remain unavailable. Numeric benchmark metrics
are combined only when benchmark definitions match. The legend separates observed
experiments from metadata predictions and shows the applied line styles, numeric
color scale and width mapping. Counts and averages describe
selected evidence, not calibrated probabilities.

Value selectors offer assessment, prediction and benchmark fields. You can also
enter a dotted field path from `environment`, `components`, `status`, `stage` or
`error`. Edge labels always show contributing attempt counts.

## Identity and latest attempts

Views read frozen definitions and provider provenance. Version labels use recorded
requested versions/releases or explicit view labels, without parsing tool logs.
Environment filters use execution evidence, or the planned host for an unexecuted
prediction.

For latest selection, add relevant saved workflow settings, scripts and environment
declarations under **Component identity overrides**. Paths are relative to each
experiment folder; files are hashed. Missing files, versions, provider provenance
or host fields keep attempts separate.

Latest selection compares component configurations, settings hashes, environment,
benchmark and acceptance criteria, using execution start times. It runs before
display grouping; merging nodes does not discard attempts. These checks establish
identity within the saved evidence, not completeness of the original provenance.

## Save and export

**Save view** downloads the current controls as JSON; **Load view JSON** restores
them. **Export graph** saves the exact selected observations, source paths,
summaries and visual calculations. Both downloads apply pending control changes.
Reapplying a saved view later may select newer attempts.

To reuse a saved view or export without starting a server:

```bash
poetry run interop-trace graph --view graph-view.json
poetry run interop-trace graph --view graph-view.json --export graph.json
```

Existing export files are preserved; choose a new filename to export again.
