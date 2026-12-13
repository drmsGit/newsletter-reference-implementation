---
id: TASK-347.4
title: 'Own install: CI builds, checks and publishes the image to GHCR'
status: To Do
assignee: []
created_date: '2026-12-13 12:32'
labels:
  - backend
dependencies:
  - TASK-347.3
parent_task_id: TASK-347
type: feature
ordinal: 200640
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Part of task-347, decision 1 of [[Own Install - final design pass]]. A job in .github/workflows/ci.yml builds the image on every push to main (and on pull requests without publishing), starts it once against the CI postgres service for a /health check, and publishes it to ghcr.io tagged with the commit and as latest. permissions: packages: write on that job only; actions pinned to commit SHAs, as backend/tests/test_ci_workflow.py enforces. The repository is public, so the image is public: it must hold nothing beyond the repository. Publishing is outward-facing: the first publishing run happens only after the user approves the job.
<!-- SECTION:DESCRIPTION:END -->
