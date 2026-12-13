---
id: TASK-347.4
title: 'Own install: CI builds, checks and publishes the image to GHCR'
status: Done
assignee:
  - '@claude'
created_date: '2026-12-13 12:32'
updated_date: '2026-12-13 13:14'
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

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-13: the image job is in .github/workflows/ci.yml (needs backend and frontend; packages: write on this job only; a postgres 16 service). It builds docker/app/Dockerfile with OCI source and revision labels (the source label links the package to the public repository), starts it once with --network host against the service and must get 200 from /health within 60 s (else the logs and exit 1), and only on a push to main logs in to ghcr.io with GITHUB_TOKEN through stdin and pushes ghcr.io/drmsgit/newsletter-reference-implementation tagged with the commit and latest. No new third-party actions. Tests in backend/tests/test_ci_workflow.py (4 new); six mutations caught after tightening the health assertion. The YAML parses (Ruby). Local dry run on x86 under emulation: the image builds for linux/amd64 and answers /health on a scratch database (dropped). Backend 2296 passed. Left: the first real run, which publishes; held until the user approves the push.

2026-12-13: first real run, CI run 49113470905 on f2ba379, all six jobs green. The image job's /health answered {status: ok}, the GHCR login succeeded, and ghcr.io/drmsgit/newsletter-reference-implementation was pushed as f2ba3797be01d6d19d5414733d5e18e0e1cb1516 and latest, digest sha256:d8fdf55d8d773c374022f9dcf1a21794f3b258fa16154b9b155eeadb7fb309a1. Public: the manifest can be fetched with an anonymous registry token (HTTP 200).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
CI builds the app image on every run, starts it and needs /health to answer, and on a push to main publishes it to ghcr.io/drmsgit/newsletter-reference-implementation tagged with the commit and latest. The first image (f2ba379) is published and publicly pullable.
<!-- SECTION:FINAL_SUMMARY:END -->
