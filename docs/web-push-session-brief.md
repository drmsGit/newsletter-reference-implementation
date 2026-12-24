# Web Push session brief

**Paste the block below into a fresh session on the MacBook.** Written
2026-12-15 on the Mac mini, at the end of the session that designed and built
the platform half of Web Push. Like `docs/react-session-brief.md`, this brief
and the queue entries are the handover; the session's conversation is not.

---

> We are continuing the Web Push work: proving the platform's `push` channel
> with a real provider on the own website (decision log in
> `docs/playbook-strategy.md` §5, entry "2026-12-13 — The push channel is
> proven by Web Push on the own website, not by an app").
>
> **Before anything else:** `git pull`, then in `backend/` run
> `venv/bin/pip install --require-hashes -r requirements.txt -r requirements-dev.txt`
> (new dependencies: `http-ece`, `py-vapid`, `cryptography`), and in
> `frontend/` run `npm ci` (the react-router lock moved to 8.5.4 on
> 2026-12-15). `test_check_installed` fails until both match their locks.
>
> **The architecture is decided and accepted:**
> `docs/architecture/ADR/ADR-205 — Web Push Is the First Push Provider, Taken In Server to Server and Expired Per Address.md`.
> ADR-167 carries a dated addendum (Web Push subscriptions have their own
> server-to-server intake). ADR-204 is the unrelated system-mail record; the
> Web Push one was renumbered to 205 because of that collision.
>
> **Built and on `main`:**
> - task-427 (`9f1420e`): `backend/app/delivery/providers/webpush.py`.
>   `send()` takes the stored address value (a dict) in every adapter.
>   Providers declare `push_platforms`. `FAN_OUT_CHANNELS` in
>   `recipients/consent.py` makes a push go to every live subscription, and a
>   404/410 marks only that address `expired`. The factory has
>   `AVAILABLE_DELIVERY_PROVIDERS`, like the AI factory.
> - task-428 (`5b2ddf3`): `backend/app/recipients/push.py`, with
>   `POST /recipients/push-subscriptions`, `.../unsubscribe` and
>   `GET .../vapid-public-key`. They sit behind the new brand-scoped permission
>   `recipients.push_subscribe` and work for known people only.
> - `backend/scripts/generate_vapid_keys.py`, `docs/implementation/WebPush.md`,
>   and the env docs (`backend/.env.example`, `docs/reference-deployment.md`).
>
> **Not verified:** no push has reached a real browser yet. That needs VAPID
> keys in the environment and the website's service worker.
>
> **Open, in the queue (read each with `backlog task view task-N --plain`):**
> - task-429 (archived 2026-12-24, tracked with the website): the website side,
>   in the website's own repository. The service
>   worker, a soft ask before `Notification.requestPermission()`, and the iOS
>   Home Screen step, which the user decided to build now. The
>   `notificationclick` handler must open `push_link` as given, so a tracked
>   link can count the click; push services have no click webhook.
> - task-430: a needs-ADR decision. A push-only visitor has no email, and the
>   CRM contract (ADR-202) finds or creates people only by email. Until it is
>   decided, the intake answers 404 for people the platform does not know.
> - Not filed yet, so ask the user before filing:
>   - a tracked `push_link`, so push clicks credit content
>     (`click_content_attribution` is still False on the adapter);
>   - the `VAPID_*` variables in `docker/own-install/compose.yml`, with task-347;
>   - task-410's rate limits for the new endpoint.
>
> task-427 and task-428 are Done but still in `docs/queue/tasks/`; moving
> finished tasks to `docs/queue/completed/` is the main session's cleanup.
> Follow CLAUDE.md: a final-design pass before implementing, the
> before-any-code-change statement, and the queue only through the `backlog`
> CLI.

---

**Machine state left behind on the Mac mini (2026-12-15).** With the user's
OK, Docker Desktop and the repository's Postgres container were started there
to run the test suite, and both are still running. The demo server on port
8000 was already down and was not touched. Codex's untracked notes doc-41 to
doc-43 in `docs/queue/docs/` were left as they were, for triage.
