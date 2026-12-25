#!/usr/bin/env python3
"""The graphics bank: pictures cut out like paper, each with its source and licence. <library>/graphics-bank/.

    run.py bank.py list                        every cut-out, its size, and which have no source on record
    run.py bank.py find "old telephone" [more ...] [--n 12]    free pictures (CC0 or public domain) from Wikimedia Commons and Openverse, with a sheet
    run.py bank.py add <image> <name> --how HOW --source URL --licence "cc0 1.0" [--title T] [--box x0,y0,x1,y1] [--height 640]
    run.py bank.py sheet                       contact-sheet.png of everything
    run.py bank.py demo                        self-check, no network

HOW: rect (a photo or page, straight edges), white (an object on white), object (an object on a plain backdrop),
     alpha (already cut out). --box is in % of the picture. `own` as the source for the user's own photo.
Only pictures free for commercial use go in: no licence or no source, no add. fonts/ holds the style's typefaces.
"""
import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
from ai_editor import library, net  # noqa: E402

FREE = re.compile(r"^(cc0|pdm|public domain|cc by( |$)|cc-by( |$)|own|licensed)", re.I)   # never NC, ND or SA
FONTS = {"big": "ClashDisplay-700", "accent": "InstrumentSerif-Italic", "small": "CabinetGrotesk-500",
         "label": "CabinetGrotesk-800", "hand": "CaveatBrush"}


def root():
    p = Path(library.path()) / "graphics-bank"
    p.mkdir(parents=True, exist_ok=True)
    return p


def sources(bank):
    try:
        return json.loads((bank / "sources.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def paper(rgb, mask, border=12, seed=4):
    """A cut-out: the picture inside mask, a cream paper edge with a slight scissors wobble, a little print grain."""
    import cv2
    import numpy as np
    rng = np.random.default_rng(seed)
    p = border * 3
    rgb = cv2.copyMakeBorder(rgb, p, p, p, p, cv2.BORDER_REPLICATE)
    m = cv2.copyMakeBorder(mask, p, p, p, p, cv2.BORDER_CONSTANT, value=0)
    wob = cv2.resize(rng.normal(size=(m.shape[0] // 30 + 2, m.shape[1] // 30 + 2)).astype(np.float32),
                     (m.shape[1], m.shape[0]), interpolation=cv2.INTER_CUBIC) * 1.7
    d = cv2.distanceTransform(255 - (m > 127).astype(np.uint8) * 255, cv2.DIST_L2, 5) + wob
    a = np.clip(border - d + .5, 0, 1)
    k = (m.astype(np.float32) / 255)[..., None]
    out = rgb * k + np.array([238, 246, 250.]) * (1 - k)
    out += rng.normal(0, 5, out.shape[:2])[..., None]
    return np.dstack([np.clip(out, 0, 255), a * 255]).astype(np.uint8)


def mask_of(im, how):
    import cv2
    import numpy as np
    h, w = im.shape[:2]
    if how == "rect":
        return np.full((h, w), 255, np.uint8)
    if how == "alpha":
        if im.shape[2] < 4:
            sys.exit("ERROR: --how alpha needs a picture that is already cut out (PNG with transparency)")
        return im[..., 3]
    if how == "white":
        m = (im[..., :3].min(2) < 222).astype(np.uint8) * 255
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5)))
        z = np.zeros_like(m)
        cs = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]
        cv2.drawContours(z, [c for c in cs if cv2.contourArea(c) > 60], -1, 255, -1)
        return z
    m = np.zeros((h, w), np.uint8)
    cv2.setRNGSeed(1)
    cv2.grabCut(im[..., :3].copy(), m, (int(w * .02), int(h * .02), int(w * .96), int(h * .96)), np.zeros((1, 65)), np.zeros((1, 65)), 6, cv2.GC_INIT_WITH_RECT)
    m = np.where((m == 1) | (m == 3), 255, 0).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    keep = [i for i in range(1, n) if st[i, 4] > .02 * m.sum() / 255]
    return np.where(np.isin(lab, keep), 255, 0).astype(np.uint8)


