// Wears every garment on both bodies through play.wasm: node play/web/verify_creator.cjs (after build.sh).
const fs = require('fs'), path = require('path'), assert = require('assert'), L = require('./look.js');
const only = process.argv[2];
(async () => {
  // Characters survive saving and sharing, and broken ones are repaired.
  for (const c of L.PRESETS) { assert.deepEqual(L.clean(c), c, c.name); assert.deepEqual(L.fromLink(L.toLink(c)), c); }
  for (const bad of [null, 7, [], { top: 'nothing', skinTone: 'red', height: 'x', name: '' }, { bottom: '__proto__' }]) { const c = L.clean(bad); assert.deepEqual(L.clean(c), c); for (const k in L.SLOTS) assert(L.SLOTS[k].some(o => o[0] === c[k]), k); }
  assert.equal(L.fromLink('%7Bbroken'), null); assert.equal(L.clean({ height: 9 }).height, 1.08); assert.equal(L.clean({ name: 'x'.repeat(99) }).name.length, 24);
  const code = await WebAssembly.compile(fs.readFileSync(path.join(__dirname, 'dist/play.wasm')));
  for (const sex of only ? [only] : ['f', 'm']) {
    const wasm = (await WebAssembly.instantiate(code, {})).exports; wasm.__wasm_call_ctors?.();
    const pack = async n => L.Pack.open(Uint8Array.from(fs.readFileSync(path.join(__dirname, `pack/${n}_${sex}.bin.gz`))).buffer), clothes = L.openBody(await pack('body')), G = clothes.garments; for (const n in G) L.addGarment(clothes, await pack(n));
    const rig = new L.Rig(wasm, await pack('rig')); assert(clothes.count <= clothes.hidden.length);
    for (const [name] of L.SLOTS.hair) if (name !== 'shaved') { const h = await pack(`hair_${name}`), p = h.floats(h.head.at); assert.equal(p.length, h.head.guides * h.head.points * 3); assert(p.every(Number.isFinite), name); }
    for (const slot of ['top', 'bottom', 'shoes']) for (const [name] of L.SLOTS[slot]) {
      const g = G[name]; if (!g) { assert(name === 'bare', `${name} is missing`); continue; }
      assert(g.verts.every(Number.isFinite) && g.drape.every(Number.isFinite), name); assert(g.tris.every(i => i < g.n), name);
      if (g.tex) assert(fs.existsSync(path.join(__dirname, 'tex', `${g.tex}.webp`)), `${name}: no picture`);
    }
    const tops = L.SLOTS.top.map(o => o[0]), bottoms = L.SLOTS.bottom.map(o => o[0]);
    for (let i = 0; i < Math.max(tops.length, bottoms.length); i++) for (const tuck of [false, true]) {
      const c = L.clean({ body: sex, top: tops[i % tops.length], bottom: bottoms[i % bottoms.length], tuck: tuck ? 'in' : 'out' }); if (tuck !== L.tucked(c)) continue;
      const names = L.wornBy(c).filter(n => L.isMoving(G[n])), sim = (rig.stand(1, clothes.sole), new L.Drape(wasm, clothes, names, { tuck, rig })), label = `${sex} ${c.top}${tuck ? ' tucked' : ''} + ${c.bottom}`;
      let f, start, spent = 0, frames = 0;
      const run = (n, speed, air = [0, 0, 0]) => { for (let k = 0; k < n; k++) { const pose = rig.walk(1 / 60, speed); for (let s = 0; s < pose.steps; s++) for (let j = 0; j < 3; j++) pose.records[s * L.RECORD + 267 + j] += air[j]; const t = performance.now(); f = sim.step(pose); spent += performance.now() - t; frames++; } };
      const total = names.reduce((n, x) => n + G[x].n, 0), check = s => { for (let k = 8; k < 8 + total * 8; k += 8) assert(Number.isFinite(f[k]) && f[k + 1] < .75 && f[k + 1] > -1.1 && Math.hypot(f[k], f[k + 2]) < 1.05, `${label}, ${s}: vertex ${(k - 8) / 8} is at ${f.slice(k, k + 3)}`); };
      run(1, 0); start = f.slice(0, 8 + total * 8); check('first');
      run(45, 0); let moved = []; for (let k = 8; k < start.length; k += 8) moved.push(Math.hypot(f[k] - start[k], f[k + 1] - start[k + 1], f[k + 2] - start[k + 2]));
      moved.sort((a, b) => a - b); const typical = moved[Math.floor(moved.length * .9)] ?? 0; check('standing'); if (!tuck) assert(typical < .02, `${label} was not baked settled: ${(typical * 1000).toFixed(1)} mm`);
      run(60, 1.5); check('walking'); run(70, 7); check('sprinting'); run(30, 7, [15, 0, 0]); check('strong wind'); run(30, 1.5, [0, 10, 0]); check('falling'); assert.equal(f[2], 0, `${label}: tore without cause`);
      let threads = 0; if (L.canRip(c)) { threads = sim.rip(false, 0, .03); assert(threads > 0, `${label}: no rip`); run(60, 3.9); check('ripped'); sim.freshen(); run(20, 0); check('fresh'); assert.equal(f[2], 0); }
      console.log(label.padEnd(30), `settled within ${(typical * 1000).toFixed(1)} mm, rip ${threads}, ${(spent / frames).toFixed(1)} ms/frame`); sim.free();
    }
  }
  console.log('creator passed');
})().catch(e => { console.error(e); process.exit(1); });
