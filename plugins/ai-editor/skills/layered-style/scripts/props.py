"""The pictures of the layered style: scenes.json items turned into HTML and one GSAP timeline (layers.py uses it).

Every item is paper: it slides in, settles, is nudged four times a second as if placed by hand, and slides out.
CSS carries each hidden start state: a GSAP fromTo with immediateRender:false shows the element until its time comes.
"""
import html

esc = lambda s: html.escape(str(s), quote=False)
CREAM, INK, TEAL, DEEP, RED, GOLD = "#FBF7EE", "#14263D", "#60CDB7", "#2FA48C", "#E4572E", "#E3B94F"
SIDES = {"below": (0, 420), "above": (0, -1000), "left": (-500, 0), "right": (500, 0)}
WIDTH = {"picture": 300, "form": 290, "number": 270, "calendar": 235, "checklist": 370, "notebook": 370, "door": 250, "sign": 220}
SPOTS = {3: ((110, 270, -9), (405, 170, 2), (700, 270, 9)),
         5: ((30, 430, -11), (190, 220, -6), (414, 150, 0), (685, 220, 6), (850, 430, 11))}
FAN_W = {3: 270, 5: 205}
MAX_AT_ONCE = 7

PAGE = '''<!doctype html><html lang="en"><head><meta charset="utf-8"><script src="assets/gsap.min.js"></script><style>%s
%s</style></head><body>%s<script>var tl=gsap.timeline({paused:true});
%s
tl.to({},{duration:.01},%f);window.tl=tl;</script></body></html>'''

CSS = f'''*{{margin:0;padding:0;box-sizing:border-box}}html,body{{width:1080px;height:1920px;overflow:hidden;background:transparent}}
.g{{position:absolute;color:{CREAM};white-space:nowrap;z-index:20}}.w{{display:inline-block;opacity:0}}
.ln.big{{font-family:big;letter-spacing:-.02em}}.ln.accent{{font-family:accent}}.ln.small{{font-family:small}}
.p{{position:absolute;opacity:0;filter:drop-shadow(0 16px 16px rgba(8,10,30,.42))}}.p img{{display:block;width:100%}}
.sheet{{background:{CREAM};border-radius:6px;color:{INK}}}.sheet i{{display:block;height:9px;margin-top:20px;border-radius:5px;background:#B9C6CF}}
.form{{padding:26px 24px 30px}}.form b{{display:block;font:27px/34px label}}.form em{{display:block;height:30px;margin:18px -8px 0;background:#8CF5E0;border-left:10px solid {DEEP};transform-origin:0 50%;transform:scaleX(0)}}
.number{{text-align:center;font-family:big}}.calendar{{text-align:center;overflow:hidden}}.calendar b{{display:block;background:{RED};color:#fff;font:34px/62px label}}.calendar span{{display:block;font-family:big}}
.list{{border-top:26px solid {GOLD};padding:20px 26px 26px}}.list b{{font:46px/56px accent;display:block}}.row{{min-height:70px;display:flex;align-items:center;gap:14px;font:32px/36px label}}
.box{{flex:none;width:50px;height:50px;border:4px solid {TEAL}}}.box svg{{display:block;width:42px;opacity:0}}.row s{{text-decoration:none;color:{DEEP};flex:none}}.row u{{text-decoration:none;display:block;clip-path:inset(0 100% 0 0)}}
.sign{{text-align:center;font-family:big;color:#8CF5E0;filter:drop-shadow(0 8px 12px rgba(8,10,30,.5))}}
.dw{{perspective:900px;position:relative}}.leaf{{position:relative;transform-origin:3% 50%}}.in{{position:absolute;left:4%;top:3%;width:92%;height:94%;background:#FFD98A;overflow:hidden;border:7px solid {CREAM}}}
.floor{{position:absolute;left:0;right:0;bottom:0;height:42%;background:#F4B860;clip-path:polygon(36% 0,64% 0,100% 100%,0 100%)}}.in img{{position:absolute;left:4%;top:22%;width:92%;opacity:0}}
.bars{{position:absolute;left:0;top:0;width:1080px;height:1300px;overflow:hidden;opacity:0}}.bar{{position:absolute;left:55px;top:170px;width:200px;height:1200px;background:{CREAM};text-align:center;font:46px/90px label;color:{INK};transform:translateY(1130px);box-shadow:0 16px 26px rgba(8,10,30,.4)}}.bar.r{{left:825px;background:{TEAL}}}
.title{{position:absolute;left:0;width:1080px;top:165px;text-align:center;color:{CREAM};text-shadow:0 6px 22px rgba(8,16,30,.55)}}.title i{{display:block;font-family:accent;color:#8CF5E0}}.title b{{display:block;font-family:big;letter-spacing:-.02em}}'''

