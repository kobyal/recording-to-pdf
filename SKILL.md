---
name: recording-to-pdf
description: Turn any talk or meeting recording (YouTube, X, AWS Summit / Corrivium livestream, a live Zoom meeting recorded on a Mac, or a local file) into a polished review document — Hebrew or English PDF/DOCX with the speaker's own slides, quotes, and for meetings the decisions and per-owner assignments plus a machine-readable record other sessions can read. Use when someone asks to record a Zoom, summarise, write up, or "make a PDF" from a recorded session, meeting, webinar, workshop or conference talk.
---

# Recording → review pack

Produces the artefact people actually read: a sectioned document, slides
interleaved with the argument, every claim traceable to the recording
(timestamps are stripped from the output by default; `--timestamps` keeps them). First built for a 5h49m Zoom workshop (42 pages), then generalised.

## Toolchain

`ffmpeg`, `yt-dlp`, `soffice`, `pdftoppm` on PATH; Python deps live in the
skill venv (`.venv`, Python 3.12 — mlx-whisper does not build on 3.14):

```bash
python3.12 -m venv ~/.claude/skills/recording-to-pdf/.venv
~/.claude/skills/recording-to-pdf/.venv/bin/pip install mlx-whisper python-docx python-pptx pillow opencv-python-headless
```

`bin/r2r` uses that venv automatically. Override with `R2R_PY=/path/to/python`.

## Pipeline

```bash
R=~/.claude/skills/recording-to-pdf/bin/r2r
$R fetch  <url|file> work/            # -> work/rec.mp4 + work/meta.json
$R asr    work/ --lang he             # -> transcript.json/.txt/_blocks.txt
$R slides work/ --flat 0.18           # -> work/frames/{raw,kept}/ + sheet_NN.jpg
# ... you read + write content.json ...
$R render work/ --content content.json --name MyTalk_HE
```

`$R all <url> work/ --lang he` runs the first three and stops where judgement
starts. `$R list <event-url>` enumerates every session on a Corrivium/AWS
Summit event site — that is how you batch a whole conference.

### Sources

| Source | Handling |
|---|---|
| YouTube | `yt-dlp`; chapters become a free agenda; **check `--list-subs` first**, real captions skip ASR |
| X (Twitter) post | `yt-dlp <post-url>` works without login (`/video/1` suffix optional). Reposts are usually clipped from a YouTube talk/interview and the caption is engagement bait — misattributed speakers, invented quotes. Take title, speaker and claims from the transcript + slides only; name the original event if the frames show it, else say it is unidentified |
| Zoom | needs `--cookies-from-browser chrome`; without it yt-dlp reports "no video formats" |
| AWS Summit / Corrivium | `fetch.py` resolves site → CMS `frontend.json` → MediaConvert HLS. No login needed for the VOD manifests even when the page is gated |
| Local file / direct `.m3u8` | passed straight through |

## Stage notes that matter

**Transcription.** `mlx-whisper` large-v3-turbo, ~12× realtime on an M1 Pro.
Hebrew (`--lang he`) uses ivrit.ai's fine-tune of the same model
(`mlx-community/ivrit-ai-whisper-large-v3-turbo-mlx`): on a real meeting it
fixed most garbled words and returned full punctuated sentences, at about the
same speed. It still misspells some names, so keep the roster prompt.
`R2R_MODEL=<hf repo>` overrides the choice.
Always pass `--lang`; auto-detect latches onto the wrong language when a talk
opens with English pre-show noise. `condition_on_previous_text=False` stops
repetition loops during silence. Read `transcript_blocks.txt` (90-second
timestamped blocks) in full — decisions are scattered and the long tail matters.

**Slides are the step that pays.** Scene detection at `--thresh 0.12` pulls one
frame per slide; dedupe by dhash removes the near-identical ones. A 25-minute
conference talk yields ~90 raw → ~55 unique in about 40 seconds. Then look at
`sheet_NN.jpg` — choosing slides is a visual job, do not skip it.

`slides.crop_all()` finds the slide rectangle inside stage furniture (the
conference production mix insets the deck) and crops to it; frames where it
finds nothing convincing pass through untouched, so the set stays whole.
For Zoom, `clean()` also paints over the camera PIP and burnt-in timestamp.

