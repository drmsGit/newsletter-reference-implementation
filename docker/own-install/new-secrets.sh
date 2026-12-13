#!/bin/sh
# Make the own install's secret files (task-347.5, ADR-152).
#
#   sh new-secrets.sh [folder]     # default: SECRETS_DIR, else ./secrets
#
# One file per secret, readable only by the account running this. The
# database password is generated once and written into both files that need
# it, so they cannot disagree. It also makes Twenty's database password (copy
# it into twenty/.env), the backup's repository password, and the backup's SSH
# key pair (put BACKUP_SSH_KEY.pub on the storage). Keys that come from
# elsewhere (Resend, Claude, the scheduler's integration key, the storage's
# host key in BACKUP_KNOWN_HOSTS) start empty; fill them in and restart the
# service that reads them. An existing file is never overwritten.
#
# Keep a copy of every value in a password manager, never in plain text in a
# backup. RESTIC_PASSWORD above all: without it no backup can be read.
set -eu

dir="${1:-${SECRETS_DIR:-./secrets}}"
umask 077
mkdir -p "$dir"
chmod 700 "$dir"

write() {  # name value
  if [ -e "$dir/$1" ]; then
    echo "kept    $1 (exists)"
  else
    printf '%s' "$2" > "$dir/$1"
    echo "created $1"
  fi
}

if [ -e "$dir/POSTGRES_PASSWORD" ] || [ -e "$dir/DATABASE_URL" ]; then
  echo "kept    POSTGRES_PASSWORD and DATABASE_URL (exist)"
else
  password=$(od -An -N24 -tx1 /dev/urandom | tr -d ' \n')
  write POSTGRES_PASSWORD "$password"
  write DATABASE_URL "postgresql://app:$password@postgres:5432/app"
fi

write TWENTY_PG_PASSWORD "$(od -An -N24 -tx1 /dev/urandom | tr -d ' \n')"
write RESTIC_PASSWORD "$(od -An -N32 -tx1 /dev/urandom | tr -d ' \n')"

if [ -e "$dir/BACKUP_SSH_KEY" ]; then
  echo "kept    BACKUP_SSH_KEY (exists)"
elif command -v ssh-keygen >/dev/null 2>&1; then
  ssh-keygen -q -t ed25519 -N "" -C own-install-backup -f "$dir/BACKUP_SSH_KEY"
  echo "created BACKUP_SSH_KEY and BACKUP_SSH_KEY.pub (put the .pub on the storage)"
else
  echo "skipped BACKUP_SSH_KEY: ssh-keygen is not installed"
fi

for name in RESEND_API_KEY RESEND_WEBHOOK_SECRET ANTHROPIC_API_KEY SCHEDULER_API_KEY BACKUP_KNOWN_HOSTS; do
  write "$name" ""
done

echo "secrets are in $dir"