TICK = f'<svg viewBox="0 0 60 60"><path d="M10 32 25 47 51 14" fill="none" stroke="{DEEP}" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/></svg>'
rows = lambda k, o=0: "".join(f'<i style="width:{(88, 64, 80, 46, 72, 84, 58)[(j + o) % 7]}%"></i>' for j in range(k))


def body(s, pid, w, ed, when, t0, need):
    """(html, js) inside one paper item."""
    kind, ws = s["kind"], ed["words"]
    if kind == "picture":
        return f'<img src="assets/{need(s["src"])}">', ""
    if kind == "form":
        js = ""
        if s.get("mark"):
            js = f'tl.to("#{pid} em",{{scaleX:1,duration:.3,ease:"power2.out"}},{when(ws, s["mark"], t0):.3f});'
        return f'<div class="sheet form"><b>{esc(s.get("text", "FORM"))}</b>{rows(3, len(pid))}{"<em></em>" if s.get("mark") else ""}{rows(2, len(pid) + 3)}</div>', js
    if kind == "number":
        return f'<div class="sheet number" style="font-size:{round(w * .85)}px;line-height:{round(w * 1.06)}px">{esc(s["text"])}</div>', ""
    if kind == "calendar":
        return f'<div class="sheet calendar"><b>{esc(s.get("label", "DAY"))}</b><span style="font-size:{round(w * .7)}px;line-height:{round(w * .85)}px">{esc(s["text"])}</span></div>', ""
    if kind == "sign":
        return f'<div class="sign" style="font-size:{round(w * 1.2)}px;line-height:{round(w * 1.2)}px">{esc(s["text"])}</div>', ""
    if kind == "door":
        js = ""
        if s.get("open"):
            t = when(ws, s["open"], t0) + s.get("_n", 0) * .16
            js = (f'tl.to("#{pid} .leaf",{{rotationY:-112,duration:.5,ease:"power2.inOut"}},{t:.3f});'
                  f'tl.fromTo("#{pid} .in img",{{scale:.3,opacity:0,y:60}},{{scale:1,opacity:1,y:0,duration:.4,ease:"power3.out",immediateRender:false}},{t + .25:.3f});')
        inside = f'<img src="assets/{need(s.get("inside", "envelope"))}">'
        return f'<div class="dw"><div class="in"><div class="floor"></div>{inside}</div><img class="leaf" src="assets/{need(s.get("src", "door-panel"))}"></div>', js
    if kind in ("checklist", "notebook"):
        js, li = "", ""
        first = when(ws, s["fill"], t0) if s.get("fill") else t0 + .5
        for j, line in enumerate(s["items"]):
            t = when(ws, line["at"], t0) if isinstance(line, dict) and "at" in line else first + j * (.42 if kind == "checklist" else .85)
            text = esc(line["text"] if isinstance(line, dict) else line)
            if kind == "checklist":
                li += f'<div class="row"><span class="box">{TICK}</span>{text}</div>'
                js += f'tl.fromTo("#{pid} .row:nth-of-type({j + 1}) svg",{{scale:0,opacity:0}},{{scale:1,opacity:1,duration:.28,ease:"back.out(2.5)",immediateRender:false}},{t:.3f});'
            else:
                li += f'<div class="row"><s>{j + 1}</s><u>{text}</u></div>'
                js += f'tl.to("#{pid} .row:nth-of-type({j + 1}) u",{{clipPath:"inset(0 0% 0 0)",duration:.7,ease:"sine.inOut"}},{t:.3f});'
        return f'<div class="sheet list"><b>{esc(s.get("text", ""))}</b>{li}</div>', js
    raise ValueError(f"scenes.json: unknown kind \"{kind}\" (picture, form, number, calendar, checklist, notebook, door, sign, bars, fan)")