**Meetings are different: use `lib/screenshare.py`, not `r2r slides`.** In a
meeting the pictures that matter are shared screens, and they hide among faces,
avatars and app chrome. `r2r slides` is tuned for decks (big scene jumps) and
dedupes whole frames, so the chrome makes different screens look identical —
on 20 Oct 2026 that left 1 picture from an hour of screen-sharing. `screenshare.py`
finds the shared-content rectangle in each frame (not dark UI, not desktop
wallpaper, edge-dense; a skin-tone check rejects camera feeds), crops to it and
dedupes on the crop:
```bash
.venv/bin/python lib/screenshare.py frames <window_jpgs_dir> work/frames   # Mac window captures
.venv/bin/python lib/screenshare.py video  work/rec.mp4      work/frames --every 2
```
Result: `work/frames/kept/ss_NNN.jpg` (+ `.txt` with the source time) and
`sheet_NN.jpg`. Same day: DevOps 1 → 5 pictures, a Meetup 3 → 10.

**Browser webinars (Webex/Meet/Zoom web)** put the share in a ~600 px box on a black
letterbox; dark slides and terminals there look like UI, so one frame can't find them.
`screenshare.py` reuses a box seen in other frames when the ring around it is
unchanged, keeps the settled frame of each picture (≥ 2 samples at `--every 2`), dedupes on
text changes too (same-template slides, terminal outputs), and enlarges small crops 2×.
An AWS Webex webinar: 41 strips → 56 slides incl. every demo output. Demo results are the
most valuable pictures: use each one next to its explanation.

**Reconcile transcript against deck.** The slides carry facts the audio does
not, and ASR garbles domain terms and names. Verify every quote at its
timestamp before it goes in.

## Writing content.json

See `lib/schema.md`. **Meetings: first pick the meeting type in `lib/meeting-types.md`** (round, requests
sync, topic status, working session, decision meeting, or a custom layout), write with its structure, and run its
**review checklist** before every render. The structure below is the talk/lecture type. Structure that works:

1. About + how to read + a source-accuracy disclaimer (`callout`)
2. Executive summary — bullets with a bold claim, then the evidence
3. Background sections, each opening with its slide
4. The demo or worked example, step by step, with the outcome slide
5. Code/infrastructure section
6. What to take away + an open-questions table
7. Glossary

Rules: interleave images with the argument, never append them; every quote
verbatim (draft with `[m:ss]`, render strips them by default); when a deck is
supplied, every slide goes in as an image next to its section; give each image a descriptive caption rather than
repeating the heading; flag uncertain names instead of asserting them.

Pictures in meetings: aim for at least one per topic where a screen was shared
(typically 5–15 per hour). Never drop a useful frame because of a toolbar, a
name strip or a corner of something private — crop it. Leave a frame out only
when the content itself is an email header with addresses, a chat panel, a
participant list or a dialog box; for an email body, crop off the
From/To/CC block and keep the body.

**Long meetings (an hour or more, several presenters): cover everything.** The
length of the document scales with the meeting; a 90-minute kickoff with four demos
came out thin at 11 pages and right at 20 pages with 24 pictures.
- Don't trust `screenshare.py` alone. On that meeting it kept 44 frames yet missed
  whole demos (architecture diagrams, a live app, agent output, a PR, a metrics
  console). Also sample one frame every 20 s, make contact sheets, and pull every
  distinct screen at full resolution:
  `ffmpeg -i work/rec.mp4 -vf "fps=1/20,scale=480:-1" work/scan/s%04d.jpg`
- Give every presenter and every demo its own section, with the concrete things
  on screen: component names, the flow step by step, the numbers shown.
- For a roadmap deck, put each stage slide next to a table of its contents and
  what was said about it in the room.
- Add a participants table (name, role, in the room or remote), including
  outside companies helping the team.
- A shared room microphone hides who spoke: name a speaker only when the reply or
  the addressing makes it clear, otherwise write "from the room"; mark names you
  could not verify with "(?)".

## Meetings (work vs. not)

A recording is a **meeting** when it is a live call among colleagues (Zoom
meeting the user joined, a forwarded meeting invite, tiles of named
participants) rather than a published talk. For meetings add the `meeting`
object to content.json (see `lib/schema.md`).

**Classify `context` yourself, don't ask:**
- `work` (+ an `org` label) when the invite addresses, the Zoom host domain
  (`<company>.zoom.us`), branding in the frames or internal system names in the
  transcript point at the user's employer. Keep the list of those signals in your
  own private notes, not in this repo.
