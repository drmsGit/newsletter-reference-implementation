---
type: reference
status: draft
created: 2026-10-18
---

# Feedback on parts 1 and 2 (S01 to S20), and what was done with it

Diede watched the first full render and sent notes on 2026-10-18: part 1 (`Feedback_Part1.docx`, S01 to S11, up to the developer) and part 2 (`Feedback_Part2.docx`, S13 to S20). Both are outside the repository. The 21 open points were then taken in an interview ("Answers" at the end). This file takes the notes one by one; part 1 is first, part 2 starts at "Part 2" below, and the open points run from 1 to 21 across both. Times are the first render's. The result is in [[STORYBOARD]] (scenes S01 to S11), [[VOICEOVER]] (both scripts) and [[TRAILER-BRIEF]] (decisions 24 to 37, the claim ledger, the sound rule). **Nothing was rendered and no voice was generated:** this is the text and the plan; the next render waits for Diede's answers to the open points.

## Screen

| At | Note | What changed | Scene |
|---|---|---|---|
| 0:00 to 0:07 | No screenshots, just the caption in the middle. | The hook is text only on black. | S01 |
| 0:05 to 0:06 | Is "369 picks/choices" false? It assumes 369 different content records; realistically it might be 18. The viewer has not seen that an email has three content blocks. | The number is dropped from the hook. It is *picks made* (123 recipients times three picks), with 15 distinct pieces of content, so "369 choices" does read as 369 different pieces and is misleading before the viewer has seen the three blocks. It comes back where it is explained: the slot's page in S07 ("Picks made 369, Distinct recipients 123, Distinct content 15"). The hook says "Each with content picked for them" instead. | S01, S07 |
| 0:15 to 0:26 | One centred object instead of two; the easy one looks good, the pile does not. Start with the square, lock it in the centre; after 0:21 extend it with more and more squares, organically, in different shades. Captions are good. | The square of locked slots builds in the middle; after 0:21 it grows into an organic cluster of squares in the pile's shades, running past the frame; the locked square stays in the middle. The pile and the pulling apart are gone. | S02 |
| 0:36 to 0:40 | Change "consent log" to the user's tracking history (not that word). Consent is stored elsewhere and easy to move; content, campaigns, rules are not, and neither is the tracking history or preferences. | The fourth line of the core is **interest profiles**, the app's own words (Recipients, "Interests: Their interest profile"). The narration says "what its recipients are interested in". | S03 |
| 0:44 to 0:50 | Do we need three "replaceable" at the boxes? Drop them if there is no good reason. | There was none: the swap and the sentence say it. Dropped. | S03 |
| 0:51 to 0:59 | The external systems are cramped; "Data warehouse" runs over its box: use "DWH"; give more space by moving the core closer to the parts or everything further right. Showing the key at once makes no sense: start narrow, widen and plop the key in when "own key and own permissions" is said. "own key · own permission" four times: drop or show once. The two outer arrows hardly point at the core: make them curves. | "DWH". The core and the parts glide right when the scene begins, so there is room. The doorways start narrow without a key; at "each with its own key and its own permissions" they widen and the keys pop in. The line is shown once, under the column. The arrows are S-curves that end on the core. | S03b |
| 1:00 to 1:02 | The permissions dialogue can be dropped; people know it from APIs, and "own key, own permissions" says enough. | Dropped (capture c45 stays in S18). | S03b |
| 1:05 to 1:10 | The working title is not very sexy, nor is "By Diede Slembrouck": maybe only "Building a communication system you control". Keep narrating "This is a reference…". | The title card shows only the tagline. | S04 |
| 1:19 to 1:22 | The slow camera downwards plus zoom is a little too much: more diagonal, slightly faster, then show the categories a second or two longer. | Diagonal path from the title to the Categories card, about 2.5 s, then a hold of about 3 s. The scene is 9 s instead of 8. | S05 |
| 1:23 to 1:26 | The variant editor's modules do not help to understand how it works. Show the preview screen with the modules: "from the catalogue", "typed in", "shows nothing until the decision runs". | The first beat is the Preview sheet's module list with exactly those words (checked in `Preview.tsx`). New capture c47. | S06 |
| 1:33 to 1:35 | Do not show the slot in the module stack but the button "personalise with a decision slot", then the "recipient top score" menu point (as now at 1:35). | The button (`CatalogueModule.tsx`: "Personalise with a decision slot"), pressed; then the strategy menu point. New capture c48. | S07 |
| 1:35 to 1:43 | Drop the three single emails with zoom and scroll: too fast, too much. The three side by side are enough; then show the picks dialogue longer, perhaps together with "recipient top score" (do we have to switch to two screens?). Show the same header and maybe the first content block, then the three picks; or three mails side by side with the same top and a parallel scroll that reveals the different blocks. | The single previews are dropped. The three emails start with the same top and scroll down together to the different tails (the tall captures c12 a, b, c exist already). Then the film stays on the slot's page, which carries the strategy *and* the counts on one screen, and holds there longer. | S07 |
| 1:59 | No need to show "5 fields saved"; drop that screen and the Publish screen; fewer camera moves and zooms: too much in too little time. | Both screens (c16) are dropped; the AI part is slower, and the scene grows from 22 to 26 s. | S08 |
| 2:00 to 2:05 | Drop the "create blank variant" screen; start directly with "propose a variant"; we are in the AI part. | Dropped (c17); the variant part starts on "Prepare from a topic". | S08 |
| 2:08 | Why is "Slot" in focus? | It was meant to show that the build fills a slot as well, but the narration never says so. The ring is dropped; the whole stack is shown. | S08 |
| 2:15 to 2:30 | The send screen is standard in any marketing platform. More important is the freeze, and the link between "afterwards open any reader's message" and "the content they received…": because of the freeze you can always see what each reader got, exactly, and why. | The Send screen is dropped and **S09 is retired**. S10 carries the freeze in one narration and shows As sent and the reason line. | S09, S10 |
| 2:34 to 2:36 | Drop the delivery screen: no narration, no valuable information. | The stranded send is dropped. | S10 |
| 2:36 to 2:40 | "Fade with time" is not the point; "build a dynamic interest profile" is. Instead of general KPIs show a signals screen with category scoring. The graph looks negative and "one click, as time passes" makes no sense. | The screen is the recipient page's "Interests" (category and score), new capture c49. The KPI table and the curve are dropped. | S11 |

