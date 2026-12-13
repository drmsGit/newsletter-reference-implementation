---
id: TASK-347.6
title: 'Own install: the nightly backup to HiDrive and a restore that has been tried'
status: Done
assignee:
  - '@claude'
created_date: '2026-12-13 12:32'
updated_date: '2026-12-13 14:10'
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

2026-12-13, decision 2 (the user): the first backup and restore are tried on the laptop against a local stand-in for HiDrive; the real HiDrive run happens on the rented server. Built: docker/own-install/backup/ (Dockerfile on restic 0.18.1 by digest plus the PostgreSQL 16 client and SSH; backup.sh with nightly, backup, snapshots and restore; compose.yml as a third stack with the backup service reading both file volumes read-only and a restore service only under a profile). A private network own-install-backup joins only the two databases (aliases platform-db, twenty-db) and the backup job. new-secrets.sh now also makes TWENTY_PG_PASSWORD, RESTIC_PASSWORD and an ed25519 key pair, plus an empty BACKUP_KNOWN_HOSTS. Secrets reach pg_dump through a pgpass file and restic through a password file, never a command line; the storage's host key is checked strictly. Also closed two gaps from task-347.5 found in the design pass: a guard that AUTH_COOKIE_INSECURE and AUTH_DEV_SHOW_CODE appear nowhere in the install, and the release runbook. Tests: 5 new in test_own_install.py (14 in all), nine mutations caught. Live: the first stand-in (atmoz/sftp, x86 only) could not run sshd under emulation, so a plain Alpine OpenSSH server stood in. Backup of both stacks with data (integration, image, Twenty file): 38 MB, repository check clean; a second backup added 1.5 MB. Apps stopped, fingerprint taken, backup, all three stacks removed with volumes, restored onto a fresh stack with only the databases started: identical in 132 table counts, two content hashes and 166 files with owner, mode and checksum. The restored stack answered /health, the old session worked, the integration and the image (byte for byte) were there, Twenty answered through Caddy. A first round had shown Twenty differences because Twenty was still loading its app catalogue between fingerprint and backup; repeated frozen. Retention: a superseded same-day snapshot was removed; restic also keeps the oldest snapshot while the history is shorter than the window. All test stacks, volumes and scratch secrets removed. Backend 2310 passed, ruff and gitleaks clean. Open, for the server: whether HiDrive's SFTP accepts the key, and the first upload's duration.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A nightly restic backup of both databases and both file stores, encrypted on the server and sent over SFTP with 7/4/6 retention and an uptime ping, plus a restore command; tried end to end against a local SFTP stand-in, with an identical restore onto a fresh stack. Runbooks for backup, restore and deploying a release are on the deployment page.
<!-- SECTION:FINAL_SUMMARY:END -->
