#!/usr/bin/env python3
"""The layered style: room (dimmed) > pictures and huge words > the speaker > the spoken words, big and small.

    run.py layers.py start EDIT                 layers/words.txt (a first type layout) and layers/scenes.json
    run.py layers.py build EDIT                 check both files against the transcript, write back.html and front.html
    run.py layers.py mix EDIT [music] [--under 20]    level the voice, set music that far below it, use the result
    run.py layers.py matte EDIT                 cut the speaker out (once per cut; about 0.1 s a frame)
    run.py layers.py sheet EDIT [t,t,... | auto]    a contact sheet at those seconds, before any render
    run.py layers.py render EDIT [--draft] [--to FILE]    the video; --draft is half size and quick
    run.py layers.py check EDIT FILE            length, loudness, black or frozen stretches, picture against sound
    run.py layers.py demo                       self-check, no video needed

EDIT holds footage.mp4 or cut.mp4 (1080x1920) and captions.json or words.json. File formats: references/scenes.md.
A stopped render carries on where it was: finished frames and parts are kept until the layout changes.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bank  # noqa: E402
import props  # noqa: E402

W, H = 1080, 1920
CREAM, GLOW, INK = "#FBF7EE", "#8CF5E0", "#14263D"
SIZE = {"small": 74, "big": 236, "accent": 150}
ROOM = [.78, .70, .66]      # blue, green, red: how much of the room's light stays
JOBS = 2                    # video parts at once: four ran a 16 GB laptop out of memory
PART = 700                  # frames in one part
norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower().replace("&", "and"))


def run(cmd, **k):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, encoding="utf-8", errors="replace", **k)
    if r.returncode:
        sys.exit(f"ERROR: {Path(str(cmd[0])).name}: {(r.stderr or r.stdout).strip()[-800:]}")
    return r.stdout


def load(edit):
    """The edit as this style needs it: footage, frame rate, frame count, spoken words, and the frames cuts land on."""
    edit = Path(edit).resolve()
    video = next((edit / v for v in ("footage.mp4", "cut.mp4") if (edit / v).exists()), None)
    words = next((edit / v for v in ("captions.json", "words.json") if (edit / v).exists()), None)
    if not video or not words:
        sys.exit(f"ERROR: {edit} needs the cut (cut.mp4) and its words (words.json): run the cut skill first")
    i = json.loads(run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                        "stream=width,height,r_frame_rate,nb_read_packets", "-of", "json", video]))["streams"][0]
    if (i["width"], i["height"]) != (W, H):
        sys.exit(f"ERROR: {video.name} is {i['width']}x{i['height']}; this style is 1080x1920. Make footage.mp4 at that size first")
    ws = json.loads(words.read_text(encoding="utf-8"))
    ws = [w for w in (ws["words"] if isinstance(ws, dict) else ws) if w.get("type", "word") == "word" and norm(w["text"])]
    fps, n = Fraction(i["r_frame_rate"]), int(i["nb_read_packets"])
    cuts = [0]
    try:
        for a, b in json.loads((edit / "report.json").read_text(encoding="utf-8"))["frames"]:
            cuts.append(cuts[-1] + b - a)
    except (OSError, ValueError, KeyError, TypeError):
        pass
    cuts = [c for c in cuts if c < n] if abs(cuts[-1] - n) <= 3 else [0]
    return {"edit": edit, "dir": edit / "layers", "video": video, "words": ws, "fps": fps, "n": n, "dur": n / float(fps), "cuts": cuts}


def when(ws, spec, after=0.0):
    """Seconds of "a phrase", "word#2" (the second time it is said), or a number; {"on": ..., "shift": s} moves it."""
    if isinstance(spec, dict):
        return when(ws, spec["on"], after) + float(spec.get("shift", 0))
    if isinstance(spec, (int, float)):
        return float(spec)
    text, _, nth = str(spec).partition("#")
    want, seen = [norm(w) for w in text.split() if norm(w)], 0
    for i in range(len(ws) - len(want) + 1):
        if ws[i]["start"] >= after - 1e-6 and [norm(w["text"]) for w in ws[i:i + len(want)]] == want:
            seen += 1
            if seen == int(nth or 1):
                return ws[i]["start"]
    raise ValueError(f"\"{spec}\" is not said" + (f" after {after:.1f} s" if after else ""))


# ---------- words.txt ----------
MARK = {"*": "big", "_": "accent", "+": "back"}


def parse(text):
    """[(side, [(words, face)])]: one group a line, `l|r|c` then lines split by " / "; * big, _ italic, + behind the head."""
    out = []
    for k, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line[0] == "#":
            continue
        if line[0] not in "lrc" or line[1:2] != " ":
            raise ValueError(f"words.txt line {k}: starts with l, r or c, then a space")
        ls = []
        for p in line[2:].split(" / "):
            p = p.strip()
            face = MARK.get(p[:1], "small")
            ls.append((p[1:].strip() if face != "small" else p, face))
        out.append((line[0], ls))
    return out


def groups(ws, layout, dur):
    """The layout laid over the transcript: every spoken word once, in order, with each group's start and end."""
    i, out = 0, []
    for side, ls in layout:
        t0, lines = ws[i]["start"] if i < len(ws) else dur, []
        for text, face in ls:
            idx = []
            for w in text.split():
                if not norm(w):
                    continue
                if i >= len(ws) or norm(ws[i]["text"]) != norm(w):
                    said = " ".join(x["text"] for x in ws[max(0, i - 3):i + 4])
                    raise ValueError(f"words.txt has \"{w}\" where the video says \"{ws[i]['text'] if i < len(ws) else '(the end)'}\" (near: {said})")
                idx.append(i)
                i += 1
            lines.append((face, idx))
        t1 = min(ws[i]["start"] - .05, ws[i - 1]["end"] + 1.2) if i < len(ws) else dur
        out.append({"side": side, "t0": t0, "t1": t1, "lines": lines})
    if i < len(ws):
        raise ValueError(f"words.txt stops before \"{' '.join(w['text'] for w in ws[i:i + 5])}\"")
    return out