## Sound

| At | Note | What changed |
|---|---|---|
| 1:41, 1:44 | The tick makes no sense: nothing is clicked. | The ticks came from cuts. **Rule from now on: a tick only where the cursor presses something**; cuts and camera moves are silent. The diagrams (S03, S03b) keep a soft tick as an element lands (the feedback did not mention them). |
| 1:57 | Too many ticks, because the check boxes are not clicked. One tick at 1:58 when "Use ticked fields" is clicked. | The cursor no longer clicks the (already ticked) boxes. |
| 2:00 to 2:09 | Check the number of ticks. | S08 now has six, one per press: Create, Draft with AI, Use ticked fields, Propose a variant, Build the variant, Approve and run. S10 has none, and S11's three "signal" ticks are gone. |

## Narration

| At | Note | What changed |
|---|---|---|
| 0:02 to 0:04 | "Recipients" instead of "readers". | Everywhere in both scripts (also S07, S10, S17). |
| 0:08 to 0:09 | "Could you say why each one was made?": "made" drops in tone, it is not a question; "each one" is unclear: the choice is the recipient's, what we mean is which content they got. | "Each with content picked for them. Could you say why?" It ends on a short question word and names what is meant (the content picked for them). |
| 0:09 | A fragment after the question ("…M"). | An audio defect of the old take; the line is read again and the tail of the new take is checked. |
| 0:24 to 0:25 | Drop "leave it": no vendor lock-in was mentioned, "change it" is powerful enough; maybe another place later. | Dropped. No later scene carries it yet (open point 2). |
| 0:36 to 0:45 | Like the screen: no consent log, a line about the recipient's tracking. "…were parts you could replace" feels better. | "…its rules, what its recipients are interested in, and everything around it were parts you could replace?" |
| 1:33 to 1:35 | "…with a slot in the middle": what does that mean? And it is at the bottom of the email. | "Now personalise it with a decision slot." |
| 1:58 to 2:00 | The screens are cramped while the narration has a long pause. "A person decides what goes out": not every email needs approval, it can be automated; the viewer must not feel "I always have to…". More: a person can always control, interfere or tweak before it goes out. | "A person ticks what to use, and can tweak anything before it goes out." The parts now sit on their screens, so there is no long pause. |
| 2:10 to 2:12 | "Even if a machine asks to send, someone has to say yes": it can be automated; with 5,923 emails not all need a check. Maybe "A machine proposes a send? An approval process makes sure…". | "A machine proposes a send? Up to a limit you set, it goes out on its own. Anything bigger waits for a yes." This is what the code does (below). |
| 2:15 to 2:30 | Changes like the screens. | "Before a send goes out, it is frozen. So afterwards you can open any recipient's message and see exactly which content they got, and why each piece was picked." |

