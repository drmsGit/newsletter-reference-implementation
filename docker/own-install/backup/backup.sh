#!/bin/sh
# The own install's backup and restore (task-347.6, decision 5 of the own
# install in docs/reference-deployment.md).
#
#   nightly         every night at BACKUP_HOUR_UTC: one backup, then wait
#   backup          one backup now
#   snapshots       list what the repository holds
#   restore [ID]    put snapshot ID (default: the latest) back: both databases
#                   and both file folders. Only onto a stack whose apps are
#                   stopped: the runbook starts the two databases alone.
#
# A backup dumps the platform's database and Twenty's, adds the platform's
# images and Twenty's stored files, and hands all of it to restic, which
# encrypts it here before it leaves the server and uploads only what changed.
# Then restic keeps 7 daily, 4 weekly and 6 monthly snapshots and deletes the
# rest. A backup that finished is reported to UPTIME_PING_BACKUP, so one that
# silently stopped is noticed. On Sundays restic also checks the repository.
#
# Every step returns on failure by hand (|| return 1): the nightly loop calls
# backup_once on the left of ||, where the shell ignores set -e, so without
# it a failed dump would still upload, prune and ping (task-347.7).
#
# Secrets are files (ADR-152): the repository password, the SSH key for the
# storage, its known host key, and both database passwords. None is ever put
# on a command line or in the log.
set -eu

secrets="${SECRETS_DIR:-/run/secrets}"
tmp="${BACKUP_TMP:-/tmp}"
work="$tmp/backup-work"
export RESTIC_PASSWORD_FILE="$secrets/RESTIC_PASSWORD"
export PGPASSFILE="$tmp/pgpass"
platform_db="${PLATFORM_DB_HOST:-platform-db}"
twenty_db="${TWENTY_DB_HOST:-twenty-db}"
twenty_user="${TWENTY_PG_USER:-postgres}"
twenty_name="${TWENTY_PG_DATABASE:-default}"

log() { echo "backup: $*" >&2; }

prepare() {
  for name in RESTIC_PASSWORD BACKUP_SSH_KEY BACKUP_KNOWN_HOSTS POSTGRES_PASSWORD TWENTY_PG_PASSWORD; do
    if [ ! -s "$secrets/$name" ]; then
      log "$name is missing or empty; nothing done"
      return 1
    fi
  done
  : "${RESTIC_REPOSITORY:?set RESTIC_REPOSITORY}"
  umask 077
  # ssh refuses a key others could read; a mounted secret's mode is the host's.
  cp "$secrets/BACKUP_SSH_KEY" "$tmp/backup-key" || return 1
  {
    printf '%s:5432:app:app:%s\n' "$platform_db" "$(cat "$secrets/POSTGRES_PASSWORD")"
    printf '%s:5432:%s:%s:%s\n' "$twenty_db" "$twenty_name" "$twenty_user" "$(cat "$secrets/TWENTY_PG_PASSWORD")"
  } > "$PGPASSFILE" || return 1
}

r() {
  restic -o sftp.args="-i $tmp/backup-key -o UserKnownHostsFile=$secrets/BACKUP_KNOWN_HOSTS -o StrictHostKeyChecking=yes -o BatchMode=yes" "$@"
}

backup_once() {
  prepare || return 1
  r cat config >/dev/null 2>&1 || { log "no repository yet, creating it"; r init || return 1; }
  { rm -rf "$work" && mkdir -p "$work"; } || return 1
  pg_dump -h "$platform_db" -U app -d app -Fc -f "$work/platform.dump" || return 1
  pg_dump -h "$twenty_db" -U "$twenty_user" -d "$twenty_name" -Fc -f "$work/twenty.dump" || return 1
  r backup --host own-install --tag nightly "$work" /data/assets /data/twenty-storage || return 1
  r forget --host own-install --tag nightly --keep-daily 7 --keep-weekly 4 --keep-monthly 6 --prune || return 1
  if [ "$(date -u +%u)" = 7 ]; then r check || return 1; fi
  rm -rf "$work" || return 1
  log "finished"
  if [ -n "${UPTIME_PING_BACKUP:-}" ]; then
    wget -q -T 10 -O /dev/null "$UPTIME_PING_BACKUP" || log "uptime ping failed"
  fi
}

restore() {
  prepare
  snapshot="${1:-latest}"
  rm -rf "$tmp/restore"
  r restore "$snapshot" --host own-install --target "$tmp/restore"
  log "restoring the platform's database"
  pg_restore --clean --if-exists --no-owner --no-acl --exit-on-error \
    -h "$platform_db" -U app -d app "$tmp/restore$work/platform.dump"
  log "restoring Twenty's database"
  pg_restore --clean --if-exists --no-owner --no-acl --exit-on-error \
    -h "$twenty_db" -U "$twenty_user" -d "$twenty_name" "$tmp/restore$work/twenty.dump"
  for folder in /data/assets /data/twenty-storage; do
    log "restoring $folder"
    find "$folder" -mindepth 1 -delete
    cp -a "$tmp/restore$folder/." "$folder/"
  done
  rm -rf "$tmp/restore"
  log "restore finished; start the stacks"
}

seconds_until() {  # hour (UTC) -> seconds until it next comes round
  now=$(date -u +%s)
  target=$(date -u -d "$(date -u +%Y-%m-%d) $(printf '%02d' "$1"):00:00" +%s)
  [ "$target" -gt "$now" ] || target=$((target + 86400))
  echo $((target - now))
}

case "${1:-nightly}" in
  nightly)
    hour="${BACKUP_HOUR_UTC:-2}"
    while true; do
      wait_for=$(seconds_until "$hour")
      log "next backup in $wait_for s"
      sleep "$wait_for"
      backup_once || log "FAILED; no uptime ping sent"
    done
    ;;
  backup) backup_once ;;
  snapshots) prepare && r snapshots --host own-install ;;
  restore) restore "${2:-latest}" ;;
  *) log "unknown command: $1"; exit 2 ;;
esac
