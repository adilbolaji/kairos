#!/usr/bin/env python3
"""Trial versions of a finished cut in three looks that do not resemble the main video or each other.

    run.py trial.py new EDIT <id> <closeup|inverse|notebook>    EDIT/trials/<id>.json to fill in
    run.py trial.py sheet EDIT <id>                             a contact sheet, before any render
    run.py trial.py draft EDIT <id>                             half size, for judging the idea
    run.py trial.py final EDIT <id>                             full size: only when the user asks for it
    run.py trial.py demo                                        self-check, no video needed

closeup: tight on the face, one slow push, one closer framing at a join, a short line of words at a time, no pictures.
inverse: the picture mirrored, words as paper blocks above the head, sideways bars and tags at the bottom.
notebook: a page on top that writes its points by hand, the speaker underneath.

<id>.json: {"look", "hook": ["line one", "line two"], "pieces": [["first words", "last words"], ...], "music": true,
 "notes": [{"text", "at", "indent", "underline": word}] (notebook, 5 at most), "bars": {"labels", "until", "levels": [{"on", "left", "right"}]} and
 "tags": [{"text", "at", "strike": word, "light": word}] (inverse), "voice" and "bed": sound files in EDIT, "bed_db": -24, "mono": false}
"pieces" are the parts of the take it keeps, by the words they start and end on, in the order they play.
"""
import json
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "layered-style" / "scripts"))
import bank  # noqa: E402
from layers import H, HERE, W, load, norm, reader, run, when, writer  # noqa: E402
from props import esc  # noqa: E402

LOOKS = ("closeup", "inverse", "notebook")
HOOK_S = 2.8
CREAM, GLOW, INK, TEAL = "#FBF7EE", "#8CF5E0", "#14263D", "#60CDB7"
PER = {"closeup": (3, 17), "inverse": (3, 17), "notebook": (4, 22)}
CSS = {
    "closeup": f'''.g{{top:1440px;font:92px/110px big;letter-spacing:-.01em;word-spacing:.12em;color:{CREAM};text-shadow:0 4px 14px rgba(0,0,0,.6)}}
#hook{{top:1360px;color:{CREAM};text-shadow:0 4px 18px rgba(0,0,0,.7)}}#hook i{{display:block;font-family:accent;line-height:1}}#hook b{{display:block;font-family:big;line-height:1.1;color:{GLOW}}}''',
    "inverse": f'''.g{{top:235px;font:88px/104px label;color:{INK}}}.g span{{background:{CREAM};padding:0 20px 8px;margin:0 -6px}}
#hook{{top:200px}}#hook i,#hook b{{display:table;margin:0 auto;font-family:label;font-style:normal;line-height:1.16;padding:0 26px 10px;background:{INK};color:{CREAM}}}#hook b{{background:{TEAL};color:{INK}}}
#bars{{position:absolute;left:40px;top:1400px;width:960px;opacity:0}}.r{{display:flex;align-items:center;height:104px}}.r u{{text-decoration:none;font:44px/80px label;width:190px;color:{CREAM};text-shadow:0 3px 10px #000}}
.r s{{display:block;width:0;height:78px;background:{CREAM}}}#b2{{background:{TEAL}}}.tag{{position:absolute;left:40px;font:70px/100px label;background:{INK};color:{CREAM};padding:0 26px 8px;transform:translateX(1100px)}}''',
    "notebook": f'''.g{{top:1500px;font:68px/84px label;color:{CREAM};text-shadow:0 0 12px rgba(0,0,0,.75),0 4px 10px rgba(0,0,0,.8)}}
#page{{position:absolute;left:0;top:0;width:1080px;height:640px;background:{CREAM} repeating-linear-gradient(#0000 0 84px,#B9D3DC 84px 88px);background-position:0 74px;border-bottom:14px solid {TEAL};overflow:hidden}}
#page:before{{content:"";position:absolute;left:96px;top:0;bottom:0;width:5px;background:#E4A79A}}#hook{{left:130px;top:215px;width:900px;text-align:left;font-family:hand;color:{INK}}}#hook i,#hook b{{display:block;font-style:normal;font-weight:400;line-height:1.12}}#hook b{{color:#208B77}}
.ln{{position:absolute;left:130px;font:80px/88px hand;color:{INK};opacity:0;white-space:nowrap}}.in{{left:215px;color:#208B77}}.ul{{position:absolute;left:130px;height:9px;border-radius:5px;background:#E4572E;transform:scaleX(0);transform-origin:0 50%}}'''}


