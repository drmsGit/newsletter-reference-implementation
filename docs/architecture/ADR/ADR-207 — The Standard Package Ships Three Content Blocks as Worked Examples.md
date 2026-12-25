---
type: adr
status: accepted
topic:
  - architecture
  - rendering
  - modules
  - content
  - design
created: 2026-12-24
modified: 2026-12-25
source:
  - "Decided by the user, 2026-12-24 (points 1–3, and 9–10 on acceptance)"
  - "Proposed by the session, agreed by the user, 2026-12-24 (points 4–8)"
depends_on:
  - "[[ADR-198 — The Email Block Set Is Seven Blocks, Square Images and Text Links]]"
  - "[[ADR-131 — Email Module Templates Use MJML as Source Format]]"
  - "[[ADR-177 — A Field Is Defined Once, Required Per Module]]"
  - "[[ADR-179 — What Enters the Catalogue, and What a Machine May Take From It]]"
  - "[[ADR-183 — A Snapshot Freezes the Composition and Every Delivery Records What It Got]]"
  - "[[ADR-187 — A Manager Hides Fields Per Module, and Required Means Required When Shown]]"
  - "[[ADR-194 — Brand Profiles Carry an Email's Look, Texts and Legal Details]]"
  - "[[ADR-201 — An Adopter's Setup Session Changes Only the Installation's Seams]]"
---

## Status
Accepted

## Context

**[[ADR-198 — The Email Block Set Is Seven Blocks, Square Images and Text Links]] fixed seven email blocks:** Hero, Headline, Image left, Image right, Column, Single text and CTA. It was written for the November 2026 demo, which needed example emails that look good. The standard package has a different job: it shows a company how a block is written, and the company then writes its own.

**The question came up through one layout.** The user wanted a block whose image takes a third of the row, for the user's own installation. ADR-198 allows only 50:50 splits. The answer was that a block a company designs for itself belongs to its installation, not to the standard package. That raised how many blocks the package needs at all. The user: *"the standard package might only have 3 content blocks (hero, two content) to show an example for mjml"*, then *"Reduce to three"*, then *"Image left, Single text"*.

**What existed when this was decided (verified 2026-12-24).**

- **A block is a set of files in `storage/modules/email/`:** a `.json` manifest, an `.mjml` source and the compiled `.html`. The folder holds ADR-198's seven, plus Editorial, the visible header and footer, and the envelope.
- **Only the Column pairs.** `column.json` is the only manifest with the key `pairs`.
- **The mark for retired blocks is gone.** ADR-198 kept Single Stack rendering under a `retired` mark. Task-381 deleted Single Stack and the mark on 2026-10-17 (commit `6ce82c5`). A block is now either in the folder or unknown.
- **Code outside the tests names blocks that leave.**
  - The AI task "variant from a topic" (`backend/app/ai/tasks/variant_from_topic.py`) and the demo editions (`backend/app/demo/editions.py`) alternate Image left and Image right.
  - `backend/scripts/seed_demo_data.py` and `backend/scripts/reset_all_data.sql` use the CTA.

**Why this supersedes ADR-198 instead of adding a dated addendum.** An addendum leaves the Decision in force. ADR-198's Decision is the list of seven blocks, its title says so, and four of the seven leave. The rules that still apply are restated here, so this record can be read alone. Earlier supersessions are ADR-165 over ADR-001, ADR-183 over ADR-062, ADR-186 over ADR-178, and ADR-194 over ADR-193.

## Decision

### Decided by the user, 2026-12-24

**1. The standard package ships three email content blocks.** Their purpose is to show how a block is written in MJML.

| Block | Content record | Layout |
|---|---|---|
| **Hero** | one | Big headline on the left, square image on the right. A real button goes with the headline. |
| **Image left** | one | Square image on the left. The right half holds an H3 headline, short body text and a text link. |
| **Single text** | one | H3 headline, long body text and a text link, top to bottom. |

