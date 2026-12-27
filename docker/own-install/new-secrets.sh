#!/bin/sh
# Make the own install's secret files (task-347.5, ADR-152).
#
#   sh new-secrets.sh [folder]     # default: SECRETS_DIR, else ./secrets
#
# One file per secret, in a folder only the account running this can open. The
# files the app, its workers and the scheduler read are readable for every
# account INSIDE that folder: a container sees a file with its owner and mode
# from the server, and those three do not run as that owner or as root. The
# others stay 600. Run it again to repair the modes; no value changes. The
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

# The pair must agree. A run stopped between the two writes leaves only the
# password, so a re-run completes the pair from it rather than leaving the app
# without a database address. A DATABASE_URL alone is never guessed back into
# a password: stop and say so.
if [ -e "$dir/DATABASE_URL" ] && [ ! -e "$dir/POSTGRES_PASSWORD" ]; then
  echo "DATABASE_URL exists without POSTGRES_PASSWORD; restore the password file or remove both, then run again" >&2
  exit 1
elif [ -e "$dir/POSTGRES_PASSWORD" ]; then
  password=$(cat "$dir/POSTGRES_PASSWORD")
else
  password=$(od -An -N24 -tx1 /dev/urandom | tr -d ' \n')
fi
write POSTGRES_PASSWORD "$password"
write DATABASE_URL "postgresql://app:$password@postgres:5432/app"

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

# On a Mac, Docker hides this; on Linux the app stops with "Permission denied".
for name in DATABASE_URL RESEND_API_KEY RESEND_WEBHOOK_SECRET ANTHROPIC_API_KEY SCHEDULER_API_KEY; do
  chmod 644 "$dir/$name"
done

echo "secrets are in $dir"
