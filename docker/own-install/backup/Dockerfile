# The own install's backup job (task-347.6): restic, plus the PostgreSQL 16
# client for the dumps and the SSH client restic's SFTP backend uses. Built on
# the server (`docker compose -f backup/compose.yml build`); small enough that
# publishing it would buy nothing.
FROM restic/restic:0.18.1@sha256:39d9072fb5651c80d75c7a811612eb60b4c06b32ffe87c2e9f3c7222e1797e76

RUN apk add --no-cache postgresql16-client openssh-client-default

COPY backup.sh /usr/local/bin/backup.sh

ENTRYPOINT ["/bin/sh", "/usr/local/bin/backup.sh"]
CMD ["nightly"]
