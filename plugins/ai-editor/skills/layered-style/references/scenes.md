# The two layout files

## words.txt

Every spoken word, in order, one group of words a line. The build stops at the first word that is missing or wrong.

```
# a comment
l Even if you think that / your interview went / *exceptionally / _well
c +nothing / that you can do
```

- `l`, `r`, `c`: left, right or centred.
- ` / ` starts a new line of type.
- `*` big, `_` italic, `+` huge behind the head, nothing = small. A mark covers its whole line.
- A long line shrinks to fit, so keep big lines to one or two words, small ones to about 25 letters.

## scenes.json

Times are what is said: `"write down"`, `"offers#2"` (the second time it is said), seconds, or
`{"on": "offers", "shift": -0.3}`. An `until` is looked for after its `at`.

```json
{"title": {"lines": ["Do this after an", "NHS interview"], "until": "apply"},
 "sound": "media/mix.wav",
 "room": [0.78, 0.70, 0.66], "zoom": 0.065, "chair": [690, 866, 936, 1100],
 "clear": [{"from": "had I stopped", "to": "part of managing"}, {"from": "once you've finished"}],
 "scenes": [], "cutaways": []}
```

| key | what |
|---|---|
| `title` | an italic line over a big line, above the head, from the first frame |
| `sound` | a file in the edit; empty = the cut's own sound |
| `room` | how much blue, green and red light the room keeps. 1 = untouched |
| `zoom` | the punch-in at every other cut. 0 = none |
| `chair` | full-size pixels x0,y0,x1,y1 of a chair back beside the neck that the cut-out keeps by mistake |
| `clear` | parts with no pictures. No `to` = to the end |
| `cutaways` | full-frame clips under the words: `{"src": "layers/collage/x.mp4", "at": ..., "until": ...}` |

### Scenes

Every scene has `kind`, `at` and `until`. A single picture also takes `slot` (`top`, `left`, `right`), or `x`, `y`, `w`, `rot`,
and `from` / `to` (`below`, `above`, `left`, `right`).

| kind | adds |
|---|---|
| `picture` | `src`: a name from the graphics bank |
| `form` | `text`: heading; `mark`: when a line is highlighted |
| `number` | `text`: one large number on paper |
| `calendar` | `text`: the day; `label` |
| `sign` | `text`: one glowing sign such as ≠ or ? |
| `checklist` | `text`: heading; `items`; `fill`: when ticking starts. An item can be `{"text", "at"}` |
| `notebook` | the same, written by hand |
| `door` | `src`; `open`: when it opens; `inside`: the bank picture behind it |
| `bars` | `labels`: two; `levels`: `[{"on": "someone", "left": 0.6, "right": 0.4}]`, 0 to 1 |
| `fan` | 3 or 5 `items` in an arc round the head, each one of the kinds above without its own times |

## Fonts

They live in the user's `graphics-bank/fonts/`, not in this plugin: Clash Display and Cabinet Grotesk are free to use in videos
but may not be passed on (Fontshare's ITF Free Font License). Ask before downloading, then save as woff2 with these names:

| file | from |
|---|---|
| `ClashDisplay-700.woff2` | fontshare.com, Clash Display Bold |
| `CabinetGrotesk-500.woff2`, `CabinetGrotesk-800.woff2` | fontshare.com, Cabinet Grotesk Medium and Extrabold |
| `InstrumentSerif-Italic.woff2` | fonts.google.com, Instrument Serif Italic |
| `CaveatBrush.woff2` | fonts.google.com, Caveat Brush |
