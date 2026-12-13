---
id: TASK-347.6
title: 'Own install: the nightly backup to HiDrive and a restore that has been tried'
status: To Do
assignee: []
created_date: '2026-12-13 12:32'
labels:
  - backend
dependencies:
  - TASK-347.5
parent_task_id: TASK-347
type: feature
ordinal: 200660
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Part of task-347, decision 5 of docs/reference-deployment.md section The own install, placed by [[Own Install - final design pass]]. docker/own-install/backup/: a nightly job dumps both databases (the platform's and Twenty's) and the ASSETS_DIR folder, encrypts them on the server before they leave it, keeps a rolling set (about 7 daily, 4 weekly, 6 monthly), copies them to the user's Strato HiDrive, and reports to the uptime monitor. The tool is chosen here. Depends on the user's check that the HiDrive plan allows SFTP, rsync or WebDAV access (fallback: a Hetzner Storage Box). The encryption key lives in the user's password manager, never beside the backup. Done when a restore onto a fresh stack has been tried and the restored platform shows the same data.
<!-- SECTION:DESCRIPTION:END -->