SMALL = set("a an the and or but so to of in on at for from with that this is are was were be been it i you your my we they he she as if then than "
            "do did have has had will would can could not just very really about which what when who how there".split())


def draft(ws):
    """A first layout: groups of up to 8 words, sides alternating, the strongest word of every other group big."""
    gs, g = [], []
    for k, w in enumerate(ws):
        g.append(w["text"])
        gap = ws[k + 1]["start"] - w["end"] if k + 1 < len(ws) else 9
        if len(g) >= 8 or gap > .45 or re.search(r"[.!?]$", w["text"]) or (len(g) >= 4 and re.search(r"[,;:]$", w["text"])):
            gs.append(g)
            g = []
    out = ["# every spoken word, in order. One group a line: l, r or c, then lines split by \" / \".",
           "# *word big, _words italic, +word huge behind the head, plain = small"]
    for k, g in enumerate(gs):
        best = max(range(len(g)), key=lambda i: (norm(g[i]) not in SMALL, len(norm(g[i]))))
        if len(g) < 3 or k % 2 or norm(g[best]) in SMALL:
            half = len(g) if len(g) < 5 else len(g) // 2
            ls = [" ".join(g[:half]), " ".join(g[half:])]
        else:
            ls = [" ".join(g[:best]), ("*" if k % 4 == 0 else "_") + g[best], " ".join(g[best + 1:])]
        out.append("lr"[k % 2] + " " + " / ".join(x for x in ls if x))
    return "\n".join(out) + "\n"


# ---------- the two pages ----------
def measure(font, text):
    from PIL import ImageFont
    return ImageFont.truetype(str(font), 200).getlength(text) / 200