def cut(ed, spec):
    """(frame ranges of the take, words retimed to the trial, seconds)."""
    ws, fps = ed["words"], float(ed["fps"])
    ranges, out, off = [], [], 0.0
    for first, last in spec["pieces"]:
        t0 = when(ws, first)
        a = next(i for i, w in enumerate(ws) if w["start"] == t0)
        end = when(ws, last, t0)
        b = next(i for i, w in enumerate(ws) if w["start"] == end) + len([w for w in last.partition("#")[0].split() if norm(w)]) - 1
        lo = max(0, ws[a]["start"] - .08, ws[a - 1]["end"] if a else 0)
        hi = min(ed["dur"], ws[b]["end"] + .3, ws[b + 1]["start"] - .03 if b + 1 < len(ws) else ed["dur"])
        fa, fb = round(lo * fps), round(hi * fps)
        ranges.append((fa, fb))
        out += [{"text": w["text"], "start": max(off, w["start"] - fa / fps + off), "end": w["end"] - fa / fps + off} for w in ws[a:b + 1]]
        off += (fb - fa) / fps
    return ranges, out, off


def chunks(ws, most, chars):
    g = [[]]
    for w in ws:
        c = g[-1]
        if c and (len(c) >= most or sum(len(x["text"]) + 1 for x in c) + len(w["text"]) > chars or re.search(r"[.,!?]$", c[-1]["text"]) or w["start"] - c[-1]["end"] > .35):
            g.append([])
        g[-1].append(w)
    return g


def captions(ws, dur, look):
    on, off, enter = {"closeup": (f'color:"{GLOW}",textShadow:"0 0 26px rgba(47,230,200,.9),0 4px 14px rgba(0,0,0,.6)"', f'color:"{CREAM}",textShadow:"0 4px 14px rgba(0,0,0,.6)"', "scale:.94"),
                      "inverse": (f'background:"{TEAL}"', f'background:"{CREAM}"', "x:-60"),
                      "notebook": (f'color:"{GLOW}"', f'color:"{CREAM}"', "y:10")}[look]
    since = 0 if look == "notebook" else HOOK_S + .05
    h, js, gs = "", "", chunks(ws, *PER[look])
    for q, g in enumerate(gs):
        a = max(0, g[0]["start"] - .05)
        b = min(gs[q + 1][0]["start"] - .05 if q + 1 < len(gs) else dur + 1, g[-1]["end"] + .7)
        if since and b <= since + .25:
            continue
        a = max(a, since)
        h += f'<div class="g" id="g{q}">' + " ".join(f'<span id="w{q}_{k}">{esc(w["text"].rstrip(".,"))}</span>' for k, w in enumerate(g)) + "</div>"
        js += f'tl.set("#g{q}",{{opacity:1}},{a:.3f});tl.from("#g{q}",{{{enter},duration:.16,ease:"power3.out",immediateRender:false}},{a:.3f});tl.set("#g{q}",{{opacity:0}},{b:.3f});'
        for k, w in enumerate(g):
            e = g[k + 1]["start"] - .05 if k + 1 < len(g) else b
            js += f'tl.set("#w{q}_{k}",{{{on}}},{max(0, w["start"] - .05):.3f});tl.set("#w{q}_{k}",{{{off}}},{e:.3f});'
        js += "\n"
    return h, js


