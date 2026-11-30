# Interop Trace

[![CI](https://github.com/schema-interop/interop-trace/actions/workflows/tests.yml/badge.svg)](https://github.com/schema-interop/interop-trace/actions/workflows/tests.yml)
[![Documentation](https://img.shields.io/badge/docs-online-blue)](https://schema-interop.github.io/interop-trace/)

Test interoperability between bioinformatics datasets, databases, workflows and
benchmarks. Explicit configurations select combinations; each run records sources,
settings, native outputs and failures. Proteomics is the first application.

## Run the first experiment

With Python 3.12+ and Poetry installed, from a source checkout:

```bash
poetry install
poetry run interop-trace run erwinia_sage --output results/simple-001
poetry run interop-trace classify results/simple-001
```

This uses a small public PRIDE peak list, a UniProt database and Sage, installed
automatically. Downloads are cached. Classification checks recovery of four
reference peptides; passing does not establish overall scientific accuracy.
See [the first experiment](docs/users/first-experiment.md) for sizes and outputs.

For a local browser interface:

```bash
poetry install --extras ui
poetry run interop-trace ui
```

Open <http://127.0.0.1:8080/> to select experiments, monitor runs and inspect
results. See [the interface guide](docs/users/interface.md).
The UI extra includes Snakemake for the supplied workflow examples. On Apple
Silicon, MS Amanda also requires Apple's one-time Rosetta installation:
`softwareupdate --install-rosetta`. Follow its license prompt before running
MS Amanda. Sage and Comet run natively.

Explore saved results with the optional [graph viewer](docs/users/graphs.md):
`poetry install --extras graph`, then
`poetry run interop-trace graph --view graph_views/sage.yaml`.

## Available components

<!-- components:start -->

| Layer | Component |
| --- | --- |
| datasets | [`pride`](docs/users/components.md#pride) |
| databases | [`uniprot`](docs/users/components.md#uniprot) |
| workflows | [`comet`](docs/users/components.md#comet) |
| workflows | [`msamanda`](docs/users/components.md#msamanda) |
| workflows | [`sage`](docs/users/components.md#sage) |
| workflows | [`sage_snakemake`](docs/users/components.md#sage-snakemake) |
| workflows | [`snakemake`](docs/users/components.md#snakemake) |
| benchmarks | [`expected_peptides`](docs/users/components.md#expected-peptides) |
| benchmarks | [`proteobench_dda`](docs/users/components.md#proteobench-dda) |

<!-- components:end -->

Generated from the registries. See [parameters and scope](docs/users/components.md).

## Documentation

- **[Users](docs/users/README.md):** [first experiment](docs/users/first-experiment.md),
  [configuration](docs/users/experiments.md), [CLI and cache](docs/users/usage.md).
- **[Developers](docs/developers/README.md):** [development guide](docs/developers/developer.md),
  [API reference](docs/developers/reference.md), [documentation builds](docs/developers/documentation.md).

## Contributing

```bash
poetry install --all-extras
poetry run pre-commit install
```

See [the developer guide](docs/developers/developer.md) for checks and
[CONTRIBUTING.md](CONTRIBUTING.md) for review policy.

## Citation and license

Cite using [CITATION.cff](CITATION.cff). Licensed under
[Apache-2.0](LICENSE).
