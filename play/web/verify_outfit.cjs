// Plays the game's outfit through play.wasm: node play/web/verify_outfit.cjs (after build.sh).
const fs = require('fs'), path = require('path'), assert = require('assert');
(async () => {
  const w = (await WebAssembly.instantiate(fs.readFileSync(path.join(__dirname, 'dist/play.wasm')), {})).instance.exports; w.__wasm_call_ctors?.();
  const raw = fs.readFileSync(path.join(__dirname, 'wardrobe.bin')), args = []; let at = 0, n;
  for (let m = 0; m < 2; m++) {
    n = raw.readUInt32LE(at); const k = raw.readUInt32LE(at + 4); at += 8;
    for (const [len, bytes] of [[n * 8, n * 32], [k, k * 4]]) { const p = w.blood_alloc(bytes, 16) >>> 0; new Uint8Array(w.memory.buffer).set(raw.subarray(at, at + bytes), p); args.push(p, len); at += bytes; }
  }
  const fit = w.fit_new(...args, 20), size = 3 + n * 6, out = w.blood_alloc(size * 4, 16) >>> 0; assert(fit);
  let stride = 0;
  const run = (name, frames, walk, wind, dt = 1 / 60) => {
    let spent = 0, low = 9, high = -9, wide = 0;
    for (let i = 0; i < frames; i++) {
      stride += dt * 10 * walk; const t = performance.now(); w.fit_wear(fit, dt, walk * Math.sin(stride), ...wind, out, size); spent += performance.now() - t;
      const f = new Float32Array(w.memory.buffer, out, size); assert(f.every(Number.isFinite), name + ': not finite'); assert.equal(f[2], 0, name + ': the skirt tore');
      for (let k = 3; k < size; k += 6) { low = Math.min(low, f[k + 1]); high = Math.max(high, f[k + 1]); wide = Math.max(wide, Math.hypot(f[k], f[k + 2])); }
    }
    console.log(name.padEnd(8), `height ${low.toFixed(2)}..${high.toFixed(2)} m, reach ${wide.toFixed(2)} m, ${(spent / frames).toFixed(1)} ms/frame`);
    assert(high < .2 && low > -.45 && wide < .55, name + ': the skirt lost its shape');
  };
  run('stand', 60, 0, [0, 0, 0]); run('run', 240, 1, [0, 0, 8]); run('sprint', 240, 1, [0, 0, 19]); run('fall', 90, .5, [0, 20, 6]);
  run('jump', 60, 1, [0, -8, 10]); run('dash', 60, 1, [30, 0, 0]); run('stop', 120, 0, [0, 0, 0]); run('144 Hz', 400, 1, [0, 0, 10], 1 / 144); run('20 Hz', 60, 1, [0, 0, 10], .05);
  w.fit_free(fit); console.log('outfit passed');
})().catch(e => { console.error(e); process.exit(1); });