def markup(spec, ws, dur):
    look = spec["look"]
    if look not in LOOKS:
        raise ValueError(f"look is one of {', '.join(LOOKS)}")
    a, b = (list(spec["hook"]) + [""])[:2]
    if not a:
        raise ValueError("a trial needs its own hook")
    big = {"closeup": (104, 112), "inverse": (100, 100), "notebook": (138, 116)}[look]
    size = lambda t, top: min(top, round((1600 if look == "notebook" else 1750) / max(1, len(t))))
    hook = f'<div id="hook"><i style="font-size:{size(a, big[0])}px">{esc(a)}</i><b style="font-size:{size(b, big[1])}px">{esc(b)}</b></div>'
    h, js = captions(ws, dur, look)
    if look == "closeup":
        return h + hook, js + f'tl.to("#hook",{{opacity:0,duration:.12}},{HOOK_S});'
    if look == "inverse":
        h, js = h + hook, js + f'tl.to("#hook",{{x:-1100,duration:.22,ease:"power2.in"}},{HOOK_S});'
        if spec.get("bars"):
            r = spec["bars"]
            h += "".join(['<div id="bars">', *[f'<div class="r"><u>{esc(t)}</u><s id="b{n}"></s></div>' for n, t in enumerate(r["labels"], 1)], "</div>"])
            t0 = when(ws, r["levels"][0]["on"])
            js += f'tl.set("#bars",{{opacity:1}},{t0 - .1:.3f});'
            for v in r["levels"]:
                js += "".join(f'tl.to("#{i}",{{width:{round(760 * v[k])},duration:.45,ease:"power3.out"}},{when(ws, v["on"], t0) - .1:.3f});' for i, k in (("b1", "left"), ("b2", "right")) if k in v)
            js += f'tl.to("#bars",{{x:-1100,duration:.25,ease:"power2.in"}},{when(ws, r["until"], t0) - .2:.3f});'
        for n, t in enumerate(spec.get("tags", [])):
            t0 = when(ws, t["at"])
            h += f'<b class="tag" id="t{n}" style="top:{1390 + n * 120}px">{esc(t["text"])}</b>'
            js += f'tl.to("#t{n}",{{x:0,duration:.35,ease:"power3.out"}},{t0 - .05:.3f});'
            if t.get("strike"):
                js += f'tl.to("#t{n}",{{opacity:.45,textDecoration:"line-through",duration:.2}},{when(ws, t["strike"], t0) + .15:.3f});'
            if t.get("light"):
                js += f'tl.to("#t{n}",{{backgroundColor:"{TEAL}",color:"{INK}",duration:.2}},{when(ws, t["light"], t0):.3f});'
        return h, js
    if len(spec.get("notes", [])) > 5:
        raise ValueError("the notebook holds 5 lines")
    page = ""
    js += 'tl.to("#hook",{opacity:0,y:-60,duration:.2},2.1);'
    for n, x in enumerate(spec.get("notes", [])):
        t = max(2.35, when(ws, x["at"]) - .1)
        page += f'<div class="ln{" in" if x.get("indent") else ""}" id="l{n}" style="top:{165 + n * 88}px">{esc(x["text"])}</div>'
        js += (f'tl.set("#l{n}",{{opacity:1}},{t:.3f});tl.fromTo("#l{n}",{{clipPath:"inset(-10% 100% -10% 0%)"}},{{clipPath:"inset(-10% 0% -10% 0%)",'
               f'duration:{.045 * len(x["text"]):.2f},ease:"none",immediateRender:false}},{t:.3f});')
        if x.get("underline"):
            page += f'<u class="ul" id="u{n}" style="top:{165 + n * 88 + 80}px;width:{len(x["text"]) * 31}px"></u>'
            js += f'tl.to("#u{n}",{{scaleX:1,duration:.35,ease:"power2.out"}},{when(ws, x["underline"], t):.3f});'
    return h + f'<div id="page">{hook}{page}</div>', js


