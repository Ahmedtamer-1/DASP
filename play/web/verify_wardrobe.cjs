// Runs the real garments through play.wasm: node play/web/verify_wardrobe.cjs (after build.sh).
const fs = require('fs'), path = require('path'), assert = require('assert');
const dist = path.join(__dirname, 'dist');
(async () => {
  const w = (await WebAssembly.instantiate(fs.readFileSync(path.join(dist, 'play.wasm')), {})).instance.exports; w.__wasm_call_ctors?.();
  const raw = fs.readFileSync(path.join(__dirname, 'wardrobe.bin')); let at = 0; const args = [], meshes = [];
  for (let m = 0; m < 2; m++) {
    const n = raw.readUInt32LE(at), k = raw.readUInt32LE(at + 4); at += 8;
    for (const [len, bytes] of [[n * 8, n * 32], [k, k * 4]]) { const p = w.blood_alloc(bytes, 16) >>> 0; new Uint8Array(w.memory.buffer).set(raw.subarray(at, at + bytes), p); args.push(p, len); at += bytes; }
    meshes.push({ n, k });
  }
  const fit = w.fit_new(...args, 15); assert(fit);
  const size = w.fit_frame_size(fit), out = w.blood_alloc(size * 4, 16) >>> 0, idx = w.blood_alloc(meshes[0].k * 4, 16) >>> 0;
  const legs = n => new Float32Array(w.memory.buffer, out, size).slice(32, 32 + n * 8), head = () => new Float32Array(w.memory.buffer, out, 32);
  let worst = 0, spent = 0, count = 0;
  const run = (frames, down, snag, x, y, gait, height = -.45, dist = 2.4) => { for (let i = 0; i < frames; i++) { const t = performance.now(); w.fit_frame(fit, 1 / 60, .7, Math.PI, 0, dist, height, down, snag, x, y, gait(i), out, size); const ms = performance.now() - t; spent += ms; count++; worst = Math.max(worst, ms); } };
  const report = s => { const h = head(), p = legs(meshes[0].n + meshes[1].n); assert(p.every(Number.isFinite), s + ': not finite'); console.log(s.padEnd(22), 'tights', h[22], 'skirt', h[23], 'engaged', h[24], `${(spent / count).toFixed(1)} ms/frame, worst ${worst.toFixed(1)}`); worst = spent = count = 0; return h; };
  const still = () => 0;
  const rest = legs(0) && (() => { run(1, 0, 0, 0, 0, still); return legs(meshes[0].n); })();
  run(120, 0, 0, 0, 0, still); assert.equal(report('standing')[22], 0);
  const now = legs(meshes[0].n); let drift = 0; for (let i = 0; i < now.length; i += 8) drift = Math.max(drift, Math.hypot(now[i] - rest[i], now[i + 1] - rest[i + 1], now[i + 2] - rest[i + 2]));
  console.log('largest creep at rest', (drift * 1000).toFixed(1), 'mm'); assert(drift < .03);
  run(180, 0, 0, 0, 0, i => .6 * Math.sin(i * .12)); let h = report('walking'); assert.equal(h[22] + h[23], 0, 'walking must not tear');
  run(60, 0, 0, 0, 0, still); report('stopped');
  run(4, 1, 1, .32, .1, still); h = report('snagged'); assert(h[24] && h[22] > 0); const first = h[22];
  run(180, 0, 0, 0, 0, still); h = report('run travelled'); assert(h[22] > first, 'a run should travel');
  assert(w.fit_indices(fit, 0, idx, meshes[0].k) < meshes[0].k);
  w.fit_mend(fit); run(200, 0, 0, 0, 0, still); assert.equal(report('mended')[22], 0); assert.equal(w.fit_indices(fit, 0, idx, meshes[0].k), meshes[0].k);
  run(12, 1, 1, .32, .43, still, -.35); h = report('skirt cut'); assert(h[23] > 0); run(120, 0, 0, 0, 0, i => .6 * Math.sin(i * .12)); report('walking torn');
  assert(w.fit_change(fit, 60, 0)); assert(w.fit_change(fit, 0, 0)); run(60, 0, 0, 0, 0, still); assert.equal(w.fit_indices(fit, 1, idx, meshes[0].k), 0); report('60 denier, no skirt');
  w.fit_free(fit); console.log('wardrobe passed');
})().catch(e => { console.error(e); process.exit(1); });
