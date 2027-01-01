// The same trousers and top, running, in every fabric: node play/web/verify_fabric.cjs (after build.sh).
// Stiff, heavy cloth must fold less sharply and follow the leg more calmly than soft cloth.
const fs = require('fs'), path = require('path'), assert = require('assert'), L = require('./look.js');
(async () => {
  const code = await WebAssembly.compile(fs.readFileSync(path.join(__dirname, 'dist/play.wasm'))), sex = 'f', pack = async n => L.Pack.open(Uint8Array.from(fs.readFileSync(path.join(__dirname, `pack/${n}_${sex}.bin.gz`))).buffer);
  const measure = async (name, stuff) => {
    const wasm = (await WebAssembly.instantiate(code, {})).exports; wasm.__wasm_call_ctors?.();
    const clothes = L.openBody(await pack('body')), rig = new L.Rig(wasm, await pack('rig')), g = L.addGarment(clothes, await pack(name)); rig.stand(1, clothes.sole);
    const sim = new L.Drape(wasm, clothes, [name], { rig, fabrics: { [name]: L.STUFF[stuff] } }), t = g.tris, at = (f, i) => [0, 1, 2].map(k => f[8 + i * 8 + k]), turn = (f, i) => [0, 1, 2].map(k => f[11 + i * 8 + k]);
    let sway = 0, fold = 0, folds = 0, shake = 0, shakes = 0, a, b;
    for (let s = 0; s < 150; s++) {
      const pose = rig.walk(1 / 60, 3.8), f = sim.step(pose); if (s < 60) { a = b; b = f; continue; }
      // Folds: how far the cloth turns per millimetre. Shake: how suddenly it changes speed.
      if (s % 10 === 0) for (let i = 0; i < t.length; i += 3) { const n = turn(f, t[i]), m = turn(f, t[i + 1]), d = Math.hypot(...at(f, t[i]).map((x, k) => x - at(f, t[i + 1])[k])) * 1000; if (d > 2) { fold += Math.acos(Math.min(1, n[0] * m[0] + n[1] * m[1] + n[2] * m[2])) * 57.3 / d; folds++; } }
      for (let i = 0; i < g.n; i += 3) { // Sway: how far it is from where the bones alone would carry it.
        const P = [0, 1, 2].map(k => g.drape[i * 3 + k]), h = [0, 0, 0]; for (let j = 0; j < 4; j++) for (let k = 0; k < 3; k++) { const q = g.bones[i * 8 + j] * 12 + k * 4, B = pose.bones; h[k] += g.bones[i * 8 + 4 + j] / 255 * (B[q] * P[0] + B[q + 1] * P[1] + B[q + 2] * P[2] + B[q + 3]); }
        sway += Math.hypot(...at(f, i).map((x, k) => x - h[k])) * 1000; shake += Math.hypot(...[0, 1, 2].map(k => f[8 + i * 8 + k] - 2 * b[8 + i * 8 + k] + a[8 + i * 8 + k])) * 1000; shakes++; } a = b; b = f;
    }
    sim.free(); return { sway: sway / shakes, fold: fold / folds, shake: shake / shakes };
  };
  for (const [name, stuffs] of [['wide', ['denim', 'twill', 'wool', 'fleece', 'poplin', 'jersey', 'nylon', 'crepe']], ['longsleeve', ['fleece', 'jersey']]]) {
    const got = {}; for (const s of stuffs) { got[s] = await measure(name, s); console.log(name.padEnd(11), s.padEnd(7), `sways ${got[s].sway.toFixed(1)} mm, folds ${got[s].fold.toFixed(2)} degrees a mm, shake ${got[s].shake.toFixed(2)} mm a frame`); }
    if (got.denim) { for (const soft of ['jersey', 'nylon', 'crepe']) assert(got.denim.fold < got[soft].fold * .9, `denim folds as sharply as ${soft}`); assert(got.denim.sway < got.crepe.sway * .6, 'denim swings like crepe'); assert(got.denim.sway < got.wool.sway, 'denim swings like suiting'); assert(got.denim.shake < got.crepe.shake, 'denim flutters like crepe'); }
    else assert(got.fleece.fold < got.jersey.fold, 'fleece folds as sharply as a T-shirt');
  }
  console.log('fabric passed');
})().catch(e => { console.error(e); process.exit(1); });
