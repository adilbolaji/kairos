#!/usr/bin/env python3
"""Paper-collage b-roll: one spoken line as cut-out pictures that build themselves on a flat paper ground. Free, on this computer.

    run.py collage.py still SPEC.json          the finished picture (SPEC.still.png), to approve before any video
    run.py collage.py render SPEC.json         SPEC.mp4: 1080x1920, silent, and SPEC.sheet.png, one frame a second
    run.py collage.py demo                     self-check, no browser needed

SPEC.json (positions in pixels of 1080x1920, x and y are the piece's centre):
  {"line": "the spoken line", "idea": "the picture in one sentence", "seconds": 5, "fps": "24000/1001", "ground": "#1E4A3C",
   "pieces": [
     {"card": "#E3B94F", "shape": "rect|circle|strip|torn", "x": 540, "y": 960, "w": 700, "h": 900, "rot": -3, "from": "below", "at": 0.3},
     {"pic": "clock", "x": 540, "y": 900, "w": 520, "tone": "halftone|colour", "rot": 4, "from": "left", "at": 0.9,
      "then": [{"at": 2.8, "rot": 20, "x": 600, "y": 880, "scale": 1.1}]}]}
Pictures come from the graphics bank (layered-style's bank.py). Pieces are drawn in order, later ones on top.
"""
import json
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from pathlib import Path

LAYERED = Path(__file__).resolve().parents[2] / "layered-style" / "scripts"
sys.path.insert(0, str(LAYERED))
import bank  # noqa: E402
from layers import run  # noqa: E402

W, H = 1080, 1920
HEX = re.compile(r"#[0-9A-Fa-f]{6}")
SIDES = {"below": (0, 1500), "above": (0, -1500), "left": (-1100, 0), "right": (1100, 0)}
SHAPES = ("rect", "circle", "strip", "torn")
STEP = 12       # positions a second: paper moved by hand, two film frames a move


def problems(s, bank_dir):
    """What would make this read as clutter or a fade instead of paper being built."""
    out, ps, sec = [], s.get("pieces", []), float(s.get("seconds", 5))
    if not HEX.fullmatch(s.get("ground", "")):
        out.append("ground: one flat colour, like #1E4A3C")
    if not 3 <= len(ps) <= 8:
        out.append(f"{len(ps)} pieces; one idea takes 3 to 8")
    if not 3 <= sec <= 10:
        out.append("seconds: 3 to 10")
    if not s.get("idea"):
        out.append("idea: say the picture in one sentence first")
    for n, p in enumerate(ps, 1):
        if ("pic" in p) == ("card" in p):
            out.append(f"piece {n}: either pic or card")
        if "pic" in p and not (bank_dir / "cutouts" / f"{p['pic']}.png").exists():
            out.append(f"piece {n}: no picture \"{p['pic']}\" in the bank (bank.py list)")
        if "card" in p and (not HEX.fullmatch(p["card"]) or p.get("shape", "rect") not in SHAPES):
            out.append(f"piece {n}: card is a colour, shape one of {', '.join(SHAPES)}")
        if p.get("from", "below") not in SIDES:
            out.append(f"piece {n}: from is below, above, left or right")
        last = max([p.get("at", 0), *[t["at"] for t in p.get("then", [])]])
        if last > sec - .8:
            out.append(f"piece {n}: still moving at {last} s; hold the finished picture for the last 0.8 s")
        if any(k not in p for k in ("x", "y", "w")):
            out.append(f"piece {n}: needs x, y and w")
    at = [p.get("at", 0) for p in ps]
    if ps and min(at) < .2:
        out.append("start on the empty paper: the first piece lands at 0.2 s or later")
    if len(at) > 2 and max(at) - min(at) < 1:
        out.append("everything lands at once; spread the pieces over a second or more")
    return out


