#!/bin/sh
# The app image's start script (task-347.3, Own Install final design pass).
#
# Compose secrets arrive as one file per secret in /run/secrets. The app reads
# only its environment and never learns where a value came from (ADR-152
# point 1), so each file becomes a variable of the same name here, before the
# app starts. Startup reports what it loaded by name, never by value (ADR-152
# point 5). A variable already set to a value is not overwritten, as main.py
# treats backend/.env.
set -eu

secrets_dir="${SECRETS_DIR:-/run/secrets}"

if [ -d "$secrets_dir" ]; then
  for file in "$secrets_dir"/*; do
    [ -f "$file" ] || continue
    name=$(basename "$file")
    case "$name" in
      [!A-Za-z_]* | *[!A-Za-z0-9_]*)
        echo "secrets: ignored $name (not a valid variable name)" >&2
        continue
        ;;
    esac
    if eval "[ -n \"\${$name:-}\" ]"; then
      echo "secrets: $name not applied (already set in the environment)" >&2
      continue
    fi
    if [ ! -r "$file" ]; then
      echo "secrets: $name cannot be read by this account ($(id -u)); on the own install, run new-secrets.sh again" >&2
      exit 1
    fi
    value=$(cat "$file")
    if [ -z "$value" ]; then
      echo "secrets: ignored $name (empty)" >&2
      continue
    fi
    export "$name=$value"
    echo "secrets: loaded $name" >&2
  done
fi

exec "$@"