def type_html(ed, gs, fonts):
    """(html, js) per layer of every spoken word: hidden until said, glowing while said, cream after."""
    ws, h, js = ed["words"], {"back": "", "front": ""}, {"back": "", "front": ""}
    behind, k = [], 0

    def block(gid, layer, t1, pos, lines):
        nonlocal k
        o = ""
        for face, size, idx in lines:
            o += f'<div class="ln {face}" style="font-size:{size}px;line-height:{round(size * .98)}px">'
            for q in idx:
                k += 1
                w, nxt = ws[q], ws[q + 1]["start"] if q + 1 < len(ws) else 9e9
                a = max(0, w["start"] - .06)
                e = max(min(w["end"] + .05, nxt), a + .16)
                first = a < 1e-6
                js[layer] += (f'tl.set("#w{k}",{{opacity:1}},0);' if first else
                              f'tl.fromTo("#w{k}",{{opacity:0,y:{round(size * .22)},scale:.92}},{{opacity:1,y:0,scale:1,duration:.2,ease:"power3.out",immediateRender:false}},{a:.3f});')
                js[layer] += (f'tl.set("#w{k}",{{color:"{GLOW}",textShadow:"0 0 {round(8 + size * .1)}px rgba(47,230,200,.85),0 4px 14px rgba(8,16,30,.55)"}},{a:.3f});'
                              f'tl.to("#w{k}",{{color:"{CREAM}",textShadow:"0 0 0px rgba(47,230,200,0),0 4px 14px rgba(8,16,30,.55)",duration:.18}},{e:.3f});\n')
                o += f'<span class="w" id="w{k}"{" style=opacity:1" if first else ""}>{props.esc(w["text"])}</span> '
            o += "</div>"
        h[layer] += f'<div class="g" id="{gid}" style="{pos}">{o}</div>'
        if t1 < ed["dur"] - .3:
            js[layer] += f'tl.to("#{gid}",{{opacity:0,y:-26,duration:.13,ease:"power2.in"}},{t1 - .13:.3f});tl.set("#{gid}",{{visibility:"hidden"}},{t1:.3f});\n'

    place = {"l": "left:70px;text-align:left", "r": "right:130px;text-align:right", "c": "left:0;width:1080px;text-align:center"}
    for n, g in enumerate(gs):
        front = []
        for face, idx in g["lines"]:
            text = " ".join(ws[q]["text"] for q in idx)
            if face == "back":
                size = min(330, int(1000 / measure(fonts["big"], text)))
                block(f"b{n}", "back", g["t1"] + .5, f"top:{round(455 - size * .93)}px;{place['c']}", [("big", size, idx)])
                behind.append((g["t0"], g["t1"] + .5))
            else:
                front.append([face, min(SIZE[face], int(880 / measure(fonts[face], text))), idx])
        tall = sum(s for _, s, _ in front)
        if front:
            z = min(1, 425 / tall)
            front = [(f, int(s * z), i) for f, s, i in front]
            block(f"g{n}", "front", g["t1"], f"top:{round(1185 + max(0, 330 - tall * z) * .35)}px;{place[g['side']]}", front)
    return h, js, behind


def build(ed, quiet=False):
    d, b = ed["dir"], bank.root()
    fonts = {k: b / "fonts" / f"{f}.woff2" for k, f in bank.FONTS.items()}
    gone = [str(f) for f in fonts.values() if not f.exists()]
    if gone:
        sys.exit("ERROR: the style's fonts are missing: " + ", ".join(gone) + ". references/scenes.md, Fonts, says where they come from")
    sc = json.loads((d / "scenes.json").read_text(encoding="utf-8"))
    try:
        gs = groups(ed["words"], parse((d / "words.txt").read_text(encoding="utf-8")), ed["dur"])
        ph, pjs, spans, used = props.scenes(sc, ed, when, b)
    except ValueError as e:
        sys.exit(f"ERROR: {e}")
    lost = [c["src"] for c in sc.get("cutaways", []) if not (ed["edit"] / c["src"]).exists()]
    if lost:
        sys.exit("ERROR: scenes.json, cutaways: no such clip in the edit: " + ", ".join(lost))
    h, js, behind = type_html(ed, gs, fonts)
    a = d / "assets"
    a.mkdir(exist_ok=True)
    gsap = Path(os.environ.get("AI_EDITOR_HOME", "").strip() or Path.home() / ".ai-video-editor") / "motion/node_modules/gsap/dist/gsap.min.js"
    if not gsap.exists():
        sys.exit("ERROR: the motion tools are not installed: run the setup skill's setup.py motion")
    for f in [gsap, *fonts.values(), *used]:
        shutil.copy(f, a / f.name)
    face = "".join(f"@font-face{{font-family:{k};src:url(assets/{f.name})}}" for k, f in fonts.items())
    for layer, body, code in (("back", ph + h["back"], pjs + js["back"]), ("front", h["front"], js["front"])):
        (d / f"{layer}.html").write_text(props.PAGE % (face, props.CSS, body, code, ed["dur"] - .01), encoding="utf-8")
    spans = sorted(spans + behind)
    (d / "back.spans.json").write_text(json.dumps(spans), encoding="utf-8")
    if not quiet:
        lull = [x for x in zip([0, *[s[1] for s in spans]], [*[s[0] for s in spans], ed["dur"]]) if x[1] - x[0] > 12]
        print(f"ok: {len(gs)} groups of words, {len(ed['words'])} words, {len(sc.get('scenes', []))} scenes"
              + ("; no picture " + ", ".join(f"{a:.0f}-{b:.0f} s" for a, b in lull) if lull else ""))
    return sc


