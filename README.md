# go-etl-demo-project

Client-facing demo project files for GORC ETL workflows.

This repository is intended to hold the project metadata and workflow definitions that a client would provide or review when configuring ETL jobs in GORC. Example files may include:

- `project.json` - top-level project configuration and metadata.
- `workflow-1.json` - an example workflow definition for an ETL pipeline.
- Additional `workflow-*.json` files for other pipeline examples.

## Purpose

The project provides a small, readable set of JSON files that demonstrate how GORC represents ETL projects and workflows outside of internal implementation code. These files can be used for demos, documentation, testing, or client review.

## Suggested Structure

```text
go-etl-demo-project/
  README.md
  project.json
  submissions/
    demo-workflow-run.json
  workflows/
    demo-workflow.json
    demo-summary-workflow.json
  data/
    demo-summary-input.txt
```

## Notes

- Keep JSON files formatted and easy to review.
- Avoid including secrets, credentials, or environment-specific private values.
- Add new workflow files with clear names when demonstrating additional ETL flows.