**2. Headline, Image right, Column and CTA leave the standard package.**

**3. A block a company designs for itself belongs to its own installation,** not to the standard package.

### Proposed by the session, agreed by the user, 2026-12-24

**4. Four other modules stay and are not counted among the three.**

- **Editorial.** It is hand-typed copy for one send ([[ADR-179 — What Enters the Catalogue, and What a Machine May Take From It]]). The AI task "variant from a topic" writes its text into it (`backend/app/campaigns/from_topic.py`), so removing it would break that task.
- **The visible header and footer** ([[ADR-194 — Brand Profiles Carry an Email's Look, Texts and Legal Details]]).
- **The envelope,** which carries the subject and preheader.

The legal footer also stays. It is not a module (ADR-194).

**5. ADR-198's rules carry over for the blocks that ship.**

- **One image format: square.** `image_url` holds it, and every block that shows an image shows the same one. More formats would each add an image field to every content record, which the user refused on 2026-10-15. Nothing crops an image or checks its ratio.
- **Two body lengths.** `body_medium` is the short text, used by Image left. `body_long` is the long text, used by Single text.
- **Headlines.** The Hero uses `headline_hero`. The H3s use `headline_medium`.
- **One real button: the Hero's.** Every other link is a text link, underlined with an arrow.
- **Everything is left-aligned, and every split is 50:50.**
- **On mobile a split stacks, image first.** This includes the Hero, whose image sits on the right on a wide screen.

These rules describe the shipped blocks. A company's own block may depart from them; the one-third image that prompted this record does.

**6. Pairing stays in the code as an extension point,** though no shipped block uses it.

- **A manifest declares it with `pairs: true`.** The block then needs a second template beside it, `_<name>_pair.html`, which is given `left` and `right`.
- **Two copies in a row share one 50:50 row.** The renderer pairs in order: first with second, third with fourth. An odd one stands alone in the left half (`lay_out` in `backend/app/rendering/service.py`).
- **A module that renders nothing does not break a row,** so its neighbours still pair ([[ADR-086 — Decision Slots Fail Gracefully]]).
- **A slot that shows two picks yields two copies, and they pair** ([[ADR-084 — Decision Slots May Resolve One or Multiple Content Records]]).
- **Each half stays a module of its own** for binding, overrides, hidden fields, required fields and click attribution.
- **The editor offers "Two columns"** when an installed block pairs.

**7. An installation that wants a removed block copies it before the removal.** A copy needs more than the block's own files:

- **the partials it includes,** and for the Column its pair template;
- **its field definitions in `storage/fields.json`.** A manifest that names an undefined field is skipped when modules load ([[ADR-177 — A Field Is Defined Once, Required Per Module]]);
- **a new run of `npm run build:modules`,** because `_mjml_head.html` is collected from every block in the folder.

**8. A company adds its own block at an existing seam.** [[ADR-201 — An Adopter's Setup Session Changes Only the Installation's Seams]] names `storage/modules/` and `storage/fields.json` as such places. ADR-201 is itself still Proposed. Point 3 does not depend on it, but the boundary for a setup session does.

### Decided by the user on accepting this record, 2026-12-24

**9. The four blocks are deleted here. On a live platform, archiving a block is recommended instead.** The user: *"in live platforms I'd recommend to archive content blcoks instead of deleting them. as we're still testing and don't send real emails we can delete them."*

- **Deleting is right here** because the platform is still in testing and sends no real email.
- **Archiving means** that a block is no longer offered to add, and still renders for existing variants, planned sends and past deliveries.
- **The platform cannot archive a block today.** The `retired` mark did this for Single Stack and was removed with it (Context). Whether and when it comes back is not decided, and no task exists for it yet.

**10. Companies can use MJML's own examples as a starting point for their blocks.** The user: *"Keep in mind that we use mjml and companies could use examples from mjml (they have live examples)."* The two kinds of example do different jobs:

- **The three shipped blocks show this platform's contract:** manifest, fields, guards and compiled template.
- **MJML's examples show layout.** They know nothing of this platform, so each needs adapting before it is a block (Notes).

## Consequences

### Positive

- **Less to maintain.** Four blocks fewer to compile, test and check in email clients.
- **The purpose of the set is clear.** Three blocks show an image split, a real button, a text link, guarded fields and both body lengths. Nobody has to read them as a complete design library.
- **A company's layout wishes no longer press on the package.** The one-third image needs no change to a shared rule.
- **A small set does not leave a company without examples.** MJML publishes its own, in the same source format.
- **A heading can no longer float above an empty slot in the shipped set.** ADR-198 accepted that cost for its Headline block, which leaves.

### Negative

**For the package:**

- **A company has fewer blocks on day one.** There is no image on the right, no two columns, no section heading and no standalone button until it writes them.
- **An email without a Hero has no real button.** The CTA was the only other place for one.
- **Demo content and the AI task must be rewritten.** Editions that alternated Image left and Image right would show the same layout several times in a row.
- **The pairing code has no shipped example.** Its tests need a block of their own, and a reader finds the mechanism only in the code and in this record.
- **Shipped blocks and a company's own blocks share one folder.** An upgrade that deletes a shipped block can delete it from a company's copy too. ADR-201 expects a company's changes to sit in files an upgrade does not overwrite, and that does not hold for a shipped block the company kept.

**Wherever a block is deleted.** For the current test data the user has accepted these. On an installation with live variants, planned sends or real deliveries they are the reason to archive instead (point 9), which the platform cannot do yet:

- **Existing variants that hold the block lose it.** The renderer leaves an HTML comment in its place. A send planned from such a variant afterwards would go out with that gap: the required-field check skips unknown modules, and nothing else was found that refuses it.
- **A send planned before the deletion may fail when it fires.** `missing_required_in_frame` (`backend/app/rendering/frame.py`) reads the manifest of every frozen content or typed-in module without checking that it still exists. This was found by reading the code, not by running it.
- **An earlier delivery that used the block cannot be rebuilt in full.** The frozen values remain, but the block shows as a comment ([[ADR-183 — A Snapshot Freezes the Composition and Every Delivery Records What It Got]] point 4).
- **Every earlier email delivery will report changed templates.** The fingerprint covers the whole channel folder, so it changes even for emails that never used the block. The hash check may also fail for those built with MJML blocks, because `_mjml_head.html` is expected to change when the CTA leaves. Archiving would not avoid the changed fingerprint, since any edit to a file in the folder changes it.

## Notes

- **Accepted by the user on 2026-12-24. Nothing is built.** The work is queue task-434, and a final-design pass comes before any code.
- **Existing data is settled for this platform.** The variants, planned sends and deliveries that hold a removed block are test data, and the blocks may be deleted under them (point 9). No migration is needed for them.
- **Left to the final-design pass:**
  - **Whether the two send cases are guarded in code.** A clear refusal for a frame or variant that holds an unknown block would protect an installation that deletes a block despite point 9.
  - **Fields without a user.** `label`, `url`, `label_2` and `url_2` were the CTA's, and `heading` was the Headline's. Removing the definitions tidies `storage/fields.json`, but a company that copied the block then has to add them back.
  - **How a kept block survives an upgrade,** given the shared folder.
- **The shape the AI task builds is settled.** The user decided on 2026-12-24 that the task "variant from a topic" places every content record in an Image left block. [[ADR-141 — In-App Assistive AI Actions]]'s addendum of 2026-12-24 records it, with what it means for the decision slot's block.
- **MJML's examples (checked by the session, 2026-12-24).**
  - **Templates:** https://mjml.io/templates lists ready-made templates. They are whole emails, not single blocks, and each opens in the live editor (https://mjml.io/try-it-live).
  - **Components:** the documentation (https://documentation.mjml.io/) has try-it-live examples per component. This was seen directly for the head components and `mj-body`. For the body components it was seen only through a summary.
- **What turns an MJML example into a block** (checked against `frontend/scripts/build-modules.mjs` and `storage/modules/email/img_left.mjml`):
  - **Take one section out of the email** and put it in an `.mjml` file of its own: a whole `<mjml>` document with an `mj-body`, which includes `_attributes.mjml` for the brand profile's look.
  - **Replace the sample texts, links and images with Jinja placeholders,** and put each `{% if %}` guard in `mj-raw`. A hideable field must sit inside such a guard ([[ADR-187 — A Manager Hides Fields Per Module, and Required Means Required When Shown]] point 5).
  - **Do not rely on the example's own head styles.** The build keeps the block's body, and from the head only `@media` and `.moz-text-html` rules, which every email with an MJML block then shares.
  - **Write the manifest,** and define any new field in `storage/fields.json`.
  - **Run `npm run build:modules`** and commit the compiled files.
- **The terms of MJML's examples are not all stated (checked by the session, 2026-12-24).** The framework, `mjmlio/mjml`, is under the MIT licence. The repository of the templates, `mjmlio/email-templates`, states no licence: GitHub reports none, it has no LICENSE file, and its `package.json` names none. Nothing is said about its images either. A company should check the terms before it reuses a template or its images. This record draws no legal conclusion.
- **What of ADR-198 is not carried over.**
  - The four blocks' own designs: the Column's lone half width, the CTA's optional second button, Image right's mobile order, and the Headline as a decorative module with its field `heading`.
  - Its point 5 on Single Stack, the `retired` mark and `section_heading`. Task-381 has carried this out. Point 9 recommends the behaviour the mark gave, not the mark itself.
  - Its reasons for building two columns as paired modules. One module with two content bindings, or one slot picking two records, would not have kept every per-module rule working per column without extra work.
  - Its build notes on how Jinja passes through the MJML compiler (addendum 2026-10-15, point 7). They still describe the build. They stay readable in ADR-198 and in the comments of `frontend/scripts/build-modules.mjs`.
- **Other records that name the seven blocks.** None of their Decisions changes. Each carries a short addendum of 2026-12-24 that points here:
  - [[ADR-187 — A Manager Hides Fields Per Module, and Required Means Required When Shown]]: which entries of its table of hideable fields describe blocks that leave. Those for Hero, Image left and Single text stand.
  - [[ADR-179 — What Enters the Catalogue, and What a Machine May Take From It]]: what follows for its addendum of 2026-10-15, which relies on the Headline block.
- **No decision-log entry.** `docs/playbook-strategy.md` §5 had no entry for this decision on 2026-12-24. Its entry on MJML as the source format is consistent with this record. The reasoning here comes from the 2026-12-24 session.

## Addendum 2026-12-24 — a block is archived by moving its files

Decided by the user on 2026-12-24, after this record was accepted. It answers what point 9 left open: archiving comes back, as queue task-435, before the first live installation. Nothing is built. The four blocks of point 2 are still deleted, not archived. Nothing above changes.

**The user:** *"content blocks are added by the dev by dropping a file. Archiving could be moving the files into an archived-folder. The only thing that must work is that an old email knows where the block lives [...] The email builder just doesn't show the archived blocks anymore; maybe if they open an old email and try to edit they have to select a differen existing one. This would also happen when trying to duplicate a campaign."*

**1. A developer archives a block by moving its files into an archive folder.** There is no setting, no screen and no database field. Moving the files back undoes it.

**2. What is already planned or sent keeps working; anything new needs a current block.**

- **Planned sends and past deliveries** still render the archived block.
- **The email builder** no longer offers it.
- **In a draft or a duplicated email** the block stays in its place, marked as archived. Planning a send is refused until it is replaced or removed. Asked whether it should stay visible in a duplicate until then, the user answered: *"Yes, keep it marked"*.

**3. Proposed by the session, not confirmed by the user:** if an upgrade puts the same block back in the main folder, the archived one wins.

**What the build has to cover** (read in the code on 2026-12-24, not run):

- **Finding the block.** Discovery in `backend/app/modules/registry.py` reads only the files directly in a channel's folder, so a block in a subfolder would be unknown today. Rendering (`get_manifest`) and offering (`list_manifests`) already go through separate functions, which keeps the change small.
- **Finding its templates.** `get_template_html` in the same file and the pair template in `backend/app/rendering/service.py` build their paths from the channel folder.
- **Refusing it for new use.** `_refuse_module_type` in `backend/app/campaigns/service.py` refuses only what `get_manifest` does not find. Once that finds archived blocks, they need a refusal of their own.
- **Compiling.** `frontend/scripts/build-modules.mjs` reads only the channel folder and collects `_mjml_head.html` from the blocks there. Archived blocks must still count, or their columns may stop stacking on a phone.
- **Fields.** The block's fields stay defined in `storage/fields.json`, or its manifest is skipped.
- **The fingerprint.** Moving the files changes it, so past deliveries report changed templates, as the Negative list says. It also reads only files directly in the channel folder, so a later edit to an archived template would go unreported unless the archive folder is included.

**Left to the final-design pass:** the folder's exact name and the wording of the mark.

## Addendum 2026-12-25 — the archived copy wins, and two copies are reported

Decided by the user on 2026-12-25, when the open decision tasks were gone through one by one. It confirms point 3 of the 2026-12-24 addendum, which was only proposed, and adds to it. The addition came from an architecture review by Codex (queue note doc-46).

**1. If an upgrade puts an archived block back in the main folder, the archived one wins.** The block stays archived.

**2. All its files come from the archived copy:** manifest, template, pair template and the shared styles collected from it. Mixing the two copies could render an old email with the wrong template.

**3. The platform reports that two copies exist,** so that a developer can resolve it.

**What follows from point 2 of the 2026-12-24 addendum, for the build:** planning any new send that holds an archived block is refused, also when it is planned from an older snapshot and the editor is never opened. Task-435 carries it as a criterion.

**Also on 2026-12-25:** ADR-201 was accepted, so point 8's remark that it is still Proposed is out of date.

Nothing above changes, and nothing is built.

## Related ADRs

### Depends On
- [[ADR-198 — The Email Block Set Is Seven Blocks, Square Images and Text Links]] — superseded by this record; its rules for the remaining blocks are restated in points 5 and 6.
- [[ADR-131 — Email Module Templates Use MJML as Source Format]] — the source format the three blocks demonstrate, compiled when a block is written.
- [[ADR-177 — A Field Is Defined Once, Required Per Module]] — field definitions, which a copied or adapted block needs too.
- [[ADR-179 — What Enters the Catalogue, and What a Machine May Take From It]] — why Editorial is typed in and not catalogue-bound.
- [[ADR-183 — A Snapshot Freezes the Composition and Every Delivery Records What It Got]] — what a rebuilt delivery can still show after a block is deleted.
- [[ADR-187 — A Manager Hides Fields Per Module, and Required Means Required When Shown]] — hidden fields in the blocks that ship, and the guard rule for new ones.
- [[ADR-194 — Brand Profiles Carry an Email's Look, Texts and Legal Details]] — the visible header and footer, and the legal footer.
- [[ADR-201 — An Adopter's Setup Session Changes Only the Installation's Seams]] — the seams where a company adds its own block.
- [[ADR-086 — Decision Slots Fail Gracefully]] — an empty slot does not break a pair.
- [[ADR-084 — Decision Slots May Resolve One or Multiple Content Records]] — several picks in a slot whose block pairs.

### Referenced By
- [[ADR-141 — In-App Assistive AI Actions]] — its variant-from-a-topic task builds from the block set; its addendum of 2026-12-24 places every record in an Image left block.
