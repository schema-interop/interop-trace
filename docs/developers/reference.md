# Technical reference

## Interfaces

- CLI help, experiment selection, component listing and cache commands through
  `interop-trace` or `python -m interop_trace`.
- Optional local NiceGUI interface through `interop-trace ui`, using the same
  experiment catalogue and CLI runner.
- Package version through `interop_trace.__version__`.
- Component protocols and records, exported by the four domain subpackages.

## Python API

::: interop_trace

::: interop_trace.interfaces.cli

## Status and assessment values

::: interop_trace.status

::: interop_trace.errors

## Setup and registration

::: interop_trace.components

::: interop_trace.registries

## Experiments

::: interop_trace.experiments.config

::: interop_trace.experiments.catalogue

::: interop_trace.experiments.runner

::: interop_trace.experiments.records

## Assessments

::: interop_trace.classification

## Metadata predictions

::: interop_trace.prediction

::: interop_trace.edam

## Local run browser

::: interop_trace.interfaces.web.runs

## Evidence graphs

::: interop_trace.graphs.config

::: interop_trace.graphs.observations

::: interop_trace.graphs.build

## Datasets

::: interop_trace.datasets.base

::: interop_trace.datasets.pride

## Databases

::: interop_trace.databases.base

::: interop_trace.databases.uniprot

## Workflows

::: interop_trace.workflows.base

::: interop_trace.workflows.sage

::: interop_trace.workflows.sage_snakemake

::: interop_trace.workflows.snakemake

::: interop_trace.workflows.comet

::: interop_trace.workflows.msamanda

## Evaluation

::: interop_trace.evaluation.base

::: interop_trace.evaluation.expected_peptides

::: interop_trace.evaluation.proteobench

## Public metadata

::: interop_trace.metadata

## Download cache

::: interop_trace.downloads
