---
type: reference
status: draft
created: 2026-10-17
---

# Capture list

The real-app screens the film needs, by scene. Every capture: the app at one recorded commit, on the `trailer_capture` database, **light theme**, brand **Grathaus Outdoor**, English interface, viewport **1440×810**, device scale **2**, saved as `captures/<id>.png`. A **tall** capture uses a viewport up to 1440×2400 so the whole column shows and a scene can scroll it. Capture before you change data, in the order of section "Order". See [[BUILD-PLAN]], [[STORYBOARD]] and [[PREPRODUCTION-CHECKS]] / [[PREPRODUCTION-CHECKS-2]] for the exact labels and states.

| id | Scene | What | Notes |
|---|---|---|---|
| c01-deliveries-list | S01, S18 | Deliveries, list only, nothing selected; the Familienherbst row `sent · 123 / 0 / 0` visible | |
| c02-slot-list | S01 | Decision slots, the Familienherbst row selected ("Für Sie ausgewählt", `recipient_top_score`, 369 picks) | |
| c03-slot-detail | S01, S07 | the same slot's page: "What it chooses from", "What it has picked" (369, 123, 15) | tall |
| c04-as-sent | S01, S10 | Deliveries, Familienherbst, one reader (Lea Huber #32), "As sent": subject, preheader, message | tall; capture BEFORE any file drop; the unsubscribe row is cropped in the scene |
| c05-slot-reasons | S10 | the slot page scrolled to "Reasons given" for one reader | |
| c06-content-search | S05 | Content, Records, search "Chiemgau", the record "Tagestouren im Chiemgau: Die Rückfahrt zuerst planen" selected | |
| c07-record-categories | S05 | the record page, the Categories card with the scores 1 to 10 | tall |
| c08-editor-chips | S06 | variant editor, a variant with Record, Slot and Typed in chips (Reparaturwoche) | |
| c09-override-before / c10-override-after | S06 | "Herbst in den Bergen / Autumn in the mountains", Deutsch: the first module's headline; then typed: "Headline — overridden here" with "Back to the catalogue value" | tall |
| c11-slot-settings | S07 | the editor's slot settings: "Für Sie ausgewählt", `recipient_top_score`, shows up to 3 | |
| c12-preview-reader-a / b / c | S07 | the Preview sheet for `lea.huber.32`, `michael.zimmermann.127`, `peter.mueller.330`: the email with the shared top and three different tails | tall; each reader found through the "Preview for a recipient" search and its result button |
| c13-new-record-dialog | S08 | Content, "New record": the dialog "New content record" | |
| c14-record-draft-source | S08 | the new record's page, "Draft with AI": a Source text pasted, Email and Push ticked | |
| c15-draft-proposal | S08 | the proposal: "Drafted fields" and "Proposed categories", "Use ticked fields" | **drawn result**: intercept the AI endpoint with a readable reply (the stand-in replies are in [[PREPRODUCTION-CHECKS-2]], appendix C and section 1.5); believable German; mark as a drawing in `CAPTURE-LOG.md` |
| c16-record-saved | S08 | after "Use ticked fields": "5 fields saved." and "Not published yet, so it cannot be sent until it is." | |
| c17-new-blank-variant | S08 | campaign "Neue Ausgabe", "New blank variant" | |
| c18-prepare-from-topic | S08 | the empty editor with "Prepare from a topic", a winter topic typed | |
| c19-topic-review | S08 | "Propose a variant" result: Hero, Editorial (a text box), Image left/right, Slot, Subject | **drawn result**, as c15 |
| c20-built-stack | S08 | after "Build the variant": the stack with Record, Slot, Typed in chips | **drawn result** |
| c21-approvals-request | S08 | Approvals: "Send a prepared campaign" from "Acme Agency (demo)", pending, with "Approve and run" | needs the approvals seed after a draft send is planned |
| c22-approvals-approved | S08 | the list after "Approve and run" | |
| c23-send-step1 / c24-send-plan / c25-send-ready | S09 | the Send screen: step 1; step 3 (the audience group line "123 of 123 in this group can be reached on email now"); step 4 "Goes to 123 recipients as of now, through mock (nothing is sent)." and "Send to 123" | |
| c26-results | S11 | the campaign page, Results card (delivery table and engagement table) | the Unsubscribes column and the footnote are cropped in the scene |
| c27-add-module-quote | S13 | the editor after the page reload: "Add a module" open with "Quote" | after the throwaway drop (below) |
| c28-quote-fields | S13 | the Quote module: Text typed (German), Heading empty | |
| c29-strategy-list | S14 | the slot settings, the Strategy list with "Recency boost", "Recipient Top Score", "Top Score" | after the drop and a page reload |
| c30-strategy-chosen | S14 | "Recency boost" chosen, its extra field "recency weight" | |
| c31-ai-prompts-list | S15 | Settings, AI prompts: the new task in the list | after the drop |
| c32-ai-prompt-detail | S15 | the new task's page: the pre-filled prompt, "Publish as version 1" | the Model select is cropped in the scene |
| c33-send-picker-email / c34-send-picker-push | S16 | the provider picker: mock, resend, example_mail / mock, example_push | after the provider drop and the reload |
| c35-campaign-two-variants | S17 | a campaign with "Deutsch (email)" and "Push (push)" | make it on the capture database: Reparaturwoche, New blank variant, channel push, Notification module, a record |
| c36-push-editor | S17 | the push variant's editor with its one module | |
| c37-push-preview | S17 | the sheet "Preview of Push" with the "Fields of Push" table | crop the `localhost` image address in the scene |
| c38-approvals-history | S18 | Approvals, Decision history | after the approval of c21 |
| c39-monitoring | S18 | Monitoring | |
| c40-audiences-rules | S18 | Audiences, the rules card only ("Who's in") | no "Leave out", no funnel, no opt-out line |
| c41-recipients-list | S18 | Recipients, list | |
| c42-brand-profile | S18 | Settings, Brand profiles | |
| c43-personalisation | S18 | Settings, Personalisation | |
| c44-roles | S18 | Settings, Roles | |
| c45-integration-matrix | S03b, S18 | Settings, Integrations, "Acme Agency (demo)", "What it may do" | the description line naming a script is cropped |
| c46-ai-prompts | S18 | Settings, AI prompts (the list) | |

## Order

1. Read-only captures first: c01 to c07, c11, c12, c26 (before any send), c36 needs data, so later.
2. Data preparation: publish the two AI prompts ("Content draft", "Variant from a topic") as version 1 and the third ("Subject & preheader") only if needed; plan a draft send and run `backend/scripts/seed_pending_actions.py` against `trailer_capture`; make the email-plus-push campaign (c35).
3. The manager flows: c08 to c10, c13 to c25 (c15, c19, c20 with intercepted AI replies), then c35 to c46.
4. **Last**, in a throwaway worktree with its own `storage/modules/email`: the file drops of S13 to S16 (the `quote` block, `recency_boost.py`, `headline_polish.py`, `example_mail.py` and `example_push.py` with the `factory.py` edits; the exact files are in [[PREPRODUCTION-CHECKS]] and [[PREPRODUCTION-CHECKS-2]], appendix), restarting the api once after the `factory.py` edit; then c27 to c34. Any change in `storage/modules/email/` makes "As sent" show template notices, so c04 and c05 are taken first.

## Changes after Diede's feedback on part 1 (2026-10-18)

Taken from [[FEEDBACK-1]]. **These captures come from the newest app, not from `b230571`.** On 2026-10-18 main gained three commits that change what the film shows: `a30f5b5` (the campaign page now has "Suggest an audience…", and each variant is a summary with Edit, Preview, Send and Duplicate; the module table is gone, and Preview opens the editor's preview sheet from the campaign page), `ec8fc48`/`0e4bd69` (a suggested audience per variant; a database migration, `backend/scripts/migrate_0053_audience_source_variant.sql`). The capture session records the commit it takes them from (main at the start of the pass; the first of these was `0e4bd69`), serves it from a new detached worktree, and applies migration 0053 to `trailer_capture` only. Same rules otherwise: light, 1440×810, device scale 2, brand Grathaus Outdoor, the `trailer_capture` database.

| id | Scene | What | Notes |
|---|---|---|---|
| c47a-campaign-preview-button | S06 | The campaign page of "Neue Ausgabe" with the variant "Winterausgabe" as a summary: Edit, **Preview**, Send, Duplicate, and "Suggest an audience…" | The cursor will press Preview. |
| c47-preview-modules | S06 | The sheet "Preview of Winterausgabe", opened from that Preview button, no recipient named: the list "Modules" with "from the catalogue", "typed in" and "not run yet — shows nothing until the decision runs", the rendered email beside it | The modules list must be fully visible. |
| c48-personalise-button | S07 | An email variant's module with no content, offering the button "Personalise with a decision slot" (next to the choice of one record) | e.g. add an empty module to a scratch variant; do not change Familienherbst or the demo campaigns the film shows. |
| c49-recipient-interests | S11 | The recipient page of #127 (Michael Zimmermann), scrolled to "Interests: Their interest profile, one per person across brands", with its Category and Score rows | The same recipient as S10 (c04-as-sent-127, c05). Check that the table is not empty. |
| c50-integration-unattended | S08 | Settings, Integrations, "Acme Agency (demo)": the card "Sending without a person" with its sentence and the field "Recipients per send, unattended" | Needed since the interview: S08 shows it for about three seconds ("Up to a limit you set…"). |
| c35-campaign-two-variants (taken again) | S17 | Reparaturwoche's campaign page scrolled to the two variant summaries, Deutsch (email) and Push (push), each with Edit, Preview, Send, Duplicate; the small decision-slots table | The old c35 (b230571) shows the module tables that are gone: keep it as `c35-campaign-two-variants-b230571.png`. Note whether "Suggest an audience…" shows AI or vendor wording (crop it if it does). |

**Taken on 2026-10-18 from `main` at `0e4bd69`** (migration 0053 applied to `trailer_capture` only; details, sizes and the crop list per capture are in `captures/CAPTURE-LOG.md`, section "Second pass"): c47a, c47, c48, c49, c50 and the new c35, all real, 2880×1620. To crop: c35 about 30 px at the top (the Results footnote's last line) and the "New blank variant" card at the bottom; c49 the "Consent history" row at the bottom edge ("opted_in") and, if shown, nothing else; c50 everything above the card "Sending without a person" (the permission matrix names opt-in) and the Deactivate button below it; c47a the lower of the two Preview buttons is the one to press, and the cut "Decision slots" card at the bottom; c47 nothing for wording. "Suggest an audience…" carries no AI or vendor wording. The extra `c47a-suggest-dialog` is not for the film.

**Not used any more:** c16-record-saved and c17-new-blank-variant (S08), c23-send-step1, c24-send-plan and c25-send-ready (S09, retired), c26-results (S11) and the drawn stranded send (S10). c45 is no longer cut into S03b but stays in S18.

**Which of the 67 first-pass captures the three commits touch:** only those that show the campaign page (c17, c26, c35 and c35-full; of these only c35 is still used). The editor's preview bar says the same thing for the generic email as before, and the sheet's content is unchanged, so c12, c36 and c37 stay valid. The film therefore draws from two commits, `b230571` and the newer one; the render records both.

## Third pass, after Diede's feedback on part 2 (2026-10-18)

Taken from [[FEEDBACK-1]], part 2. The file drops of S15 and S16 are made again with new files ([[PREPRODUCTION-CHECKS-3]]; the files have only been compile-checked), so this pass needs the throwaway worktree and the scratch database again, with the same care as the first pass's fourth step: the drops are made in a **throwaway worktree that is not the real checkout**, restarting the api once after the `factory.py` edit, and every file is removed again afterwards. Take them from the newest main (the commit recorded in `captures/CAPTURE-LOG.md`, `0e4bd69` or later), light, 1440×810, device scale 2, brand Grathaus Outdoor, the `trailer_capture` database.

| id | Scene | What | Notes |
|---|---|---|---|
| c31-ai-prompts-list (again) | S15 | Settings, AI prompts, after the drops: the list holds the four built tasks, the existing **"Audience selection"** (a film-only sample, appendix E of [[PREPRODUCTION-CHECKS-3]]) and the new **"Reactivation weekly"** | The new card appears on refocus or when Settings is re-entered: no reload. Also take c31-before (audience_selection only) if cheap. Keep the old c31 as `c31-ai-prompts-list-headline.png`. |
| c32-ai-prompt-detail (again) | S15 | The "Reactivation weekly" page: description, Output, the pre-filled prompt (*Create an audience that should be targeted this week…*), "Publish as version 1" | Crop the Model select (it lists vendor model names). The prompt text must be the file's, readable in full. |
| c33-send-picker-email (again) | S16 | The email variant's send step with the Provider list open, after the `factory.py` edit: "mock (test provider)", "real email service", "example_email_provider" | No "resend" and no "nothing is sent" anywhere in the frame; crop the step 2 note at the top as before. |
| c34-send-picker-push (again) | S16 | The push variant's send step with the list open: "mock (test provider)", "example_push_provider" | Crop the `push_image_url` row and the line "Planning freezes the email…" as before. |
| c40b-audiences-screen | S18 | The whole Audiences screen at the standard viewport, scrolled to the top, **an audience selected** ("Interesse: Familie & Kinder") | **Decided 2026-10-18: show it as it is** (exclusion exists): "Leave out", "opted out" and the funnel line "Not agreed to email −2" may stay in the frame, no fallback. **First make the descriptions neutral on `trailer_capture`** (`audience_groups.description` reads "Grathaus demo segment (task-71)", which means nothing to a viewer; use plain text such as "People interested in family and kids"). Never crop or zoom it. |

Also record in `CAPTURE-LOG.md`: the console lines of the `factory.py` edit (restart time), whether the new task appeared without a restart, what the two pickers listed, and write the results back into [[PREPRODUCTION-CHECKS-3]]. **S18 uses full frames:** while taking c40b, also look at the nine other S18 captures as full frames and list any word the film must not show (the first pass noted the Deliveries legend "Sent / failed / excluded" and the history line "123 delivered", which are fine since 2026-10-18); no new capture is needed if the answer is the known ones.

**No longer used:** c30-strategy-chosen (S14).

**Taken in the third pass (2026-10-18, from `0e4bd69`; details and the cut list per capture in `captures/CAPTURE-LOG.md`, "Third pass"):** c31, c31-before, c32, c33, c34 and c40b. Cuts: c32 the Model block and the empty bottom; c33 the top 16 px; c34 the `push_image_url` row and the line "Planning freezes the email…"; c40b none. **S18's last shot is c31** (six cards), not c46 (four). Asked afterwards: both film-only tasks set `held_form=False`, and c31-before, c31 and c32 are taken again.
