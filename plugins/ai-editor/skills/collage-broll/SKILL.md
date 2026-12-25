---
name: collage-broll
description: Makes paper-collage b-roll for a video. Turns one spoken line into a visual metaphor built from black and white halftone cut-outs and coloured paper on a flat ground, whose pieces slide in and assemble by hand like stop motion, as a silent vertical 5 second clip to lay over the voice. Works on this computer for free, from the user's graphics bank. The user approves the idea, then the still, then the clip. Use when the user says "collage b-roll", "paper collage", "halftone b-roll", "stop motion b-roll", "make b-roll for this line" or "illustrate this sentence". Not for pictures behind the speaker's head (layered-style), not for copying a reel onto the user's own footage (broll-reel), and not for charts or interface animations (motion).
license: MIT
compatibility: Python 3.9+, ffmpeg, Node 20+ and the motion tools the setup skill installs. Uses layered-style's scripts and the graphics bank, so it runs from the full ai-editor plugin folder. No key and no upload.
---

# Collage b-roll

Paths: `${CLAUDE_SKILL_DIR}` means the folder containing this SKILL.md, and `${CLAUDE_PLUGIN_ROOT}` the plugin folder two levels above it.

Read `${CLAUDE_PLUGIN_ROOT}/PRINCIPLES.md` first: the rules every video follows.

Every question to the user goes in the question box: call the AskUserQuestion tool (2-4 options, the recommended one first). Only in an agent without that tool, ask numbered questions in text.

`RUN="${CLAUDE_PLUGIN_ROOT}/lib/ai_editor/run.py"`, `C="${CLAUDE_SKILL_DIR}/scripts/collage.py"`,
`B="${CLAUDE_PLUGIN_ROOT}/skills/layered-style/scripts/bank.py"`. Run with `python3` on Mac and Linux, `py` on Windows.

The method (metaphor, still, then motion, with an approval at each) comes from gbro-collage-broll, credited in
THIRD_PARTY_NOTICES.md. That one paints stills and video with paid models; this one builds them from real cut-outs.

## 1. The idea

Pick the line that carries an idea, not a fact on its own: two or three clips in a 3 minute video. For each, offer 2 or 3
metaphors, one sentence each, and ask which. A good one:

- is one situation with something happening in it: "an empty chair waits under a giant clock while the letter slides away"
- can be read in a second with the sound off
- takes 3 to 8 pieces, and does not just show the noun that was said
- holds no text, logo or real person's face

## 2. The still

`python3 "$RUN" "$B" list` shows the pictures there are; add missing ones the way layered-style section 5 says. Write
`EDIT/layers/collage/<id>.json` (the format is at the top of `collage.py`), then:

```bash
python3 "$RUN" "$C" still EDIT/layers/collage/<id>.json
```

- **Ground:** one flat strong colour (deep green, ink blue, brick, mustard). Another colour for each clip.
- **Subjects:** `halftone`, large, overlapping each other. One piece may stay in `colour`: the thing the line is about.
- **Card:** one or two flat shapes behind them, in one or two colours that fight the ground a little.
- **Room:** the spoken words sit at y 1185 to 1610 when the clip runs in layered-style. Nothing important there.
- Look at it at phone size, fix it, then show the user the still and ask.

## 3. The clip

Order the pieces as the thought builds: place, subject, then what happens to it. Start on empty paper, spread the
landings over 2 to 3 seconds, use `then` for the one move that makes the point, and hold the end.

```bash
python3 "$RUN" "$C" render EDIT/layers/collage/<id>.json     # the clip and a sheet of it
```

Give it the length of the line it covers (`seconds`, 3 to 10) and the edit's own `fps`. Show it, and ask again.

## 4. Into the edit

- **layered-style:** a `cutaways` entry in `scenes.json`, from the first word of the line to the word after it.
- **style-edit:** a full-frame visual at that beat.

The voice carries on underneath, so come back to the speaker's face within 5 seconds or so.