# ---------- frames and parts ----------
def capture(ed, layer, frames, scale):
    """PNG frames of a layer, three browsers at once. A changed page throws its old frames away."""
    d = ed["dir"]
    page, out = d / f"{layer}.html", d / "frames" / f"{layer}-{scale:g}"
    key = hashlib.sha1(page.read_bytes()).hexdigest()
    if (out / "key").exists() and (out / "key").read_text(encoding="utf-8") != key:
        shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "key").write_text(key, encoding="utf-8")
    todo = [f for f in frames if not (out / f"{f:06d}.png").exists()]
    step = max(1, -(-len(todo) // 3))
    fps = f"{ed['fps'].numerator}/{ed['fps'].denominator}"
    # a command line holds a few thousand numbers at most, so long lists go in blocks
    blocks = [todo[i:i + min(step, 1200)] for i in range(0, len(todo), min(step, 1200))]
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(lambda b: run(["node", HERE / "frames.mjs", page, out, fps, scale, ",".join(map(str, b))]), blocks))
    return out


def busy(ed):
    """The frames where the back layer has anything on it (every other one is empty)."""
    f, s = float(ed["fps"]), set()
    for a, b in json.loads((ed["dir"] / "back.spans.json").read_text(encoding="utf-8")):
        s.update(range(max(0, int((a - .2) * f)), min(ed["n"], int((b + .3) * f) + 1)))
    return s


def zoom(ed, sc, f):
    """A gentle punch-in at every other cut, with a slow drift inside each piece."""
    amount = float(sc.get("zoom", .065))
    c = ed["cuts"] + [ed["n"]]
    i = next(i for i in range(len(c) - 1) if c[i] <= f < c[i + 1])
    return 1 + amount * (i % 2) + (.012 * (f - c[i]) / max(1, c[i + 1] - c[i]) if amount else 0)


def matte_key(ed, sc):
    st = ed["video"].stat()
    return hashlib.sha1(f"{st.st_size}-{st.st_mtime_ns}-{sc.get('chair')}".encode()).hexdigest()[:8]


def matte(ed, sc):
    d = ed["dir"] / "matte"
    d.mkdir(exist_ok=True)
    key = matte_key(ed, sc)
    parts = [(a, min(a + PART, ed["n"])) for a in range(0, ed["n"], PART)]
    todo = [(a, b) for a, b in parts if not (d / f"{key}-{a}.mkv").exists()]
    chair = ",".join(map(str, sc["chair"])) if sc.get("chair") else "-"
    with ThreadPoolExecutor(JOBS) as ex:
        list(ex.map(lambda p: run([sys.executable, HERE / "cutout.py", ed["video"], d / f"{key}-{p[0]}.mkv", p[0], p[1], str(ed["fps"]), chair]), todo))
    print(f"speaker cut out: {ed['n']} frames, {len(todo)} of {len(parts)} parts new")


def reader(path, first, count, fps, fmt, size):
    """Raw frames of a video from an exact frame number."""
    return subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{max(0, (first - .5) / float(fps)):.6f}", "-i", str(path), "-frames:v", str(count),
                             "-fps_mode", "passthrough", "-vf", f"scale={size[0]}:{size[1]}", "-f", "rawvideo", "-pix_fmt", fmt, "-"], stdout=subprocess.PIPE)


