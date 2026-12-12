// render.mjs sweepTemp, run in node with no Remotion install: Remotion's leftover temp folders (an assets copy per
// render and stills run, the bundle of a killed run) are removed once STALE_H old, and nothing else is touched. A
// day of renders once left 274 of them (80 GB) and filled the disk.
import fs from 'fs';
import os from 'os';
import path from 'path';
import assert from 'assert';
const src = fs.readFileSync(new URL('../plugins/ai-editor/remotion/render.mjs', import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const stale = src.match(/const STALE_H = [\d.]+;/), fn = src.match(/function sweepTemp\([\s\S]*?\n}\n/);
assert.ok(stale && fn, 'render.mjs defines STALE_H and sweepTemp');
assert.ok(/\nsweepTemp\(\);/.test(src), 'every render.mjs run sweeps first');
const sweepTemp = new Function('fs', 'os', 'path', `${stale[0]}\n${fn[0]}\nreturn sweepTemp;`)(fs, os, path);
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'sweep-test-'));
const make = (name, hoursOld) => {
  const p = path.join(dir, name); fs.mkdirSync(p); fs.writeFileSync(path.join(p, 'cut.mp4'), 'x');
  const t = (Date.now() - hoursOld * 3600e3) / 1000; fs.utimesSync(p, t, t); return p;
};
const oldAssets = make('remotion-v4.0.530-assetsy01kumjwbq', 5);
const oldBundle = make('remotion-webpack-bundle-01wLQh', 26);
const live = make('remotion-v4.0.530-assetsz1iku5v16h', 0.5);   // a render running now
const other = make('my-project-cache', 48);                     // not Remotion's
const nearly = make('remotion-webpack-bundle-abc', 2.9);         // under STALE_H
try {
  assert.equal(sweepTemp(dir), 2);
  assert.ok(!fs.existsSync(oldAssets) && !fs.existsSync(oldBundle), 'old Remotion folders removed');
  assert.ok(fs.existsSync(live) && fs.existsSync(nearly), 'a folder a running render may read stays');
  assert.ok(fs.existsSync(other), 'only remotion-* folders are touched');
  assert.equal(sweepTemp(path.join(dir, 'missing')), 0, 'a missing temp dir is fine');
} finally { fs.rmSync(dir, { recursive: true, force: true }); }
console.log('render sweep ok');
