---
id: TASK-429
title: 'Own website: service worker, soft ask and push subscribe flow'
status: To Do
assignee: []
created_date: '2026-12-15T09:49:24Z'
updated_date: '2026-12-24 10:12'
labels:
  - frontend
milestone: m-3
dependencies:
  - TASK-427
  - TASK-428
  - TASK-418
type: feature
ordinal: 203080
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
**Why this exists.** The proof the user wants is a visitor of the own website (task-418, its own repository, likely Next.js) getting a real notification sent from the own install. The platform side is the adapter task and the intake task. This task is the browser side: the service worker, the subscribe flow and the copy. It lives in the website's repository, not in this one; it is tracked here because task-418 is.

**Decided (decision log, 2026-12-13):**
- The copy leads with the benefit: "Get real-time updates in your browser, no app needed", without an apologetic "yet".
- Desktop and Android subscribe with one browser permission prompt in the tab.
- iPhone and iPad (Safari 16.4 and later) can subscribe only once the site has been added to the Home Screen as a web app. A plain Safari tab cannot subscribe at all.

**Open when this task was written (2026-12-15), to be decided by the user before it starts:** whether the iOS Home Screen step is built now or iOS stays on email for the launch, and the soft ask. The browser asks for notification permission once: a decline cannot be asked again unless the visitor re-enables it in the browser's settings. So `Notification.requestPermission()` should only be called after an explanation the visitor actively accepts, never on page load. Record the user's answers in this task's notes when they are given.

**Technical notes for whoever builds it.**
- The service worker receives the encrypted payload's JSON. That JSON is the push renderer's fields (`push_title`, `push_body`, `push_image_url`, `push_link`; `storage/modules/push/notification.json` in the platform repo), which it maps onto `self.registration.showNotification(...)`, opening `push_link` on `notificationclick`.
- `PushManager.subscribe({userVisibleOnly: true, applicationServerKey: <VAPID public key>})` produces the subscription, which the site's backend forwards to the platform through the intake task's endpoint.
- iOS Home Screen web apps need a web app manifest with `display: standalone`.
- Push needs HTTPS. The demo's ngrok tunnel on the Mac mini serves HTTPS, but never start, stop or restart that server for testing.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A visitor on desktop or Android sees an explanation first and the browser permission prompt only after accepting it
- [ ] #2 A visitor who subscribes receives a real notification sent from the own install, and clicking it opens the notification link
- [ ] #3 iPhone and iPad visitors see what the user decided: a Home Screen step, or the email signup instead of push
- [ ] #4 A visitor who declined is not asked again and is told how to re-enable it if they want
- [ ] #5 The copy leads with no app needed and never apologises for the missing app
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-15, the user decided: (1) the iOS Home Screen step is built now, for launch; iPhone and iPad visitors get a guided 'add to Home Screen first' step, not email-only. (2) Soft ask first: Notification.requestPermission() is called only after the visitor accepts an in-page explanation, never on page load.

2026-12-24, decided with the user: this is work on the user's own installation, not on the reference. It moved to the private repository for that installation and is archived here, not dropped.
<!-- SECTION:NOTES:END -->