def item(s, pid, ed, when, need, z=1):
    ws, kind = ed["words"], s["kind"]
    if kind not in WIDTH:
        raise ValueError(f"scenes.json: unknown kind \"{kind}\" (picture, form, number, calendar, checklist, notebook, door, sign, bars, fan)")
    t0 = when(ws, s["at"]) + s.get("_delay", 0)
    t1 = when(ws, s["until"], t0)
    if t1 - t0 < 1:
        raise ValueError(f"scenes.json: {kind} at \"{s['at']}\" is up for {t1 - t0:.1f} s; give it at least 1 s")
    w = s.get("w", WIDTH[kind])
    slot = s.get("slot", "top")
    x = s.get("x", {"left": 40, "right": 1040 - w}.get(slot, (1080 - w) / 2))
    y = s.get("y", 270 if slot in ("left", "right") else 140)
    rot = s.get("rot", {"left": -8, "right": 8}.get(slot, -3))
    fx, fy = SIDES[s.get("from", slot if slot in ("left", "right") else "below")]
    ox, oy = SIDES[s.get("to", slot if slot in ("left", "right") else "above")]
    inner, js = body(s, pid, w, ed, when, t0, need)
    a = max(0, t0 - .15)
    js = (f'gsap.set("#{pid}",{{rotation:{rot}}});tl.fromTo("#{pid}",{{x:{fx},y:{fy},rotation:{rot * 3 + 8},opacity:0}},{{x:0,y:0,rotation:{rot},opacity:1,duration:.42,ease:"power3.out",immediateRender:false}},{a:.3f});' + js)
    js += "".join(f'tl.set("#{pid} .b",{{rotation:{(1.1, -.9, .5, -1.2)[(q + len(pid)) % 4]},x:{(2, -2, 1, -1)[q % 4]}}},{a + .42 + q * .25:.3f});' for q in range(int(max(0, t1 - a - .7) / .25)))
    if t1 < ed["dur"] - .1:
        js += f'tl.to("#{pid}",{{x:{ox},y:{oy},rotation:{rot * 4 + 6},opacity:0,duration:.3,ease:"power2.in"}},{t1 - .3:.3f});'
    h = f'<div class="p" id="{pid}" style="left:{x:g}px;top:{y:g}px;width:{w}px;z-index:{s.get("z", z)}"><div class="b">{inner}</div></div>'
    return h, js + "\n", (a, t1)


def bars(s, pid, ed, when):
    """Two bars behind the shoulders. levels: [{"on": word, "left": 0-1, "right": 0-1}], a side left out keeps its height."""
    ws = ed["words"]
    t0 = when(ws, s["at"])
    t1 = when(ws, s["until"], t0)
    l, r = s["labels"]
    js = f'tl.set("#{pid}",{{opacity:1}},{t0 - .1:.3f});'
    for v in s["levels"]:
        t = when(ws, v["on"], t0 - .01)
        for side, c in (("left", ""), ("right", ".r")):
            if side in v:
                js += f'tl.to("#{pid} .bar{c or ":not(.r)"}",{{y:{round(560 * (1 - v[side]))},duration:.5,ease:"back.out(1.3)"}},{t - .1:.3f});'
    js += f'tl.to("#{pid}",{{y:700,opacity:0,duration:.3,ease:"power2.in"}},{t1 - .3:.3f});\n'
    return f'<div class="bars" id="{pid}"><div class="bar">{esc(l)}</div><div class="bar r">{esc(r)}</div></div>', js, (t0 - .1, t1)


