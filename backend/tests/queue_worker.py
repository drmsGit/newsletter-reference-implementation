"""A real send worker in a process of its own, for tests/test_send_queue.py.

    python -m tests.queue_worker <log file> <hang after n people, or 0> <mails per call>

The mock provider writes every address it is handed to the log file, and after
`n` of them hangs in the middle of the next hand-over, which is where a test
kills the process or cuts its connection. DATABASE_URL is the test database."""
import os
import sys
import time

from app.delivery.providers import mock
from app.send_worker import run_worker


def main() -> None:
    log, hang_after = sys.argv[1], int(sys.argv[2])
    mock.MockProvider.batch_size = int(sys.argv[3])
    capture = mock.MockProvider.send
    handed = 0

    def send(self, address, artifact):
        nonlocal handed
        with open(log, "a") as file:
            file.write(f"{os.getpid()} {address['email']}\n")
        if hang_after and handed == hang_after:
            time.sleep(60)
        handed += 1
        return capture(self, address, artifact)

    mock.MockProvider.send = send
    run_worker(os.getppid())


if __name__ == "__main__":
    main()