- `personal` for the user's own non-work calls; `public` is for talks (then omit
  `meeting` entirely).

**What a meeting record must capture** (another session reads it to know what
happened): a 2–3 sentence `summary`; `decisions` as short statements;
`actions` with one row per task and a named `owner` (use the participant's
name as it appears in Zoom; "לא נקבע" when nobody took it); `due` only if said;
`open_questions`. Who said what is often unclear in ASR — attribute only when
the transcript or tile makes it clear, otherwise leave the owner as said
("הצוות של מיכל").

**Status-round meetings** (e.g. a weekly team sync over a shared Jira board):
people report roughly in the order of the board's quick-filter buttons
(left→right, or reversed on another board). Read the filter bar from a frame
and use that order to attribute each update; the name the host calls out
("איתי, בוקר טוב") anchors it. **Attribute with the speaker timeline first:**
`.venv/bin/python lib/zoom_speakers.py <win_dir> work/transcript.json <audio start HH:MM:SS> work/attributed.txt`
OCRs the green active-speaker tile in every other window capture (macOS Vision)
and writes the transcript with `<<name>>` at each change — write the per-person
table from that. For a screen recording of the Zoom app instead (any OS; OCR is
macOS Vision or Windows.Media.Ocr):
`python lib/zoom_speakers.py video work/rec.mp4 work/transcript.json work/attributed.txt --self "<recorder's Zoom name>"`
reads the green-bordered tile (gallery / filmstrip during a share) or the big
tile's label (speaker view) every second; `--self` drops the recorder's own tile.
Re-run ASR with `initial_prompt` = participant names + domain
terms and `no_speech_threshold=0.9`; the default pass silently drops stretches.
When in doubt, check the Zoom frames at that moment: the active speaker's tile
has a green border (frame time = recording start + transcript offset). The person
called on is not always the one who answers. Ask the user who was absent before
attributing by board order. If you keep a roster of correct name spellings,
check it before writing names.

**Who said it — rules that catch the common mistakes:**
- Distrust the timeline when it flips speaker every few seconds, mid-sentence, with near-equal counts
  (a two-person call with both sharing came out 376/376). Attribute from content instead, and say so in
  the about callout.
- A name at the start of a turn ("Dana, Yossi?") is usually who is being
  *addressed*, not who speaks. Take the speaker from the timeline/green tile.
- First-person statements ("I'm on vacation Sunday–Monday", "I'll send it",
  "my team") belong to the person actually speaking — never to the name
  mentioned just before.
- `<<Name?>>` (with `?`) is a guess carried over from the last seen tile.
  Check the frames at that offset before attributing anything personal
  (absence, ownership, an opinion) to that person.
- The user who recorded the meeting is a participant too; their own updates
  get attributed to them like anyone else's.
  Their own tile is often missing from the strip (self-view hidden), so when
  they talk there is no green tile and the timeline shows the previous speaker
  with `?`. A `?` run that answers a question put to someone else is often the user.

**People file (private).** A people file says who is who: canonical full name, Zoom display name,
English spelling, `gender`, nicknames/ASR misspellings (`aka`), team, role and
what they work on. Format: `examples/people.example.md`. It holds real
colleagues' details, so keep it **outside any repo** and point
`R2R_PEOPLE` at it (`export R2R_PEOPLE=~/path/to/PEOPLE.md`). Then:
- `r2r asr` passes every name + `aka` as whisper's `initial_prompt`;
- `zoom_speakers.py` maps OCR'd tile names to the canonical name.

When writing, read your private people file and use it:
- **Gender** drives Hebrew verb/adjective agreement (סיפר/סיפרה, הציע/הציעה).
  Never infer gender from a name; if it's `?` or the person isn't listed,
  phrase neutrally ("לדברי X", "X: ...").