def add(bank, image, name, how, source, licence, title="", box=None, height=640):
    import cv2
    import numpy as np
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name):
        sys.exit("ERROR: the name is lowercase words with dashes, like old-telephone")
    if not FREE.match(licence or "") or not source:
        sys.exit("ERROR: only pictures free for commercial use, with their source: --source URL --licence \"cc0 1.0\" (or own / own)")
    im = cv2.imdecode(np.fromfile(str(image), np.uint8), cv2.IMREAD_UNCHANGED)
    if im is None:
        sys.exit(f"ERROR: cannot read {image}")
    im = cv2.cvtColor(im, cv2.COLOR_GRAY2BGR) if im.ndim == 2 else im
    if box:
        h, w = im.shape[:2]
        im = im[int(box[1] / 100 * h):int(box[3] / 100 * h), int(box[0] / 100 * w):int(box[2] / 100 * w)]
    m = mask_of(im, how)
    x, y, w, h = cv2.boundingRect(m)
    if w * h < 400:
        sys.exit("ERROR: nothing left after the cut; try another --how")
    im, m = im[y:y + h, x:x + w, :3], m[y:y + h, x:x + w]
    s = height / h
    im, m = (cv2.resize(v, None, fx=s, fy=s, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC) for v in (im, m))
    (bank / "cutouts").mkdir(exist_ok=True)
    (bank / "originals").mkdir(exist_ok=True)
    dst = bank / "cutouts" / f"{name}.png"
    if dst.exists():
        sys.exit(f"ERROR: {name} is already in the bank; pick another name")
    cv2.imencode(".png", paper(im, cv2.GaussianBlur(m, (0, 0), 1.5) if how != "rect" else m))[1].tofile(str(dst))
    (bank / "originals" / f"{name}{Path(image).suffix.lower()}").write_bytes(Path(image).read_bytes())
    s = sources(bank)
    s[name] = {"title": title, "licence": licence, "page": source}
    (bank / "sources.json").write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")
    return dst