def scenes(sc, ed, when, bank):
    """(html, js, [(start, end)], [files used]) of scenes.json."""
    ws, used, h, js, spans = ed["words"], {}, "", "", []

    def need(name):
        f = bank / "cutouts" / f"{name}.png"
        if not f.exists():
            near = ", ".join(sorted(p.stem for p in (bank / "cutouts").glob("*.png")))
            raise ValueError(f"scenes.json: no picture \"{name}\" in the graphics bank (has: {near or 'nothing yet'})")
        used[f.name] = f
        return f.name

    title = sc.get("title") or {}
    if any(title.get("lines", [])):
        t1 = when(ws, title.get("until", 5))
        a, b = (list(title["lines"]) + [""])[:2]
        size = lambda t, top: min(top, round(1720 / max(1, len(t))))
        h += (f'<div class="title" id="title"><i style="font-size:{size(a, 120)}px;line-height:1">{esc(a)}</i>'
              f'<b style="font-size:{size(b, 138)}px;line-height:1.08">{esc(b)}</b></div>')
        js += f'tl.to("#title",{{y:-500,opacity:0,duration:.3,ease:"power2.in"}},{t1 - .3:.3f});\n'
        spans.append((0.0, t1))
    clear = [(when(ws, c["from"]), when(ws, c["to"], when(ws, c["from"])) if c.get("to") else ed["dur"]) for c in sc.get("clear", [])]
    for n, s in enumerate(sc.get("scenes", [])):
        if s["kind"] == "bars":
            got = [bars(s, f"s{n}", ed, when)]
        elif s["kind"] == "fan":
            k = len(s["items"])
            if k not in SPOTS:
                raise ValueError("scenes.json: a fan holds 3 or 5 items")
            got = []
            for j, it in enumerate(s["items"]):
                x, y, rot = SPOTS[k][j]
                got.append(item({"w": FAN_W[k], "x": x, "y": y, "rot": rot, "at": s["at"], "until": s["until"], "_delay": j * .13, "_n": j,
                                 **({"open": s["open"]} if s.get("open") else {}), **it}, f"s{n}i{j}", ed, when, need, z=5 - abs(j - k // 2)))
        else:
            got = [item(s, f"s{n}", ed, when, need)]
        for a, b, span in got:
            for c0, c1 in clear:
                if span[0] < c1 - .3 and span[1] > c0 + .3:
                    raise ValueError(f"scenes.json: {s['kind']} at \"{s['at']}\" ({span[0]:.1f}-{span[1]:.1f} s) is inside a part kept clear of pictures ({c0:.1f}-{c1:.1f} s)")
            h, js = h + a, js + b
            spans.append(span)
    for t in [a for a, _ in spans]:
        up = sum(a <= t < b for a, b in spans)
        if up > MAX_AT_ONCE:
            raise ValueError(f"scenes.json: {up} pictures at once at {t:.1f} s; {MAX_AT_ONCE} at most")
    return h, js, spans, list(used.values())


def demo(ed, when):
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as t:
        b = Path(t)
        (b / "cutouts").mkdir()
        for n in ("clock", "door-panel", "envelope"):
            (b / "cutouts" / f"{n}.png").write_bytes(b"")
        ok = {"title": {"lines": ["do this", "after <it>"], "until": 1.5}, "scenes": [
            {"kind": "picture", "src": "clock", "at": "think", "until": "exceptionally"},
            {"kind": "fan", "at": "exceptionally", "until": "really", "open": "idea", "items": [{"kind": "door"}] * 3},
            {"kind": "bars", "at": "no idea#2", "until": 9, "labels": ["YOU", "THEM"], "levels": [{"on": "idea", "left": .5}, {"on": "all", "right": .9}]}]}
        h, js, spans, used = scenes(ok, ed, when, b)
        assert "after &lt;it&gt;" in h and len(spans) == 6 and {f.stem for f in used} == {"clock", "door-panel", "envelope"}
        for bad, why in (({"kind": "picture", "src": "cat", "at": "think", "until": 5}, "graphics bank"), ({"kind": "blob", "at": 1, "until": 5}, "unknown kind"),
                         ({"kind": "number", "text": 1, "at": "think", "until": "it"}, "at least 1 s")):
            try:
                scenes({"scenes": [bad]}, ed, when, b)
            except ValueError as e:
                assert why in str(e), e
                continue
            raise AssertionError(why)
        try:
            scenes({**ok, "clear": [{"from": "exceptionally", "to": "really"}]}, ed, when, b)
            raise AssertionError("a picture in a clear part passed")
        except ValueError as e:
            assert "kept clear" in str(e)
