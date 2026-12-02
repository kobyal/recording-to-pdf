# Meeting types: pick a structure, then review

One layout doesn't fit every recording. Before writing content.json:
1. **Classify**: read the transcript and frames, then pick the type below that matches what actually happened.
   Don't go by the title: a meeting called "status" can be a requests sync, not a round. A recurring series with
   its own guide (your private notes) uses the guide's structure.
2. **Write** with that type's structure.
3. **Review** with the checklist at the end, fix what fails, then render. Say the chosen type in one line
   of the about callout.

If two types fit (a round that turned into a long design debate), take the main one and add the other's
section. If none fits, write a **custom** structure: the about callout, a summary, sections that follow the
meeting's real arc, then tasks and open questions, and say in the callout that it's a custom layout.

Section names below are in English; write them in the meeting's language.

## 1. Round (status round: weekly team sync, stand-up)
People report one after another, often over a shared board.
1. Highlights: about 5 one-sentence bullets, facts only, no tasks.
2. One section per group in the round: board image, then a Who | Update table, one row per person in speaking
   order. 1–2 sentences each, the same length and tone for everyone, no "will do" items. Absentees on one line.
3. Discussions: only topics several people actually discussed, one short paragraph each.
4. Tasks (Who | What | When), the only place tasks appear.
5. Open questions.

## 2. Requests sync (one team brings needs to another: support desk, partner team)
1. Summary: the 3–6 asks, one bullet each, with the answer or agreement.
2. One section per ask, always the same three bold-labelled bullets: The ask (what and why, who asked),
   What was shown (what was shown or explained), What was agreed (agreed or refused, by whom). Use `bullets`
   with bold labels, not a two-column table: a table with empty headers renders an empty dark bar and squeezed
   columns. Side topics that weren't asks go in one short "Other updates" list before the tasks.
3. Tasks, then open questions.

## 2b. Topic status (a host walks a status document topic by topic)
Not per person and not asks: the order is the document's.
1. Summary: one bullet per topic, each with its status word (done / in progress / open / blocked).
2. One section per topic, in the document's order: first a bold "Status:" line (a `bullets` item; `body` text
   doesn't render bold), then what was said (who said what), then the screen if one was shown. Merge tiny
   topics into one "Other" section rather than many one-liners.
3. Since last time: a table Item | Was | Now for items from the previous record that were discussed;
   items not discussed stay in `meeting.actions` with their last status, they are not listed here.
4. Tasks (all open items, including carried-over ones, each once), then open questions.