**What the code does about automatic sends (checked 2026-10-18).** An integration, the key a machine uses, has a setting "Sending without a person": *"A send it fires to at most this many recipients goes out at once; a bigger one waits for a person in Approvals. 0: every send waits."* (`IntegrationDetail.tsx`; the suggested limit is 100, `backend/app/auth/integrations.py`; the hold is `_hold_for_size` in `backend/app/delivery/router.py`; queue task-341). So Diede's point is built: not every send needs a yes. The demo's "Acme Agency" has limit 0, which is why its request waits in the capture.

## Open points (all answered in the interview: see "Answers" at the end)

Each has a default that the text already follows; say which to change.

1. **The question in S01.** "Could you say why?" may still fall at the end in the voice. Fallback: "Could you say why they got it?". Decided only by listening to the re-read.
2. **Where "leave it" could return.** Diede suggested another place. A lock-in line needs something demonstrable (an export, a way out), and none is shown, so the default is that it stays out. A softer home would be S19 or S20, as a tone line without a claim.
3. **The name on screen.** S04 shows only the tagline, and (part 2) S20 follows it: the product name, a working title, is on no screen of the film, and "By Diede Slembrouck" sits on the last screen. Say if the name should come back anywhere (the last screen is the natural place). See also point 19.
4. **S06's narration.** It keeps "points to it". It could speak the preview's words instead: "A campaign doesn't copy content. It points to the catalogue. Some parts are typed in, and one waits for a decision." Your note calls the words "speakable".
5. **S07's two screens.** The slot's page already shows the strategy `recipient_top_score` next to the counts, so the film could skip the strategy menu in the editor and go from the button straight to the three emails. The default keeps the menu (you asked for it) as a short beat after the button.
6. **A visible anchor for "frozen" in S10.** With the Send screen gone, nothing on screen says "frozen". The app has one line, "Planning freezes the email as it is now; later edits need a new send" (send step). A crop of that line (two seconds) would do; the default shows only the pill "Frozen before it goes out."
7. **S11's narration.** You wrote "Narration fits". I read it as "the sentence may stay" and moved the weight with one change: "Their clicks come back as signals, and build a dynamic interest profile that shapes the next pick." The old sentence was "…signals that fade with time, and shape the next pick."
8. **"Sending without a person" in S08.** An optional two-second cut-in of the integration's card (new capture c50) would show where the limit lives. Default: not shown.
9. **The label "interest profiles"** in the core and the narration "what its recipients are interested in". Alternatives: "recipient interests", "what it knows about recipients" ("knows" suggests tracking more than you may want).
10. **The S08 sentence about the limit.** "Up to a limit you set" uses "you"; the narrator already says "you" in S04 ("a communication system you control").
11. **Timing.** The manager's act keeps its 90 seconds but the scenes change: S05 9 s, S06 10 s, S07 20 s, S08 26 s, S10 15 s, S11 10 s (S09 gone). If you would rather give S10 or S07 more room, say where the seconds come from.

## For the next render, part 1 (not done)