def compose(ed, sc, first, end, scale, pick=None):
    """Yields (frame, picture): every layer put together. pick: only those frames."""
    import cv2
    import numpy as np
    cv2.setNumThreads(2)
    w, h = int(W * scale), int(H * scale)
    d, key, full = ed["dir"], matte_key(ed, sc), busy(ed)
    room = np.array(sc.get("room", ROOM), np.float32)
    y = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    shade = 1 - .38 * np.clip((y - .56) / .3, 0, 1)      # the chest, darker, so the type reads on any top

    def over(im, layer, f):
        p = cv2.imread(str(d / "frames" / f"{layer}-{scale:g}" / f"{f:06d}.png"), cv2.IMREAD_UNCHANGED)
        if p is None:
            raise RuntimeError(f"{layer} frame {f} is missing")
        if p.shape[2] < 4:
            return p.astype(np.float32)
        a = p[..., 3:4].astype(np.float32) / 255
        return im * (1 - a) + p[..., :3] * a if a.any() else im

    def take(proc, n):
        b = proc.stdout.read(n)
        if len(b) != n:
            raise RuntimeError("a video ended early")
        return np.frombuffer(b, np.uint8)

    clips = [(round(when(ed["words"], c["at"]) * ed["fps"]), round(when(ed["words"], c["until"]) * ed["fps"]), ed["edit"] / c["src"]) for c in sc.get("cutaways", [])]
    runs = [(first, end)] if pick is None else [(f, f + 1) for f in pick]
    for a0, b0 in runs:
        cam = reader(ed["video"], a0, b0 - a0, ed["fps"], "bgr24", (w, h))
        part = a0 // PART
        al = None
        caps = {}
        for f in range(a0, b0):
            if al is None or f // PART != part:
                part = f // PART
                al = reader(d / "matte" / f"{key}-{part * PART}.mkv", f - part * PART, min(b0, (part + 1) * PART) - f, ed["fps"], "gray", (w // 2, h // 2))
            im, a = take(cam, w * h * 3).reshape(h, w, 3), take(al, (w // 2) * (h // 2)).reshape(h // 2, w // 2)
            z = zoom(ed, sc, f)
            t = np.float32([[z, 0, 540 * scale * (1 - z)], [0, z, 900 * scale * (1 - z)]])
            im = cv2.warpAffine(im, t, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
            a = cv2.warpAffine(cv2.resize(a, (w, h), interpolation=cv2.INTER_CUBIC), t, (w, h), borderMode=cv2.BORDER_REPLICATE)
            a = np.clip((a.astype(np.float32)[..., None] / 255 - .3) / .62, 0, 1)
            back = im * room + np.array([10, 4, 2], np.float32)
            if f in full:
                back = over(back, "back", f)
            out = (im * 1.03 * a + back * (1 - a)) * shade
            for s, e, src in clips:      # a full-frame clip (collage b-roll) under the words
                if s <= f < e:
                    if src not in caps:
                        caps[src] = cv2.VideoCapture(str(src))
                        caps[src].set(cv2.CAP_PROP_POS_FRAMES, f - s)
                    ok, c = caps[src].read()
                    if ok:
                        caps[(src, "last")] = c
                    c = caps[(src, "last")]
                    out = cv2.resize(c, (w, h), interpolation=cv2.INTER_AREA if c.shape[1] > w else cv2.INTER_CUBIC).astype(np.float32)
            yield f, np.clip(over(out, "front", f), 0, 255).astype(np.uint8)
        for c in caps.values():
            if hasattr(c, "release"):
                c.release()


def writer(out, w, h, fps, draft):
    return subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
                             "-vf", "scale=out_color_matrix=bt709", "-c:v", "libx264", "-crf", "23" if draft else "17", "-preset", "veryfast" if draft else "fast",
                             "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                             "-video_track_timescale", str(fps.numerator), str(out)], stdin=subprocess.PIPE)


def part(ed, first, end, scale, out):
    sc = json.loads((ed["dir"] / "scenes.json").read_text(encoding="utf-8"))
    tmp = Path(out).with_suffix(".tmp.mp4")
    wr = writer(tmp, int(W * scale), int(H * scale), ed["fps"], scale < 1)
    for _, im in compose(ed, sc, first, end, scale):
        wr.stdin.write(im.tobytes())
    wr.stdin.close()
    if wr.wait():
        sys.exit("ERROR: ffmpeg could not write the part")
    os.replace(tmp, out)


def sheet(ed, sc, times):
    import cv2
    import numpy as np
    fps = float(ed["fps"])
    if times == "auto":      # the middle of every scene, else every 8 s
        s = [(a + b) / 2 for a, b in json.loads((ed["dir"] / "back.spans.json").read_text(encoding="utf-8"))]
        cut = [(when(ed["words"], c["at"]) + when(ed["words"], c["until"])) / 2 for c in sc.get("cutaways", [])]
        times = [0.0]
        for t in sorted(s + cut + [t for t in range(1, int(ed["dur"]), 8) if all(abs(t - x) > 3 for x in s)]):
            if t - times[-1] > .8:      # the five pieces of a fan are one picture
                times.append(t)
    else:
        times = [float(t) for t in times.split(",")]
    fr = sorted({min(ed["n"] - 1, int(t * fps)) for t in times})
    b = busy(ed)
    capture(ed, "front", fr, .5)
    capture(ed, "back", [f for f in fr if f in b], .5)
    tiles = []
    for f, im in compose(ed, sc, 0, ed["n"], .5, fr):
        im = cv2.resize(im, (270, 480), interpolation=cv2.INTER_AREA)
        cv2.putText(im, f"{f / fps:.1f}", (6, 472), 0, .55, (255, 255, 255), 2)
        tiles.append(im)
    cols = min(9, len(tiles))
    tiles += [np.zeros_like(tiles[0])] * (-len(tiles) % cols)
    out = ed["dir"] / "sheet.png"
    cv2.imencode(".png", np.vstack([np.hstack(tiles[i:i + cols]) for i in range(0, len(tiles), cols)]))[1].tofile(str(out))
    print(out)


def render(ed, sc, is_draft, to):
    scale = .5 if is_draft else 1
    d = ed["dir"]
    free, need = shutil.disk_usage(d).free, ed["n"] * (.5e6 if is_draft else 1.1e6) + 1e9
    if free < need:
        sys.exit(f"ERROR: this needs about {need / 1e9:.0f} GB free while it runs; the disk has {free / 1e9:.0f} GB")
    capture(ed, "front", range(ed["n"]), scale)
    capture(ed, "back", sorted(busy(ed)), scale)
    key = hashlib.sha1(b"".join((d / f).read_bytes() for f in ("front.html", "back.html", "scenes.json"))).hexdigest()[:8]
    seg = d / "parts" / f"{key}-{scale:g}"
    for old in (d / "parts").glob(f"*-{scale:g}"):
        if old != seg:
            shutil.rmtree(old)
    seg.mkdir(parents=True, exist_ok=True)
    parts = [(a, min(a + PART, ed["n"])) for a in range(0, ed["n"], PART)]
    with ThreadPoolExecutor(JOBS) as ex:
        list(ex.map(lambda p: run([sys.executable, __file__, "_part", ed["edit"], p[0], p[1], scale, seg / f"{p[0]:06d}.mp4"]),
                    [p for p in parts if not (seg / f"{p[0]:06d}.mp4").exists()]))
    (seg / "list.txt").write_text("".join(f"file '{a:06d}.mp4'\n" for a, _ in parts), encoding="utf-8")
    sound = ed["edit"] / sc["sound"] if sc.get("sound") else ed["video"]
    out = Path(to).resolve() if to else ed["edit"] / ("layers-draft.mp4" if is_draft else "render.mp4")
    run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", seg / "list.txt", "-i", sound, "-map", "0:v", "-map", "1:a:0",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{ed['dur']:.4f}", "-movflags", "+faststart", out])
    check(ed, sc, out)
    print(f"{out}\nHappy with it? layers.py tidy {ed['edit'].name} frees the frames")


def check(ed, sc, video):
    """FAILs what a viewer would notice. The sync check matches the face, without its brightness, to frames either side."""
    import cv2
    import numpy as np
    bad, fps = [], ed["fps"]
    v = json.loads(run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries", "stream=width,height,nb_read_packets", "-of", "json", video]))["streams"][0]
    if int(v["nb_read_packets"]) != ed["n"]:
        bad.append(f"{v['nb_read_packets']} frames, the cut has {ed['n']}")
    log = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(video), "-vf", "scale=270:-1,blackdetect=d=0.1,freezedetect=n=0.0003:d=0.5",
                          "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    bad += [m.group(0) for m in re.finditer(r"(black_start|freeze_start)\S*\s*\S+", log)]
    loud, peak = re.findall(r"I:\s+(-?[\d.]+) LUFS", log)[-1], re.findall(r"Peak:\s+(-?[\d.]+) dBFS", log)[-1]
    if not -16 <= float(loud) <= -12 or float(peak) > -1:
        bad.append(f"sound {loud} LUFS, peak {peak} dBFS (want about -14, under -1)")
    look = lambda x: (lambda s: (s - s.mean()) / (s.std() + 1e-6))(cv2.resize(x[430:540, 210:330], None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA).astype(float))
    grey = lambda src, a, n: np.frombuffer(reader(src, a, n, fps, "gray", (540, 960)).stdout.read(), np.uint8).reshape(-1, 960, 540)
    clips = [(when(ed["words"], c["at"]) * fps, when(ed["words"], c["until"]) * fps) for c in sc.get("cutaways", [])]
    marks = [3, *range(PART, ed["n"] - 5, PART), ed["n"] - 4]
    for f in sorted({m + k for m in marks for k in (0, -1) if 2 <= m + k < ed["n"] - 2}):
        if any(a <= f < b for a, b in clips):
            continue
        z = zoom(ed, sc, f)
        t = np.float32([[z, 0, 270 * (1 - z)], [0, z, 450 * (1 - z)]])
        got, near = look(grey(video, f, 1)[0]), grey(ed["video"], f - 2, 5)
        diff = [np.abs(look(cv2.warpAffine(s, t, (540, 960))) - got).mean() for s in near]
        # a still face matches its neighbours too: only a clearly better neighbour is a slip
        if diff[2] > min(diff) * 1.15 + .01:
            bad.append(f"frame {f} shows frame {f - 2 + int(np.argmin(diff))}")
    print(f"{v['width']}x{v['height']}, {v['nb_read_packets']} frames, {loud} LUFS, peak {peak} dBFS")
    for b in bad:
        print("FAIL", b)
    print("checks ok" if not bad else f"{len(bad)} problem(s)")
    return not bad


def fit(edit):
    """A 9:16 cut at another size gets a 1080x1920 footage.mp4 beside it. The cut itself is never changed."""
    cut, out = Path(edit).resolve() / "cut.mp4", Path(edit).resolve() / "footage.mp4"
    if out.exists() or not cut.exists():
        return
    i = json.loads(run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,color_transfer", "-of", "json", cut]))["streams"][0]
    if (i["width"], i["height"]) == (W, H):
        return
    if abs(i["width"] / i["height"] - W / H) > .01:
        sys.exit(f"ERROR: the cut is {i['width']}x{i['height']}; this style needs a vertical 9:16 video")
    if i.get("color_transfer") in ("arib-std-b67", "smpte2084"):
        sys.exit("ERROR: this cut is HDR and would come out washed out: export it as standard colour (SDR) first")
    tmp = out.with_suffix(".tmp.mp4")
    run(["ffmpeg", "-v", "error", "-y", "-i", cut, "-vf", f"scale={W}:{H}:flags=lanczos", "-c:v", "libx264", "-crf", "14", "-preset", "fast",
         "-pix_fmt", "yuv420p", "-fps_mode", "passthrough", "-c:a", "copy", tmp])
    os.replace(tmp, out)
    print(out)


def loudness(f):
    log = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(f), "-vn", "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    v = re.findall(r"I:\s+(-?[\d.]+) LUFS", log)
    if not v or float(v[-1]) < -60:
        sys.exit(f"ERROR: no sound in {f}")
    return float(v[-1])


def mix(ed, music, under):
    """layers/mix.wav: the voice at -14.4 LUFS, the music looped to length and `under` LU below it. Measured, never guessed."""
    out, lim = ed["dir"] / "mix.wav", "alimiter=limit=0.63:level=false"
    voice = ed["dir"] / "voice.wav"
    run(["ffmpeg", "-v", "error", "-y", "-i", ed["video"], "-vn", "-af", f"volume={-14.4 - loudness(ed['video']):.2f}dB,{lim}", "-ar", "48000", voice])
    run(["ffmpeg", "-v", "error", "-y", "-i", voice, "-af", f"volume={max(0, min(3, -14.4 - loudness(voice))):.2f}dB,{lim}", "-ar", "48000", out])      # what the limiter took back
    if music:
        os.replace(out, voice)
        gain, end = loudness(voice) - under - loudness(music), ed["dur"]
        run(["ffmpeg", "-v", "error", "-y", "-i", voice, "-stream_loop", "-1", "-i", music, "-filter_complex",
             f"[1:a]aresample=48000,volume={gain:.2f}dB,atrim=0:{end:.3f},afade=t=in:d=1,afade=t=out:st={end - 1.5:.3f}:d=1.5[m];[0:a][m]amix=2:duration=first:normalize=0,{lim}[x]",
             "-map", "[x]", out])
    voice.unlink()
    f = ed["dir"] / "scenes.json"
    sc = json.loads(f.read_text(encoding="utf-8"))
    sc["sound"] = "layers/mix.wav"
    f.write_text(json.dumps(sc, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{out}: {loudness(out)} LUFS" + (f", music {under:g} under the voice" if music else ", voice only"))


def start(ed):
    d = ed["dir"]
    d.mkdir(exist_ok=True)
    for name, text in (("words.txt", draft(ed["words"])),
                       ("scenes.json", json.dumps({"title": {"lines": ["", ""], "until": 5}, "sound": "", "room": ROOM, "zoom": .065, "clear": [], "scenes": [], "cutaways": []}, indent=1))):
        if (d / name).exists():
            print(f"kept {d / name}")
        else:
            (d / name).write_text(text, encoding="utf-8")
            print(d / name)


def demo():
    ws = [{"text": t, "start": i * .5, "end": i * .5 + .4} for i, t in enumerate("If you think it went exceptionally well, you have no idea. You really have no idea at all.".split())]
    assert when(ws, "no idea") == 4.5 and when(ws, "no idea#2") == 7.0 and when(ws, {"on": "well", "shift": -.2}) == 2.8 and when(ws, "idea", 6) == 7.5
    for bad in ("nurse", "no idea#3"):
        try:
            when(ws, bad)
        except ValueError:
            continue
        raise AssertionError(bad)
    gs = groups(ws, parse(draft(ws)), 9)                      # the draft always covers the transcript
    assert [q for g in gs for _, i in g["lines"] for q in i] == list(range(len(ws)))
    g = groups(ws, parse("l If you think / it went\nr *exceptionally / _well,\nc +you / have no idea.\nl You really have no idea at all."), 9)
    assert g[1]["lines"][0] == ("big", [5]) and g[2]["lines"][0] == ("back", [7]) and g[0]["t1"] <= ws[5]["start"]
    for text in ("l If you think it went well", "l If you", "x If you"):
        try:
            groups(ws, parse(text), 9)
        except ValueError:
            continue
        raise AssertionError(text)
    ed = {"words": ws, "dur": 9.0, "fps": Fraction(24000, 1001), "n": 216, "cuts": [0, 100]}
    assert zoom(ed, {}, 0) == 1 and zoom(ed, {}, 100) == 1.065 and zoom(ed, {"zoom": 0}, 150) == 1
    props.demo(ed, when)
    print("layers demo ok")


def main():
    a = sys.argv[1:]
    if a == ["demo"]:
        return demo()
    if len(a) < 2 or a[0] not in ("start", "build", "matte", "sheet", "render", "check", "tidy", "mix", "_part"):
        sys.exit(__doc__)
    if a[0] == "start":
        fit(a[1])
    ed = load(a[1])
    if a[0] == "start":
        return start(ed)
    if a[0] == "tidy":
        for x in ("frames", "parts"):
            shutil.rmtree(ed["dir"] / x, ignore_errors=True)
        return print("frames and parts gone; the layout and the speaker cut-out stay")
    if not (ed["dir"] / "scenes.json").exists():
        sys.exit("ERROR: run layers.py start first")
    if a[0] == "mix":
        under = float(a[a.index("--under") + 1]) if "--under" in a else 20
        return mix(ed, a[2] if len(a) > 2 and a[2] != "--under" else None, under)
    if a[0] == "_part":
        return part(ed, int(a[2]), int(a[3]), float(a[4]), a[5])
    sc = json.loads((ed["dir"] / "scenes.json").read_text(encoding="utf-8")) if a[0] == "check" else build(ed)
    if a[0] == "check":
        sys.exit(0 if check(ed, sc, Path(a[2])) else 1)
    if a[0] in ("matte", "sheet", "render"):
        matte(ed, sc)
    if a[0] == "sheet":
        sheet(ed, sc, a[2] if len(a) > 2 else "auto")
    if a[0] == "render":
        render(ed, sc, "--draft" in a, a[a.index("--to") + 1] if "--to" in a else None)


if __name__ == "__main__":
    main()
