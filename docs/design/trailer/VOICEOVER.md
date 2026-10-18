---
type: reference
status: draft
created: 2026-10-17
---

# Trailer narration: two scripts

Clean read-aloud text for [[STORYBOARD]]. **A** is the master: a neutral narrator, third person. **B** tells the same beats in the first person, for Diede to record later. Both fit the same scene timings, so either can be laid under the same picture.

## How to read it

- A calm, unhurried read. No trailer growl: the drama is in the picture and the music.
- About 135 words a minute. The film is about 4:46; A is about 495 words, B about 510, so about 70 percent of the film is narrated. If the first animatic feels crowded, S03b and S16b are the first lines to compress or cut.
- **The first cut uses a synthetic read of script A** (decided 2026-10-17): the final voice is ElevenLabs Alice (British female, multilingual v2); Kokoro `bf_emma` is the free draft voice. AI, API and CRM are left as written. Script B is for Diede to record later.
- **Changed on 2026-10-17, after the pre-production checks** ([[PREPRODUCTION-CHECKS]]), in both scripts: S07 now says "marked ready" where it said "approved" (the app has no such word); S09 and S10 no longer mention readers who were left out, because the demo has none to show (S09 itself is retired since 2026-10-18). The first wording of S09 was "… leaves out whoever said no, and tells you who and why." and of S10 "… and the reason anyone was left out." They do not return until unsubscription is built ([[TRAILER-BRIEF]], section 16, decision 8): Diede decided on 2026-10-17 that the film makes no claim about unsubscribing, opt-out or readers left out. S03 and S18 still say "consent" until decision 10 of the same section is made.
- **Changed on 2026-10-17, after Diede's review of the storyboard:** S03 gains the AI premise ("AI has changed what a company, or its agency, can build for itself."); a new line S03b for other systems reaching the core; S12 says "by hand or with an AI assistant"; S16 says "Email or push, any sending service"; a new line S16b says the reasons stay with the code in the same repository; S20 adds "Always adapting to your business." S08's narration is unchanged.
- **Changed on 2026-10-18, after Diede's feedback on part 1** ([[FEEDBACK-1]]): "readers" became "recipients" everywhere. S01 is a new, shorter line (no "369 choices"; the question is "Could you say why?"). S02 drops "or leave it". S03 swaps "its consent" for "what its recipients are interested in" and says "parts you could replace". S07 starts with "Now personalise it with a decision slot" (the old "with a slot in the middle" meant nothing). S08's last two sentences are new: a person can tweak before anything goes out, and a machine's send goes out on its own up to a limit a person sets, while bigger ones wait for a yes. **S09 is retired**; S10 now carries the freeze. S11 speaks of a dynamic interest profile. Script B follows A. The words are not read again until Diede has seen this text: only changed lines are paid for (the cache serves the rest).
- **Changed on 2026-10-18, after Diede's feedback on part 2** ([[FEEDBACK-1]]): S13 says what the developer does ("adds a manifest and a template") and that the block appears "automatically"; S14 says "A new model to decide who sees what" and "One file" is a sentence of its own, so the voice lands on "One"; S15 says "A new AI task, not only for content"; S20 is read to the end in three takes, one per screen: the tagline and "Always adapting to your business." together, "A playbook. Working code." and "Interested? Let's talk." ("conversation" is gone: the address on the last screen covers it; script B says "I built a playbook and working code"). S16b's narration is unchanged: its tags on screen now follow the words. S19's narration is unchanged: the screen shows "Transparency. Customisation. Vendor neutral." while the voice says the three promises.
- **Changed after the interview on the open points (2026-10-18):** S01's question is "Could you say why they got it?"; S03 says "what it knows about its recipients"; S11 keeps the old sentence ("…signals that fade with time, and shape the next pick"); S14 says "A new strategy to decide who sees what" (the app's word); S20's second line is explained: "A playbook that explains it. Working code behind it." S06, S08 ("Up to a limit you set") and S13 ("automatically") stay as written.
- **Delivery tags, added 2026-10-18 on Diede's request** (the words are unchanged; a check confirmed each line, tags removed, equals the line before). ElevenLabs Eleven v3 reads square-bracket tags placed right before the words they colour, so the question tone is asked for instead of hoped for. The set is small on purpose: `[calm]` is the base; `[matter-of-fact]` for the explaining lines; `[warm]` for the human beats (S05, S18, the start of S20); `[thoughtful]` for reflective lines; `[confident]` where a line lands ("And every pick can be explained.", "One file, written by…"), but not on S19's "Keep the core." or S20's "Working code behind it.", which are statements and end on a fall (with `[confident]` v3 ended it on a rise; Diede chose `[matter-of-fact]` after listening to five endings on 2026-10-18); and the questions: `[inquisitive]` for S01's "Could you say why they got it?" and S08's "A machine proposes a send?", `[curious]` for S03's "So what if…", `[warmly curious]` for S20's "Interested? Let's talk." A tag lasts until the next one inside one request, so each separately read take (S01's question, every S08 sentence, S19's three lines, S20's three takes) starts with its own. Tags go to ElevenLabs only when the voice config says `"audio_tags": true` on Eleven v3 or newer; for every other voice, and for multilingual v2, the tools strip them, and captions, which come from `STORYBOARD.md`, and word counts never contain them. In script B the tags are direction for the speaker. **Not read yet:** whether Alice on v3 keeps her character, and whether each tag does what its name says, is for the first audition to settle.
- **Changed 2026-10-18, after the v3 audition (Diede):** S03 is phrased as Diede suggested: "So what if it kept the core? Its content, its campaigns, its rules, what it knows about its recipients. And everything around it were parts you could replace?" The words are the same, only the sentences changed, so the list can run as one phrase and the pause falls before "And everything" (measured 0.64 s). In the first v3 read there was a break of about 0.4 s after "rules,"; it stayed after the new split (0.46 s), and a spoken-only edit that drops that comma (config key `speech_edits`; captions keep the written text) did not remove it (0.36 s). Open: "its rules, and what it knows" or a noun phrase ("its knowledge of its recipients") would flow, but change the words; Diede decides. S01's question now starts at 8.9 s (was 7.3) because v3 pauses between the three statements, and S08's "Up to a limit you set" at 18.1 s (was 17.6), when the limit card is on screen.
- **Things to check in the re-read:** the end of S01's question must still sound like a question although it ends on "it", and the take must end clean: the old take had a stray fragment ("M") after "…was made?" at about 0:09; S14's "One file" must carry the stress; S20's "Interested? Let's talk." is a light, open question; S20 is read in three takes (the first two sentences; the next two; the last).
- Each scene is a separate take. The time in brackets is the scene's length on screen; the read should end a little before it. Leave a breath before the first word of every take; the picture starts before the voice.
- S01 and S19 have a held silence after the last word. Do not fill it.
- Numbers are spoken out ("a hundred and twenty-three"). They are the live demo's, re-read read-only from the final reset of 2026-10-17 and unchanged ([[TRAILER-BRIEF]], section 15); if the demo is ever reset again, the line is re-read.
- Captions are burned in from these texts. Keep the wording identical to what is read.

