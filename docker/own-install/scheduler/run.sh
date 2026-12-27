#!/bin/sh
# The own install's scheduler (task-347.5, final design pass decision 2).
#
# The platform has no scheduler of its own (ADR-094): this calls
# POST /delivery/process-due every SCHEDULER_INTERVAL_SECONDS, once per brand
# in SCHEDULER_BRANDS (brand ids, space-separated), with an integration key
# allowed to send unattended. Each send it fires is audited with that
# integration as actor. It then closes approvals past their deadline. A run where
# every send call succeeded is reported to UPTIME_PING_SCHEDULER, so a scheduler
# that stopped is noticed.
#
# The key never appears on a command line: it is handed to curl on stdin.
set -u

key_file="${SCHEDULER_KEY_FILE:-/run/secrets/SCHEDULER_API_KEY}"
interval="${SCHEDULER_INTERVAL_SECONDS:-300}"

while true; do
  key=$(cat "$key_file" 2>/dev/null || true)
  if [ -z "$key" ] || [ -z "${SCHEDULER_BRANDS:-}" ]; then
    echo "scheduler: waiting for SCHEDULER_API_KEY and SCHEDULER_BRANDS" >&2
  else
    all_ok=1
    for brand in $SCHEDULER_BRANDS; do
      if printf 'Authorization: Bearer %s\n' "$key" | curl -fsS -m 60 -o /dev/null \
          -X POST -H @- -H "X-Brand: $brand" http://app:8000/delivery/process-due; then
        echo "scheduler: process-due ran for brand $brand"
      else
        echo "scheduler: process-due failed for brand $brand" >&2
        all_ok=0
      fi
    done
    # Closes approvals past their deadline, for every brand at once. Approving
    # refuses an expired one anyway, so a failure here is said and nothing more:
    # it must not read as a scheduler that stopped sending.
    set -- $SCHEDULER_BRANDS
    printf 'Authorization: Bearer %s\n' "$key" | curl -fsS -m 60 -o /dev/null \
        -X POST -H @- -H "X-Brand: ${1:-}" http://app:8000/approvals/process-expired \
      || echo "scheduler: process-expired failed; does the key hold view?" >&2
    if [ "$all_ok" = 1 ] && [ -n "${UPTIME_PING_SCHEDULER:-}" ]; then
      curl -fsS -m 10 -o /dev/null "$UPTIME_PING_SCHEDULER" || echo "scheduler: uptime ping failed" >&2
    fi
  fi
  sleep "$interval"
done
