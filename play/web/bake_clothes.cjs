// Records how the clothes hang: node play/web/bake_clothes.cjs [f|m ...]
// Run it after tools/characters/scripts/styles.py, pack.py, and build.sh, and run pack.py again afterwards.
// Every garment is simulated on the standing person until it settles. Its drape is written into
// clothes_f.bin and clothes_m.bin as it would lie on the body in its first pose, with the bones undone.
const fs = require('fs'), path = require('path'), L = require('./look.js'), { isMainThread, Worker, workerData, parentPort } = require('worker_threads');
const SECONDS = 8, at = f => path.join(__dirname, f);
/* The point that the given bones would move to `q`. */
function undo(b, bones, i, q) {
  const m = new Float64Array(12); for (let k = 0; k < 4; k++) for (let j = 0; j < 12; j++) m[j] += bones[b[i * 8 + k] * 12 + j] * b[i * 8 + 4 + k] / 255;
  const [a, B, c, x, d, e, f, y, g, h, I, z] = m, v = [q[0] - x, q[1] - y, q[2] - z], D = a * (e * I - f * h) - B * (d * I - f * g) + c * (d * h - e * g);
  return [((e * I - f * h) * v[0] + (c * h - B * I) * v[1] + (B * f - c * e) * v[2]) / D, ((f * g - d * I) * v[0] + (a * I - c * g) * v[1] + (c * d - a * f) * v[2]) / D, ((d * h - e * g) * v[0] + (B * g - a * h) * v[1] + (a * e - B * d) * v[2]) / D];
}
async function bake(sex) {
  const wasm = (await WebAssembly.instantiate(fs.readFileSync(at('dist/play.wasm')), {})).instance.exports; wasm.__wasm_call_ctors?.();
  const pack = async n => L.Pack.open(Uint8Array.from(fs.readFileSync(at(`pack/${n}_${sex}.bin.gz`))).buffer), clothes = L.openBody(await pack('body')), rig = new L.Rig(wasm, await pack('rig')), out = {};
  for (const n in clothes.garments) L.addGarment(clothes, await pack(n));
  for (const g of Object.values(clothes.garments).filter(L.isMoving)) {
    rig.stand(1, clothes.sole); const sim = new L.Drape(wasm, clothes, [g.name], { bare: true, rig, over: g.slot === 'top' ? .018 : 0 }), pose = L.standing(rig), sum = new Float64Array(g.n * 3), last = 60;
    let f, moved = 0; const spent = performance.now();
    // The mean of the last second, so that a breath or a swing is not baked in.
    for (let i = 0; i < SECONDS * 60; i++) { f = sim.step(pose); if (i >= SECONDS * 60 - last) for (let v = 0; v < g.n; v++) for (let k = 0; k < 3; k++) { const x = f[8 + v * 8 + k]; if (!Number.isFinite(x)) throw Error(`${g.name} is not finite`); sum[v * 3 + k] += x / last; } }
    const drape = new Float32Array(g.n * 3); for (let v = 0; v < g.n; v++) { const q = [0, 1, 2].map(k => sum[v * 3 + k]); moved = Math.max(moved, Math.hypot(...q.map((x, k) => x - f[8 + v * 8 + k]))); drape.set(undo(g.bones, pose.bones, v, q), v * 3); }
    console.log(`${sex} ${g.name.padEnd(11)} ${g.n} points, still moving ${(moved * 1000).toFixed(1)} mm, ${((performance.now() - spent) / SECONDS / 60).toFixed(1)} ms a frame`); out[g.name] = drape; sim.free();
  }
  const file = at(`clothes_${sex}.bin`), raw = Uint8Array.from(fs.readFileSync(file)), n = new Uint32Array(raw.buffer, 0, 1)[0], head = JSON.parse(Buffer.from(raw.buffer, 4, n).toString());
  for (const g of head.garments) if (out[g.name]) new Float32Array(raw.buffer, 4 + n + g.drape[0], g.drape[1]).set(out[g.name]);
  fs.writeFileSync(file, raw);
}
if (isMainThread) for (const sex of process.argv.length > 2 ? process.argv.slice(2) : ['f', 'm']) new Worker(__filename, { workerData: sex }).on('error', e => { console.error(e); process.exitCode = 1; });
else bake(workerData);