def sheet(files, out, size=285, cols=6, ground="#5b4bb0"):
    from PIL import Image, ImageDraw
    if not files:
        sys.exit("nothing to show")
    im = Image.new("RGB", (cols * (size + 15), -(-len(files) // cols) * (size + 45)), ground)
    d = ImageDraw.Draw(im)
    for i, f in enumerate(files):
        x, y = i % cols * (size + 15), i // cols * (size + 45)
        a = Image.open(f).convert("RGBA")
        a.thumbnail((size, size))
        im.paste(a, (x, y + 24), a)
        d.text((x + 4, y + 4), Path(f).stem, fill="white", font_size=14)
    im.save(out)
    print(out)


def get(url, tries=3):
    """One request at a time, a second apart, and a wait when the site asks for one: free archives block anything faster."""
    for k in range(tries):
        time.sleep(1)
        try:
            return net.urlopen(urllib.request.Request(url, headers={"User-Agent": "graphics-bank/1.0"}), timeout=30).read()
        except urllib.error.HTTPError as e:
            if e.code != 429 or k == tries - 1:
                raise
            wait = str(e.headers.get("Retry-After") or "")
            time.sleep(min(60, int(wait) if wait.isdigit() else 15 * (k + 1)))


def commons_rows(d):
    """Wikimedia Commons' answer as [{url, title, licence, page}]: public domain and CC0 only, best match first."""
    out = []
    for x in sorted((d.get("query") or {}).get("pages", {}).values(), key=lambda x: x.get("index", 0)):
        i = (x.get("imageinfo") or [{}])[0]
        lic = ((i.get("extmetadata") or {}).get("LicenseShortName") or {}).get("value", "")
        if i.get("thumburl") and re.match(r"(cc0|public domain|pdm)", lic, re.I):
            out.append({"url": i["thumburl"], "title": x["title"].removeprefix("File:"), "licence": lic, "page": i.get("descriptionurl")})
    return out


def pictures(**k):
    """Commons pictures at its ready-made sizes. A picture smaller than the size asked for comes back as the original,
    which the site limits hard, so those are asked for again one size down."""
    out, small = commons_rows(wiki(prop="imageinfo", iiprop="url|extmetadata", iiurlwidth=960, iiextmetadatafilter="LicenseShortName", **k)), {}
    ask = [r["title"] for r in out if "/thumb/" not in r["url"]]
    for i in range(0, len(ask), 25):
        for r in commons_rows(wiki(titles="|".join("File:" + t for t in ask[i:i + 25]), prop="imageinfo", iiprop="url|extmetadata", iiurlwidth=500,
                                   iiextmetadatafilter="LicenseShortName")):
            small[r["title"]] = r
    return [small.get(r["title"], r) for r in out]


def commons(query, n):
    return pictures(generator="search", gsrnamespace=6, gsrlimit=n, gsrsearch=f"{query} filetype:bitmap")


def wiki(**k):
    """Commons' API. It answers a busy search with an error inside a normal page, which is not "nothing found"."""
    d = json.loads(get("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({"action": "query", "format": "json", **k})))
    if "error" in d:
        raise ValueError(d["error"].get("info", "error")[:80])
    return d


def index(bank):
    """Names of the Pearson Scott Foresman dictionary engravings (about 4,600, public domain, black on white), kept for 90 days."""
    f = bank / "_incoming" / "engravings.json"
    if f.exists() and time.time() - f.stat().st_mtime < 90 * 86400:
        return json.loads(f.read_text(encoding="utf-8"))
    names, more = [], {}
    while more is not None:
        d = wiki(list="categorymembers", cmtitle="Category:Pearson Scott Foresman publisher", cmtype="file", cmlimit=500, **more)
        names += [x["title"] for x in d["query"]["categorymembers"]]
        more = d.get("continue")
    f.parent.mkdir(exist_ok=True)
    f.write_text(json.dumps(names), encoding="utf-8")
    return names


def matches(names, query):
    """Engravings named for any word of the query: an exact name first, then the shorter names."""
    ws = [w for w in re.findall(r"[a-z]+", query.lower()) if len(w) > 2]
    out = []
    for t in names:
        have = re.findall(r"[a-z]+", re.sub(r"\(PSF\)|\.\w+$|^File:", "", t).lower())
        hit = sum(any(h in (w, w + "s", w + "es") for h in have) for w in ws)
        if hit:
            out.append((-hit, len(have), t))
    return [t for _, _, t in sorted(out)]


def engravings(query, n, bank=None):
    ts = matches(index(bank or root()), query)[:min(n, 20)]
    return pictures(titles="|".join(ts)) if ts else []


def openverse(query, n):
    q = urllib.parse.urlencode({"q": query, "license": "cc0,pdm", "page_size": n})
    return [{"url": x["url"], "title": x.get("title"), "licence": f"{x['license']} {x.get('license_version') or ''}".strip(), "page": x.get("foreign_landing_url")}
            for x in json.loads(get(f"https://api.openverse.org/v1/images/?{q}", tries=1))["results"]]


def find(bank, query, n=12):
    """Dictionary engravings, then the rest of Commons, then Openverse. Pictures land in _incoming/<query>/ with their page and licence."""
    from PIL import Image
    d = bank / "_incoming" / re.sub(r"[^a-z0-9]+", "-", query.lower()).strip("-")
    d.mkdir(parents=True, exist_ok=True)
    rows, found = [], []
    for site in (engravings, commons, openverse):
        try:      # Openverse stops answering after 10 searches a day without an account: the other site still counts
            found += site(query, n - len(found)) if len(found) < n else []
        except (OSError, ValueError, KeyError) as e:
            print(f"  {site.__name__} did not answer: {e}", file=sys.stderr)
    for k, x in enumerate(found, 1):
        f = d / f"{k:02d}.png"
        try:
            f.write_bytes(get(x["url"]))
            im = Image.open(f)
            im.load()
            im.thumbnail((1600, 1600))
            im.convert("RGBA" if "A" in im.getbands() else "RGB").save(f)
        except Exception as e:   # one dead link never stops the search
            f.unlink(missing_ok=True)
            print(f"  skipped {k}: {e}", file=sys.stderr)
            continue
        rows.append({"file": f.name, **{a: x[a] for a in ("title", "licence", "page")}})
        print(f"{f}\n  {x['title']} | {x['licence']} | {x['page']}")
    (d / "found.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    if rows:
        sheet([d / r["file"] for r in rows], d / "sheet.png")
    else:
        print("nothing free found; try a plainer word")


def demo():
    import tempfile

    import cv2
    import numpy as np
    with tempfile.TemporaryDirectory() as t:
        b = Path(t)
        im = np.full((200, 300, 3), 255, np.uint8)
        cv2.circle(im, (150, 100), 60, (40, 90, 200), -1)
        cv2.imwrite(str(b / "a.png"), im)
        out = cv2.imread(str(add(b, b / "a.png", "red-dot", "white", "own", "own", height=300)), cv2.IMREAD_UNCHANGED)
        assert out.shape[2] == 4 and out[out.shape[0] // 2, out.shape[1] // 2, 3] == 255 and out[0, 0, 3] == 0
        assert sources(b)["red-dot"]["licence"] == "own"
        for lic, src in (("cc by-nc 4.0", "https://x"), ("cc by-sa 4.0", "https://x"), ("", "https://x"), ("cc0 1.0", "")):
            try:
                add(b, b / "a.png", "no", "white", src, lic)
            except SystemExit:
                continue
            raise AssertionError(f"added with {lic!r} {src!r}")
    one = lambda lic: {"title": "File:A.jpg", "index": 1, "imageinfo": [{"thumburl": "u", "descriptionurl": "p", "extmetadata": {"LicenseShortName": {"value": lic}}}]}
    got = commons_rows({"query": {"pages": {"1": one("CC BY-SA 4.0"), "2": one("Public domain"), "3": {"title": "File:B.jpg"}}}})
    assert [x["licence"] for x in got] == ["Public domain"] and commons_rows({}) == []
    names = ["File:Key (PSF).png", "File:Skeleton Key 2 (PSF).png", "File:Monkey (PSF).png", "File:Keys (PSF).svg"]
    assert matches(names, "a key") == ["File:Key (PSF).png", "File:Keys (PSF).svg", "File:Skeleton Key 2 (PSF).png"]
    print("bank demo ok")


def main():
    if sys.argv[1:] == ["demo"]:
        return demo()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = ap.add_subparsers(dest="cmd", required=True)
    s.add_parser("list")
    s.add_parser("sheet")
    f = s.add_parser("find")
    f.add_argument("query", nargs="+")
    f.add_argument("--n", type=int, default=12)
    a = s.add_parser("add")
    a.add_argument("image")
    a.add_argument("name")
    a.add_argument("--how", required=True, choices=("rect", "white", "object", "alpha"))
    a.add_argument("--source", required=True)
    a.add_argument("--licence", required=True)
    a.add_argument("--title", default="")
    a.add_argument("--box", type=lambda v: [float(x) for x in v.split(",")])
    a.add_argument("--height", type=int, default=640)
    o = ap.parse_args()
    b = root()
    if o.cmd == "add":
        print(add(b, o.image, o.name, o.how, o.source, o.licence, o.title, o.box, o.height))
    elif o.cmd == "find":
        for q in o.query:
            find(b, q, o.n)
    elif o.cmd == "sheet":
        sheet(sorted((b / "cutouts").glob("*.png")), b / "contact-sheet.png")
    else:
        from PIL import Image
        src = sources(b)
        for p in sorted((b / "cutouts").glob("*.png")):
            print(f"{p.stem:18} {'x'.join(map(str, Image.open(p).size))}{'' if p.stem in src else '   (no source on record)'}")
        for k, f in FONTS.items():
            if not (b / "fonts" / f"{f}.woff2").exists():
                print(f"missing font: fonts/{f}.woff2 ({k})")


if __name__ == "__main__":
    main()