## Script A: neutral narrator, third person

**S01** [0:00 to 0:14, 20 words]
[calm] One campaign. A hundred and twenty-three recipients. Each with content picked for them. [inquisitive] Could you say why they got it?

**S02** [0:14 to 0:30, 27 words]
[calm] Most companies end up choosing between two things. A tool that's easy, until they outgrow it. And a system that's powerful, until they try to change it.

**S03** [0:30 to 0:50, 42 words]
[thoughtful] But AI has changed what a company, or its agency, can build for itself. [curious] So what if it kept the core? Its content, its campaigns, its rules, what it knows about its recipients. [curious] And everything around it were parts you could replace?

**S03b** [0:50 to 1:04, 26 words]
[matter-of-fact] A CRM, a shop, a warehouse, an analytics tool: other systems reach the core through the API, each with its own key and its own permissions.

**S04** [1:04 to 1:14, 11 words]
[confident] This is a reference for building a communication system you control.

**S05** [1:14 to 1:23, 17 words]
[warm] A manager starts with content. Written once, kept in one place, and scored by what it's about.

**S06** [1:23 to 1:33, 19 words]
[matter-of-fact] A campaign doesn't copy it; it points to it. When one headline has to change, only that email changes.

**S07** [1:33 to 1:53, 32 words]
[matter-of-fact] Now personalise it with a decision slot. It picks content for each recipient, from content a person marked ready. Same email, three recipients, three different picks. [confident] And every pick can be explained.

