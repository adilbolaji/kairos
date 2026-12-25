---
name: layered-style
description: Edits an approved vertical cut in the layered style, where the room is dimmed, paper cut-out pictures and huge words sit behind the speaker's head, and every spoken word is set in mixed big, italic and small type that moves round the lower frame and glows as it is said. Keeps the graphics bank, a folder of cut-out pictures with their source and licence that every video draws from. Use when the user says "layered style", "style A", "graphics behind my head", "put the pictures behind me", "big words behind me", "the style from the NHS interview video", "add this to my graphics bank" or "find graphics for this", or when their saved style names it. Not for cutting a raw take (cut), not for captions with cards in a creator's style (style-edit), not for full-frame collage clips (collage-broll), and not for other openings of a finished reel (trial-reels).
license: MIT
compatibility: Python 3.9+, ffmpeg, Node 20+ and the motion tools the setup skill installs. Vertical 1080x1920 cuts. Runs from the full ai-editor plugin folder. Rendering is local and free; finding pictures needs internet.
---

# Layered style

Paths: `${CLAUDE_SKILL_DIR}` means the folder containing this SKILL.md, and `${CLAUDE_PLUGIN_ROOT}` the plugin folder two levels above it.

Read `${CLAUDE_PLUGIN_ROOT}/PRINCIPLES.md` first: the rules every video follows (asking, looking real, story, privacy, cost).

Every question to the user goes in the question box: call the AskUserQuestion tool (2-4 options, the recommended one first). Only in an agent without that tool, ask numbered questions in text.

`RUN="${CLAUDE_PLUGIN_ROOT}/lib/ai_editor/run.py"`, `S="${CLAUDE_SKILL_DIR}/scripts"`, `EDIT` the edit's folder.
Run with `python3` on Mac and Linux, `py` on Windows. `cutout.py`, `props.py` and `frames.mjs` are run by `layers.py`.

## 1. Start from an approved cut

`EDIT` holds the cut (`footage.mp4` at 1080x1920, else `cut.mp4`) and its words (`captions.json`, else `words.json`).
A 9:16 cut at another size is resized by `start`; the cut itself is never changed. Correct names and mishearings in the words first: the type on screen comes from them.

```bash
python3 "$RUN" "$S/layers.py" start EDIT
```

This writes `EDIT/layers/words.txt`, a first type layout, and an empty `EDIT/layers/scenes.json`. Formats and every kind
of picture: `references/scenes.md`.

## 2. Set the type

Go through `words.txt` line by line. The draft picks big words by length; you pick them by meaning.

- Big (`*`) or italic (`_`) is the word the sentence turns on: the claim, the number, the contrast. Never "about" or "really".
- One strong word a group, and some groups with none. If every line shouts, nothing does.
- Behind the head (`+`) is for one or two short words at the turning points, three or four in a whole video, never while a picture is up.
- Sides change from group to group, with a centred line now and then.

## 3. Choose the pictures

Pick 6 to 12 moments in 3 minutes, each showing the thing being said (the clock on "the hours", doors on "the job I wanted").

- A picture has to add something: how many, which one, what changed. A decoration on every noun is what the user cut out.
- **Leave personal stories and the closing lesson without pictures.** Put them in `clear`; the build refuses a picture there.
- Not the same kind twice running. A row of five once or twice a video.
- Pictures come from the graphics bank (section 5). Look there before finding new ones.

```bash
python3 "$RUN" "$S/layers.py" build EDIT     # every word present and in order, every picture's timing, nothing in a clear part
```

**Sound:** ask which music, or none, following the saved taste. Then level it: 20 under the voice is the quiet end that
suits talking to camera.

```bash
python3 "$RUN" "$S/layers.py" mix EDIT MUSIC --under 20     # no MUSIC: only the voice is levelled
```

## 4. Look, draft, finish

```bash
python3 "$RUN" "$S/layers.py" sheet EDIT            # cuts the speaker out (minutes, once per cut), then a still of every scene
python3 "$RUN" "$S/layers.py" render EDIT --draft   # half size, for the user
python3 "$RUN" "$S/layers.py" render EDIT           # full size, after they approve
python3 "$RUN" "$S/layers.py" tidy EDIT             # frees several GB once they are happy
```

Run the renders in the background. A stopped one carries on where it was. Never run two at once: the parts
already use most of a 16 GB laptop's memory.

On the sheet, check: no picture over the face, hair edges clean, no chair or room stuck to the neck (set `chair`), type clear of
the face, the room still looks like the user's room (raise `room` towards 1 if it is gloomy). Fix, then sheet those seconds
again: `sheet EDIT 12.5,40`. The render ends with its own checks; a FAIL is fixed before the user sees the video.

Show the draft on the review page (`python3 "${CLAUDE_PLUGIN_ROOT}/lib/ai_editor/review.py" EDIT ...`, as style-edit step 8 does)
and ask for notes. A note about the style itself goes to the taste skill.

## 5. The graphics bank

`graphics-bank/` in the user's library, shared by every video.

```bash
python3 "$RUN" "$S/bank.py" list
python3 "$RUN" "$S/bank.py" find "old telephone"       # several words at once are fine; public domain only, with a sheet
python3 "$RUN" "$S/bank.py" add PICTURE old-telephone --how white --source URL --licence "cc0 1.0"
python3 "$RUN" "$S/bank.py" sheet
```

- `find` looks first in 4,600 public domain dictionary engravings, black on white and all in one style: search one plain noun
  ("hourglass"), add with `--how white`, and use `--box` to leave printed labels out.
- Drawings, old objects and modern photos all belong in the bank. Which one a video uses is the user's choice: ask, or follow
  what they picked last. Never leave a kind out on taste alone; show it and let them say.
- Only free for commercial use, with its page and licence. The script refuses the rest. A CC BY picture needs a credit in the caption.
- The user's own photo beats all of these: `--source own --licence own`.
- Look at the cut-out before using it: `object` can lose thin parts. Try `rect` or a tighter `--box`.

## 6. Extras, only when chosen

- **Collage clips:** offer 2 or 3 lines that suit the collage-broll skill. None is a normal answer.
- **Trial versions:** the trial-reels skill's section 3b, from the same `EDIT`.

## Learned rules

Notes on this style's videos land here.
