/* How a person is drawn: skin, eyes, hair strands, and fabrics. Used by look.js, which needs this file first.

   Each page brings its own light. Its shader head must define KEY and KEY_LIGHT (direction and color of the
   sun), ambient(normal), mirror(direction), sun(lit) for shadows, finish(color, world, V), and `eye`. */
(root => {
const BONES = 22;
/* A bone is three rows of a matrix. Shared with the shaders of index.html. */
const SKIN = `
layout(location=7) in uvec4 boneAt; layout(location=8) in vec4 boneShare; uniform vec4 bones[${BONES * 3}];
void follow(inout vec3 p, inout vec3 m) {
  vec4 a = vec4(0), b = vec4(0), c = vec4(0);
  for (int i = 0; i < 4; i++) { int k = int(boneAt[i]) * 3; a += bones[k] * boneShare[i]; b += bones[k + 1] * boneShare[i]; c += bones[k + 2] * boneShare[i]; }
  vec4 q = vec4(p, 1.); p = vec3(dot(a, q), dot(b, q), dot(c, q)); m = vec3(dot(a.xyz, m), dot(b.xyz, m), dot(c.xyz, m));
}`;
const LIGHT = `
float hash(vec2 p) { vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
vec3 hash3(vec3 p) { p = fract(p * vec3(.1031, .1030, .0973)); p += dot(p, p.yxz + 33.33); return fract((p.xxy + p.yxx) * p.zyx); }
float noise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f*f*(3.-2.*f); return mix(mix(hash(i), hash(i+vec2(1,0)), f.x), mix(hash(i+vec2(0,1)), hash(i+vec2(1,1)), f.x), f.y); }
float cloud(vec3 p) { vec3 i = floor(p), f = fract(p); f = f*f*(3.-2.*f); float r = 0.; for (int k = 0; k < 8; k++) { vec3 o = vec3(k & 1, (k >> 1) & 1, k >> 2); vec3 w = mix(1. - f, f, o); r += hash3(i + o + 7.).x * w.x * w.y * w.z; } return r; }
/* Distance to the nearest of the points strewn one per unit cube, and random numbers that belong to it. */
vec4 specks(vec3 p) { vec3 b = floor(p - .5); vec4 best = vec4(9.); for (int k = 0; k < 8; k++) { vec3 c = b + vec3(k & 1, (k >> 1) & 1, k >> 2), h = hash3(c + 3.); float d = length(p - c - .15 - .7 * h); if (d < best.x) best = vec4(d, hash3(c + 91.)); } return best; }
/* Tilts a normal by a height in metres. */
vec3 bump(vec3 N, vec3 world, float h) { vec3 x = dFdx(world), y = dFdy(world), a = cross(y, N), b = cross(N, x); float d = dot(x, a); return normalize(abs(d) * N - sign(d) * (dFdx(h) * a + dFdy(h) * b) + N * 1e-12); }
float shine_of(vec3 N, vec3 V, float rough, float f0) {
  vec3 H = normalize(KEY + V); float a = rough * rough, nh = max(dot(N, H), 0.), nl = max(dot(N, KEY), 0.), nv = max(dot(N, V), 1e-3), q = nh * nh * (a * a - 1.) + 1., k = a * .5 + .001;
  return min(a * a / (q * q), 60.) * (f0 + (1. - f0) * pow(1. - max(dot(V, H), 0.), 5.)) * .25 / ((nv * (1. - k) + k) * (nl * (1. - k) + k)) * nl;
}
/* Fabric, leather, rubber. \`sheen\` is the soft glow of loose fibers towards the edges. */
vec3 plain_look(vec3 base, vec3 N, vec3 V, vec3 world, vec4 lit, float rough, float f0, float sheen) {
  float s = sun(lit), nl = dot(N, KEY), edge = pow(1. - max(dot(N, V), 0.), 3.), f = f0 + (1. - f0) * pow(1. - max(dot(N, V), 0.), 5.);
  vec3 c = base * (KEY_LIGHT * max((nl + .12) / 1.12, 0.) * s + ambient(N)) + KEY_LIGHT * shine_of(N, V, rough, f0) * s;
  c += sheen * edge * (base * .7 + .05) * (KEY_LIGHT * max((nl + .5) / 1.5, 0.) * mix(.3, 1., s) + ambient(N));
  return finish(c + mirror(reflect(-V, N)) * f * (1. - rough) * (1. - rough), world, V);
}`;
/* Skin keeps the colors painted on the body, scaled to the chosen tone, and adds what those are too coarse for. */
const PERSON = `
uniform vec3 tan, lipTint, iris, hairTint; uniform vec4 eyes[2], marked, style; uniform vec2 gaze;   // marked: freckles, moles, blush, scar. style: scalp, stubble, brows, wet.
vec3 skin_look(vec3 base, vec4 mark, vec3 at, vec3 N, vec3 V, vec3 world, vec4 lit) {
  float px = length(fwidth(at)), near = 1. - smoothstep(.00025, .0011, px), lip = smoothstep(.12, .75, mark.x), up = eyes[0].y; vec3 f = vec3(abs(at.x), at.y - up, at.z);   // Measured from the eyes.
  float face = smoothstep(-.15, -.10, f.y) * smoothstep(.03, -.01, f.z), h = 0., rough = .46;
  base *= tan;
  // Blood shows in patches, more in cheeks, nose, ears, and knuckles.
  float mottle = cloud(at * 70.) * .55 + cloud(at * 190.) * .45 - .5;
  float cheek = exp(-dot((f.xy - vec2(.040, -.036)) / vec2(.021, .019), (f.xy - vec2(.040, -.036)) / vec2(.021, .019))) * face, nose = exp(-dot((f.xy - vec2(0., -.040)) / vec2(.014, .013), (f.xy - vec2(0., -.040)) / vec2(.014, .013))) * step(f.z, -.085);
  base *= 1. + mottle * vec3(.10, .17, .16) * (1. - lip); base *= 1. - vec3(.0, .10, .09) * (cheek * .8 + nose * .7);
  base = mix(base, base * vec3(1.06, .60, .62), clamp(marked.z * (cheek * .62 + nose * .12), 0., .9));
  if (marked.x > 0.) { // Freckles: across the nose and cheeks, fewer on shoulders and arms.
    float where = face * exp(-pow(abs(f.y + .030) / .030, 2.4)) * smoothstep(.085, .035, f.x) + .30 * face * smoothstep(-.02, .03, f.y) + .28 * smoothstep(.10, .17, f.x) * smoothstep(-.42, -.25, f.y);
    for (int k = 0; k < 2; k++) { vec4 s = specks(at * (k == 0 ? 270. : 430.) + float(k) * 31.); float size = mix(.09, .36, s.y * s.y * s.y); base *= mix(vec3(1), mix(vec3(.86, .72, .60), vec3(.68, .50, .38), s.z), (1. - smoothstep(size * .30, size, s.x + .10 * (noise(at.xy * 3000.) - .5))) * step(s.w, where * marked.x) * (1. - lip) * smoothstep(.0030, .0008, px)); }
  }
  if (marked.y > 0.) { vec4 s = specks(at * 34. + 5.); float size = mix(.030, .055, s.y); float on = (1. - smoothstep(size * .7, size, s.x)) * step(s.w, .16) * step(1.5, marked.y);
    on = max(on, 1. - smoothstep(.0009, .0014, length(vec2(at.x - .0235, f.y + .058)) + step(-.05, at.z))); base *= mix(vec3(1), vec3(.30, .20, .16), on); h += on * .0002; }
  float scar = 0.;
  if (marked.w > .5) { vec2 a = marked.w < 1.5 ? vec2(.040, .036) : marked.w < 2.5 ? vec2(.050, -.026) : vec2(.013, -.050), b = marked.w < 1.5 ? vec2(.033, .010) : marked.w < 2.5 ? vec2(.030, -.052) : vec2(.009, -.074);
    vec2 p = vec2(at.x, f.y) - a, d = b - a; float t = clamp(dot(p, d) / dot(d, d), 0., 1.); scar = (1. - smoothstep(.0006, .0015, length(p - d * t) + .0004 * noise(vec2(t * 14., 2.)))) * step(at.z, -.04); base = mix(base, base * vec3(1.22, 1.02, 1.0) + .035, scar * .75); h -= scar * .00018; }
  // The scalp is seen between the hairs; a shaved head and a stubble are short ends of hair.
  float ends = 0.; vec4 e = specks(at * 1150.); float dots = (1. - smoothstep(.16, .34, e.x)) * near;
  float beard = style.y * smoothstep(-.036, -.056, f.y + .30 * max(f.x - .045, 0.)) * smoothstep(-.135, -.112, f.y) * smoothstep(.030, .0, at.z) * (1. - lip) * smoothstep(.0, .006, abs(f.y + .0585) + smoothstep(.028, .040, f.x) * .01);
  float shaved = smoothstep(.08, .75, mark.z) * step(style.x, 1.5) * step(.5, style.x); ends = max(beard, shaved);
  base = mix(base, base * .62 + hairTint * .10, ends * .62); base = mix(base, hairTint * .7, ends * dots * .75);
  if (style.x > 1.5) base = mix(base, hairTint * .55 + base * .06, smoothstep(.25, 1.1, mark.z + .5 * (noise(at.xy * 1400.) - .5)) * .92);
  base = mix(base, hairTint * .5 + base * .30, mark.w * style.z * .34);
  // Pores and fine lines, and lines across the lips.
  if (near > 0.) { vec4 p = specks(at * mix(1500., 1050., face)); h -= near * (1. - lip) * mix(.000022, .000042, face) * (1. - smoothstep(.0, .5, p.x)); h += near * (cloud(at * vec3(2600., 1500., 2600.)) - .5) * .000020; h -= near * lip * .00010 * pow(noise(vec2(at.x * 1300., at.y * 90.)), 2.); }
  vec3 redder = base * vec3(1.02, .80, .78); base = mix(base, mix(redder, lipTint * (.55 + .9 * dot(base, vec3(.35, .45, .2))), step(0., lipTint.x) * .72), lip);
  float oil = face * (exp(-pow(f.x / .016, 2.)) + smoothstep(.02, .05, f.y) * .8); rough = mix(rough - .07 * clamp(oil, 0., 1.) + .06 * mottle, .30, lip) + ends * .10 - scar * .08;
  N = bump(N, world, h);
  float s = sun(lit), nl = dot(N, KEY), nv = max(dot(N, V), 0.); vec3 w = vec3(.40, .17, .10), deep = pow(vec3(s), vec3(.70, 1., 1.08));   // Red light travels furthest inside.
  vec3 d = max((nl + w) / (1. + w), 0.); d = d * d * (.35 + .65 * d) * .4 + d * .6;
  vec3 c = base * (KEY_LIGHT * d * deep + ambient(N) * mix(vec3(1), vec3(1.05, .97, .95), .6));
  float wet = mix(.028, .038, lip); c += KEY_LIGHT * (shine_of(N, V, rough * .85, wet) * .26 + shine_of(N, V, min(rough * 1.5, 1.), wet) * .52) * s;
  c += mirror(reflect(-V, N)) * (wet + (1. - wet) * pow(1. - nv, 5.)) * (1. - rough) * mix(.38, .7, lip) + base * vec3(1., .62, .5) * pow(1. - nv, 3.5) * .10 * (ambient(N) + KEY_LIGHT * s * .4);
  return finish(c, world, V);
}
vec3 eye_look(vec3 at, vec3 N, vec3 V, vec3 world, vec4 lit) {
  vec4 e = eyes[at.x > 0. ? 1 : 0]; vec2 q = (at.xy - e.xy - gaze) / (e.w * .84); float r = length(q), a = atan(q.y, q.x), px = length(fwidth(q));
  float thread = noise(vec2(a * 9.5 + 40., r * 2.2)) * .6 + noise(vec2(a * 26. + 90., r * 3.)) * .4, pupil = .36;
  vec3 color = mix(iris, vec3(dot(iris, vec3(.3, .5, .2))), .25) * .52 * (.35 + 1.35 * thread) * mix(1.35, .75, smoothstep(pupil, 1., r)); color = mix(color, iris.brg * .3 + vec3(.20, .11, .04), .35 * (1. - smoothstep(pupil, .62, r)));
  color *= 1. - .82 * smoothstep(.78, 1.0, r); color = mix(vec3(.004), color, smoothstep(pupil - .03 - px, pupil + .03 + px, r));
  vec2 out_ = at.xy - e.xy; float corner = smoothstep(.007, .0135, abs(out_.x)); float vein = smoothstep(.70, .95, noise(vec2(out_.x * 900. + 3. * noise(out_ * 700.), out_.y * 2600.))) * corner;
  vec3 white = mix(vec3(.60, .575, .55), vec3(.52, .33, .29), corner * .55 + vein * .28);
  vec3 base = mix(color, white, smoothstep(.96 - px, 1.07 + px, r));
  float lid = smoothstep(.0078, .0022, out_.y) * smoothstep(-.0095, -.0035, out_.y); // The lids and lashes shade the ball.
  float s = sun(lit), nl = max((dot(N, KEY) + .3) / 1.3, 0.); vec3 c = base * (KEY_LIGHT * nl * mix(.35, 1., s) + ambient(N)) * mix(.38, 1., lid);
  c += KEY_LIGHT * shine_of(N, V, .13, .04) * mix(.4, 1., s) * .8 + mirror(reflect(-V, N)) * (.03 + .5 * pow(1. - max(dot(N, V), 0.), 5.)) * lid;
  return finish(c, world, V);
}`;
/* What each garment is made of: how its threads lie, how rough it is, and how it glows at the edges.
   Threads are sized in metres, so that every garment is woven on the same scale. */
const STUFF = { denim: 0, jersey: 1, fleece: 2, twill: 3, wool: 4, poplin: 5, nylon: 6, leather: 7, crepe: 8 };
const WEAVE = `
uniform int stuff;
void weave(vec3 at, inout vec3 base, inout float h, inout float rough, inout float f0, inout float sheen) {
  vec3 n = abs(normalize(cross(dFdx(at), dFdy(at)) + 1e-12)); vec2 q = n.y > .75 ? at.xz : n.x > n.z ? at.zy : at.xy; float px = length(fwidth(q));
  #define SEEN(f) (1. - smoothstep(.22, .75, px * f))
  if (stuff == 0) { // Denim: blue threads slant over white ones, uneven along their length.
    float f = 1050., a = (q.x + q.y) * f, ridge = sin(a * 6.2832), yarn = noise(vec2(floor(a) * 3.7, (q.x - q.y) * 420.)), slub = (noise(vec2(q.x * 1500., q.y * 45.)) + noise(vec2(q.x * 330., q.y * 1700.)) - 1.) * SEEN(900.), see = SEEN(f);
    base *= 1. + .11 * slub + .30 * (yarn - .5) * see; base = mix(base, base * .45 + vec3(.26, .29, .32), .30 * mix(.22, smoothstep(.2, 1., -ridge) * (.5 + yarn), see)); h += .00011 * ridge * see + .00005 * slub; rough = .82; sheen = .12;
  } else if (stuff == 1) { // Jersey: columns of small V stitches.
    float f = 1150., c = q.x * f, v = abs(fract(c) - .5) * 2., row = q.y * f * 1.1 + v * .55, see = SEEN(f); h += (.00007 * (1. - v * v) + .00003 * sin(row * 6.2832)) * see;
    base *= 1. + (.10 * (.5 - v) + .05 * sin(row * 6.2832)) * see + .07 * (noise(q * vec2(1200., 260.)) - .5); rough = .88; sheen = .28;
  } else if (stuff == 2) { // Fleece: brushed, so light catches in the fuzz.
    float a = cloud(at * 900.), b = cloud(at * 2300.); base *= .90 + .20 * a * SEEN(500.) + .10 * b * SEEN(1400.); h += (.00022 * a * SEEN(500.) + .00008 * b * SEEN(1400.)); rough = .96; f0 = .02; sheen = .75;
  } else if (stuff == 3) { // Cotton twill: a steep, even slant.
    float f = 1000., r = sin((q.x * 1.7 + q.y) * f * 6.2832 * .6), see = SEEN(f); base *= 1. + .11 * r * see + .10 * (noise(vec2(q.x * 700., q.y * 60.)) - .5); h += .00007 * r * see; rough = .86; sheen = .10;
  } else if (stuff == 4) { // Worsted wool: smooth, of mixed fibers.
    float f = 1900., r = sin((q.x + q.y) * f * 6.2832), m = noise(vec2(q.x * 2600., q.y * 210.)) - .5, see = SEEN(f); base *= 1. + .10 * r * see + .26 * m * SEEN(1300.); h += .00003 * r * see; rough = .68; f0 = .03; sheen = .30;
  } else if (stuff == 5) { // Poplin: plain weave, crisp.
    float f = 1500., see = SEEN(f); vec2 w = sin(q * f * 6.2832); base *= 1. + .07 * w.x * w.y * see + .05 * (noise(vec2(q.x * 1500., q.y * 90.)) + noise(vec2(q.x * 90., q.y * 1500.)) - 1.); h += .00003 * w.x * w.y * see; rough = .74; sheen = .08;
  } else if (stuff == 6) { // Nylon: tight and slippery.
    float f = 1700., see = SEEN(f); h += .00002 * sin(q.x * f * 6.2832) * see; rough = .42; f0 = .045; sheen = .15;
  } else if (stuff == 7) { // Leather: a grain of small cells, creased where it bends.
    vec4 g = specks(at * 620.); float see = SEEN(620.), crease = noise(q * 60.) * noise(q * vec2(35., 190.)); h += (.00016 * (1. - smoothstep(.05, .62, g.x)) - .00012 * crease) * see; base *= 1. - .22 * smoothstep(.35, .7, g.x) * see; rough = .40 + .14 * crease; f0 = .05;
  } else { // Crepe: dull and pebbled, falls softly.
    float c = cloud(at * 1500.); h += .00005 * c * SEEN(900.); base *= .96 + .08 * c; rough = .62; f0 = .035; sheen = .20;
  }
}`;
/* One strand per instance, grown from a guide hair in the texture. It turns its flat side to the viewer. */
const STRAND_VS = `#version 300 es
precision highp float; precision highp int; precision highp sampler2D;
uniform sampler2D guides; uniform mat4 vp, model, lightVp, depthVp; uniform vec4 bones[${BONES * 3}]; uniform vec3 eye, sway[2], skull[2];
uniform int points, across, first, count; uniform float thick, spread, tip, frizz, loose, spin, pixel, step_, ragged; uniform bool deep, soft;
out vec3 world, T, out_; out vec4 lit; out vec3 facts; out float cover; flat out float dice;
vec3 any3(float n) { vec3 p = fract(vec3(n) * vec3(.1031, .1030, .0973)); p += dot(p, p.yzx + 33.33); return fract((p.xxy + p.yzz) * p.zyx); }
vec4 at(int g, int k) { int i = g * points + k; return texelFetch(guides, ivec2(i % across, i / across), 0); }
void main() {
  int g = first + (gl_InstanceID * 7919) % count, last = points - 1, rows = min((gl_VertexID >> 1) * int(step_), last); float side = float(gl_VertexID & 1) * 2. - 1.;
  vec3 r = any3(float(gl_InstanceID) + .5), r2 = any3(float(gl_InstanceID) + 5071.5); dice = r2.x;
  // No two strands end at the same height.
  float t = float(rows) / float(last) * (1. - ragged * r2.y * r2.y), f = t * float(last); int k = min(int(f), last - 1); f -= float(k); vec4 one = at(g, k), two = at(g, k + 1), here = mix(one, two, f); vec3 p = here.xyz, a = at(g, max(k - 1, 0)).xyz, b = at(g, min(k + 2, last)).xyz, along = normalize(mix(two.xyz - a, b - one.xyz, f) + 1e-7);
  // Neighbours of the guide: spread at the root, drawn together towards the tip, and never quite straight.
  vec3 off = (r * 2. - 1.); off -= along * dot(off, along); p += off * spread * mix(1., tip, t) + frizz * t * t * vec3(sin(t * 17. + r.x * 40.), sin(t * 13. + r.y * 40.), sin(t * 15. + r.z * 40.));
  float w = loose < 1. ? pow(smoothstep(loose, 1., t), 1.3) : 0.; w *= .8 + .4 * r2.y; vec3 c = skull[0], move = mix(sway[0], sway[1], t) * w;
  float s = spin * w; move += vec3(p.z - c.z, 0., -(p.x - c.x)) * s;
  if (p.y < c.y - .12) { vec3 away = normalize(vec3(p.x, 0., p.z - .03)); move -= away * min(dot(move, away), 0.) * .9; }   // Not into the back.
  p += move; if (w > 0.) { vec3 q = (p - c) / skull[1]; float l = length(q); if (l < 1.02 && p.y > c.y - .05) p = c + q / l * 1.02 * skull[1]; }
  // The head carries it, and further down the chest.
  float chest = smoothstep(c.y - .13, c.y - .30, p.y); vec4 h = vec4(p, 1.); vec3 u = along; mat3x4 m = mat3x4(mix(bones[15], bones[9], chest), mix(bones[16], bones[10], chest), mix(bones[17], bones[11], chest));
  p = vec3(dot(m[0], h), dot(m[1], h), dot(m[2], h)); u = vec3(dot(m[0].xyz, u), dot(m[1].xyz, u), dot(m[2].xyz, u)); vec3 o = here.xyz - vec3(c.x, min(here.y, c.y), c.z); o = vec3(dot(m[0].xyz, o), dot(m[1].xyz, o), dot(m[2].xyz, o));
  world = (model * vec4(p, 1.)).xyz; T = normalize(mat3(model) * u); out_ = normalize(mat3(model) * o + 1e-6);
  vec3 V = deep ? vec3(depthVp[0][2], depthVp[1][2], depthVp[2][2]) : eye - world; float far = length(V), half_ = thick * (.75 + .5 * r2.z) * mix(1., .28, t * t) * min(1., .55 + t * 9.);
  // Strands thinner than a pixel are drawn a pixel wide, and as many fewer of them.
  float least = deep ? 0. : far * pixel * .46, wide = max(half_, least); cover = soft ? half_ / wide : 1.; if (!deep && !soft && r2.z > 1.7 * thick / max(thick, least)) wide = 0.;
  vec3 across_ = normalize(cross(T, V) + 1e-7); world += across_ * side * wide; facts = vec3(t, side, here.w);
  lit = lightVp * vec4(world + (deep ? vec3(0) : out_ * .007), 1.); gl_Position = (deep ? depthVp : vp) * vec4(world, 1.);
  if (!deep && chest > 0.) { vec4 near = vp * vec4(world - V / far * .03 * chest, 1.); gl_Position.z = near.z / near.w * gl_Position.w; }   // Over the clothes on the shoulders.
  gl_Position.z = 2. * gl_Position.z - gl_Position.w;
}`;
/* After Kajiya and Kay, with the two highlights of Marschner: a white one shifted to the root and one that
   passed through the strand, tinted and shifted to the tip. */
const STRAND_FS = `
in vec3 world, T, out_; in vec4 lit; in vec3 facts; in float cover; flat in float dice; uniform vec3 hairTint; uniform float rough, glint; out vec4 color;
void main() {
  vec3 V = normalize(eye - world), t = normalize(T), N = normalize(out_ + normalize(cross(cross(t, V) + 1e-6, t)) * .35); float s = mix(.22, 1., sun(lit)), open = 1. - facts.z * .88, age = facts.x;
  vec3 base = hairTint * (.70 + .62 * dice) * mix(.80, 1.18, age); base = mix(base, base * vec3(1.25, 1.02, .82), smoothstep(.5, 1., age) * .35);
  vec3 H = normalize(KEY + V); float shift = (dice - .5) * .16, tl = dot(t, KEY), nl = dot(N, KEY), wrap = clamp(nl * .6 + .4, 0., 1.);
  vec3 a = normalize(t + N * (.10 + shift)), b = normalize(t - N * (.16 - shift)); float ha = dot(a, H), hb = dot(b, H), one = pow(sqrt(max(1. - ha * ha, 0.)), mix(260., 60., rough)), two = pow(sqrt(max(1. - hb * hb, 0.)), mix(46., 16., rough));
  float through = pow(max(dot(-V, KEY), 0.), 6.) * (1. - facts.z), lum = dot(base, vec3(.3, .5, .2));
  vec3 c = base * (KEY_LIGHT * sqrt(max(1. - tl * tl, 0.)) * wrap * s * open * .95 + ambient(N) * mix(.22, 1., open * open));
  c += glint * min(1., dot(KEY + V, KEY + V) * .5) * KEY_LIGHT * s * open * smoothstep(-.15, .45, nl) * (vec3(.085) * one * (.5 + dice) + (base * 1.5 + .012) * two * .62);
  c += KEY_LIGHT * base * min(through, .6) * .30 * s + glint * mirror(normalize(N + t * (dice - .5) * .7)) * (.018 + .05 * pow(1. - abs(dot(t, V)), 2.) * (.4 + dice)) * open;
  color = vec4(finish(c, world, V), cover);
}`;
const DEEP_FS = `#version 300 es
precision highp float; void main() {}`;

/* Styles: how wide the strands of a guide spread, how tight their tips are, how unruly they are, from where
   on they swing freely, and how fast. \`rough\` widens the highlights. */
const STYLES = {
  bob: { ragged: .16, spread: .0036, tip: .75, frizz: .0009, loose: .28, rate: 13, reach: .55, rough: .25 }, curly: { ragged: .35, spread: .0042, tip: .55, frizz: .0034, loose: .22, rate: 19, reach: .30, rough: .75 },
  long: { ragged: .30, spread: .0040, tip: .70, frizz: .0016, loose: .30, rate: 8.5, reach: 1, rough: .30 }, ponytail: { ragged: .26, spread: .0030, tip: .80, frizz: .0012, loose: .46, rate: 7.5, reach: 1.25, rough: .25 },
  bun: { ragged: .10, spread: .0028, tip: .90, frizz: .0008, loose: 1, rate: 20, reach: 0, rough: .25 }, face: { ragged: .3, spread: .0004, tip: .6, frizz: .0001, loose: 1, rate: 20, reach: 0, rough: .5 },
};
/* The strands of one head: guides in a texture, and the way they swing. */
class Strands {
  constructor(gl, file, name) {
    this.gl = gl; this.style = STYLES[name]; const { head } = file, p = file.floats(head.at), bury = head.bury && file.ints(head.bury), n = p.length / 3; this.points = head.points; this.guides = head.guides; this.brows = head.brows ?? 0;
    this.across = Math.min(2048, n); const rows = Math.ceil(n / this.across), d = new Float32Array(this.across * rows * 4);
    for (let i = 0; i < n; i++) { d[i * 4] = p[i * 3]; d[i * 4 + 1] = p[i * 3 + 1]; d[i * 4 + 2] = p[i * 3 + 2]; d[i * 4 + 3] = bury ? bury[i] / 255 : 0; }
    this.tex = gl.createTexture(); gl.activeTexture(gl.TEXTURE0 + 5); gl.bindTexture(gl.TEXTURE_2D, this.tex); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA32F, this.across, rows, 0, gl.RGBA, gl.FLOAT, d);
    for (const k of [gl.TEXTURE_MIN_FILTER, gl.TEXTURE_MAG_FILTER]) gl.texParameteri(gl.TEXTURE_2D, k, gl.NEAREST); gl.activeTexture(gl.TEXTURE0); this.vao = gl.createVertexArray();
  }
  free() { this.gl.deleteTexture(this.tex); this.gl.deleteVertexArray(this.vao); }
  draw(prog, view, hero, { first = 0, count = this.guides, strands, thick, color, spread = this.style.spread, shadow = false, detail = 1 }) {
    const gl = this.gl, { u } = prog, s = this.style, sway = hero.sway, step = detail > .45 || this.points < 12 ? 1 : 2;
    gl.uniform1i(u.points, this.points); gl.uniform1i(u.across, this.across); gl.uniform1i(u.first, first); gl.uniform1i(u.count, count); gl.uniform1f(u.thick, thick); gl.uniform1f(u.spread, spread); gl.uniform1f(u.tip, s.tip); gl.uniform1f(u.frizz, s.frizz); gl.uniform1f(u.loose, s.loose); gl.uniform1f(u.step_, step); gl.uniform1f(u.ragged, s.ragged); gl.uniform1i(u.soft, +(this.brows > 0)); if (u.glint) gl.uniform1f(u.glint, this.brows ? .12 : 1);
    gl.uniform3fv(u['sway[0]'], sway ? sway.at : new Float32Array(6)); gl.uniform1f(u.spin, sway ? sway.spin : 0); if (u.hairTint) gl.uniform3fv(u.hairTint, color); if (u.rough) gl.uniform1f(u.rough, s.rough);
    gl.activeTexture(gl.TEXTURE0 + 5); gl.bindTexture(gl.TEXTURE_2D, this.tex); gl.activeTexture(gl.TEXTURE0); gl.uniform1i(u.guides, 5);
    gl.bindVertexArray(this.vao); gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, (Math.ceil((this.points - 1) / step) + 1) * 2, strands);
  }
}
/* Hair lags behind the head and swings back: two springs, a slow one for the tips, and one for turning. */
class Sway {
  constructor(name) { this.s = STYLES[name] ?? STYLES.bun; this.at = new Float32Array(6); this.speed = new Float32Array(6); this.spin = this.turn = 0; this.head = null; }
  step(pose, record) {
    if (!pose.steps || !this.s.reach) return; const dt = 1 / 60;
    for (let k = Math.max(0, pose.steps - 3); k < pose.steps; k++) {
      const r = pose.records.subarray(k * record, (k + 1) * record), m = r.subarray(60, 72), c = [0, .72, .03], at = [0, 1, 2].map(i => m[i * 4] * c[0] + m[i * 4 + 1] * c[1] + m[i * 4 + 2] * c[2] + m[i * 4 + 3]), yaw = Math.atan2(m[2], m[10]) + (pose.steps ? Math.atan2(pose.model[8], pose.model[10]) : 0);
      const old = this.head; this.head = { at, yaw, v: old ? at.map((x, i) => (x - old.at[i]) / dt) : [0, 0, 0], w: old ? Math.atan2(Math.sin(yaw - old.yaw), Math.cos(yaw - old.yaw)) / dt : 0 };
      if (!old) continue; const push = [0, 1, 2].map(i => { const a = r[264 + i] + (i === 1 ? 9.81 : 0) - (this.head.v[i] - old.v[i]) / dt * .7 + r[267 + i] * .9; return Math.max(-28, Math.min(28, a)); });
      for (let j = 0; j < 2; j++) { const w = this.s.rate * (j ? .72 : 1); for (let i = 0; i < 3; i++) { const q = j * 3 + i, lim = .075 * this.s.reach; this.speed[q] += (push[i] * this.s.reach * .42 - w * w * this.at[q] - .62 * w * this.speed[q]) * dt; this.at[q] += this.speed[q] * dt; if (Math.abs(this.at[q]) > lim) { this.at[q] = Math.sign(this.at[q]) * lim; this.speed[q] *= .3; } } }
      const w = this.s.rate * .8; this.turn += (-(this.head.w - old.w) / dt * .5 - w * w * this.spin - .6 * w * this.turn) * dt; this.spin = Math.max(-.7, Math.min(.7, this.spin + this.turn * dt));
    }
  }
}
const api = { BONES, SKIN, LIGHT, PERSON, WEAVE, STUFF, STRAND_VS, STRAND_FS, DEEP_FS, Strands, Sway };
if (typeof module !== 'undefined') module.exports = api; else root.DaspPerson = api;
})(this);