## 3. Working session (live troubleshooting or a build together on a shared screen)
1. Summary: the problem, what was found, where it stands.
2. Background: the problem and how it shows up.
3. What was tried, in order: each step with its screen and its result (worked / didn't / unclear).
4. Status and next step; tasks; open questions.
A timeline matters here: keep the order of attempts.

## 3b. Troubleshooting record (a debug session whose document will be used to fix the same system again)
**Only on request**: use it when the user asks for it for that meeting (or a series guide says so). Never pick it
by classification alone; an ordinary debug session is type 3.
Not a summary: a reference that people **and agents** use to troubleshoot the same system later. Length follows the
material: a one-hour session can be 25+ pages. Every explanation given is kept, in full, credited to whoever gave it.
1. Summary: the problems, one line each with status (solved / workaround / open / hypothesis), and the main finding.
2. System and environment: what the system is and how it is built, as explained in the session: components, flow,
   auth chain, environments and how each differs; versions, hosts, ports, config files and keys as shown. A flow
   diagram (the presenter's, or built from what was said, saying so).
3. One section per problem: **Symptom** (exact error text in a code line, where and when it shows), **Repro**
   (steps), **What was checked**, in order: each check with its screenshot, the command/config/log shown and its
   result. Then **Finding / cause** (confirmed or hypothesis, say which), **Fix or workaround** (exact steps),
   **Status**.
4. Explanations: every explanation of how something works that isn't tied to one problem, with its screen.
5. Diagnosis checklist: a numbered list to diagnose these problems next time (what to look at, the command, what a
   good and a bad result look like), built only from what was done or said in the session.
6. Open hypotheses, tasks, glossary.
Rules:
- **Pictures:** many. Include every distinct screen that shows code, config, logs, errors, consoles or portals. Keep
  near-duplicates out, but keep every new error or setting.
- **Captions:** each caption **transcribes** the picture's key text (error strings, setting names and values, log
  lines), so an agent reading content.json gets it without the image.
- **Exact text:** strings, paths, commands and versions go in code format, never paraphrased; mark uncertain ones as
  such.
- **Secrets:** crop out or leave out any secret, token, client secret, password, cookie or personal data. A hostname
  or setting name is fine.
- **Order:** follow the session, so the checks read as a timeline.

## 4. Decision / design meeting (kickoff, architecture, process design)
1. Summary: the decisions first, then what is still open.
2. Context and goal.
3. Options discussed: for each, who pushed it, pros and cons as said.
4. Decisions (and who decided), then the flow or architecture agreed, with its diagram or screen.
5. Tasks; open questions. For a long kickoff with demos, give each presenter and demo its own section
   (see "Long meetings" in SKILL.md).

## 4b. Technical deep-dive (a technical talk or demo: an evaluation system, an architecture walk-through, a new tool)
For readers who were not there and want to use it: the value is the technical content, not who said what.
Understand it before writing: read the whole transcript and every slide, and reconstruct the system as a whole
(what it does, its parts, how data flows, why it was built this way).
1. Executive summary: what the system or method is, the problem it solves, where it stands, 4–6 bullets.
2. Problem and goal: why it is needed, what failed before, what "good" means here.
3. Architecture: components and data flow, with the presenter's diagram or one built from what was said
   (a built diagram says so). Name the real technologies, models, libraries and versions mentioned.
4. How it works: one section per mechanism or stage, in pipeline order, with its slide or screen. Concrete
   details: parameters, prompts, metrics and their definitions, thresholds, sizes, numbers, as said or shown.
5. Results and metrics: what was measured, how, the numbers, what they mean; keep the presenter's caveats.
6. Decisions and trade-offs: what was chosen over what and why.
7. Questions and answers: the audience's questions with the answers, condensed.
8. Relevance to us: only what was actually said about using it here (integration, owners, next steps);
   no invented recommendations.
9. Glossary for every technical term a non-specialist colleague would stop at.
10. Tasks and open questions, only if any were raised.
Explain terms where they first appear. Technical accuracy beats brevity: a long, exact document is right here.

**Internal vs external.** An internal deep-dive is read by the presenter's own colleagues and managers:
- No "what didn't work" / failures section, and no wording that grades the work or the presenter. Limitations
  appear only as the presenter stated them, inside the section they belong to, in neutral words.
- Section 8, tasks and open questions are in; questions carry the asker's name. Internal names stay, and the
  document is not published outside the organisation.
An external technical talk keeps a "Lessons and pitfalls" section (the speaker's own), drops section 8 unless the
talk addressed it, and writes questions without names.

## 5. Talk / lecture / webinar (public)
The default structure in SKILL.md "Writing content.json": about, executive summary, sections with their slides,
demo, takeaways, glossary. No `meeting` object.

## Review checklist (run every time, before render)
First `r2r check content.json` (render also runs it): fix every FAIL, and look at every WARN and either fix
it or know why it's fine. It covers the measurable rules below (tasks once, names, IDs/emails/phones, empty
table headers, literal `**`, numbering, missing images, round-row length, type stated). Then read for the rest.
- **Fit**: does the structure match what happened? A round written as a story, or a working session squeezed
  into a table, means the wrong type.
- **Once only**: each task appears in one place (the tasks table); summary bullets don't repeat table rows
  word for word; `meeting.actions` = the tasks table. Put "Tasks" (or "משימות") in that section's heading:
  render then skips its own per-owner tasks and decisions sections, which would repeat it.
- **Fair**: no person gets more space than their part in the meeting; whoever recorded the meeting is a
  participant like anyone else, with no section of their own in a round.
- **Consistent**: same tone and length across rows; tasks verb-first; dates in one format; section numbering
  continuous.
- **Names**: full names from the people file everywhere; unknown names flagged, then looked up (the user's
  screenshots and mails often have them); never an employee ID, email address or phone number.
- **Accuracy**: every claim traceable to the transcript or a frame; uncertain hearing marked as such;
  numbers checked against the frames.
- **Pictures**: one per topic where a screen was shared; cropped so no address bar with tokens, email
  addresses, chat popups or real people's lists show; captions describe, not repeat the heading.
- **Length**: in proportion to the meeting; nothing padded, nothing important dropped.
- **No recording remarks**: nothing in the document says how or where it was recorded (which machine, app or
  recorder) or comments on who did or didn't attend. Recording quality may be mentioned when it affected the
  content ("the audio dropped for 5 minutes").
