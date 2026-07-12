# go-etl-demo-project

Client-facing demo project files for GOET ETL workflows.

This repository keeps the small JSON fixtures that a client would submit or review when configuring workflows. The existing demo files remain available:

- `project.json`
- `workflows/demo-workflow.json`
- `workflows/demo-summary-workflow.json`
- `workflows/demo-local-singularity-workflow.json`
- `workflows/demo-fake-hpcc-workflow.json`
- `workflows/demo-docker-slurm-workflow.json`
- `workflows/gdrive-field-boundaries-cache-smoke.json`
- `workflows/gdrive-release-data-h18v07-cache-smoke.json`
- `workflows/crossproduct-caretaker-scale.json`
- `submissions/demo-workflow-run.json`
- `submissions/demo-local-singularity-workflow-run.json`
- `submissions/demo-fake-hpcc-workflow-run.json`
- `submissions/gdrive-field-boundaries-cache-smoke-hpcc.json`
- `submissions/gdrive-release-data-h18v07-cache-smoke-hpcc.json`
- `submissions/crossproduct-caretaker-scale-hpcc.json`
- `data/demo-summary-input.txt`
- `data/demo-summary-input-2.txt`

## Python Fixture

The new `python-hello` fixture proves the source-admission-to-Python-execution path with local source-reference admission.

- `workflows/python-hello.json` declares a top-level `source_manifest`, a single `python_script` work item, and the source files the controller must admit.
- `submissions/python-hello-local.json` submits that workflow through the local filesystem source provider.
- `scripts/hello.py` uses only the Python standard library, reads `GOET_INPUT_JSON` when present, and writes one JSON document to `GOET_OUTPUT_JSON`.
- `environments/system-python.json` is a small placeholder that documents the system-Python runner contract without requiring virtualenv, conda, uv, pip, or network access.
- `data/input.json` is a tiny client-facing sample input file that the workflow stages as a support file.

## Google Drive Cache Smoke

`workflows/gdrive-field-boundaries-cache-smoke.json` declares a single Google Drive `gdrive_rclone` data asset for `Data/Field_Boundaries/field_segments_minmax_report.tsv`. The controller compiles the workflow into `cache_data -> python_script`; the Python step is intentionally trivial and only proves the cached asset unblocks compute.

`workflows/gdrive-release-data-h18v07-cache-smoke.json` uses the same path for the larger `Data/Field_Boundaries/ReleaseData.7z` archive and selects `h18v07/WELD_h18v07_2010_field_segments` plus the matching `.hdr` through the external `seven_zip` extractor.

## Crossproduct Caretaker Scale Smoke

`workflows/crossproduct-caretaker-scale.json` uses canonical workflow syntax with `list.crossproduct(years, tiles)` to produce 16 independent `write_demo_output` work items. It is intended for HPCC caretaker capacity tests where the controller runtime has `worker_max_active` greater than one.

## Layout

```text
go-etl-demo-project/
  README.md
  project.json
  workflows/
    demo-*.json
    python-hello.json
  submissions/
    demo-*.json
    python-hello-local.json
  scripts/
    hello.py
  environments/
    system-python.json
  data/
    demo-summary-input.txt
    demo-summary-input-2.txt
    input.json
```

## Manual Run Notes

The fixture is intentionally small and uses local source-reference admission. If the full end-to-end flow is not automated in your environment, the usual sequence is:

1. Start the GOET controller from the `go-etl` repository.
2. Start the GOET worker so it can claim queued work.
3. Submit `submissions/python-hello-local.json`.
4. Confirm the controller admits `workflows/python-hello.json`, stages the declared source files, and runs `scripts/hello.py` with system Python.

## Notes

- Keep JSON files formatted and easy to review.
- Avoid secrets, credentials, hostnames, usernames, and private paths.
- Add new workflow files with clear names when demonstrating additional ETL flows.
