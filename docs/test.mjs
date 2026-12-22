// Checks the web builder against build.py: for every combination of options, the patch made by docs/builder.js from
// docs/data.js must be byte for byte what build.py makes. Needs the game, python3 and clang, like build.py itself.
//     node docs/test.mjs <game.3ds, game.cia or code.bin>
import { createRequire } from 'node:module';
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const require = createRequire(import.meta.url);
const { DQ11Builder: B } = require('./builder.js');
const run = promisify(execFile);
const here = path.dirname(fileURLToPath(import.meta.url));
const data = JSON.parse(fs.readFileSync(path.join(here, 'data.js'), 'utf8').replace(/^[^{]*/, '').replace(/;\s*$/, ''));
const game = process.argv[2];
if (!game) { console.error('usage: node docs/test.mjs <game.3ds, game.cia or code.bin>'); process.exit(2); }

// the game's code, in a file of its own (so 400 builds don't each read gigabytes)
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'dq11web-'));
const fd = fs.openSync(game, 'r'), head = Buffer.alloc(0x20); fs.readSync(fd, head, 0, 0x20, 0);
const off = B.codeOffset(game, head, fs.fstatSync(fd).size, data.codeSize);
if (off < 0) { console.error('not a .3ds, a .cia or the code'); process.exit(2); }
const code = Buffer.alloc(data.codeSize); fs.readSync(fd, code, 0, data.codeSize, off);
const codeFile = path.join(tmp, 'code.bin'); fs.writeFileSync(codeFile, code);

let seed = 12345; const rnd = () => (seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648;
function flags(o) {
  const f = [];
  if (!o.tilt) f.push('--no-tilt'); if (!o.nudge) f.push('--no-nudge'); if (!o.skipIntro) f.push('--no-skip-intro');
  if (o.fastSpeed) f.push('BATTLE_SPEED=' + o.fastSpeed); else f.push('--no-fast-battles');
  if (o.mode === 'alt') f.push('--stereo'); if (o.mode === 'both') f.push('--stereo', '--both'); if (o.mode === 'cull') f.push('--cull'); if (o.mode === 'cullzl') f.push('--cull', '--zl');
  if (o.bars && o.mode !== 'none') f.push('--profile'); if (o.catchup) f.push('--catchup'); if (!o.fastForward) f.push('--no-fast-forward'); if (o.invert) f.push('--invert'); if (o.orbit) f.push('--orbit'); if (o.zrToggle) f.push('--zr-toggle');
  for (const [n, v] of Object.entries(o.values || {})) f.push(n + '=' + String(v));
  return f;
}
const cases = [];
for (const tilt of [1, 0]) for (const nudge of [1, 0]) for (const skipIntro of [1, 0]) for (const fastSpeed of [0, ...data.speeds])
  for (const mode of ['none', 'both', 'cull', 'cullzl', 'alt']) for (const bars of mode === 'none' ? [0] : [0, 1]) for (const catchup of [0, 1]) {
    const o = { tilt, nudge, skipIntro, fastSpeed, mode, bars, catchup };
    cases.push({ ...o, invert: false, orbit: rnd() < 0.5, fastForward: rnd() < 0.5, zrToggle: rnd() < 0.5, values: {} });   // the defaults
    const values = {};
    for (const [n, s] of Object.entries(data.settings)) values[n] = Math.round((s.min + rnd() * (s.max - s.min)) / s.step) * s.step;
    if (rnd() < 0.3) values.CULL_FADE = values.CULL_DIST;                  // fade off
    cases.push({ ...o, invert: rnd() < 0.5, orbit: rnd() < 0.5, fastForward: rnd() < 0.5, zrToggle: rnd() < 0.5, values }); // other settings
  }
let bad = 0, done = 0;
async function one(o, i) {
  const out = path.join(tmp, i + '.ips'), f = flags(o);
  await run('python3', [path.join(here, '..', 'mod', 'build.py'), codeFile, out, ...f]);
  const want = fs.readFileSync(out), got = Buffer.from(B.buildIps(data, o)); fs.unlinkSync(out);
  if (!want.equals(got)) { bad++; if (bad <= 5) console.log('DIFFERENT:', f.join(' ') || '(no options)', want.length, got.length); }
  done++;
}
const queue = cases.map((o, i) => [o, i]);
await Promise.all(Array.from({ length: os.cpus().length }, async () => { while (queue.length) { const [o, i] = queue.shift(); await one(o, i); } }));
fs.rmSync(tmp, { recursive: true });
console.log(`${done - bad}/${done} patches identical to build.py`);
process.exit(bad ? 1 : 0);
