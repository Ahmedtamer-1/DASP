// Plays the game's outfit through play.wasm: node play/web/verify_outfit.cjs (after build.sh).
const fs = require('fs'), path = require('path'), assert = require('assert'), L = require('./look.js');
(async () => {
  const w = (await WebAssembly.instantiate(fs.readFileSync(path.join(__dirname, 'dist/play.wasm')), {})).instance.exports; w.__wasm_call_ctors?.();
  const legs = {}; const raw = fs.readFileSync(path.join(__dirname, 'wardrobe.bin')), args = []; let at = 0, n;
  for (let m = 0; m < 2; m++) {
    n = raw.readUInt32LE(at); const k = raw.readUInt32LE(at + 4); at += 8; if (!m) legs.n = n;
    for (const [len, bytes] of [[n * 8, n * 32], [k, k * 4]]) { const p = w.blood_alloc(bytes, 16) >>> 0; new Uint8Array(w.memory.buffer).set(raw.subarray(at, at + bytes), p); args.push(p, len); at += bytes; }
  }
  const fit = w.fit_new(...args, 20), size = w.fit_wear_size(fit), skirtEnd = 8 + n * 6, out = w.blood_alloc(size * 4, 16) >>> 0; assert(fit);
  const torn = () => new Float32Array(w.memory.buffer, out, size)[3];
  const rig = new L.Rig(w, await L.Pack.open(Uint8Array.from(fs.readFileSync(path.join(__dirname, 'pack/rig_f.bin.gz'))).buffer));
  L.lend(w, ['worn_tights', 'worn_skirt'].map(x => L.shares(rig.skin(x))), (...a) => w.fit_bind(fit, ...a));
  // `speed` runs on the spot; `wind` is air that comes on top of it, as when falling or in a storm.
  const run = (name, frames, speed, wind, dt = 1 / 60) => {
    let spent = 0, low = 9, high = -9, wide = 0;
    for (let i = 0; i < frames; i++) {
      const pose = rig.walk(dt, speed); for (let s = 0; s < pose.steps; s++) for (let k = 0; k < 3; k++) pose.records[s * L.RECORD + 267 + k] += wind[k];
      const t = performance.now(), used = L.lend(w, [pose.records], (...a) => w.fit_wear(fit, ...a, pose.blend, out, size)); spent += performance.now() - t;
      const f = new Float32Array(w.memory.buffer, out, used); assert(f.every(Number.isFinite), name + ': not finite'); assert.equal(f[2], 0, name + ': the skirt tore');
      const hips = pose.bones[7]; // Measured from the hips, which bob and dip.
      for (let k = 8; k < skirtEnd; k += 6) { low = Math.min(low, f[k + 1] - hips); high = Math.max(high, f[k + 1] - hips); wide = Math.max(wide, Math.hypot(f[k], f[k + 2])); }
    }
    console.log(name.padEnd(11), `${torn()} threads snapped,`, `height ${low.toFixed(2)}..${high.toFixed(2)} m, reach ${wide.toFixed(2)} m, ${(spent / frames).toFixed(1)} ms/frame`);
    assert(high < .3 && low > -.45 && wide < .62, name + ': the skirt lost its shape');
  };
  run('stand', 60, 0, [0, 0, 0]); run('walk', 150, 1.5, [0, 0, 0]); run('run', 240, 3.9, [0, 0, 0]); run('sprint', 240, 7, [0, 0, 0]); run('fall', 90, 2, [0, 10, 0]);
  run('jump', 60, 3.9, [0, -4, 0]); run('storm', 60, 7, [15, 0, 0]); run('stop', 120, 0, [0, 0, 0]); run('144 Hz', 400, 3.9, [0, 0, 0], 1 / 144); run('20 Hz', 60, 3.9, [0, 0, 0], .05);
  assert.equal(torn(), 0, 'running must not tear whole tights');
  assert(w.fit_rip(fit, 1, .010) > 0); run('scraped', 60, 3.9, [0, 0, 0]); assert(torn() > 0);
  assert(w.fit_rip(fit, 0, .018) > 0); run('fell', 60, 3.9, [0, 0, 0]);
  for (let i = 0; i < 6; i++) { w.fit_rip(fit, 1, .010); run('slide ' + i, 20, 3.9, [0, 0, 0]); }
  run('torn sprint', 700, 7, [0, 0, 0]); run('torn stand', 60, 0, [0, 0, 0]);
  w.fit_freshen(fit); run('fresh', 30, 3.9, [0, 0, 0]); assert.equal(torn(), 0); assert(w.fit_rip(fit, 0, .018) > 0); run('again', 60, 3.9, [0, 0, 0]);
  w.fit_free(fit); console.log('outfit passed');
})().catch(e => { console.error(e); process.exit(1); });