- **Narration to read again** (A; B follows once A is fixed): S01, S02, S03, S07, S08, S10, S11 and S17, about 1,300 characters. The paid voice serves every unchanged line from its cache, so a re-read costs a few hundred credits at most. Listen to the S01 tail (the fragment) and to the question's intonation.
- **Captures, from the newest app.** Main changed on 2026-10-18 (commits `a30f5b5`, `ec8fc48`, `0e4bd69`): the campaign page now has "Suggest an audience…" and shows each variant as a summary with Edit, **Preview**, Send and Duplicate, and its module table is gone; Preview opens the editor's preview sheet from the campaign page; a suggested audience is made per variant (database migration 0053). So the new captures are taken from the newest main, with the commit recorded, from a new detached worktree, after migration 0053 is applied to `trailer_capture` (never to `app`): **c47a** the campaign page of "Neue Ausgabe" with the Preview button, **c47** the sheet it opens, with the module notes (S06); **c48** a module without content with "Personalise with a decision slot" (S07); **c49** recipient #127's "Interests" (S11); **c50** optional, "Sending without a person" (S08); and **c35 again** (S17: the campaign page with two variants, the old one shows the module tables that are gone). The other 67 captures stay valid: only the screens that show the campaign page changed. The film now draws from two commits, `b230571` and the newer one. No longer used: c16, c17, c23 to c26 and the stranded send.
- **Scenes to redraw:** S01 (text only), S02 (one growing object), S03 and S03b (new fourth line, no "replaceable", gliding diagram, DWH, staged keys, curved arrows), S04 (tagline only), S05 (camera), S06, S07, S08, S10, S11. S09 is removed from the scene list.
- **Mix:** the duration table (`DUR` in `animatic/tools/mix_eleven.py`) loses S09 and takes the new lengths; `SPLIT` for S08 moves to the new sentence starts (about 0.8, 6.2 and 16.4 s into the scene); the third hit of S01 moves from 8.6 to the question (about 7.1); ticks come from the cursor presses (`render/ticks.mjs`, only presses, no cuts) with the soft diagram ticks of S03 and S03b kept; the three "signal" ticks of S11 go. The music segments keep their boundaries (the manager's act still runs from 1:14 to 2:44).
- **Pacing report** (`animatic/PACING.md`) and the captions (`captions.srt`) are made again from the new takes.

# Part 2: S13 to S20

`Feedback_Part2.docx` covers the developer part and the end. Times are the first render's. The result is in [[STORYBOARD]] (S13 to S20), [[VOICEOVER]], [[TRAILER-BRIEF]] (decisions 38 to 46) and a new note with the replacement files, [[PREPRODUCTION-CHECKS-3]]. **Again nothing was rendered, no voice generated, and nothing in the app or in a scratch environment was run or changed.**

## Screen

| At | Note | What changed | Scene |
|---|---|---|---|
| 3:17 to 3:20 | The first decision screen (the dropdown shows the new decision) is enough; the category rows and the weight would only raise questions the trailer cannot answer. | The manager's part is the open Strategy list only; the chosen state and the extra field are dropped (c30 no longer used). | S14 |
| 3:21 to 3:25 | Change `headline_polish` to `audience_selection`: it targets a different section and is better than "another content AI"; it only needs to show up in the list. The task the developer builds is `reactivation_weekly`, and the prompt shows something like "create an audience that should be targeted this week". If this part can feel like "every day or week you automatically get suggestions", good. The prompt dialogue must show a text that fits the task. The narration does not name the task, so "the developer defines, the manager prompts" can stay. | The task is about audiences. **My reading of the two names:** the file and the key are `reactivation_weekly` (what the developer writes), and the card in the list is labelled **Audience selection** (what the manager sees); the prompt is "Create an audience that should be targeted this week…". The new file is in [[PREPRODUCTION-CHECKS-3]]. **The weekly, automatic part is not claimed:** the platform neither runs nor schedules an AI task (and no screen runs this one); a weekly job would have to call the API from outside, which is possible and not built. The weekly feeling comes only from the name and the prompt (open point 14). | S15 |
| 3:45 to 3:48 | The first dropdown still shows "resend". Change to "mock (test provider)", "example_email_provider" and "example_push_provider", no "nothing sent": it should send in the video. | Those labels. The real adapter is relabelled "real email service" in the same edit, so no vendor name shows; the mock reads "(test provider)"; the new providers show their bare names (the picker falls back to the name). The example files lose a docstring that said "Throwaway, for the trailer's pre-production check. It sends nothing", which the draft film would have shown while the file types in. | S16 |
| 3:56 to 4:00 | The three tags (decision, task, change) are spread evenly, but "one repository" sits right beside "change". Spread horizontally, or, to stress the union in ONE, find a layout that matches the intention. | The three tags sit in one row, spread across the width, and "One repository." is one line under all three with a thin bracket: the union. | S16b |
| 4:11 | Do not show the pill "Mock (Nothing is sent)". Who cares? | Dropped. | S17 |
| 4:12 to 4:22 | The narration speed and the switching of screens are good. (1) Do not show the small audience rule: show the audience screen in full. (2) Show all screens in full, no camera roll, no zoom: the movement is the different screens plus the selected menu entry. | Every screen is a static full frame. The Audiences screen is a new full capture (c40b) because the old full one carries wording the film must not show (open point 17). | S18 |
| 4:23 to 4:28 | Rethink the three lines: they look bound together but target three different problems: "See what it does" (transparency), "Change it with a file" (customisation), "Keep the core" (vendor neutral). Perhaps the narration stays and the screen shows "Transparency. Customization. Vendor neutral." What do I think? | **I agree.** The screen shows the three problem words; the narration and the burned-in captions carry the three promises. Reasons and risks are in the storyboard (open point 18). | S19 |
| 4:35 to 4:46 | The narration stops ten seconds before the video. "Conversation" does not fit, and the LinkedIn address covers the screen. Show "A playbook. Working code." (not "the"), maybe in one go, on a separate screen, because "Always adapting to your business" is very important and gets no room. Move "By Diede Slembrouck" to the last screen (Diede built the playbook and the code), so that "Building a communication system you control" and "Always adapting…" stick together; the small print goes to the last screen too. Maybe add "Open for beta clients?" or "Pilots?" | Three screens: (1) the tagline with "Always adapting to your business." under it; (2) "A playbook. Working code."; (3) "Interested? Let's talk.", "By Diede Slembrouck", the address and the small print. No "conversation", no "the". The line about beta or pilots is not shown by default (business decision, open point 21). | S20 |

## Narration

| At | Note | What changed |
|---|---|---|
| 2:58 to 3:00 | "A new content block, a manifest and a template" sounds like three things to do: "For a new content block, he adds a manifest and a template." | "For a new content block, the developer adds a manifest and a template." (no gendered pronoun). Script B: "I add". |
| 3:00 to 3:01 | "It automatically appears in the editor." | "It appears in the editor automatically." The server picks the file up by itself; the open editor shows it after a page reload, which the film shows (open point 12). |
| 3:09 to 3:11 | "A new model to decide who sees what": "way" is too generic. | "A new model to decide who sees what." (open point 13: "model" may read as an AI model). |
| 3:11 | "One (!) file": stress the one. | "One file, written by whoever knows the data." is a sentence of its own, so the voice lands on "One"; a note for the paid read is in `voice-direction.json`. |
| 3:21 to 3:25 | Give the feeling that the task can relate to anything in the platform, not just selecting content. | "A new AI task, not only for content. The developer defines what it may read and return; the wording of the prompt belongs to the manager." |
| 3:56 to 4:00 | The narration is fine but does not fit the tags on screen. | The narration is unchanged; the tags now use its words (the code, the decisions, the rules for AI). |
| 4:35 to 4:46 | The narration stops ten seconds early; "playbook, working code, conversation" take time without explanation; "conversation" is covered by the address; end with "Interested? Let's talk." or better. | "Building a communication system you control. Always adapting to your business. A playbook. Working code. Interested? Let's talk." Three takes, one per screen, ending about three seconds before the film. Script B: "…I built a playbook and working code. Interested? Let's talk." |

## Open points, part 2 (all answered in the interview: see "Answers" at the end)

Same rule: each has a default that the text already follows.

12. **"Automatically" in S13.** The server rescans by itself; the *open* editor needs a page reload, which the film shows. Default: say "automatically", keep the reload beat. Alternative: "It appears in the editor" without the word.
13. **"Model" in S14.** Kept as written. In a film that also tells an AI story, "model" can be heard as an AI model; the app's own word is "strategy" ("A new strategy to decide who sees what").
14. **S15: names and the weekly feeling.** The default reads your note as: file and key `reactivation_weekly`, label "Audience selection". If you want one name everywhere, say which. For "every day or week you automatically get suggestions": it is not built (nothing schedules an AI task; a weekly job would call the API from outside). Options: (a) name and prompt only, nothing said (default); (b) the narration says a weekly job can call it through the API (true, a claim about possibility, not a feature); (c) the product gains a scheduler for AI tasks, which is work outside the film.
15. **S16 labels.** The real adapter shows as "real email service" and the mock as "mock (test provider)", edited in the same `factory.py` change, so the diff has three removed lines. Alternatives: keep "resend (real)" (a vendor name), or another generic label.
16. **S16b tags.** "The code. The decisions. The rules for AI." follow the narration; "One repository." is the bracket. The alternative is to keep "The decision. The task. The change." and change the narration to match ("…the decision, the task, the change, all in one repository"), which loses the line about the rules for working with AI.
17. **S18's Audiences screen.** The full capture of an audience shows "Leave out … People who opted out…", the funnel line "Not agreed to email −2" and "Grathaus demo segment (task-71)", none of which the film may show. Plan: a new capture at the top of the page on neutral descriptions; if the forbidden wording is still in the frame, the screen with nothing selected (list and empty pane). Say if you prefer the second regardless.
18. **S19's words.** "Customisation" is spelled British, like "personalise". The captions at the bottom keep saying the three promises. "Vendor neutral" is a positioning word; the repository describes itself that way and the film shows the parts being swapped.
19. **No product name.** With S04 and S20 both showing only the tagline, the name appears nowhere in the film. If you want it, the last screen (with "By Diede Slembrouck") is the natural place.
20. **"A playbook. Working code." is narrated bare.** It is short and the screen gives it its own moment, but it is not explained. An option: "A playbook that explains it. Working code behind it."
21. **"Open for beta clients?" or "Pilots?"** The business documents say public beta is blocked on the positioning statement (`LAUNCH-GATES.md`, gate 1) and do not define "pilot"; the small print says "a local proof of concept". Default: neither is said. If you want a line, "Open for pilots?" needs your decision first (it belongs in the playbook's decision log).

## For the next render, part 2 (not done)

- **A third capture pass** ([[CAPTURE-LIST]], "Third pass"): the file drops of S15 and S16 again, with the new files of [[PREPRODUCTION-CHECKS-3]] (never in the real checkout), taking c31, c32, c33 and c34 again, plus c40b (the whole Audiences screen on neutral descriptions). c27 to c29 stay; c30 is no longer used.
- **Scenes to redraw:** S13 (the cut to the manager at about 3:02), S14 (the open list only), S15 and S16 (new files in the editor scenes; the labels), S16b (three tags in a row, the bracket), S17 (no pill), S18 (static full frames, the cover patches), S19 (three words), S20 (three screens).
- **Narration to read again:** S13, S14, S15 and S20 (A; B follows), about 700 characters, plus the part 1 list. S20 becomes a split take: `SPLIT` in `animatic/tools/mix_eleven.py` and `narrate_tts.py` gets S20 with starts at about 0.8, 8.2 and 13.0 seconds into the scene.
- **Mix:** unchanged apart from S20's three takes; ticks come from cursor presses only.
- **Teaser:** S13, S16 and S20 are in it; S20's three screens are its end.

# Answers (interview on the open points, 2026-10-18)

All 21 points were answered one at a time. The text of [[STORYBOARD]], [[VOICEOVER]] and [[TRAILER-BRIEF]] (decisions 47 to 63) follows these answers.

| Point | Question | Answer |
|---|---|---|
| 1 | S01's closing question | **"Could you say why they got it?"** (the voice may still drop at "it"; the read decides) |
| 2 | Where "leave it" returns | **Nowhere**; S19's "Vendor neutral" carries the idea |
| 3 and 19 | The product name on screen | **No name anywhere** for now (S04 and S20) |
| 4 | S06's narration | **Unchanged**; the screen shows "from the catalogue", "typed in", "shows nothing until the decision runs" |
| 5 | S07's strategy menu beat | **Keep it, short** |
| 6 | What shows "frozen" in S10 | **The pill only** ("Frozen before it goes out.") |
| 7 | S11's narration | **The old sentence stays**: "…signals that fade with time, and shape the next pick"; the pill carries the interest profile |
| 8 | "Sending without a person" in S08 | **In**, before the Approvals request (c50) |
| 9 | The core's fourth item | Box **"interest profiles"**; voice **"what it knows about its recipients"** |
| 10 | "Up to a limit you set" | **Keep "you"** |
| 11 | Scene lengths | **Keep** (S05 9, S06 10, S07 20, S08 26, S10 15, S11 10) |
| 12 | "Automatically" in S13 | **Say it**, keep the reload beat on screen |
| 13 | "model" or "strategy" in S14 | **"strategy"** (the app's word) |
| 14 | S15's two names and the weekly feeling | **Two tasks:** `audience_selection` is an existing entry that only shows up in the lists; `reactivation_weekly` is the new one the developer builds (label "Reactivation weekly", prompt "create an audience that should be targeted this week"). **Name and prompt only, nothing said** about weekly or automatic suggestions |
| 15 | The real adapter's label | **"real email service"**; the mock is "mock (test provider)" |
| 16 | S16b's tags | **"The code." "The decisions." "The rules for AI."** with "One repository." as the bracket |
| 17 | S18's Audiences screen | **As it is**, with an audience selected: *exclusion exists even though the unsubscribe link does not work yet.* Reach: **screens only**, no new narration; this reopens decision 8 for screens |
| 18 | S19's spelling | **"Customisation"** |
| 20 | Explaining "A playbook. Working code." | **Narrated**: "A playbook that explains it. Working code behind it." (the screen keeps the short form) |
| 21 | A pilots or beta line | **No**; only "Interested? Let's talk." |

## What the answers change, beyond the text already updated

- **`audience_selection` is not in the product.** The playbook lists AI audience selection as roadmap item 3D (designed in ADR-140 to 144, not built). It appears in S15 only as a film-only sample file, as an entry in the lists; the film never says it ships. The capture pass has been told to add the file (appendix E of [[PREPRODUCTION-CHECKS-3]]) and to relabel the new task.
- **Exclusion on screens (decision 49).** Whatever the app shows about exclusion may now be on screen: the Audiences screen's "Leave out" card and funnel line, the history's "Sent: 123 delivered, 0 failed, 0 excluded" and the Deliveries legend are not covered any more. Still out: the dead unsubscribe link row of "As sent", the Unsubscribes column, and any claim in the narration about who was left out (the demo's sends have none). A reader of the ledger should know decision 8 now reads "partly superseded".
- **S08's last part** is re-timed around the limit card: the stack to about 18 s, the card from 18 to 21.4 s, the request with the press at about 23.4 s, the result to 26 s; the sentence splits at about 16.4 ("A machine proposes a send?"), 18.2 ("Up to a limit you set, it goes out on its own.") and 21.6 s ("Anything bigger waits for a yes.").
- **S20's takes:** the first two sentences (about 0.8 s into the scene), "A playbook that explains it. Working code behind it." (about 8.0 s) and "Interested? Let's talk." (about 13.2 s); about three seconds of silence at the end.

## The consolidated list for the next render (replaces the two lists above)

- **Captures:** the third pass is running (c31 and c32 with two tasks, c33, c34 with the new labels, c40b with an audience selected and neutral descriptions); c47a, c47, c48, c49 and c50 exist; c35 is taken again; c30 is not used. Drop the cover patches over the history line and the Deliveries legend.
- **Narration to read again (A first, then B):** S01, S03, S07, S08, S10, S13, S14, S15, S17, S20 (S11 returns to the old sentence). S20 is read in three takes: `SPLIT` in `animatic/tools/mix_eleven.py` and `narrate_tts.py` gets S20 as above; S01's third hit moves to the question (about 7.1 s).
- **Mix:** `DUR` loses S09 and takes the new lengths; ticks come from presses only (`render/ticks.mjs`), the diagrams keep their soft ticks, S11 loses its three "signal" ticks; the music segments keep their boundaries.
- **Scenes to draw again:** S01, S02, S03, S03b, S04, S05, S06, S07, S08, S10, S11, S13 to S20 (S09 is removed). S18 and S19 are static; S16b gets its bracket.
- **Then** the first render of the new version; the old `trailer-v1.mp4` stays as it is for comparison.