**S08** [1:53 to 2:19, 42 words]
[matter-of-fact] AI can suggest and draft. [calm] A person ticks what to use, and can tweak anything before it goes out. [inquisitive] A machine proposes a send? [confident] Up to a limit you set, it goes out on its own. [calm] Anything bigger waits for a yes.

**S10** [2:19 to 2:34, 29 words]
[calm] Before a send goes out, it is frozen. So afterwards you can open any recipient's message and see exactly which content they got, and why each piece was picked.

**S11** [2:34 to 2:44, 15 words]
[calm] Their clicks come back as signals that fade with time, and shape the next pick.

**S12** [2:44 to 2:56, 25 words]
[thoughtful] Behind the screens, a developer keeps it growing, by hand or with an AI assistant. [confident] Not by asking a vendor, but by adding a file.

**S13** [2:56 to 3:08, 19 words]
[matter-of-fact] For a new content block, the developer adds a manifest and a template. It appears in the editor automatically.

**S14** [3:08 to 3:20, 16 words]
[matter-of-fact] A new strategy to decide who sees what. [confident] One file, written by whoever knows the data.

**S15** [3:20 to 3:32, 26 words]
[matter-of-fact] A new AI task, not only for content. The developer defines what it may read and return; the wording of the prompt belongs to the manager.

**S16** [3:32 to 3:48, 32 words]
[calm] Even the delivery provider is a part, not a foundation. Email or push, any sending service: a file and a few lines, and the company changes who sends, without touching a campaign.

**S16b** [3:48 to 4:00, 25 words]
[thoughtful] The reason stays with the code. Files point to the decisions behind them, including the rules for working with AI, all in the same repository.

**S17** [4:00 to 4:12, 17 words]
[matter-of-fact] One campaign: an email for some recipients, a push notification for others, each shaped for its channel.

**S18** [4:12 to 4:22, 18 words]
[warm] Audiences. Brands. Roles. Consent. A record of who did what. All in one place, all of it yours.

**S19** [4:22 to 4:28, 12 words]
[calm] See what it does. [calm] Change it with a file. [matter-of-fact] Keep the core.

**S20** [4:28 to 4:46, 23 words]
[warm] Building a communication system you control. Always adapting to your business. [confident] A playbook that explains it. [matter-of-fact] Working code behind it. [warmly curious] Interested? Let's talk.

## Script B: first person, for Diede to record

Only the wording that changes is different; every beat, length and order is the same as A.

**S01** [0:00 to 0:14, 24 words]
[calm] One campaign. A hundred and twenty-three recipients. Each with content picked for them. [thoughtful] I wanted to be able to say why they got it.

**S02** [0:14 to 0:30, 27 words]
[calm] I kept meeting companies caught between two things. A tool that's easy, until you outgrow it. And a system that's powerful, until you try to change it.

**S03** [0:30 to 0:50, 44 words]
[thoughtful] AI has changed what a company, or its agency, can build for itself. [confident] So I started from the other end. The company keeps the core: its content, its campaigns, its rules, what it knows about its recipients. The parts around it, you can replace.

