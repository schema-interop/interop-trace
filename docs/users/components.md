# Components and scope

Component YAML definitions select a registered `type` and its `parameters`.
Listing or constructing components never downloads resources. The runner calls
setup before execution where needed. These tables are generated from the registries.

<!-- components:start -->

| Layer | Component | Description |
| --- | --- | --- |
| datasets | [`pride`](components.md#pride) | Selected public PRIDE measurements |
| databases | [`uniprot`](components.md#uniprot) | Query-based UniProtKB exports |
| workflows | [`comet`](components.md#comet) | Local Comet peptide identification |
| workflows | [`msamanda`](components.md#msamanda) | Local MS Amanda peptide identification |
| workflows | [`sage`](components.md#sage) | Local proteomics search and LFQ |
| workflows | [`sage_snakemake`](components.md#sage-snakemake) | Sage search executed with Snakemake |
| workflows | [`snakemake`](components.md#snakemake) | Supplied Snakemake projects with native configuration and results |
| benchmarks | [`expected_peptides`](components.md#expected-peptides) | Expected-peptide recovery from target matches |
| benchmarks | [`proteobench_dda`](components.md#proteobench-dda) | Q Exactive DDA precursor-ion quantification |

<!-- components:end -->

## pride

| Parameter | Meaning |
| --- | --- |
| `project` | Public PRIDE project accession |
| `files` | Nonempty list of exact, distinct filenames |

Retrieves selected measurements from a public project. Preparation writes
`pride.json` with catalogue and file metadata. It preserves filenames, native
formats and compression. It does not convert RAW to mzML or infer sample metadata.
Published checksums are recorded without verifying downloaded contents.
Select files explicitly and check their sizes in PRIDE before running.

## uniprot

| Parameter | Meaning |
| --- | --- |
| `query` | Nonempty [UniProt query](https://www.uniprot.org/help/api_queries) |
| `format` | Native export format; defaults to `fasta` |

Preparation returns the cached response and writes `uniprot.json`, recording the
query and original release headers. Other exports, such as XML, are allowed;
consumers decide whether they can read them. Cache reuse does not check for newer
releases. The database supplies search candidates, not benchmark ground truth.

## sage

| Parameter | Meaning |
| --- | --- |
| `configuration` | Path to native Sage JSON settings |
| `version` | Release tag; defaults to `"0.14.7"` |
| `executable` | Optional existing executable instead of a download |
| `threads` | Positive integer; defaults to `2` |

Quote version strings. Paths resolve relative to the component YAML file.
Setup downloads and extracts a pinned [Sage release](https://github.com/lazear/sage/releases/tag/v0.14.7)
for supported macOS (Intel/ARM), Linux (x86-64/ARM64) or Windows (x86-64) systems.
A supplied executable skips downloading. Selected dataset and database paths
override inputs in the native JSON. Sage interprets formats and search settings;
the wrapper does not validate declared compatibility or convert files.

Each run saves `sage-settings.json`, the exact input JSON copy Sage executes.
`sage.command.json` records its argument list, working directory and the
`RAYON_NUM_THREADS` override. `version.command.json` records the version probe.
These records are written before execution and remain available on failure.
On success, Sage's native `results.json` records its effective settings, including
defaults and input overrides. Native outputs, `sage.log` and `version.txt` are
preserved. The official 0.14.7 Apple silicon binary reports `sage 0.14.6`;
we preserve both the requested release and executable response.
A nonzero exit records a workflow failure.
Native warnings and confidence estimates still require interpretation after a
successful exit.

## Sage Snakemake

`sage_snakemake` runs Sage through one bundled Snakemake rule. It accepts the
same parameters as `sage` and uses the same cached executable and native settings.
The `erwinia_sage_snakemake_adapter` experiment demonstrates this adapter.
Install with `poetry install --extras snakemake`.
For the browser interface, install with `poetry install --extras "ui snakemake"`.
The rule runs locally with the configured thread limit. Each experiment saves
`sage.smk`, `pipeline.json`, `snakemake-version.txt`, `snakemake.log`, the invocation
records and the usual Sage settings, version, logs and native outputs. The saved
pipeline supplies the exact input paths and Sage command; relative Sage settings
resolve from the original settings directory.

Snakemake requires `results.sage.tsv` as the rule output. Command failures or a
missing target fail the workflow stage. Incomplete outputs are retained for
inspection. Evaluation consumes the native `sage` result dialect. Each run uses
a fresh directory.

## snakemake

`snakemake` runs a supplied workflow project with its native configuration.
Install the engine with `poetry install --extras snakemake`. Configure input keys
and named result files for your pipeline; no pipeline-specific Python adapter is
required. See the [configuration example](experiments.md#snakemake-projects).

| Parameter | Meaning |
| --- | --- |
| `project` | Local directory containing the pipeline's sources and resources |
| `snakefile` | Entrypoint within the project; default `workflow/Snakefile` |
| `configuration` | Optional native YAML or JSON file within the project |
| `inputs` | Config keys mapped to `dataset.files`, `database.path`, `dataset.sample_metadata` or `cache.directory` |
| `result` | Native `format` and `files` mapping from evaluator roles to project-relative output paths |
| `cores` | Positive integer; default `2` |
| `deployment` | Optional `conda` or `apptainer`; requires that software on the host |
| `targets` | Optional list of target files or rules; otherwise Snakemake uses its default target |
| `arguments` | Optional list of native Snakemake arguments, such as profiles or resources |

`project` resolves relative to the component YAML. Use a source-only project
directory containing its scripts, settings and required resources, without old
generated outputs. Execution copies it into the experiment's `workflow/project/`,
excluding `.git`, `.snakemake` and `__pycache__`. Outputs must stay within that copy;
the run directory must be outside the source project. Input files remain at their
prepared locations, usually in the shared download cache.

Snakemake handles dependency deployment from the pipeline's declarations. Its
environments are separate from Interop Trace's download registry; use native
options such as `--conda-prefix` to share environments across runs. Existing
workflow profiles are respected; native arguments can select another profile or
executor. The default executor is local. This adapter uses the installed,
pinned Snakemake version, so supplied projects must support that version.

Each execution preserves the project copy, `snakemake-config.json` with supplied
settings and input overrides, the engine version, invocation records and
`snakemake.log`. Defaults loaded by the Snakefile remain in the project sources.
Nonzero exits or missing configured result files fail the workflow stage;
partial outputs remain available. Evaluation reads the declared native dialect
through the configured file roles, without output conversion. The result mapping
selects the files passed to evaluation; other files remain accessible in the run
browser.

Assessment classifies an unavailable Snakemake installation as `environment`,
invalid native configuration or binding paths discovered during execution as
`configuration`, and unavailable explicitly bound inputs as `missing_input`. Errors
reported by a nonzero Snakemake exit remain `process_error`; logs are preserved
without inferring a cause from them. Invalid experiment definitions still stop
the run before execution.

## comet

| Parameter | Meaning |
| --- | --- |
| `configuration` | Path to native Comet parameters, including thread count |
| `version` | Release tag without `v`; defaults to `"2026.03.0"` |
| `executable` | Optional existing executable instead of a download |

Setup caches the [official Comet binary](https://github.com/UWPR/Comet/releases/tag/v2026.03.0)
for macOS/Linux (Intel or ARM64) or Windows (x86-64). Input paths and output locations
override the native configuration through Comet's command-line options. Each
measurement produces numbered native files, a log and its command record.
`comet.params` preserves the exact settings used. The log includes Comet's version.
Gzipped measurements are decompressed once beside their cached source; clearing
the shared cache removes both copies. Inputs are never converted to another format.

## msamanda

| Parameter | Meaning |
| --- | --- |
| `configuration` | Path to native MS Amanda XML settings |
| `version` | Bundled standalone version; defaults to `"3.0.22.864"` |
| `executable` | Optional existing executable, with its supporting XML definitions |
| `threads` | Positive integer; limits .NET processor count, default `2` |

Setup caches the [official standalone bundle](https://github.com/hgb-bin-proteomics/MSAmanda),
pinned to both a repository revision and release directory. It includes its .NET
runtime. Published builds are Intel x86-64 for macOS, Linux and Windows.
**Apple Silicon Macs require Rosetta**: run `softwareupdate --install-rosetta`
once and follow Apple's license prompt before execution. Setup checks that Intel
translation works and reports this requirement before downloading the bundle;
Linux ARM requires a supplied executable. The macOS download is about 46.3 MB.
MS Amanda is distributed under its own [freeware license](https://github.com/hgb-bin-proteomics/MSAmanda/blob/master/LICENSE).

Each run saves the original `msamanda-input.xml`, the resolved
`msamanda-settings.xml`, and copies of the enzyme/modification definitions.
Definitions explicitly named in the input XML resolve relative to that file;
otherwise the bundled definitions are used. Runtime data stays under the run's
`runtime/` directory. Numbered native CSV files, logs and command records preserve
each measurement's output; the native banner records the executable version.
Gzip preparation is shared with Comet. No rescoring tool is installed or run.
Databases without the required `.fasta` extension get a named hard link in the
workflow directory; a copy is used when the database is on another filesystem.
The original database and its provenance remain unchanged.

## Expected peptides

| Parameter | Meaning |
| --- | --- |
| `peptides` | Nonempty list of distinct reference peptide strings |
| `max_q_value` | Sage spectrum q-value threshold in [0, 1], default `0.01`; `null` disables filtering |
| `sequence_only` | Ignore modifications and match uppercase amino-acid sequences; default `false` |

`expected_peptides` reads Sage's `results.sage.tsv`, Comet's numbered `.comet.txt`
files or MS Amanda's numbered `.msamanda.csv` files. It selects rank-one target
matches and counts each peptide once across measurements. Comet's default
`DECOY_` and Amanda's `REV_` protein prefixes identify decoys. Keep these prefixes
when configuring native decoy generation.

Sage reports recovery before and after filtering on `spectrum_q`; exact Sage
modification notation is required unless `sequence_only: true` is selected.
The Comet and Amanda readers require **`sequence_only: true` and `max_q_value: null`**;
they provide sequence-only recovery without q-value filtering. Reports label it as
unfiltered and omit confidence-threshold metrics. An empty, correctly headed table
gives zero recovery; missing columns or invalid target rows raise an error.

`expected_peptides.json` records the reference, matching mode, confidence filter,
matching/missing peptides, source tables and metrics. Expectations must come from an independent
reference. This diagnostic does not estimate precision, FDR or quantification
accuracy, and unlisted peptides are not assumed incorrect. No extras are needed.

## ProteoBench DDA

| Parameter | Meaning |
| --- | --- |
| `min_observations` | Minimum observations across all six runs; integer 1–6, default `3` |

Install with `poetry install --extras proteobench`.
`proteobench_dda` uses the pinned ProteoBench release to score Sage's `lfq.tsv`
and `results.json`
for the [published Q Exactive DDA HYE design](https://proteobench.readthedocs.io/en/stable/modules/dda/dda-ion-qexactive/).
It requires all six runs from [PXD028735](https://www.ebi.ac.uk/pride/archive/projects/PXD028735):

```text
LFQ_Orbitrap_DDA_Condition_A_Sample_Alpha_01.mzML
LFQ_Orbitrap_DDA_Condition_A_Sample_Alpha_02.mzML
LFQ_Orbitrap_DDA_Condition_A_Sample_Alpha_03.mzML
LFQ_Orbitrap_DDA_Condition_B_Sample_Alpha_01.mzML
LFQ_Orbitrap_DDA_Condition_B_Sample_Alpha_02.mzML
LFQ_Orbitrap_DDA_Condition_B_Sample_Alpha_03.mzML
```

`.mzML.gz` is also accepted. Preserve `_HUMAN`, `_YEAST` and `_ECOLI` protein flags;
expected A/B intensity ratios are 1, 2 and 0.25. Enable Sage LFQ while keeping
charge states separate in its native configuration:

```json
{"quant": {"lfq": true, "lfq_settings": {"combine_charge_states": false}}}
```

The adapter does not add confidence filtering or impute missing intensities.
Reports contain metrics and provenance (`proteobench.json`), a per-ion table
(`ions.tsv`) and copies of packaged settings. Metrics cover quantified ion count,
ratio error and within-condition variation; undefined metrics are named separately.
Evaluation is local, with no leaderboard submission or reference download.

This adapter requires the six-run reference inputs; it cannot score the first
experiment's MGF peptide-identification output.