def halftone(path, out, width):
    """A black and white print of a cut-out: ink dots at 45 degrees, cream paper, the cream edge kept."""
    import cv2
    import numpy as np
    im = cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_UNCHANGED)
    s = width * 1.25 / im.shape[1]
    im = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
    g = cv2.cvtColor(im[..., :3], cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
    solid = im[..., 3] > 128
    lo, hi = np.percentile(g[solid], (3, 97)) if solid.any() else (0, 1)
    g = np.clip((g - lo) / max(.05, hi - lo), 0, 1)
    yy, xx = np.mgrid[:g.shape[0], :g.shape[1]].astype(np.float32)
    k = np.pi / 7.5
    screen = (np.cos((xx + yy) * k * .7071) * np.cos((xx - yy) * k * .7071) + 1) / 2
    # half dots, half photograph: dots alone lose the picture at phone size
    ink = np.clip(.5 + (g - screen) * 3.2, 0, 1) * .6 + g * .4
    rgb = np.array([34, 26, 24.]) + (np.array([226, 238, 243.]) - np.array([34, 26, 24.])) * ink[..., None]
    cv2.imencode(".png", np.dstack([rgb, im[..., 3]]).astype(np.uint8))[1].tofile(str(out))


def ground(colour, out, seed=7):
    """Uncoated paper: the flat colour, fine grain and a few long fibres."""
    import cv2
    import numpy as np
    r = np.random.default_rng(seed)
    b = np.array([int(colour[i:i + 2], 16) for i in (5, 3, 1)], np.float32)
    n = r.normal(0, 3.2, (H, W)).astype(np.float32) + cv2.resize(r.normal(0, 3, (H // 90, W // 90)).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
    f = np.zeros((H, W), np.float32)
    for _ in range(500):
        x, y, a = r.integers(0, W), r.integers(0, H), r.uniform(0, np.pi)
        cv2.line(f, (int(x), int(y)), (int(x + 26 * np.cos(a)), int(y + 26 * np.sin(a))), float(r.choice((-5, 6))), 1, cv2.LINE_AA)
    cv2.imencode(".png", np.clip(b + (n + f)[..., None], 0, 255).astype(np.uint8))[1].tofile(str(out))


def torn(seed, n=26):
    import random
    r = random.Random(seed)
    j = lambda: r.uniform(0, 2.6)
    e = [i / n * 100 for i in range(n)]
    pts = [(x, j()) for x in e] + [(100 - j(), y) for y in e] + [(100 - x, 100 - j()) for x in e] + [(j(), 100 - y) for y in e]
    return "polygon(" + ",".join(f"{x:.1f}% {y:.1f}%" for x, y in pts) + ")"


def page(s, d, bank_dir):
    a = d / "assets"
    a.mkdir(parents=True, exist_ok=True)
    gsap = bank.library.home() / "motion/node_modules/gsap/dist/gsap.min.js"
    if not gsap.exists():
        sys.exit("ERROR: the motion tools are not installed: run the setup skill's setup.py motion")
    shutil.copy(gsap, a / "gsap.min.js")
    ground(s["ground"], a / "ground.png")
    h, js = "", ""
    for n, p in enumerate(s["pieces"]):
        w, rot, t = p["w"], p.get("rot", 0), p.get("at", 0)
        if "pic" in p:
            src = bank_dir / "cutouts" / f"{p['pic']}.png"
            f = a / f"p{n}.png"
            if p.get("tone", "halftone") == "halftone":
                halftone(src, f, w)
            else:
                shutil.copy(src, f)
            inner, hh = f'<img src="assets/{f.name}">', "auto"
        else:
            shape = p.get("shape", "rect")
            hh = f"{p.get('h', w)}px"
            clip = {"circle": "border-radius:50%", "torn": f"clip-path:{torn(n)}"}.get(shape, "border-radius:3px")
            edge = "" if shape == "torn" else "border:7px solid #FAF3E3;"
            inner = f'<div style="width:100%;height:100%;background:{p["card"]} url(assets/grain.png);{edge}{clip}"></div>'
        fx, fy = SIDES[p.get("from", "below")]
        h += f'<div class="p" id="p{n}" style="left:{p["x"]}px;top:{p["y"]}px;width:{w}px;height:{hh}">{inner}</div>'
        js += (f'gsap.set("#p{n}",{{xPercent:-50,yPercent:-50}});'
               f'tl.fromTo("#p{n}",{{x:{fx},y:{fy},rotation:{rot * 2 + 14}}},{{x:0,y:0,rotation:{rot},duration:.55,ease:"power3.out"}},{t:.3f});'
               f'tl.to("#p{n}",{{rotation:{rot + (1.6 if n % 2 else -1.6)},duration:.09}},{t + .55:.3f});tl.to("#p{n}",{{rotation:{rot},duration:.09}},{t + .64:.3f});')
        for m in p.get("then", []):
            to = [f"{k}:{m[k] - p[k]}" for k in ("x", "y") if k in m] + [f"{k2}:{m[k]}" for k, k2 in (("rot", "rotation"), ("scale", "scale")) if k in m]
            js += f'tl.to("#p{n}",{{{",".join(to)},duration:{m.get("for", .5)},ease:"power2.inOut"}},{m["at"]:.3f});'
        js += "\n"
    import cv2
    import numpy as np
    g = np.random.default_rng(3).normal(0, 1, (300, 300))
    cv2.imencode(".png", np.dstack([np.full((300, 300, 3), 0, np.uint8), np.clip(np.abs(g) * 9, 0, 40).astype(np.uint8)]))[1].tofile(str(a / "grain.png"))
    css = ("*{margin:0;padding:0;box-sizing:border-box}html,body{width:1080px;height:1920px;overflow:hidden}body{background:url(assets/ground.png)}"
           ".p{position:absolute;filter:drop-shadow(0 14px 13px rgba(10,10,20,.36))}.p img{display:block;width:100%}")
    (d / "index.html").write_text(f'<!doctype html><html lang="en"><head><meta charset="utf-8"><script src="assets/gsap.min.js"></script><style>{css}</style></head>'
                                  f'<body>{h}<script>var tl=gsap.timeline({{paused:true}});\n{js}tl.to({{}},{{duration:.01}},{s.get("seconds", 5)});window.tl=tl;</script></body></html>', encoding="utf-8")


def held(s, moves):
    """For each position, the one to photograph: a position where nothing has moved since the last is the last again."""
    busy = []
    for p in s["pieces"]:
        busy.append((p.get("at", 0), p.get("at", 0) + .75))
        busy += [(m["at"], m["at"] + m.get("for", .5)) for m in p.get("then", [])]
    out = [0]
    for k in range(1, moves + 1):
        out.append(k if any(a < k / STEP and b > (k - 1) / STEP for a, b in busy) else out[-1])
    return out


def make(spec, still):
    s = json.loads(spec.read_text(encoding="utf-8"))
    b = bank.root()
    bad = problems(s, b)
    if bad:
        sys.exit("ERROR: " + "\n       ".join(bad))
    fps, sec = Fraction(s.get("fps", "24000/1001")), float(s.get("seconds", 5))
    n = round(sec * fps)
    d = spec.with_suffix(".build")
    if d.exists():
        shutil.rmtree(d)
    page(s, d, b)
    moves = round(sec * STEP)
    shot = lambda fr: run(["node", LAYERED / "frames.mjs", d / "index.html", d / "f", str(STEP), 1, ",".join(map(str, fr))])
    if still:
        shot([moves])
        out = spec.with_suffix(".still.png")
        shutil.copy(d / "f" / f"{moves:06d}.png", out)
        shutil.rmtree(d)
        return print(out)
    use = held(s, moves)
    every = sorted(set(use))
    with ThreadPoolExecutor(2) as ex:
        list(ex.map(shot, (every[::2], every[1::2])))
    lst = "".join(f"file 'f/{use[min(moves, int(i / fps * STEP))]:06d}.png'\nduration {float(1 / fps):.9f}\n" for i in range(n))
    (d / "list.txt").write_text(lst, encoding="utf-8")
    out = spec.with_suffix(".mp4")
    run(["ffmpeg", "-v", "error", "-y", "-r", str(fps), "-f", "concat", "-safe", "0", "-i", d / "list.txt", "-frames:v", n, "-r", str(fps), "-vf", "format=rgb24,scale=out_color_matrix=bt709",
         "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-an", "-movflags", "+faststart", out])
    got = subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-show_entries", "stream=nb_read_packets,width,height", "-of", "csv=p=0", str(out)], capture_output=True, text=True).stdout.strip()
    if got != f"{W},{H},{n}":
        sys.exit(f"ERROR: wrote {got}, wanted {W},{H},{n}")
    run(["ffmpeg", "-v", "error", "-y", "-i", out, "-vf", f"fps=2,scale=216:-1,tile={round(sec * 2)}x1", "-frames:v", 1, spec.with_suffix(".sheet.png")])
    shutil.rmtree(d)
    print(f"{out}\n{spec.with_suffix('.sheet.png')}")


def demo():
    import tempfile

    import cv2
    import numpy as np
    with tempfile.TemporaryDirectory() as t:
        b = Path(t)
        (b / "cutouts").mkdir()
        a = np.zeros((120, 90, 4), np.uint8)
        a[10:110, 10:80] = (60, 120, 200, 255)
        a[10:60, 10:80, :3] = 235
        cv2.imwrite(str(b / "cutouts/clock.png"), a)
        ok = {"idea": "a clock eats the day", "ground": "#1E4A3C", "seconds": 5, "pieces": [
            {"card": "#E3B94F", "x": 540, "y": 900, "w": 600, "at": .3}, {"pic": "clock", "x": 540, "y": 900, "w": 400, "at": 1, "then": [{"at": 3, "rot": 20}]},
            {"card": "#E4572E", "shape": "torn", "x": 540, "y": 1300, "w": 500, "at": 1.8}]}
        assert problems(ok, b) == [], problems(ok, b)
        for change, why in (({"ground": "blue"}, "ground"), ({"pieces": ok["pieces"][:1]}, "3 to 8"), ({"idea": ""}, "one sentence"),
                            ({"pieces": [{**p, "at": .3} for p in ok["pieces"][::2]] + [{**ok["pieces"][1], "at": .3, "then": []}]}, "at once"),
                            ({"pieces": [*ok["pieces"][:2], {"pic": "cat", "x": 1, "y": 1, "w": 1, "at": 4.8}]}, "in the bank")):
            assert any(why in p for p in problems({**ok, **change}, b)), why
        halftone(b / "cutouts/clock.png", b / "h.png", 300)
        h = cv2.imread(str(b / "h.png"), cv2.IMREAD_UNCHANGED)
        assert h.shape[1] == 375 and h[0, 0, 3] == 0 and h[:230, 60:300, :3].mean() > h[270:, 60:300, :3].mean() + 40
        u = held(ok, 60)
        assert u[0] == u[3] == 0 and u[60] == u[50] < 45 and len(set(u)) < 45 and all(a <= b for a, b in zip(u, u[1:]))
        assert torn(1) == torn(1) != torn(2)
    print("collage demo ok")


def main():
    a = sys.argv[1:]
    if a == ["demo"]:
        return demo()
    if len(a) != 2 or a[0] not in ("still", "render"):
        sys.exit(__doc__)
    make(Path(a[1]).resolve(), a[0] == "still")


if __name__ == "__main__":
    main()