**S03b** [0:50 to 1:04, 28 words]
[matter-of-fact] A CRM, a shop, a warehouse, an analytics tool: other systems reach the core through the API, each with its own key and the permissions I give it.

**S04** [1:04 to 1:14, 13 words]
[confident] This is what I built: a reference for a communication system you control.

**S05** [1:14 to 1:23, 15 words]
[warm] It starts with content. Written once, kept in one place, scored by what it's about.

**S06** [1:23 to 1:33, 19 words]
[matter-of-fact] A campaign doesn't copy it. It points to it. When one headline has to change, only that email changes.

**S07** [1:33 to 1:53, 36 words]
[matter-of-fact] Now I personalise it with a decision slot. It picks content for each recipient, from content a person marked ready. Same email, three recipients, three different picks. [confident] And I can see why each pick was made.

**S08** [1:53 to 2:19, 43 words]
[matter-of-fact] AI can suggest and draft. [calm] I tick what to use, and I can tweak anything before it goes out. [confident] When a machine proposes a send, up to a limit I set it goes out on its own. [calm] Anything bigger waits for my yes.

**S10** [2:19 to 2:34, 29 words]
[calm] Before a send goes out, it is frozen. So afterwards I can open any recipient's message and see exactly which content they got, and why each piece was picked.

**S11** [2:34 to 2:44, 15 words]
[calm] Their clicks come back as signals that fade with time, and shape the next pick.

**S12** [2:44 to 2:56, 24 words]
[thoughtful] Behind the screens, someone has to keep it growing, by hand or with an AI assistant. [confident] I wanted that to mean adding a file.

**S13** [2:56 to 3:08, 18 words]
[matter-of-fact] For a new content block, I add a manifest and a template. It appears in the editor automatically.

**S14** [3:08 to 3:20, 16 words]
[matter-of-fact] A new strategy to decide who sees what. [confident] One file, written by whoever knows the data.

**S15** [3:20 to 3:32, 26 words]
[matter-of-fact] A new AI task, not only for content. The developer decides what it may read and return. The wording of the prompt stays with the manager.

**S16** [3:32 to 3:48, 32 words]
[calm] Even the delivery provider is a part, not a foundation. Email or push, any sending service: a file and a few lines, and the company changes who sends, without touching a campaign.

**S16b** [3:48 to 4:00, 27 words]
[thoughtful] I wanted the reason to stay with the code. Files point to the decisions behind them, even the rules for working with AI. All in one repository.

**S17** [4:00 to 4:12, 17 words]
[matter-of-fact] One campaign: an email for some recipients, a push notification for others, each shaped for its channel.

**S18** [4:12 to 4:22, 20 words]
[warm] Audiences. Brands. Roles. Consent. A record of who did what. All in one place, and all of it the company's.

**S19** [4:22 to 4:28, 12 words]
[calm] See what it does. [calm] Change it with a file. [matter-of-fact] Keep the core.

**S20** [4:28 to 4:46, 26 words]
[warm] Building a communication system you control, always adapting to your business. [confident] I built a playbook that explains it, [matter-of-fact] and working code behind it. [warmly curious] Interested? Let's talk.

## Lines that must not be added in a re-record

Not "every week you automatically get suggestions" (no AI task is scheduled by the platform), not "open for beta" (public beta is gated), not "369 choices" or any count of picks before the slot's page explains it, not "someone has to say yes" for every send (a person sets how much a machine may send on its own), not "consent log" or "tracking", not "readers" (say recipients), not "two files", not "a weekend", not "open source" or "free", not "GDPR", not "real email", not an open rate, not a vendor's name, nothing about unsubscribing, opt-out or readers who were left out, not "no developers needed", not "syncs with" or "connectors", not "public" documentation. The reasons are in [[TRAILER-BRIEF]], section 11.
