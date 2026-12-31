// Records how the clothes hang: node play/web/bake_clothes.cjs [f|m ...]
// Run it after tools/characters/scripts/styles.py and build.sh. Every garment is simulated on the
// standing body until it settles, and its drape is written back into clothes_f.bin and clothes_m.bin.
const fs = require('fs'), path = require('path'), { readClothes, isMoving, Drape, Rig } = require('./look.js');
const SECONDS = 8;
(async () => {
  const code = fs.readFileSync(path.join(__dirname, 'dist/play.wasm'));
  for (const sex of process.argv.length > 2 ? process.argv.slice(2) : ['f', 'm']) {
    const file = path.join(__dirname, `clothes_${sex}.bin`), raw = Uint8Array.from(fs.readFileSync(file)), clothes = readClothes(raw.buffer);
    const wasm = (await WebAssembly.instantiate(code, {})).instance.exports; wasm.__wasm_call_ctors?.();
    const rig = new Rig(wasm, Uint8Array.from(fs.readFileSync(path.join(__dirname, `rig_${sex}.bin`))).buffer);
    for (const g of Object.values(clothes.garments).filter(isMoving)) {
      const sim = new Drape(wasm, clothes, [g.name], { bare: true, rig });
      let f, before, moved = 0, spent = performance.now();
      for (let i = 0; i < SECONDS * 60; i++) { if (i === SECONDS * 60 - 30) before = f; f = sim.step(); }
      spent = (performance.now() - spent) / (SECONDS * 60);
      for (let i = 0; i < g.n; i++) { for (let k = 0; k < 3; k++) { const x = f[8 + i * 8 + k]; if (!Number.isFinite(x)) throw Error(`${g.name} is not finite`); g.drape[i * 3 + k] = x; } moved = Math.max(moved, Math.hypot(...[0, 1, 2].map(k => f[8 + i * 8 + k] - before[8 + i * 8 + k]))); }
      console.log(`${sex} ${g.name.padEnd(11)} ${g.n} points, still moving ${(moved * 1000).toFixed(1)} mm in the last half second, ${spent.toFixed(1)} ms a frame`);
      sim.free();
    }
    fs.writeFileSync(file, raw);
  }
})().catch(e => { console.error(e); process.exit(1); });