def framing(look, f, first, total, starts):
    """(scale, source point, where it lands). The close-up moves once: too many zooms was the first thing the user cut."""
    if look == "closeup":
        z = 1.42 + .1 * f / first if f < first else 1.66 + .03 * (f - first) / max(1, total - first)
        return z, (550, 800), (540, 745)
    turn = sum(x <= f for x in starts)
    if look == "inverse":
        return (1.1, 1.16)[turn // 5 % 2], (540, 0), (540, 20)
    return (1.0, 1.05)[turn // 4 % 2], (540, 460), (540, 790)


def compose(ed, spec, ranges, ws, frames, scale, pick=None):
    import cv2
    import numpy as np
    cv2.setNumThreads(3)
    w, h = int(W * scale), int(H * scale)
    look, total, f = spec["look"], sum(b - a for a, b in ranges), 0
    starts = [round(g[0]["start"] * float(ed["fps"])) for g in chunks(ws, 3, 17)]
    y = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    for a, b in ranges:
        rd = reader(ed["video"], a, b - a, ed["fps"], "bgr24", (W, H))
        for _ in range(b - a):
            raw = rd.stdout.read(W * H * 3)
            if len(raw) != W * H * 3:
                raise RuntimeError("the take ended early")
            n, f = f, f + 1
            if pick is not None and n not in pick:
                continue
            im = np.frombuffer(raw, np.uint8).reshape(H, W, 3)
            im = im[:, ::-1] if look == "inverse" else im
            z, (cx, cy), (tx, ty) = framing(look, n, ranges[0][1] - ranges[0][0], total, starts)
            im = cv2.warpAffine(im, np.float32([[z * scale, 0, (tx - cx * z) * scale], [0, z * scale, (ty - cy * z) * scale]]), (w, h),
                                flags=cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
            if look == "closeup":
                if spec.get("mono"):
                    im = cv2.cvtColor(im.astype(np.uint8), cv2.COLOR_BGR2GRAY)[..., None].repeat(3, 2).astype(np.float32)
                im *= 1 - .45 * np.clip((y - .62) / .2, 0, 1)
            p = cv2.imread(str(frames / f"{n:06d}.png"), cv2.IMREAD_UNCHANGED)
            if p.shape[2] == 4:
                al = p[..., 3:4].astype(np.float32) / 255
                im = im * (1 - al) + p[..., :3] * al
            yield n, np.clip(im, 0, 255).astype(np.uint8)


def make(ed, tid, mode):
    d = ed["edit"] / "trials"
    spec = json.loads((d / f"{tid}.json").read_text(encoding="utf-8"))
    try:
        ranges, ws, dur = cut(ed, spec)
        h, js = markup(spec, ws, dur)
    except ValueError as e:
        sys.exit(f"ERROR: {tid}.json: {e}")
    total, scale = sum(b - a for a, b in ranges), 1 if mode == "final" else .5
    print(f"{tid}: {spec['look']}, {dur:.1f} s: " + " ".join(w["text"] for w in ws))
    a = d / "assets"
    a.mkdir(exist_ok=True)
    fonts = {k: bank.root() / "fonts" / f"{f}.woff2" for k, f in bank.FONTS.items()}
    for f in [*fonts.values(), bank.library.home() / "motion/node_modules/gsap/dist/gsap.min.js"]:
        if not f.exists():
            sys.exit(f"ERROR: missing {f} (layered-style's references/scenes.md, Fonts)")
        shutil.copy(f, a / f.name)
    face = "".join(f"@font-face{{font-family:{k};src:url(assets/{f.name})}}" for k, f in fonts.items())
    base = ("*{margin:0;padding:0;box-sizing:border-box}html,body{width:1080px;height:1920px;overflow:hidden;background:transparent}"
            ".g,#hook{position:absolute;left:30px;width:980px;text-align:center;white-space:nowrap}.g{opacity:0}.g span{display:inline-block}")
    (d / f"{tid}.html").write_text(f'<!doctype html><html lang="en"><head><meta charset="utf-8"><script src="assets/gsap.min.js"></script><style>{face}{base}{CSS[spec["look"]]}</style></head>'
                                   f'<body>{h}<script>var tl=gsap.timeline({{paused:true}});{js}tl.to({{}},{{duration:.01}},{dur});window.tl=tl;</script></body></html>', encoding="utf-8")
    fr = d / f"{tid}.frames"
    shutil.rmtree(fr, ignore_errors=True)
    want = sorted({round(k * (total - 1) / 9) for k in range(10)}) if mode == "sheet" else list(range(total))
    fps = f"{ed['fps'].numerator}/{ed['fps'].denominator}"
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(lambda b: run(["node", HERE / "frames.mjs", d / f"{tid}.html", fr, fps, scale, ",".join(map(str, b))]), [b for b in (want[i::3] for i in range(3)) if b]))
    if mode == "sheet":
        import cv2
        import numpy as np
        out = d / f"{tid}.sheet.png"
        cv2.imencode(".png", np.hstack([cv2.resize(im, (270, 480), interpolation=cv2.INTER_AREA) for _, im in compose(ed, spec, ranges, ws, fr, scale, set(want))]))[1].tofile(str(out))
        shutil.rmtree(fr)
        return print(out)
    silent, out = d / f"{tid}.silent.mp4", d / f"{tid}-{mode}.mp4"
    wr = writer(silent, int(W * scale), int(H * scale), ed["fps"], scale < 1)
    for _, im in compose(ed, spec, ranges, ws, fr, scale):
        wr.stdin.write(im.tobytes())
    wr.stdin.close()
    if wr.wait():
        sys.exit("ERROR: ffmpeg could not write the trial")
    f = float(ed["fps"])
    voice = ed["edit"] / spec["voice"] if spec.get("voice") else ed["video"]
    cmd, c = ["ffmpeg", "-v", "error", "-y", "-i", silent, "-i", voice], ""
    for n, (x, y) in enumerate(ranges):
        s = (y - x) / f
        c += f"[1:a]atrim={x / f:.5f}:{y / f:.5f},asetpts=PTS-STARTPTS,afade=t=in:d=0.015,afade=t=out:st={s - .03:.4f}:d=0.03[a{n}];"
    c += "".join(f"[a{n}]" for n in range(len(ranges))) + f"concat=n={len(ranges)}:v=0:a=1[v];"
    if spec.get("music") and spec.get("bed"):
        cmd += ["-i", ed["edit"] / spec["bed"]]
        c += f"[2:a]atrim=0:{total / f:.4f},volume={spec.get('bed_db', -24)}dB,afade=t=out:st={total / f - .8:.3f}:d=0.8[m];[v][m]amix=2:normalize=0[x]"
    else:
        c += "[v]anull[x]"
    run([*cmd, "-filter_complex", c, "-map", "0:v", "-map", "[x]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out])
    silent.unlink()
    shutil.rmtree(fr)
    got = int(re.sub(r"\D", "", run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", out])))
    log = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(out), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    loud = re.findall(r"I:\s+(-?[\d.]+) LUFS", log)[-1]
    print(f"{out}\n{got} of {total} frames, {loud} LUFS" + ("" if got == total and -16 <= float(loud) <= -12 else "  FAIL: wrong length or loudness (want about -14)"))


def new(ed, tid, look):
    d = ed["edit"] / "trials"
    d.mkdir(exist_ok=True)
    f = d / f"{tid}.json"
    if f.exists():
        sys.exit(f"ERROR: {f} is there already; pick another id")
    s = {"look": look, "hook": ["", ""], "pieces": [["first words", "last words"]], "music": look != "closeup", "voice": "", "bed": "", "bed_db": -24}
    s.update({"closeup": {"mono": False}, "inverse": {"bars": None, "tags": []}, "notebook": {"notes": [{"text": "", "at": "", "indent": False}]}}[look])
    f.write_text(json.dumps(s, indent=1), encoding="utf-8")
    print(f)


def demo():
    from fractions import Fraction
    ws = [{"text": t, "start": 1 + i * .5, "end": 1.4 + i * .5} for i, t in enumerate("So I almost missed it. You have no idea how they did, write down what they asked you today.".split())]
    ed = {"words": ws, "dur": 12.0, "fps": Fraction(24000, 1001)}
    r, w2, dur = cut(ed, {"pieces": [["write down", "you today"], ["you have", "they did"]]})
    assert [w["text"] for w in w2][:2] == ["write", "down"] and w2[-1]["text"] == "did," and r[0][0] > r[1][0]
    assert abs(dur - sum(b - a for a, b in r) / float(ed["fps"])) < 1e-6 and all(x["start"] <= y["start"] for x, y in zip(w2, w2[1:]))
    assert r[0][0] / float(ed["fps"]) >= ws[11]["end"] - .03      # never opens on the tail of the word before
    for look, extra in (("closeup", {}), ("inverse", {"bars": {"labels": ["YOU", "THEM"], "until": "did", "levels": [{"on": "have", "left": .4}, {"on": "idea", "right": .9}]}, "tags": [{"text": "<a>", "at": "asked"}]}),
                        ("notebook", {"notes": [{"text": "what they asked", "at": "asked"}]})):
        h, js = markup({"look": look, "hook": ["one", "two"], **extra}, w2, dur)
        assert 'id="hook"' in h and "<a>" not in h and js.count("tl.") > 10
    zs = [framing("closeup", f, 200, 300, [])[0] for f in range(300)]
    assert sum(abs(b - a) > .02 for a, b in zip(zs, zs[1:])) == 1      # one change of framing, at the join
    try:
        markup({"look": "closeup", "hook": [""]}, w2, dur)
        raise AssertionError("no hook passed")
    except ValueError:
        pass
    print("trial demo ok")


def main():
    a = sys.argv[1:]
    if a == ["demo"]:
        return demo()
    if len(a) < 3 or a[0] not in ("new", "sheet", "draft", "final") or not re.fullmatch(r"[\w-]+", a[2]):
        sys.exit(__doc__)
    ed = load(a[1])
    if a[0] == "new":
        if len(a) != 4 or a[3] not in LOOKS:
            sys.exit(__doc__)
        return new(ed, a[2], a[3])
    make(ed, a[2], a[0])


if __name__ == "__main__":
    main()
