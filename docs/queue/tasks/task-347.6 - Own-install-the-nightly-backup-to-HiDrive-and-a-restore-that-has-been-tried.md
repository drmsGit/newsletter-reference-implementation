---
id: TASK-347.6
title: 'Own install: the nightly backup to HiDrive and a restore that has been tried'
status: To Do
assignee: []
created_date: '2026-12-13 12:32'
updated_date: '2026-12-13 13:52'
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

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-13: the user checked the HiDrive plan. It includes WebDAV, SMB, rsync, SFTP/FTPS, SCP and Git access. So HiDrive works as the target, and the Hetzner Storage Box fallback is not needed. Still open: the backup tool (asked next) and whether HiDrive's SFTP accepts an SSH key or only a password.

2026-12-13, decision 1 (the user): the backup tool is restic, with HiDrive reached over SFTP. restic encrypts on the server, uploads only what changed, keeps the 7 daily / 4 weekly / 6 monthly rule itself (forget --prune), and restores with one command. Its repository password is a secret file on the server and a copy in the user's password manager, never on HiDrive. Not chosen: dumps encrypted by hand and copied with rsync (retention and encryption written by us, a full upload every night); borg (needs its own program on the storage side, which HiDrive does not offer).
<!-- SECTION:NOTES:END -->
