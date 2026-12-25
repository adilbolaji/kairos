// Transparent PNG frames of a page with a paused GSAP timeline at window.tl.
//   node frames.mjs <page.html> <out dir> <fps, e.g. 24000/1001> <scale> <frames: "0-250" (end not included) or "0,40,90">
// Frames already on disk are kept, so a stopped run carries on. Uses the browser the motion tools installed.
import { createRequire } from "node:module";
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, renameSync } from "node:fs";
import { join, resolve } from "node:path";
import { homedir } from "node:os";
import { pathToFileURL } from "node:url";

const [page, out, fps, scale, want] = process.argv.slice(2);
if (!want) { console.error("usage: frames.mjs <page.html> <out dir> <fps> <scale> <frames>"); process.exit(2); }
const [num, den = 1] = fps.split("/").map(Number);
const list = want.includes("-") ? (([a, b]) => Array.from({ length: b - a }, (_, i) => a + i))(want.split("-").map(Number)) : want.split(",").map(Number);
const file = (f) => join(out, String(f).padStart(6, "0") + ".png");
mkdirSync(out, { recursive: true });
const todo = list.filter((f) => !existsSync(file(f)));
if (!todo.length) process.exit(0);

const motion = join(process.env.AI_EDITOR_HOME || join(homedir(), ".ai-video-editor"), "motion");
let puppeteer, chrome;
try {
  puppeteer = createRequire(join(motion, "package.json"))("puppeteer-core");
  const bin = join(motion, "node_modules", ".bin", process.platform === "win32" ? "hyperframes.cmd" : "hyperframes");
  chrome = execFileSync(bin, ["browser", "path"], { encoding: "utf8", shell: process.platform === "win32" }).trim().split(/\r?\n/).pop();
} catch { console.error("ERROR: the motion tools are not installed (setup.py motion)"); process.exit(2); }

const b = await puppeteer.launch({ executablePath: chrome, headless: true, args: ["--allow-file-access-from-files"] });
let bad = 0;
try {
  const p = await b.newPage();
  p.on("pageerror", (e) => { bad++; console.error("page error:", e.message); });
  await p.setViewport({ width: 1080, height: 1920, deviceScaleFactor: Number(scale) });
  await p.goto(pathToFileURL(resolve(page)).href);
  await p.evaluate(async () => {
    await Promise.all([...document.fonts].map((f) => f.load()));
    await Promise.all([...document.images].map((i) => i.decode()));
  });
  for (const f of todo) {
    await p.evaluate((t) => { window.tl.time(t, false); }, (f * den) / num);
    await p.screenshot({ path: file(f).replace(/png$/, "tmp.png"), omitBackground: true });
    renameSync(file(f).replace(/png$/, "tmp.png"), file(f));
  }
} finally { await b.close(); }
process.exit(bad ? 1 : 0);