- **Role / works on** resolve who an update or topic belongs to when ASR is
  unclear (the portal migration update is Yossi's, not whoever was called).
- **Spelling**: write the canonical name, not the ASR's version.
- **Full names, always**: write every person by full name from the people file
  (first + last) — in summary, body, quote `by`, action owners. A role may follow the
  name, never replace it ("the organiser", "the security rep" alone are wrong). Unsure
  who said it → name the two likely people, not a role. In Zoom speaker view the active
  speaker's name is on the main tile (bottom-left): OCR it every ~5 s from the video to
  attribute when there's no green-tile timeline.
- **No shared screen?** Don't pad with camera frames. Make 1–2 explanatory visuals
  (an HTML diagram of the flow/decision rendered with headless Chrome, RTL for Hebrew)
  plus `table` blocks, and say in the about callout that no screen was shared.
  Image files go in `work/frames/kept/`; render silently skips missing ones, so
  check its output for "missing image" and `pdfimages -list` before sending.

**Context file (private, optional).** Next to the people file you can keep a
context file for a recurring meeting: a glossary of internal systems and terms
(with the ASR's usual misspellings), the running topics with owner and status,
and key dates. Read it before writing; it fixes names of systems, items and
numbers the transcript garbles. The meeting wins when they conflict. To keep it
current, put proposed changes in `meeting.context_updates` (strings, or
`{item, old, new, date, source}`); `render` copies them to `record.json` and
`context_updates.md` so a later session can apply them. Keep it outside any repo.

**Render with an index:**
```bash
$R render work/ --content content.json --name NAME --index reviews/INDEX.md
```
This writes `work/out/record.json` + `record.md` next to the PDF and upserts
one row in `INDEX.md` (date · context · title · #actions · record path), so
other sessions can find what was decided.

Meeting recordings and reviews are private material: keep them outside any
public repo, and don't send them anywhere the user didn't name.

## Recording a live Zoom on a Mac

If you also run an unattended cloud recorder, queue important meetings there too: a second, independent
recording is the best guard against a lost one. The Mac recording below can bridge the first minutes.

Once the user is in the meeting, one command does everything below:

```bash
lib/zoom_record.sh start [--lang he]   # new ~/Documents/r2r-work/zoom-YYYYMMDD-HHMM: Zoom track + mic track + window frames + silent-Zoom alarm, check at 35 s
lib/zoom_record.sh check               # health check of the latest recording
lib/zoom_record.sh stop                # stop everything, write zoom.wav / mic.wav / audio.wav (runs by itself at meeting end)
```

**Two tracks, no OBS** (the default: an OBS recording once held only the user's mic, with nobody noticing):
`lib/zoom_audio.swift` (built once into `.build/zoom_audio`) records the Zoom app's own audio, i.e. the
**others**, with ScreenCaptureKit to `zoom.f32` (raw mono float32, 48 kHz). ffmpeg records the default mic,
i.e. **you**, to `mic.aac` (ADTS). Both files grow on disk, so `check` can read them mid-meeting and a crash
loses nothing. Kept apart, your own voice can never make a dead Zoom track look healthy. `zoom_audio`
pads gaps with silence, and ffmpeg stamps the mic by wall clock, so both keep time. `tracks.txt` holds their
start times. `stop` writes `zoom.wav` (others), `mic.wav` (you) and `audio.wav` (both, aligned, 16 kHz) for
`r2r asr`. Transcribe `zoom.wav` alone when you need to know who else was heard. `start` first kills recorders
left over from an earlier meeting: a stale one keeps the capture, and the new recorder then writes nothing.
On speakers use `--no-mic`: the mic also hears Zoom, so everyone else would be recorded twice.
`--obs` adds the old OBS recording (Zoom audio + mic + Zoom video in one mp4) next to the two tracks.
Use it only when asked: OBS has crashed at launch and has lost the other side before.

**Silent-Zoom alarm** (`zoom_record.sh watch`, started by `start`). Every 30 s it measures the last 60 s
of the Zoom track (`lib/zoom_level.py`) and OCRs the newest window frame. It alarms when:
- the Zoom track was silent for a whole minute (peak < −50 dB), or
- the track stopped growing (recorder stuck), or
- Zoom shows "Join audio" / "Connecting to audio".

An alarm is a macOS notification plus one email to `R2R_ALERT_TO` (comma-separated, set in
`~/.config/r2r/alert.env`, outside any repo), and again after 10 min of silence. The mail says when the mic is picking the user up
(only one side is recorded) and when Zoom shows "Personalized audio: on". `alerts.log` and `watch.log` sit
in the folder. Tests: `tests/test_zoom_record.py` (fake recorders, no mail).

**Display must be awake:** with the display asleep ScreenCaptureKit lists no displays and records nothing
(screen locked, display off). `start` keeps the display awake (`caffeinate -d -i`) while the Zoom
recorder runs. `zoom_audio` wakes it and retries if needed, and restarts its stream if macOS stops it.
A locked screen is fine.

It refuses to start without a meeting: no `CptHost`/`aomhost` process and no meeting window. An idle Zoom
app (no meeting) keeps a hidden 1728×1084 "Zoom" window and the floating-video window, so
`zoom_window.swift` counts those only while they are on screen. Counting them always meant
recordings never stopped by themselves while Zoom stayed open (one ran 15 h). `check` prints OK/FAIL for:
- frames;
- the recorders;
- the alarm loop;
- "Join audio" / "Personalized audio" on screen;
- the **Zoom track only** ("others"), with what Whisper heard in its last 30 s.

- **Verify by transcribing, not by volume:** silence comes back as "Thank you." or gibberish; good
  meeting audio sits around −22 dB mean. A Zoom track at −91 dB is digital silence: Zoom plays nothing.
- Picture: capture the **Zoom Meeting window**, not the screen, so the user can
  keep working — `screencapture -x -o -l<windowid> -t jpg` every 3 s, window id
  from `CGWindowListCopyWindowInfo` (owner `zoom.us`, name "Zoom Meeting",
  layer 0, or layer 3 while the user shares their own screen), re-resolved every minute — `lib/zoom_wincap.sh <scratch> <rec_dir>`
  with `lib/zoom_window.swift` does exactly this. Works while covered; fails only if
  minimised. Feed those JPEGs to `lib/screenshare.py frames` (see above), not
  `r2r slides`.
- End trigger: Zoom's meeting processes `CptHost` / `aomhost` (neither runs while Zoom sits idle), else
  `MEETING 0` from `zoom_window.swift` twice in a row, about a minute apart (one odd window list must not
  end the recording). Then `zoom_wincap.sh` runs `stop`. Never use System Events window lists:
  Accessibility can be revoked mid-meeting.
- `<rec_dir>/wincap.log` records every window switch and failed capture. Zoom keeps unnamed windows parked
  off-display and titles the meeting window just "Zoom" while viewing a share, so a picker that ignores
  either one captures nothing. Don't filter the capture on `kCGWindowIsOnscreen`: it is false for a
  full-screen meeting on another Space, which `screencapture -l` still captures.
- OBS traps (only with `--obs`): a quit leaves a crash sentinel → next launch blocks on a dialog; `start`
  deletes `~/Library/Application Support/obs-studio/.sentinel` first. Edit the scene JSON only with OBS
  closed (it overwrites on exit).

## Recording a live Zoom on Windows

`lib/zoom_live.py` needs no admin rights, OBS or extra drivers:

```bash
python lib/zoom_live.py start <work> [--every 2]   # stops by itself when the meeting window is gone
python lib/zoom_live.py status <work>
python lib/zoom_live.py stop <work>                # or create <work>\STOP
```

Audio is WASAPI loopback of the default playback device (everyone but the user's own
mic); pictures are the Zoom meeting window via PrintWindow (works while covered, not
while minimised), or the primary screen while the user shares. It writes `rec.mp4`
(audio only) for `r2r asr` and `win/*.jpg` for `screenshare.py frames`. Without
LibreOffice, `render` converts the DOCX to PDF with Word instead.

## Hebrew / RTL

`lib/builder.py` handles three separate Word bugs that LibreOffice hides:
element order inside `w:pPr`, complex-script properties (`w:szCs`/`w:bCs`),
and `w:jc` being logical inside a bidi paragraph (emit none). Verify in Word or
Pages, not only in a LibreOffice preview. Pages default to A4.

## Verify

```bash
pdftoppm -jpeg -r 50 out/NAME.pdf /tmp/p && \
  .venv/bin/python -c "import sys;sys.path.insert(0,'lib');import slides,glob;\
  slides.sheet(sorted(glob.glob('/tmp/p-*.jpg')),'/tmp/sheet.jpg',cols=4,tw=420)"
```

Then look at every page. Watch for: blank pages after an explicit `pagebreak`
that followed a full page, images that swallow a page, orphaned headings.

## Cost

25-minute talk on an M1 Pro: fetch ~30 s, ASR ~2 min, slides ~40 s, render
~10 s. The writing is the real work.
