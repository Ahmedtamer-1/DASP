/* Characters made in the creator: their clothes, colors, simulation, and drawing. Shared by
   creator.html, index.html, bake_clothes.cjs, and verify_creator.cjs.

   A character is a small plain object, see `PRESETS`. Bodies, clothes, hair, and skeletons come from
   play/web/pack, which tools/characters/scripts/pack.py writes. person.js holds the materials. */
(root => {
const P = typeof module !== 'undefined' ? require('./person.js') : root.DaspPerson, { BONES, SKIN, STUFF } = P;
const SLOTS = {
  body: [['f', 'Woman'], ['m', 'Man']],
  hair: [['bob', 'Bob'], ['curly', 'Curly'], ['long', 'Long'], ['ponytail', 'Ponytail'], ['bun', 'Bun'], ['shaved', 'Shaved']],
  top: [['tee', 'T-shirt'], ['oversized', 'Oversized tee'], ['longsleeve', 'Long sleeve'], ['hoodie', 'Hoodie'], ['shirt', 'Shirt'], ['striped', 'Striped shirt'], ['jacket', 'Field jacket'], ['suit', 'Suit and tie'], ['crop', 'Cropped tee'], ['tank', 'Tank']],
  print: [['plain', 'Plain'], ['stripes', 'Stripes'], ['band', 'Band'], ['sun', 'Sun']],
  tuck: [['out', 'Out'], ['in', 'Tucked in']],
  bottom: [['baggy', 'Baggy jeans'], ['jeans', 'Straight jeans'], ['slim', 'Slim jeans'], ['cargo', 'Cargos'], ['wide', 'Wide leg'], ['trousers', 'Suit trousers'], ['joggers', 'Joggers'], ['track', 'Track pants'], ['shorts', 'Shorts'], ['skirt', 'Skirt'], ['midi', 'Midi skirt']],
  rips: [['none', 'Whole'], ['knees', 'Ripped knees']],
  legs: [['bare', 'None'], ['sheer', 'Sheer tights'], ['opaque', 'Opaque tights']],
  shoes: [['sneakers', 'Sneakers'], ['boots', 'Boots'], ['leather', 'Leather shoes'], ['bare', 'Barefoot']],
  freckles: [['none', 'None'], ['light', 'Light'], ['many', 'Many']],
  moles: [['none', 'None'], ['one', 'Beauty mark'], ['some', 'Several']],
  blush: [['none', 'None'], ['soft', 'Soft'], ['strong', 'Strong']],
  scar: [['none', 'None'], ['brow', 'Brow'], ['cheek', 'Cheek'], ['lip', 'Lip']],
  brows: [['thin', 'Thin'], ['natural', 'Natural'], ['full', 'Full']],
  stubble: [['none', 'None'], ['light', 'Light'], ['heavy', 'Heavy']],
  lips: [['bare', 'Bare'], ['rose', 'Rose'], ['nude', 'Nude'], ['red', 'Red'], ['plum', 'Plum']],
};
/* Colors are written as the page shows them. */
const COLORS = {
  skinTone: ['#efb79c', '#e1aa90', '#c79176', '#a6765f', '#825d4c', '#62473b'],
  hairColor: ['#17120f', '#4a2f20', '#8a5a33', '#c9a25f', '#9c3b22', '#b9bcc2', '#5a6fd0', '#d06a9c'],
  eyeColor: ['#5a3620', '#2e1c12', '#8a6a35', '#5d7a4a', '#4f7fa6', '#83909c'],
  topColor: ['#f0ede6', '#1b1c20', '#8d9299', '#b3372f', '#2f5d50', '#2c4a85', '#e0a53a', '#c9a7c7'],
  accent: ['#f0ede6', '#1b1c20', '#d8432f', '#f0ab2e', '#3fa796', '#4a74d6'],
  bottomColor: ['#33507d', '#7f9fc4', '#1d1f26', '#c7b795', '#5d6545', '#8b8d92', '#6b2c39', '#e7e2d6'],
  shoesColor: ['#f2f0ea', '#1c1c1f', '#b3372f', '#7a4d2c', '#3b5fa8', '#d8b04a'],
};
/* What a face has unless it says otherwise. */
const FACE = { eyeColor: '#5a3620', freckles: 'none', moles: 'none', blush: 'none', scar: 'none', brows: 'natural', stubble: 'none', lips: 'bare' };
const PRESETS = [
  { name: 'Mika', blush: 'soft', body: 'f', skinTone: '#e1aa90', hair: 'bob', hairColor: '#17120f', height: 1, top: 'crop', topColor: '#f0ede6', print: 'plain', accent: '#d8432f', tuck: 'out', bottom: 'baggy', bottomColor: '#7f9fc4', rips: 'none', legs: 'bare', shoes: 'sneakers', shoesColor: '#f2f0ea' },
  { name: 'Dre', stubble: 'light', eyeColor: '#2e1c12', body: 'm', skinTone: '#825d4c', hair: 'curly', hairColor: '#17120f', height: 1.03, top: 'oversized', topColor: '#1b1c20', print: 'sun', accent: '#f0ab2e', tuck: 'out', bottom: 'baggy', bottomColor: '#33507d', rips: 'none', legs: 'bare', shoes: 'sneakers', shoesColor: '#b3372f' },
  { name: 'Noor', moles: 'one', lips: 'rose', body: 'f', skinTone: '#c79176', hair: 'long', hairColor: '#4a2f20', height: .98, top: 'hoodie', topColor: '#c9a7c7', print: 'plain', accent: '#f0ede6', tuck: 'out', bottom: 'cargo', bottomColor: '#5d6545', rips: 'none', legs: 'bare', shoes: 'boots', shoesColor: '#1c1c1f' },
  { name: 'Theo', freckles: 'many', eyeColor: '#5d7a4a', body: 'm', skinTone: '#efb79c', hair: 'curly', hairColor: '#8a5a33', height: 1, top: 'jacket', topColor: '#5d6545', print: 'plain', accent: '#2c4a85', tuck: 'out', bottom: 'slim', bottomColor: '#33507d', rips: 'knees', legs: 'bare', shoes: 'boots', shoesColor: '#7a4d2c' },
  { name: 'Yuki', freckles: 'light', blush: 'soft', eyeColor: '#83909c', body: 'f', skinTone: '#efb79c', hair: 'bob', hairColor: '#5a6fd0', height: .97, top: 'tee', topColor: '#2f5d50', print: 'stripes', accent: '#f0ede6', tuck: 'in', bottom: 'midi', bottomColor: '#c7b795', rips: 'none', legs: 'opaque', shoes: 'sneakers', shoesColor: '#f2f0ea' },
  { name: 'Sami', stubble: 'heavy', scar: 'brow', brows: 'full', body: 'm', skinTone: '#a6765f', hair: 'curly', hairColor: '#17120f', height: 1.02, top: 'shirt', topColor: '#2c4a85', print: 'plain', accent: '#1b1c20', tuck: 'out', bottom: 'jeans', bottomColor: '#1d1f26', rips: 'none', legs: 'bare', shoes: 'leather', shoesColor: '#7a4d2c' },
  { name: 'Ada', lips: 'plum', eyeColor: '#2e1c12', body: 'f', skinTone: '#62473b', hair: 'bun', hairColor: '#17120f', height: 1.02, top: 'longsleeve', topColor: '#1b1c20', print: 'plain', accent: '#f0ab2e', tuck: 'in', bottom: 'wide', bottomColor: '#6b2c39', rips: 'none', legs: 'bare', shoes: 'boots', shoesColor: '#1c1c1f' },
  { name: 'Leo', body: 'm', skinTone: '#e1aa90', hair: 'curly', hairColor: '#c9a25f', height: .99, top: 'suit', topColor: '#1d2433', print: 'plain', accent: '#1b1c20', tuck: 'out', bottom: 'trousers', bottomColor: '#1d2433', rips: 'none', legs: 'bare', shoes: 'leather', shoesColor: '#1c1c1f', eyeColor: '#4f7fa6', stubble: 'light' },
].map(p => ({ ...FACE, ...p }));
/* Fills in what is missing or unknown, so that saved and shared characters always load. */
function clean(c) {
  const out = { ...PRESETS[0] }; c = c && typeof c === 'object' ? c : {};
  for (const k in SLOTS) if (SLOTS[k].some(o => o[0] === c[k])) out[k] = c[k];
  for (const k in COLORS) if (/^#[0-9a-f]{6}$/i.test(c[k])) out[k] = c[k].toLowerCase();
  out.height = Number.isFinite(+c.height) ? Math.min(1.08, Math.max(.92, +c.height)) : 1;
  out.name = String(c.name ?? 'Unnamed').slice(0, 24) || 'Unnamed';
  return out;
}
const isSkirt = c => c.bottom === 'skirt' || c.bottom === 'midi';
const isTrousers = c => !isSkirt(c);
const canRip = c => isTrousers(c) && c.bottom !== 'shorts';
const PRINTED = ['tee', 'oversized', 'longsleeve', 'crop'], TUCKS = ['tee', 'oversized', 'longsleeve'];
const canPrint = c => PRINTED.includes(c.top), canTuck = c => TUCKS.includes(c.top), canTights = c => isSkirt(c) || c.bottom === 'shorts';
const tucked = c => c.tuck === 'in' && canTuck(c);
/* Cut numbers used by the fabric shader. From 30 on they have a texture. */
const CUTS = { cargo: 2, shorts: 3, joggers: 4, skirt: 5, midi: 5, oversized: 32, crop: 32, hoodie: 11, tank: 12, sneakers: 20, boots: 21, baggy: 30, jeans: 30, slim: 30, wide: 31, trousers: 31, track: 31, shirt: 31, striped: 31, jacket: 31, suit: 31, tee: 32, longsleeve: 32, leather: 33 };
/* What each garment is sewn from. It decides how the cloth looks and how it moves. */
const MADE_OF = { baggy: 'denim', jeans: 'denim', slim: 'denim', cargo: 'twill', shorts: 'twill', jacket: 'twill', wide: 'wool', trousers: 'wool', suit: 'wool', joggers: 'fleece', hoodie: 'fleece', track: 'nylon', skirt: 'twill', midi: 'crepe', shirt: 'poplin', striped: 'poplin', leather: 'leather', boots: 'leather' };
const stuffOf = name => STUFF[MADE_OF[name] ?? 'jersey'];
const wornBy = c => [c.bottom, c.top, c.legs === 'bare' || !canTights(c) ? null : 'tights', c.shoes === 'bare' ? null : c.shoes].filter(Boolean);

/* A file of play/web/pack: see pack.py for the format. */
const TYPES = { u1: Uint8Array, i1: Int8Array, u2: Uint16Array, i2: Int16Array, u4: Uint32Array };
class Pack {
  constructor(bytes) { const n = new Uint32Array(bytes, 0, 1)[0]; this.head = JSON.parse(new TextDecoder().decode(new Uint8Array(bytes, 4, n))); this.bytes = new Uint8Array(bytes, 4 + n); }
  /* Some servers unpack such files themselves. */
  static async open(bytes) { const b = new Uint8Array(bytes); return new Pack(b[0] === 0x1f && b[1] === 0x8b ? await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer() : bytes); }
  ints([at, n, type, columns]) {
    const out = new TYPES[type](n * columns), size = +type[1], all = n * columns, b = this.bytes;
    for (let c = 0; c < columns; c++) { let run = 0, p = at + c * n;
      for (let i = c; i < all; i += columns, p++) { let z = b[p]; if (size > 1) z |= b[p + all] << 8; if (size > 2) z |= b[p + 2 * all] << 16 | b[p + 3 * all] << 24; run = run + ((z >>> 1) ^ -(z & 1)) | 0; out[i] = run; } }
    return out;
  }
  floats({ q, lo, span }) { const a = this.ints(q), out = new Float32Array(a.length), k = q[3]; for (let i = 0; i < a.length; i++) out[i] = a[i] / 65535 * span[i % k] + lo[i % k]; return out; }
}
/* What clothes need to know about a body. Garments are added as they are loaded, with `addGarment`. */
function openBody(file) {
  const { head } = file, garments = {}; for (const g of head.garments) if (g.slot !== 'hair') garments[g.name] = { ...g };
  return { file, sole: head.sole, count: head.count, skin: file.floats(head.skin), skinTris: file.ints(head.skinTris), hidden: file.ints(head.hidden), garments };
}
function addGarment(clothes, file) {
  const g = clothes.garments[file.head.name]; if (g.verts) return g;
  g.drape = file.floats(file.head.drape); g.tris = Uint32Array.from(file.ints(file.head.tris)); g.seen = file.head.seen ? Uint32Array.from(file.ints(file.head.seen)) : g.tris; g.bones = file.ints(file.head.bones); g.verts = file.floats(file.head.verts); g.n = g.verts.length / 6;
  // How high a waistband reaches, for tucking tops into it.
  if (g.slot === 'bottom') { const y = Array.from({ length: g.n }, (_, i) => g.verts[i * 6 + 1]).sort((a, b) => a - b); g.waist = y[Math.floor(g.n * .985)]; }
  return g;
}
/* A waistband or a collar stays where it was sewn. So does a hood, which is marked by a negative value.
   Garments with a texture say what is held. */
const isHeld = (g, i) => g.tex ? g.verts[i * 6 + 5] > .5 : g.slot === 'bottom' ? g.verts[i * 6 + 5] < .006 : g.verts[i * 6 + 5] < .012 || g.verts[i * 6 + 3] < 0;
const isMoving = g => g.moving ?? (g.slot === 'bottom' || g.slot === 'top' && g.name !== 'tank');

/* A skeleton with its recordings, which tools/characters/scripts/motion.py made. dasp/src/anim.blood moves it. A pose says how many steps ran, how far the frame is between the
   last two, where the character stands, where its bones are, and one record per step for the clothes. */
const RECORD = 272, POSE_HEAD = 288;
const readPose = f => ({ steps: f[0], blend: f[1], held: [f[2], f[3]], model: f.slice(8, 24), bones: f.slice(24, POSE_HEAD), records: f.slice(POSE_HEAD, POSE_HEAD + f[0] * RECORD) });
/* The standing body, as if it had been posed `steps` times. */
function still(steps = 1, sole = 0) {
  const r = new Float32Array(RECORD); for (let b = 0; b < BONES; b++) r[b * 12] = r[b * 12 + 5] = r[b * 12 + 10] = 1;
  r[265] = -9.81; r[270] = -.898 - sole; const records = new Float32Array(RECORD * steps); for (let i = 0; i < steps; i++) records.set(r, i * RECORD);
  return { steps, blend: 1, held: [2, 2], model: new Float32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, .898 + sole, 0, 1]), bones: r.slice(0, BONES * 12), records };
}
/* One step of standing still, as the skeleton stands. */
const standing = rig => { let p; for (let i = 0; i < 90; i++) p = rig.walk(1 / 60, 0); return { ...p, steps: 1, blend: 1, records: p.records.slice(-RECORD) }; };
class Rig {
  constructor(wasm, file) {
    this.wasm = wasm; this.file = file; const { head } = file;
    this.handle = lend(wasm, [Float32Array.from(head.joints), Float32Array.from(head.soles)], (...a) => wasm.rig_new(...a));
    ['idle', 'walk', 'run'].forEach((name, kind) => {
      const c = head.clips.find(c => c.name === name), rot = Float32Array.from(file.ints(c.rot), x => x / 32767), down = Float32Array.from(file.ints(c.down));
      lend(wasm, [rot, file.floats(c.hips), down], (...a) => wasm.rig_clip(this.handle, kind, c.time, c.speed, ...a));
    });
    this.size = POSE_HEAD + 4 * RECORD; this.out = wasm.blood_alloc(this.size * 4, 16) >>> 0; this.stand(1, 0);
  }
  /* Which bones move each vertex: four bones and their shares, a byte each. */
  skin(name) { return this.file.ints(this.file.head.skins[name]); }
  stand(scale, sole) { if (!this.wasm.rig_stand(this.handle, scale, sole)) throw Error('the skeleton could not be built'); this.pose = this.walk(1 / 60, 0); }
  resize(scale, sole) { this.wasm.rig_size(this.handle, scale, sole); }
  /* Walks on the spot, looking along `look`. */
  walk(dt, speed, look = [0, 0, 0]) { const n = this.wasm.rig_walk(this.handle, dt, speed, ...look, this.out, this.size); return this.pose = readPose(new Float32Array(this.wasm.memory.buffer, this.out, n)); }
  free() { this.wasm.rig_free(this.handle); this.wasm.blood_free(this.out, this.size * 4); }
}
/* Copies arrays into the simulation for the length of one call. */
function lend(wasm, arrays, f) {
  const at = arrays.map(a => { const p = wasm.blood_alloc(Math.max(a.byteLength, 4), 16) >>> 0; new Uint8Array(wasm.memory.buffer).set(new Uint8Array(a.buffer, a.byteOffset, a.byteLength), p); return p; });
  const out = f(...at.flatMap((p, i) => [p, arrays[i].length])); at.forEach((p, i) => wasm.blood_free(p, Math.max(arrays[i].byteLength, 4))); return out;
}

const shares = s => { const out = new Float32Array(s.length); for (let i = 0; i < s.length; i++) out[i] = i % 8 < 4 ? s[i] : s[i] / 255; return out; };
/* The simulated part of an outfit. Works without a page. Garments that `from` wears too are taken over as
   they hang, which leaves `from` without them. */
class Drape {
  constructor(wasm, clothes, names, { bare = false, tuck = false, shoes = true, fabrics = {}, rig, from = null, over = 0 } = {}) {
    this.wasm = wasm; this.clothes = clothes; this.tuck = tuck;
    const moving = names.map(n => clothes.garments[n]).filter(isMoving), under = moving.find(g => g.slot === 'bottom');
    // Tops are worn over trousers, which make the hips this much wider.
    const room = tuck || !under ? over : { slim: .009, track: .009, jeans: .012, trousers: .012, wide: .014, skirt: .016, midi: .018, baggy: .030, cargo: .028 }[under.name] ?? .018;
    // Shoes are thicker than feet, and trousers fall over them.
    let skin = clothes.skin;
    if (shoes) skin = clothes.shod ??= (() => { const s = clothes.skin.slice(), n = pointNormals(s, 4, clothes.skinTris); for (let i = 0; i < s.length / 4; i++) { const k = .017 * Math.min(1, Math.max(0, (-.70 - clothes.skin[i * 4 + 1]) / .08)); for (let j = 0; j < 3; j++) s[i * 4 + j] += n[i * 3 + j] * k; } return s; })();
    this.handle = lend(wasm, [skin, clothes.skinTris, clothes.shares ??= shares(rig.skin('shape'))], (...a) => wasm.look_new(...a, room)); this.sole = shoes ? clothes.sole : 0;
    if (!this.handle) throw Error('the body could not be built');
    this.pieces = []; this.kept = [];
    let at = 8;
    for (const g of moving) {
      const old = from?.clothes === clothes && (g.slot !== 'top' || from.tuck === tuck) ? from.pieces.findIndex(p => p.g === g) : -1;
      if (old >= 0 && wasm.look_carry(this.handle, from.handle, old)) { from.pieces.splice(old, 1); this.kept.push(g.name); }
      else {
        const v = new Float32Array(g.n * 7);
        for (let i = 0; i < g.n; i++) { v.set(g.verts.subarray(i * 6, i * 6 + 3), i * 7); v[i * 7 + 3] = +isHeld(g, i); v.set(g.drape.subarray(i * 3, i * 3 + 3), i * 7 + 4); }
        if (!lend(wasm, [v, g.tris, shares(g.bones)], (...a) => wasm.look_wear(this.handle, ...a, fabrics[g.name] ?? stuffOf(g.name), +(g.slot === 'top'), +tuck, +bare))) throw Error(`${g.name} could not be put on`);
      }
      this.pieces.push({ g, at, n: g.n }); at += g.n * 8;
    }
    this.size = wasm.look_size(this.handle);
    this.most = Math.max(3, ...moving.map(g => g.tris.length));
    this.out = wasm.blood_alloc(this.size * 4, 16) >>> 0; this.idx = wasm.blood_alloc(this.most * 4, 16) >>> 0;
  }
  step(pose = still(1, this.sole), wind = [0, 0, 0]) {
    lend(this.wasm, [pose.records], (...a) => this.wasm.look_frame(this.handle, ...a, pose.blend, ...wind, this.out, this.size));
    return this.f = new Float32Array(this.wasm.memory.buffer, this.out, this.size).slice();
  }
  triangles(k, open) { const n = this.wasm.look_indices(this.handle, k, +open, this.idx, this.most); return new Uint32Array(this.wasm.memory.buffer, this.idx, n).slice(); }
  rip(slide, side, size) { return this.wasm.look_rip(this.handle, +slide, side, size); }
  freshen() { this.wasm.look_freshen(this.handle); }
  free() { this.wasm.look_free(this.handle); this.wasm.blood_free(this.out, this.size * 4); this.wasm.blood_free(this.idx, this.most * 4); }
}

// --- Drawing -------------------------------------------------------------------------------------
/* `mode` is 0 for the body, 1 for something that follows the bones, and 2 for simulated cloth. */
const VS = SKIN + `
layout(location=0) in vec3 pos; layout(location=1) in vec3 nrm; layout(location=2) in vec4 pigment; layout(location=3) in float arm;
layout(location=4) in vec3 rest; layout(location=5) in vec4 info; layout(location=6) in vec2 state;
uniform mat4 vp, model, lightVp; uniform vec3 eye; uniform float pull, behind; uniform int mode, cut; out vec2 uv; out vec4 marks;
out vec3 world, n, home, facts; out vec4 lit, dye; out vec2 wear;
void main() {
  vec3 p = pos, m = nrm;
  if (mode != 2) follow(p, m);
  p -= normalize(m + 1e-6) * pull * smoothstep(-.06, .04, rest.y);   // A waistband under a loose top.
  vec4 w = model * vec4(p, 1.); world = w.xyz; n = mat3(model) * m; home = mode == 2 ? rest : pos; if (cut >= 30) uv = vec2(info.x, 1. - info.y); facts = info.xyz; marks = info; wear = state; dye = pigment;
  lit = lightVp * vec4(w.xyz + normalize(n + 1e-6) * .012, 1.);
  gl_Position = vp * w;
  if (behind != 0.) { // Sorts the layers around the hips without moving them on screen.
    float y = mode < 2 ? pos.y : rest.y, much = smoothstep(-.36, -.27, y) * (1. - smoothstep(.26, .38, y)) * (mode < 2 ? 1. - arm : 1.);
    vec4 o = vp * vec4(w.xyz + normalize(w.xyz - eye) * behind * much, 1.); gl_Position.z = o.z / o.w * gl_Position.w; }
  gl_Position.z = 2. * gl_Position.z - gl_Position.w;
}`;
const FABRIC = `
precision highp int;
in vec3 world, n, home, facts; in vec4 lit, dye, marks; in vec2 wear, uv; uniform sampler2D skin, creases;
uniform vec3 tint, accent; uniform int mode, cut, art; uniform float tuck, sheer; out vec4 color;
float band(float d, float w) { float a = fwidth(d) + 1e-5; return 1. - smoothstep(w - a, w + a, abs(d)); }
float stitch(float d, float s) { return band(d, .0007) * smoothstep(.15, .3, abs(fract(s * 300.) - .5) + smoothstep(.2, .6, fwidth(s * 300.)) * .25); }
float box(vec2 p, vec2 b, float r) { vec2 q = abs(p) - b + r; return length(max(q, 0.)) + min(max(q.x, q.y), 0.) - r; }
void trousers(inout vec3 c, inout float dent, vec3 thread) {
  float x = abs(home.x), top = facts.z, hem = facts.y, u = facts.x, side = (u - .3571) * .62, seams = 0., line = 0.;
  bool front = home.z < .035;
  if (cut <= 3) {
    line = max(line, stitch(top - .036, side)); line = max(line, stitch(hem - .018, side * 1.1));
    seams = max(seams, band(top - .038, .0012)); seams = max(seams, band(hem - .0165, .0008));
    float loops = band(x - .062, .005) + band(x - .135, .005); c *= 1. - .18 * loops * step(top, .038);
    if (top > .038) { // Outer seam, fly, and pockets.
      seams = max(seams, band(side, .0012)); if (cut == 1) line = max(line, stitch(side - .005, home.y));
      if (front) {
        float hip = top - .038, scoop = length(vec2((x - .165) * .95, hip * 1.0)) - .078;
        if (hip < .085 && x > .06) { line = max(line, stitch(scoop + .003, x * .7 + hip)); seams = max(seams, band(scoop, .0013)); }
        if (hip < .13) { seams = max(seams, band(home.x, .0011)); float fly = max(home.x - .030, 0.) ; line = max(line, stitch(length(vec2(max(home.x, 0.) - .0, max(hip - .085, 0.) * 1.)) - .030, hip + home.x) * step(0., home.x)); }
      } else {
        vec2 q = vec2(x - .088, home.y + .055); float pocket = max(box(q, vec2(.062, .070), .004), dot(q, normalize(vec2(sign(q.x) * .32, -1.))) - .068);
        line = max(line, stitch(pocket + .004, q.x + q.y)); seams = max(seams, band(pocket, .0012)); dent += .10 * smoothstep(.006, 0., pocket) * step(0., pocket);
        line = max(line, stitch(q.y - .052, q.x) * step(pocket, -.003));
        seams = max(seams, band(home.x, .0011) * step(top, .2));
      }
    }
    if (cut == 2) { // Cargo pockets on the outside of the thighs, with flaps.
      vec2 q = vec2(side, home.y + .34); float bag = box(q, vec2(.066, .088), .010), flap = box(q - vec2(0., .070), vec2(.071, .026), .006);
      dent += .34 * smoothstep(.016, 0., bag) * step(0., bag) + .30 * smoothstep(.012, 0., flap) * step(0., flap) * step(q.y, .06);
      c *= 1. + .07 * step(bag, 0.) + .05 * step(flap, 0.);
      line = max(line, stitch(bag + .004, q.x + q.y) * step(0., flap)); line = max(line, stitch(flap + .004, q.x + q.y)); seams = max(seams, max(band(bag, .0014) * step(0., flap), band(flap, .0014)));
      seams = max(seams, band(q.x, .0016) * step(bag, 0.) * step(0., flap)); c *= 1. - .5 * smoothstep(.0045, .003, length(vec2(abs(q.x) - .045, q.y - .056)));
      vec2 k = vec2((u - .3571) * .62, home.y + .52); seams = max(seams, band(k.y, .0010) * step(abs(k.x), .10));
    }
  } else if (cut == 4) { // Joggers: gathered waist and ankle, and a drawstring.
    float rib = max(step(top, .036), step(hem, .045)); c *= 1. - .22 * rib * (.5 + .5 * sin(u * 6.283 * 84.)) * smoothstep(1.5, .5, fwidth(u * 84.) * 3.);
    seams = max(band(top - .037, .0014), band(hem - .046, .0014)); seams = max(seams, band(side, .001) * step(.037, top));
    if (home.z < 0.) c = mix(c, vec3(.75), band(x - .012 - top * .05, .0028) * step(top, .12) * step(.02, top));
  } else { seams = band(top - .034, .0012); line = stitch(hem - .012, u * 1.2); }
  c *= 1. - .45 * seams; c = mix(c, thread, line * .8);
}
void shirt(inout vec3 c, inout float dent) {
  float seams = 0., edge = facts.y, neck = facts.z, sleeve = facts.x; bool front = home.z < .045;
  vec3 ink = accent; float inked = 0.;
  if (art == 1 && sleeve < 2.) { float s = sleeve > .5 ? edge : home.y; inked = smoothstep(-.02, .02, sin(s * 6.283 / .042) - .25); }
  if (art == 2) inked = band(home.y - .335, .040) * step(sleeve, .5) + band(edge - .055, .014) * step(.5, sleeve);
  if (art == 3 && front && sleeve < .5) { vec2 q = home.xy - vec2(0., .345); float r = length(q), cutout = step(q.y, .012) * step(.55 + q.y * 5., fract(q.y * 62.)); float a = fwidth(r); inked = (1. - smoothstep(.068 - a, .068 + a, r)) * (1. - cutout); }
  if (cut == 11 && sleeve < -.5) { inked = 0.; dent += .12 * smoothstep(.0, 1., noise(home.xz * 40.)); }
  c = mix(c, ink, inked);
  if (cut == 11) {
    float rib = step(edge, .045) * step(-.5, sleeve), turns = sleeve > .5 ? atan(home.z, home.y * 2.) * 26. : atan(home.x, home.z - .035) * 60.;
    c *= 1. - .20 * rib * (.5 + .5 * sin(turns * 2.)) * smoothstep(1.6, .4, fwidth(turns)); seams = max(seams, band(edge - .046, .0016) * step(-.5, sleeve));
    if (front && abs(sleeve) < .5) { // Pouch and drawstrings.
      vec2 q = vec2(abs(home.x), home.y - .055); float pouch = max(box(q, vec2(.115, .072), .004), dot(q - vec2(.115, .0), normalize(vec2(1., .62))));
      dent += .22 * smoothstep(.010, 0., pouch) * step(0., pouch); seams = max(seams, band(pouch, .0014)); c *= 1. + .05 * step(pouch, 0.);
      float cord = band(abs(home.x) - .030 - .006 * sin(home.y * 40.), .0030) * step(.395 + .02 * sign(home.x), home.y); c = mix(c, vec3(.86, .84, .80), cord); dent += .10 * band(abs(home.x) - .036 - .006 * sin(home.y * 40.), .004) * step(.40, home.y);
    }
  } else if (cut == 10) { seams = max(band(neck - .017, .0010), max(band(edge - .017, .0006), band(edge - .021, .0006))); c *= 1. - .06 * step(neck, .017); }
  c *= 1. - .35 * seams;
}
void shoe(inout vec3 c, inout float dent, inout float shine) {
  float s = facts.x, x = facts.y, y = facts.z; bool boot = cut == 21;
  float rim = .012 + .010 * smoothstep(.6, 1., s);
  if (y < rim) { c = boot ? vec3(.035) : vec3(.80, .79, .75); c *= 1. - .35 * band(y - rim + .004, .0010) - (boot ? .4 : .15) * step(.5, fract(s * 34.)) * step(y, -.010); shine *= .5; return; }
  dent += .25 * smoothstep(.006, 0., y - rim);
  float front = smoothstep(.40, .46, s), toe = band(s - .80 + x * x * 40., .0016), tongue = step(abs(x), .017) * step(.42, s) * step(s, .76) + step(abs(x), .017) * step(.085, y) * step(.3, s);
  if (!boot && s > .80 - x * x * 40.) c = mix(c, vec3(.80, .79, .75), .85);
  c *= 1. - .4 * toe; c *= 1. - .22 * tongue;
  float row = boot && y > .075 ? y * 72. : s * 26., lace = step(abs(x), .020) * step(.44, s) * step(s, .74) + step(abs(x), .020) * step(.075, y) * step(.35, s) * float(boot);
  c = mix(c, boot ? vec3(.10, .08, .06) : vec3(.88), min(lace, 1.) * smoothstep(.30, .20, abs(fract(row) - .5)));
  if (!boot) { float swoosh = band(s - .30 - y * 1.6, .035) * step(.017, abs(x)) * step(y, .062) * step(rim + .006, y); c = mix(c, accent, swoosh); }
  c *= 1. - .35 * band(s - .20 - y * .4, .0025);
}
void main() {
  vec3 N = normalize(n + vec3(0, 1e-6, 0)), V = normalize(eye - world); bool back = dot(N, V) < 0.; if (back) N = -N;
  vec3 base = tint; float dent = 0., shine = 1., alpha = 1., rough = .8, f0 = .04, sheen = 0., h = 0.;
  if (mode == 0) {
    float kind = dye.a * 255.; base = dye.rgb * dye.rgb; vec4 e = eyes[home.x > 0. ? 1 : 0];
    if (kind > 1.5 && kind < 2.5 && distance(home, e.xyz) < e.w * 2.6) { color = vec4(eye_look(home, N, V, world, lit), 1.); return; }
    if (kind < 1.5 || kind < 2.5 && home.y < .7) { color = vec4(skin_look(base, marks, home, N, V, world, lit), 1.); return; }
    if (kind < 3.5) { rough = .32; base *= .8; } else { rough = .9; sheen = .25; }
  }
  else if (sheer > 0.) {
    float ndv = clamp(dot(N, V), .06, 1.), panel = smoothstep(-.0012, .0012, max(home.y + .10, home.y < -.78 ? -.088 - home.z : -1.));
    alpha = 1. - pow(1. - mix(sheer, .95, panel), 1. / mix(1., ndv, .9)); if (home.y > tuck) discard; rough = .55; sheen = .5;
  } else if (cut >= 20 && cut < 30) { shoe(base, dent, shine); rough = cut == 21 ? .38 : .55; if (cut == 21 && shine > .9) weave(home, base, h, rough, f0, sheen); }
  else {
    if (home.y < tuck && (cut >= 30 ? abs(home.x) < .205 : facts.x < .5)) discard;
    vec2 q = cut >= 30 && cut < 32 ? vec2(home.x + home.z, home.y) : cut < 10 ? vec2(facts.x * .62, home.y) : vec2(home.x + home.z, home.y); 
    if (cut >= 30) { // The texture shades the chosen colour, or keeps its own.
      vec3 t = texture(skin, uv).rgb, k = texture(creases, uv).rgb; rough = .9;
      vec3 dx = dFdx(world), dy = dFdy(world); vec2 ux = dFdx(uv), uy = dFdy(uv); float d = ux.x * uy.y - ux.y * uy.x;
      if (abs(d) > 1e-12) { vec3 T = normalize((dx * uy.y - dy * ux.y) / d), B = -normalize((dy * ux.x - dx * uy.x) / d); vec2 m = (k.xy - .502) * 2.; m = sign(m) * max(abs(m) - .025, 0.); if (dot(m, m) < .9) N = normalize(N + (T * m.x + B * m.y) * 1.1); }
      float shade = t.r / .86; vec3 dyed = tint * shade * shade;
      if (cut == 30) dyed = mix(tint * shade, vec3(.42, .47, .53), .30 * smoothstep(.95, 1.30, shade));
      base = mix(t * t, dyed, k.z);
      if (cut == 32) { vec3 ink = accent; float inked = 0.;
        if (art == 1) inked = smoothstep(-.02, .02, sin(home.y * 6.283 / .042) - .25);
        if (art == 2) inked = band(home.y - .335, .040);
        if (art == 3 && home.z < .045) { vec2 p = home.xy - vec2(0., .345); float r = length(p), a = fwidth(r); inked = (1. - smoothstep(.068 - a, .068 + a, r)) * (1. - step(p.y, .012) * step(.55 + p.y * 5., fract(p.y * 62.))); }
        base = mix(base, ink, inked); }
      if (cut == 33) dent = home.y < -.898 ? .3 : 0.;
    }
    else if (cut <= 2) { // Denim: a diagonal weave over white, washed out where it rubs.
      float wash = noise(q * vec2(38., 9.)) * .5 + noise(q * 150.) * .25, rub = exp(-pow((home.y + .24) / .13, 2.)) * smoothstep(.03, -.05, home.z) + .6 * exp(-pow((home.y + .40) / .07, 2.)) * smoothstep(.0, -.05, home.z);
      if (cut == 1) base = mix(base * (.82 + .3 * wash), mix(base, vec3(.62, .68, .74), .42), clamp(rub * .75, 0., 1.)); else base *= .92 + .16 * wash;
    } else base *= .94 + .10 * noise(q * 60.);
    weave(home, base, h, rough, f0, sheen);
    if (cut >= 30) {} else if (cut < 10) trousers(base, dent, cut == 1 ? vec3(.62, .36, .13) : base * 1.5 + .02); else if (cut < 12) shirt(base, dent);
    if (wear.y > .02) { // Torn cloth frays white, and cross threads stay in the hole.
      float gone = smoothstep(.10, .115, wear.y + .02 * noise(q * 500.)), fray = smoothstep(.02, .10, wear.y);
      float row = q.y * 420. + .8 * noise(q * 60.), id = floor(row), thread = step(abs(fract(row) - .5), .20) * step(.42 + .5 * smoothstep(.45, 1., wear.y), hash(vec2(id, floor(q.x * 22.))));
      base = mix(base, vec3(.70, .71, .70), max(fray * .6, gone)); if (gone > .5 && thread < .5) discard;
    }
    if (back) base *= .62;
  }
  N = bump(N, world, h - min(dent, .8) * .0012);
  vec3 c = plain_look(base * (1. - min(dent, .8) * .8), N, V, world, lit, rough, f0 * shine, sheen);
  color = vec4(c * alpha, alpha);
}`;
// The lights are bright, so colors are taken a little darker than they are written.
const bright = hex => [1, 3, 5].map(i => Math.pow(parseInt(hex.slice(i, i + 2), 16) / 255, 2.2)), linear = hex => bright(hex).map(x => x * .86);

class Stage {
  /* `head` is the page's own light, see person.js. `get` fetches a file. */
  constructor(gl, wasm, head, get) {
    this.gl = gl; this.wasm = wasm; this.get = get; this.files = {}; this.pictures = {}; this.bodies = {}; this.quality = 1; this.beat = 0; this.busy = 0; const start = `#version 300 es\nprecision highp float; precision highp int;`; head += P.LIGHT;
    this.solid = this.program(start + VS, head + P.PERSON + P.WEAVE + FABRIC); this.strand = this.program(P.STRAND_VS, head + P.STRAND_FS); this.strandDepth = this.program(P.STRAND_VS, P.DEEP_FS);
    this.depth = this.program(start + VS, start + ` in vec3 home, facts; in vec2 wear; uniform float tuck; uniform int mode, cut; void main() { if (mode == 2 && (wear.y > .11 || home.y < tuck && (cut >= 30 ? abs(home.x) < .205 : facts.x < .5))) discard; }`);
  }
  program(vs, fs) {
    const gl = this.gl, p = gl.createProgram();
    for (const [type, src] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
      const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(s));
      gl.attachShader(p, s);
    }
    gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(p));
    const u = {}; for (let i = 0; i < gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i++) { const n = gl.getActiveUniform(p, i).name; u[n] = gl.getUniformLocation(p, n); }
    return { p, u };
  }
  /* Slow computers get fewer, thicker strands. Call once a frame with the milliseconds since the last. */
  pace(ms) { if (!(ms > 0 && ms < 400)) return; this.mean = (this.mean ?? 16) * .95 + ms * .05; if (++this.beat < 40) return; this.beat = 0; this.quality = this.mean > 24 ? Math.max(.25, this.quality * .75) : this.mean < 17.5 ? Math.min(1, this.quality * 1.12) : this.quality; }
  file(name) { return this.files[name] ??= this.get(name).catch(e => { delete this.files[name]; throw e; }); }
  pack(name) { return this.files['+' + name] ??= this.get(`pack/${name}.bin.gz`).then(b => Pack.open(b)).catch(e => { delete this.files['+' + name]; throw e; }); }
  /* The buffers, skeleton, and face hair of a body, shared by everyone who has it. */
  body(sex) { return this.bodies[sex] ??= Promise.all([this.pack(`body_${sex}`), this.pack(`rig_${sex}`), this.pack(`face_${sex}`)]).then(([file, bones, face]) => {
    const gl = this.gl, { head } = file, at = file.floats(head.at), n = at.length / 4, b = { sex, eyes: head.eyes, y: new Float32Array(n), tris: Uint32Array.from(file.ints(head.tris)), clothes: openBody(file), rig: new Rig(this.wasm, bones), face: new P.Strands(gl, face, 'face') };
    for (let i = 0; i < n; i++) b.y[i] = at[i * 4 + 1];
    const normal = file.ints(head.normal), pad = new Int8Array(n * 4); for (let i = 0; i < n; i++) for (let k = 0; k < 3; k++) pad[i * 4 + k] = normal[i * 3 + k];
    b.data = [at, pad, file.ints(head.color), file.ints(head.marks), file.ints(head.bones)].map(d => { const x = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, x); gl.bufferData(gl.ARRAY_BUFFER, d, gl.STATIC_DRAW); return x; });
    return b;
  }).catch(e => { delete this.bodies[sex]; throw e; }); }
  hair(name, sex) { const k = `hair_${name}_${sex}`; return name === 'shaved' ? null : this.pictures[k] ??= this.pack(k).then(f => new P.Strands(this.gl, f, name)).catch(e => { delete this.pictures[k]; throw e; }); }
  /* Everything the character needs, fetched but not dressed. */
  async fetch(c) {
    const body = this.body(c.body), names = wornBy(c), [b, hair, garments] = await Promise.all([body, this.hair(c.hair, c.body), Promise.all(names.map(n => this.pack(`${n}_${c.body}`)))]);
    garments.forEach(g => addGarment(b.clothes, g));
    const tex = names.map(n => b.clothes.garments[n].tex).filter(Boolean).flatMap(n => [n, n + '_n']), pictures = Object.fromEntries(await Promise.all(tex.map(async f => [f, await this.picture(f)])));
    return { body: b, hair, pictures };
  }
  /* Dresses a character. `from()` is who it replaces: clothes they share are handed over, so nothing jumps.
     Gives null, and leaves that one alone, if `wanted()` no longer holds when the files are there. */
  async load(character, { wanted = () => true, from = () => null } = {}) { const c = clean(character); this.busy++; let got; try { got = await this.fetch(c); } finally { this.busy--; } return wanted() ? new Hero(this, c, got, from()) : null; }
  /* Only the body and hair, in what the body itself wears. */
  async person(character) { const c = clean(character), [body, hair] = await Promise.all([this.body(c.body), this.hair(c.hair, c.body)]); return new Person(this, c, { body, hair }); }
  /* Fetches the other clothes and hairstyles for a body in the background, so that a change is instant. */
  async warm(sex, still = () => true) {
    const wanted = async () => { while (this.busy) await new Promise(f => setTimeout(f, 60)); return still(); };
    const b = await this.body(sex); for (const [name] of SLOTS.hair) if (await wanted()) await this.hair(name, sex);
    for (const g of Object.values(b.clothes.garments)) if (await wanted()) { addGarment(b.clothes, await this.pack(`${g.name}_${sex}`)); if (g.tex) await Promise.all([this.picture(g.tex), this.picture(g.tex + '_n')]); await new Promise(f => setTimeout(f, 30)); }
  }
  /* A texture from play/web/tex, kept for the next character. */
  picture(name) {
    return this.pictures[name] ??= this.file(`tex/${name}.webp`).then(b => createImageBitmap(new Blob([b], { type: 'image/webp' }), { premultiplyAlpha: 'none', colorSpaceConversion: 'none' })).then(im => {
      const gl = this.gl, t = gl.createTexture(); gl.activeTexture(gl.TEXTURE0 + 6); gl.bindTexture(gl.TEXTURE_2D, t); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false); gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, im); gl.generateMipmap(gl.TEXTURE_2D); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
      const sharp = gl.getExtension('EXT_texture_filter_anisotropic'); if (sharp) gl.texParameterf(gl.TEXTURE_2D, sharp.TEXTURE_MAX_ANISOTROPY_EXT, 4);
      gl.activeTexture(gl.TEXTURE0); im.close(); return t;
    }).catch(e => { delete this.pictures[name]; throw e; });
  }
}
function pointNormals(verts, step, tris) {
  const n = new Float32Array(verts.length / step * 3), key = new Map(), same = new Uint32Array(n.length / 3);
  for (let i = 0; i < same.length; i++) { const k = [0, 1, 2].map(j => Math.round(verts[i * step + j] * 1e5)).join(); if (!key.has(k)) key.set(k, i); same[i] = key.get(k); }
  for (let t = 0; t < tris.length; t += 3) {
    const [a, b, c] = [0, 1, 2].map(j => tris[t + j] * step), e = [0, 1, 2].map(j => verts[b + j] - verts[a + j]), f = [0, 1, 2].map(j => verts[c + j] - verts[a + j]);
    const m = [e[1] * f[2] - e[2] * f[1], e[2] * f[0] - e[0] * f[2], e[0] * f[1] - e[1] * f[0]];
    for (let j = 0; j < 3; j++) for (let k = 0; k < 3; k++) n[same[tris[t + j]] * 3 + k] += m[k];
  }
  for (let i = 0; i < same.length; i++) { const s = same[i] * 3, l = Math.hypot(n[s], n[s + 1], n[s + 2]) || 1; if (s === i * 3) for (let k = 0; k < 3; k++) n[s + k] /= l; else n.copyWithin(i * 3, s, s + 3); }
  return n;
}
const LIPS = { rose: [.44, .13, .15], nude: [.42, .20, .14], red: [.45, .025, .03], plum: [.17, .03, .07] }, NONE = [-1, -1, -1];
/* A body with a face and hair, ready to be moved and drawn. */
class Person {
  constructor(stage, c, { body, hair }, from = null) {
    this.stage = stage; this.c = c; this.home = body; this.hair = hair; this.rig = body.rig; this.pose = body.rig.pose; this.buffers = []; this.arrays = []; const gl = stage.gl;
    this.sway = from?.sway && from.c.hair === c.hair ? from.sway : new P.Sway(c.hair); this.glance = [0, 0, 0, 0];
    this.body = this.array(); const [at, normal, color, marks, bones] = body.data, use = (b, loc, n, type, norm, stride, offset) => { gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, n, type, norm, stride, offset); };
    use(at, 0, 3, gl.FLOAT, false, 16, 0); use(at, 3, 1, gl.FLOAT, false, 16, 12); use(normal, 1, 3, gl.BYTE, true, 4, 0); use(color, 2, 4, gl.UNSIGNED_BYTE, true, 4, 0); use(marks, 5, 4, gl.UNSIGNED_BYTE, true, 4, 0); this.bonesFrom(bones);
    this.bodyIndex = this.data(4, gl.ELEMENT_ARRAY_BUFFER, gl.DYNAMIC_DRAW); this.show(body.tris);
  }
  array() { const v = this.stage.gl.createVertexArray(); this.stage.gl.bindVertexArray(v); this.arrays.push(v); return v; }
  data(d, target = this.stage.gl.ARRAY_BUFFER, usage = this.stage.gl.STATIC_DRAW) { const gl = this.stage.gl, b = gl.createBuffer(); gl.bindBuffer(target, b); gl.bufferData(target, d, usage); this.buffers.push(b); return b; }
  point(at, size, stride, offset) { const gl = this.stage.gl; gl.enableVertexAttribArray(at); gl.vertexAttribPointer(at, size, gl.FLOAT, false, stride, offset); }
  /* Which bones move the vertices of the array at hand. */
  bonesFrom(b) { const gl = this.stage.gl; gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.enableVertexAttribArray(7); gl.vertexAttribIPointer(7, 4, gl.UNSIGNED_BYTE, 8, 0); gl.enableVertexAttribArray(8); gl.vertexAttribPointer(8, 4, gl.UNSIGNED_BYTE, true, 8, 4); }
  show(tris) { const gl = this.stage.gl; this.bodyCount = tris.length; gl.bindVertexArray(this.body); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, this.bodyIndex); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, tris, gl.DYNAMIC_DRAW); gl.bindVertexArray(null); }
  paint(c) { this.c = c; }
  /* Leaves out the skin under these garments. Rips open below the hips, so only the skin down there comes back. */
  cover(names, torn = null) {
    const { hidden, garments } = this.home.clothes, { tris: t, y } = this.home; let bits = 0, n = 0; for (const n of names) bits |= 1 << garments[n].bit;
    const keep = new Uint32Array(t.length), bottom = torn ? 1 << garments[torn].bit : 0, open = i => hidden[i] & (torn && y[i] < -.24 ? bits & ~bottom : bits);
    for (let i = 0; i < t.length; i += 3) if (!(open(t[i]) & open(t[i + 1]) & open(t[i + 2]))) { keep[n++] = t[i]; keep[n++] = t[i + 1]; keep[n++] = t[i + 2]; }
    this.show(keep.subarray(0, n));
  }
  step(pose) {
    this.pose = pose; this.sway.step(pose, RECORD);
    // Eyes jump between spots, and now and then to a new one.
    const g = this.glance; g[2] -= pose.steps / 60; if (g[2] < 0) { g[2] = .5 + Math.random() * 2.2; const wide = Math.random() < .3 ? .0016 : .0004; g[0] = (Math.random() - .5) * 2 * wide; g[1] = (Math.random() - .5) * wide; }
  }
  frame(prog, view, shadow) {
    const gl = this.stage.gl, { p, u } = prog; gl.useProgram(p); gl.uniformMatrix4fv(u.vp, false, view.vp); gl.uniformMatrix4fv(u.model, false, view.model); if (u.lightVp) gl.uniformMatrix4fv(u.lightVp, false, view.lightVp ?? view.vp);
    if (u.eye) gl.uniform3fv(u.eye, view.eye); gl.uniform4fv(u['bones[0]'], this.pose.bones); return u;
  }
  look(u) {
    const gl = this.stage.gl, c = this.c, tan = bright(c.skinTone).map((x, j) => x * .62 / [.47, .255, .175][j]), pick = (o, v) => o[v] ?? 0;
    // The first body color is the characters' own, and is left alone. Others scale it, so the detail stays.
    gl.uniform3fv(u.tan, c.skinTone === '#e1aa90' ? [1, 1, 1] : tan); gl.uniform3fv(u.lipTint, LIPS[c.lips] ?? NONE); gl.uniform3fv(u.iris, bright(c.eyeColor)); gl.uniform3fv(u.hairTint, linear(c.hairColor));
    gl.uniform4fv(u['eyes[0]'], this.home.eyes.flatMap(e => [...e.at, e.iris])); gl.uniform2f(u.gaze, this.glance[0], this.glance[1]);
    gl.uniform4f(u.marked, pick({ light: .38, many: .85 }, c.freckles), pick({ one: 1, some: 2 }, c.moles), pick({ soft: .45, strong: .9 }, c.blush), pick({ brow: 1, cheek: 2, lip: 3 }, c.scar));
    gl.uniform4f(u.style, c.hair === 'shaved' ? 1 : 2, pick({ light: .45, heavy: .95 }, c.stubble), { thin: .6, natural: 1, full: 1.4 }[c.brows], 0);
  }
  drawBody(u) {
    const gl = this.stage.gl; gl.disable(gl.CULL_FACE); gl.vertexAttribI4ui(7, 0, 0, 0, 0); gl.vertexAttrib2f(6, 0, 0); gl.vertexAttrib1f(3, 0); gl.vertexAttrib4f(2, 0, 0, 0, 0); gl.vertexAttrib4f(4, 0, -9, 0, 0); gl.vertexAttrib4f(5, 0, 0, 0, 0);
    if (u.eye) this.look(u); if (u.skin) { gl.uniform1i(u.skin, 6); gl.uniform1i(u.creases, 7); } if (u.sheer) gl.uniform1f(u.sheer, 0);
    gl.uniform1i(u.mode, 0); gl.uniform1f(u.pull, 0); gl.uniform1f(u.tuck, -9); gl.uniform1i(u.cut, 0);
    gl.bindVertexArray(this.body); gl.drawElements(gl.TRIANGLES, this.bodyCount, gl.UNSIGNED_INT, 0);
  }
  /* Hair, brows, and lashes. How many strands depends on how large the head is on screen. */
  drawHair(view, shadow = false) {
    const gl = this.stage.gl, c = this.c, prog = shadow ? this.stage.strandDepth : this.stage.strand, u = this.frame(prog, view), v = view.vp, m = this.pose.bones, e = this.home.eyes[0].at, tint = linear(c.hairColor), k = [0, .74, 0], q = [0, 1, 2].map(i => m[60 + i * 4 + 1] * k[1] + m[60 + i * 4 + 3]), at = [0, 1, 2].map(i => view.model[i] * q[0] + view.model[4 + i] * q[1] + view.model[8 + i] * q[2] + view.model[12 + i]);
    const pixel = 2 / (Math.hypot(v[1], v[5], v[9]) * gl.drawingBufferHeight), far = shadow ? 1 : Math.max(.3, Math.hypot(...at.map((x, i) => x - view.eye[i]))), size = .25 / (far * pixel), detail = shadow ? .22 : Math.min(1, Math.max(.10, size / 480)) * this.stage.quality;
    gl.uniform1i(u.deep, +shadow); gl.uniformMatrix4fv(u.depthVp, false, view.vp); gl.uniform3fv(u['skull[0]'], [0, e[1] + .018, .012, .083, .110, .102]); if (u.pixel) gl.uniform1f(u.pixel, pixel);
    if (!shadow) { gl.enable(gl.SAMPLE_ALPHA_TO_COVERAGE); gl.colorMask(true, true, true, false); }
    if (this.hair) this.hair.draw(prog, view, this, { strands: Math.round(27000 * detail ** .8), thick: .00013 / detail ** .7, color: tint, shadow, detail });
    if (!shadow && size > 40) { const f = this.home.face, thin = Math.min(1, size / 300), full = { thin: .55, natural: 1, full: 1.7 }[c.brows];
      f.draw(prog, view, this, { count: f.brows, strands: Math.round(f.brows * 3 * full * thin), thick: .00006 * (.8 + .2 * full) / thin ** .7, spread: .0011 * full, color: tint.map(x => x * .8 + .004) });
      f.draw(prog, view, this, { first: f.brows, count: f.guides - f.brows, strands: Math.round((f.guides - f.brows) * 1.6 * thin), thick: .00005 / thin ** .7, spread: .0003, color: tint.map(x => x * .2 + .003) }); }
    if (!shadow) { gl.disable(gl.SAMPLE_ALPHA_TO_COVERAGE); gl.colorMask(true, true, true, true); } gl.bindVertexArray(null);
  }
  /* `view` holds vp, model, eye, and lightVp. With `shadow` only depth is drawn. */
  draw(view, shadow = false) { const u = this.frame(shadow ? this.stage.depth : this.stage.solid, view); if (u.behind) this.stage.gl.uniform1f(u.behind, 0); this.drawBody(u); this.drawHair(view, shadow); }
  free() { const gl = this.stage.gl; this.buffers.forEach(b => gl.deleteBuffer(b)); this.arrays.forEach(a => gl.deleteVertexArray(a)); }
}
/* One dressed character. */
class Hero extends Person {
  constructor(stage, c, got, from = null) {
    super(stage, c, got, from); const { body, pictures } = got, { clothes, rig } = body, gl = stage.gl, names = wornBy(c); this.clothes = clothes;
    this.sole = c.shoes === 'bare' ? 0 : clothes.sole; rig.resize(c.height, this.sole);
    this.drape = new Drape(stage.wasm, clothes, names, { tuck: tucked(c), shoes: c.shoes !== 'bare', rig, from: from?.drape });
    this.parts = names.map(name => {
      const g = clothes.garments[name], piece = this.drape.pieces.findIndex(p => p.g === g), vao = this.array(), part = { g, piece, vao, n: g.seen.length, cut: CUTS[name] ?? 0, stuff: stuffOf(name), look: pictures[g.tex], creases: pictures[g.tex + '_n'] };
      const fixed = this.data(g.verts); this.point(4, 3, 24, 0); this.point(5, 3, 24, 12);
      if (piece < 0) { gl.bindBuffer(gl.ARRAY_BUFFER, fixed); this.point(0, 3, 24, 0); this.data(g.normals ??= pointNormals(g.verts, 6, g.tris)); this.point(1, 3, 12, 0); if (g.tex && g.slot === 'top') { gl.bindBuffer(gl.ARRAY_BUFFER, fixed); this.point(3, 1, 24, 20); } this.bonesFrom(this.data(g.bones)); }
      else { part.stream = this.data(g.n * 32, gl.ARRAY_BUFFER, gl.DYNAMIC_DRAW); this.point(0, 3, 32, 0); this.point(1, 3, 32, 12); this.point(6, 2, 32, 24); }
      part.ib = this.data(g.seen, gl.ELEMENT_ARRAY_BUFFER, piece < 0 ? gl.STATIC_DRAW : gl.DYNAMIC_DRAW);
      return part;
    });
    gl.bindVertexArray(null); this.paint(c); this.torn = 0; this.version = 0; this.cover();
    if (!this.drape.kept.includes(c.bottom) || from.c.rips !== c.rips) this.freshen();
    // Each garment was baked alone. Layers push each other a little, which is over before anyone looks.
    const p = rig.pose.steps ? { ...rig.pose, records: rig.pose.records.slice(-RECORD), steps: 1 } : still(1, this.sole), swing = this.sway.head; for (let i = 0; i < (this.drape.kept.length === this.drape.pieces.length ? 1 : 3); i++) this.clothe(p); this.pose = p; this.sway.head = swing;
  }
  /* Changes colors and prints only. */
  paint(c) { this.c = c; const color = { top: linear(c.topColor), bottom: linear(c.bottomColor), shoes: linear(c.shoesColor), legs: [.018, .016, .022] }; for (const p of this.parts) p.color = color[p.g.slot]; this.waist = this.clothes.garments[c.bottom].waist; }
  /* Skin that clothes cover for good is left out, so it can never show through. A tear brings it back. */
  cover() { super.cover(wornBy(this.c), this.torn ? this.c.bottom : null); }
  /* `pose` comes from the rig, or from the game. The clothes make the same steps, so they fit the body as it is drawn. */
  step(pose, wind) { super.step(pose); this.clothe(pose, wind); }
  clothe(pose, wind) {
    const gl = this.stage.gl, f = this.drape.step(pose, wind);
    const torn = f[2] > 0, changed = f[3] !== this.version; this.version = f[3];
    for (const p of this.parts) if (p.piece >= 0) {
      const s = this.drape.pieces[p.piece]; gl.bindBuffer(gl.ARRAY_BUFFER, p.stream); gl.bufferSubData(gl.ARRAY_BUFFER, 0, f, s.at, s.n * 8);
      if (changed && p.g.seen === p.g.tris) { const a = this.drape.triangles(p.piece, 0), b = this.drape.triangles(p.piece, 1), all = new Uint32Array(a.length + b.length); all.set(a); all.set(b, a.length); p.n = all.length; gl.bindVertexArray(p.vao); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, all, gl.DYNAMIC_DRAW); gl.bindVertexArray(null); }
    }
    if (torn !== !!this.torn) { this.torn = +torn; this.cover(); }
  }
  rip(slide, side, size) { return canRip(this.c) ? this.drape.rip(slide, side, size) : 0; }
  /* Back to how the character was made, ripped knees included. */
  freshen() { this.drape.freshen(); if (this.c.rips === 'knees' && canRip(this.c)) { this.drape.rip(false, 1, .030); this.drape.rip(false, -1, .024); } }
  draw(view, shadow = false) {
    const gl = this.stage.gl, c = this.c, over = c.top !== 'shirt' && !tucked(c), u = this.frame(shadow ? this.stage.depth : this.stage.solid, view);
    if (u.accent) { gl.uniform3fv(u.accent, linear(c.accent)); gl.uniform1i(u.art, ['plain', 'stripes', 'band', 'sun'].indexOf(c.print)); }
    if (u.behind) gl.uniform1f(u.behind, isSkirt(c) ? .115 : over ? .085 : 0); this.drawBody(u);
    for (const part of this.parts) {
      const slot = part.g.slot; if (slot === 'legs') continue;
      gl.uniform1i(u.mode, part.piece < 0 && (slot === 'shoes' || part.g.tex) ? 1 : 2); if (u.stuff) gl.uniform1i(u.stuff, part.stuff);
      if (part.look) { gl.activeTexture(gl.TEXTURE0 + 6); gl.bindTexture(gl.TEXTURE_2D, part.look); if (part.creases) { gl.activeTexture(gl.TEXTURE0 + 7); gl.bindTexture(gl.TEXTURE_2D, part.creases); } gl.activeTexture(gl.TEXTURE0); } if (u.cut) gl.uniform1i(u.cut, part.cut); if (u.tint) gl.uniform3fv(u.tint, part.color);
      gl.uniform1f(u.tuck, slot === 'top' && tucked(c) ? this.waist - .03 : -9); gl.uniform1f(u.pull, slot !== 'bottom' ? 0 : over ? .006 : tucked(c) || c.top === 'shirt' ? -.006 : 0);
      // Layers are sorted by a few centimetres of depth: trousers behind a loose top, in front of a tucked one. The skin is always last.
      if (!shadow) gl.uniform1f(u.behind, slot !== 'bottom' ? 0 : over ? .045 : -.030);
      gl.bindVertexArray(part.vao); gl.drawElements(gl.TRIANGLES, part.n, gl.UNSIGNED_INT, 0);
    }
    this.drawHair(view, shadow);
  }
  /* Tights, which the skin shows through. Call after everything solid has been drawn. */
  drawSheer(view) {
    const part = this.parts.find(p => p.g.slot === 'legs'); if (!part) return;
    const gl = this.stage.gl, u = this.frame(this.stage.solid, view);
    gl.uniform1i(u.mode, 1); gl.uniform1i(u.cut, 0); gl.uniform1f(u.behind, isSkirt(this.c) ? .112 : this.c.top !== 'shirt' && !tucked(this.c) ? .082 : 0); gl.uniform1f(u.pull, 0); gl.uniform1f(u.tuck, -.05); gl.uniform1f(u.sheer, this.c.legs === 'sheer' ? .52 : .90); gl.uniform3fv(u.tint, part.color); gl.vertexAttrib1f(3, 0);
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.enable(gl.CULL_FACE); gl.depthMask(false);
    gl.bindVertexArray(part.vao); gl.drawElements(gl.TRIANGLES, part.n, gl.UNSIGNED_INT, 0);
    gl.depthMask(true); gl.disable(gl.CULL_FACE); gl.disable(gl.BLEND); gl.uniform1f(u.sheer, 0); gl.bindVertexArray(null);
  }
  free() { this.drape.free(); super.free(); }
}
/* Saved characters, and which one the game uses. Storage can be switched off, so nothing relies on it. */
const Roster = {
  read() { try { const a = JSON.parse(localStorage.getItem('dasp.characters')); return Array.isArray(a) ? a.map(clean) : []; } catch { return []; } },
  write(list) { try { localStorage.setItem('dasp.characters', JSON.stringify(list)); return true; } catch { return false; } },
  playing() { try { const c = JSON.parse(localStorage.getItem('dasp.player')); return c ? clean(c) : null; } catch { return null; } },
  play(c) { try { c ? localStorage.setItem('dasp.player', JSON.stringify(c)) : localStorage.removeItem('dasp.player'); return true; } catch { return false; } },
};
const toLink = c => encodeURIComponent(JSON.stringify(clean(c)));
const fromLink = s => { try { return s ? clean(JSON.parse(decodeURIComponent(s))) : null; } catch { return null; } };
const api = { SLOTS, COLORS, PRESETS, clean, isSkirt, canRip, canPrint, canTuck, canTights, tucked, wornBy, Pack, openBody, addGarment, isMoving, shares, stuffOf, STUFF, still, readPose, RECORD, POSE_HEAD, lend, SKIN, standing, Rig, Drape, Stage, Person, FACE, Roster, toLink, fromLink };
if (typeof module !== 'undefined') module.exports = api; else root.DaspLook = api;
})(this);
