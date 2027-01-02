// The cathedral and its town: what things are made of, and the sky over them. The numbers are those of mason.blood.
const int STONE = 1, PAVING = 2, LAND = 3, GLASS = 4, SLATE = 5, TIMBER = 6, WATER = 7, LEAF = 8, TUFT = 9, PLASTER = 10, TILE = 11, BARK = 12, IRON = 13, GILT = 14, WINDOW = 15, LAMP = 16, FLAME = 17, CLOAK = 18, WING = 19, SPARK = 20;
const vec3 DOORS = vec3(80., .72, 0.);

/* Like `noise`, but with whole numbers: the corners of its grid are the same from every side, so it has no seams. */
float corner_(ivec2 i) { uint h = uint(i.x) * 374761393u + uint(i.y) * 668265263u; h = (h ^ (h >> 13u)) * 1274126177u; return float((h ^ (h >> 16u)) & 0xffffffu) / 16777215.; }
float grain_(vec2 p) { ivec2 i = ivec2(floor(p)); vec2 f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(corner_(i), corner_(i + ivec2(1, 0)), f.x), mix(corner_(i + ivec2(0, 1)), corner_(i + ivec2(1, 1)), f.x), f.y); }
/* How much a place is inside of the cathedral. The same as `indoors` in cathedral.blood. */
float indoors(vec3 p) {
  vec3 q = p - DOORS; float z = abs(q.z); if (q.y < -.5 || q.y > 42.4) return 0.; float east = length(vec2(max(q.x - 90.3, 0.), z));
  bool high = q.x < 97.6 && east < 7.3 || q.x > 53.8 && q.x < 68.4 && z < 21.9, low = q.y < 19. && q.x < 105. && east < 14.7; return high || low ? clamp((q.x + 1.) / 8., 0., 1.) : 0.;
}
/* Glass as in Chartres: mostly blue, with ruby, gold, green. `h` goes along the window and up. */
vec3 dye_of(float h) { return h < .42 ? vec3(.045,.15,.80) : h < .64 ? vec3(.78,.04,.05) : h < .78 ? vec3(1.,.58,.09) : h < .87 ? vec3(.07,.50,.20) : h < .95 ? vec3(.85,.82,.66) : vec3(.40,.09,.55); }
vec3 pattern(vec2 h, float soft) {
  vec2 g = h / vec2(1.16, 1.62), id = floor(g), f = (fract(g) - .5) * vec2(1.16, 1.62); float r = length(f * vec2(1., .86)), a = atan(f.y, f.x); vec3 c; float lead;
  if (r < .50) { float k = floor((a / 6.2832 + .5) * 6.), in_ = step(.27, r); c = in_ > .5 ? dye_of(hash(id * 7.3 + k)) : dye_of(hash(id + 31.)); lead = min(abs(r - .50), abs(r - .27)); if (in_ > .5) lead = min(lead, abs(fract((a / 6.2832 + .5) * 6. + .5) - .5) / 6. * 6.2832 * r); }
  else { vec2 q = h / vec2(.29, .27) + vec2(.5 * mod(floor(h.y / .27), 2.), 0.), i = floor(q), e = min(fract(q), 1. - fract(q)) * vec2(.29, .27); c = mix(vec3(.05,.17,.78), dye_of(hash(i + 3.)), step(.55, hash(i * 1.7))); lead = min(min(e.x, e.y), r - .50); }
  c *= .72 + .5 * hash(floor(h * 9.)); return c * smoothstep(.006 - soft, .016 + soft, lead);
}
vec3 wheel(vec2 h, float R, float soft) {
  float r = length(h) / R, a = atan(h.x, h.y) / 6.2832 + .5, n = r < .24 ? 6. : r < .64 ? 12. : 24., k = floor(a * n), ring = r < .24 ? 0. : r < .44 ? 1. : r < .64 ? 2. : r < .82 ? 3. : 4.;
  vec3 c = dye_of(mod(k, 2.) < 1. ? hash(vec2(k, ring)) * .46 : hash(vec2(k + 9., ring * 5.))); float lead = min(abs(fract(a * n + .5) - .5) / n * 6.2832 * r * R, R * min(min(abs(r - .24), abs(r - .44)), min(abs(r - .64), abs(r - .82)))); return c * smoothstep(.008 - soft, .022 + soft, lead);
}
/* The color of the glass at a place in a wall that faces `n`. */
vec3 glass_at(vec3 p, vec3 n, float soft) {
  vec3 q = p - DOORS; if (abs(n.x) > .9 && q.x < 2. && q.y > 26.) return wheel(vec2(q.z, q.y - 33.), 5.9, soft); if (abs(n.z) > .9 && abs(q.z) > 21. && q.y > 23.) return wheel(vec2(q.x - 61.1, q.y - 30.5), 5.7, soft);
  vec3 t = normalize(cross(vec3(0,1,0), n) + 1e-5); return pattern(vec2(dot(q, abs(t)), q.y), soft);
}
/* What light takes on that comes in along `d`: it crosses the walls in known places, so no ray is needed for it. */
vec3 stained(vec3 p, vec3 d) {
  vec3 q = p - DOORS; vec3 n = vec3(0, 0, 1); float t = 1e9, s = d.z < 0. ? -1. : 1.; bool across = q.x > 53.8 && q.x < 68.4;
  if (abs(d.z) > 1e-4) {
    float a = (s * 7.3 - q.z) / d.z; if (abs(q.z) < 7.35 && a > 0.) { float y = q.y + d.y * a, x = q.x + d.x * a; if (y > 26. && y < 42.5 && !(x > 53.8 && x < 68.4)) t = a; }
    float b = (s * (across ? 21.9 : 14.7) - q.z) / d.z; if (t > 1e8 && b > 0.) { float x = q.x + d.x * b; if (x < 90.3) t = b; }
  }
  if (d.x < -1e-4) { float a = (-.6 - q.x) / d.x; if (a > 0. && a < t) { t = a; n = vec3(1, 0, 0); if (q.y + d.y * a < 20.) return vec3(1.); } }   // Through the doors it comes as it is.
  if (d.x > 1e-4 && abs(q.z) > 7.3 && across) { float a = (68.4 - q.x) / d.x; if (a < t) { t = a; n = vec3(1, 0, 0); } }
  if (t > 1e8) { t = 14.; n = normalize(vec3(d.x, 0., d.z) + 1e-5); } return glass_at(p + d * t, n, .03) * 1.15;
}

// --- The sky ---
vec3 air(vec3 d) {
  float r = sqrt(asin(clamp(d.y, 0., 1.)) / (PI * .5)) * 7., z = acos(clamp(dot(normalize(d.xz + 1e-6), normalize(F.sun.xz + 1e-6)), -1., 1.)) / PI * 3.; int i = min(int(r), 6), a = min(int(z), 2); float u = r - float(i), v = z - float(a); u = u * u * (3. - 2. * u) * .35 + u * .65;
  return mix(mix(F.air[i * 4 + a].rgb, F.air[i * 4 + a + 1].rgb, v), mix(F.air[i * 4 + 4 + a].rgb, F.air[i * 4 + 5 + a].rgb, v), u);
}
vec3 haze(vec3 d) {
  vec3 c = air(d); float s = max(dot(d, F.sun.xyz), 0.); c += F.sunlit * (pow(s, 24.) * .05 + pow(s, 220.) * .22) * smoothstep(-.06, .04, F.sun.y); return d.y < 0. ? mix(c, c * vec3(.62,.66,.70), smoothstep(0., -.25, d.y)) : c;
}
float stars(vec3 d, out vec3 tone) { // They turn around the pole with the hours.
  float a = F.day.x / 24. * 6.2832; vec3 pole = vec3(0., .7648, -.6443), e = normalize(cross(pole, vec3(1,0,0))); vec3 q = vec3(d.x * cos(a) + dot(d, e) * sin(a), dot(d, pole), dot(d, e) * cos(a) - d.x * sin(a));
  float s = 0.; tone = vec3(1.); for (int k = 0; k < 2; k++) { float n = k == 0 ? 46. : 105.; vec3 b = floor(q * n), h = hash3(b + 17. * float(k)); vec3 at = (b + .2 + .6 * h) / n; float much = step(k == 0 ? .962 : .90, hash3(b + 5.).x); float m = pow(h.y, 6.) * 2.4 + .16; s += much * m * smoothstep(k == 0 ? .0006 + .0011 * pow(h.y, 4.) : .0009, .0002, length(normalize(at) - q)) * (.85 + .15 * sin(F.time * (3. + 5. * h.z) + h.x * 40.)); tone = mix(vec3(1.,.82,.66), vec3(.72,.84,1.2), h.z); }
  float way = exp(-pow(dot(q, normalize(vec3(.46, .42, .78))) * 4.2, 2.)); float dust = cloud(q * 7.) * .6 + cloud(q * 17.) * .4; return s + 0.05 * way * smoothstep(.25, .8, dust);
}
vec3 heavens(vec3 d) {
  vec3 c = haze(d); if (d.y < -.02) return c; float s = dot(d, F.sun.xyz);
  float cover = 0.; vec3 puff = vec3(0.);
  if (d.y > .012) { vec2 q = d.xz / (d.y + .10) * 1.1 + F.time * vec2(.0045, .0016) + F.day.x * vec2(.31, .12); float n = 0., a = .5; vec2 p = q; for (int i = 0; i < 5; i++) { n += a * grain_(p); p = p * 2.07 + 1.7; a *= .5; } cover = smoothstep(.50, .82, n) * smoothstep(.012, .16, d.y) * .82;
    vec3 side = F.airUp * 1.05 + F.lamps[0].color * (.10 + .16 * smoothstep(.95, .55, n)) ; float edge = pow(max(dot(d, F.lamps[0].dir), 0.), 7.); puff = side + F.lamps[0].color * edge * .55 * (1. - cover * .6); }
  if (F.day.z > 0.) { vec3 t; float k = stars(d, t); c += t * k * F.day.z * .42 * (1. - cover) * smoothstep(0., .12, d.y); }
  float m = acos(clamp(dot(d, F.moon.xyz), -1., 1.)) / .016; if (F.moon.w > 0. && m < 9.) { float disc = smoothstep(1., .93, m); vec3 q = d * 210.; float seas = smoothstep(.42, .62, cloud(q) * .65 + cloud(q * 2.3) * .35); c = mix(c, vec3(.92,.94,.90) * mix(1.15, .68, seas) * max(F.moon.w, .2) + c * .5, disc * step(.05, F.moon.w)); c += vec3(.34,.42,.60) * exp(-max(m - 1., 0.) * .75) * .16 * F.moon.w * (1. - disc); }
  c += F.sunlit * 12. * smoothstep(.99990, .99996, s); return mix(c, puff, cover);
}
/* Light from everywhere at a place. Inside it comes through the glass: more of it near the windows. */
vec3 ambient_at(vec3 p, vec3 n, float in_) {
  vec3 o = mix(F.airDown, F.airUp, n.y * .5 + .5); if (in_ <= 0.) return o; vec3 q = p - DOORS; float high = clamp(q.y / 34., 0., 1.);
  float side = abs(q.z) < 7.3 ? .5 + .5 * abs(n.z) : .75 + .25 * abs(n.z); vec3 i = (F.airUp + F.lamps[0].color * max(F.lamps[0].dir.y, .12) * .16) * vec3(.94,.90,1.02) * mix(.20, .34, high) * side * (.82 + .18 * n.y) + vec3(.030,.0165,.0075) * F.day.y * (1.25 - .9 * high);
  return mix(o, i, in_);
}

// --- What a pixel of it looks like ---
struct Stuff { vec3 base; float rough, f0, metal, height, grain; vec3 glow; int kind; };
/* Courses of stone. Gives how far a joint is, and a number for the stone. */
float masonry(vec2 h, vec2 size, out float id) { float row = floor(h.y / size.y); vec2 q = vec2(h.x / size.x + .5 * mod(row, 2.) + .23 * hash(vec2(row, 3.)), h.y / size.y), f = fract(q); id = hash(vec2(floor(q.x), row)); vec2 e = min(f, 1. - f) * size; return min(e.x, e.y); }
float joint(float e, float w, float px) { return smoothstep(w + px, w * .4, e) * clamp(w * 2.2 / max(px, 1e-4), 0., 1.); }
/* The leaves and blades on a card. */
bool cut_out(int kind, vec2 uv, vec3 p) {
  if (kind == TUFT) { float x = uv.x * 7., i = floor(x), f = fract(x) - .5, h = hash(vec2(i, floor(p.x * 3.) + floor(p.z * 3.) * 17.)); float k = hash(vec2(h * 91., i)), bend = (k - .5) * 1.5 * uv.y * uv.y; return uv.y > .30 + .70 * h || abs(f - (h - .5) * .5 - bend) > (.10 + .16 * k) * (1. - uv.y * uv.y / (.30 + .70 * h)); }
  vec2 q = uv * 4.4, i = floor(q), f = fract(q) - .5; float h = hash(i + 3.), a = h * 6.28; f += (vec2(hash(i + 9.), hash(i + 5.)) - .5) * .3; f = mat2(cos(a), -sin(a), sin(a), cos(a)) * f; return abs(f.y) > .30 * (1. - 4.2 * f.x * f.x) || length(uv - .5) > .52;
}
Stuff stuff_of(int kind, vec3 tint, vec3 p, vec3 n, vec2 uv, vec3 V, float px) {
  Stuff s = Stuff(tint, .85, .04, 0., 0., 0., vec3(0.), SOLID); vec3 t = normalize(cross(vec3(0,1,0), n) + 1e-5); vec2 h = vec2(dot(p, t), p.y); float near = smoothstep(.03, .004, px), id; bool in_ = p.x > 78. && p.y > .6 && indoors(p - n * .0 + V * .8) > .3; float big = grain_(p.xz * .13 + p.y * .17) * .6 + grain_(vec2(p.x + p.z, p.y) * .9) * .4;
  if (kind == STONE) {
    float e = abs(n.y) > .75 ? 1. : masonry(h, vec2(.98, .44), id), j = abs(n.y) > .75 ? 0. : joint(e, .010, px); if (abs(n.y) > .75) id = .5;
    s.base *= (.86 + .24 * id) * (.80 + .34 * big); s.base = mix(s.base, s.base * vec3(1.06,1.,.90), hash(vec2(id, 2.)));
    if (!in_) { float run = grain_(vec2(h.x * 2.6, p.y * .16)) * smoothstep(.3, .9, grain_(vec2(h.x * .7, p.y * .06) + 4.)); s.base *= mix(1., .58, run * .8); s.base = mix(s.base, vec3(.20,.20,.16), smoothstep(.55, .95, n.y) * .6); s.base *= mix(.72, 1., smoothstep(-.1, 1.6, p.y)); } else s.base *= 1.10;
    s.base *= 1. - .42 * j; s.height = -j * .006 + grain_(h * 36. + p.z) * .0014 * near; s.grain = .9 + .2 * grain_(h * 70.); s.base *= mix(1., s.grain, near); s.rough = .84;
  } else if (kind == PAVING) {
    if (p.x > 76.4 && p.y > .5) { vec2 q = p.xz - DOORS.xz; vec2 g = vec2(q.x + q.y, q.x - q.y) * .7071 / .62, i = floor(g), f = min(fract(g), 1. - fract(g)) * .62; float k = mod(i.x + i.y, 2.), j = joint(min(f.x, f.y), .004, px); s.base = mix(vec3(.47,.43,.36), vec3(.115,.115,.125), k) * (.82 + .3 * hash(i));
      vec2 c = q - vec2(17.5, 0.); float r = length(c); if (r < 5.9) { float ring = r / 5.3 * 12.5, w = abs(fract(ring) - .5), a = atan(c.y, c.x), line = smoothstep(.40, .46, w + .0); float row = floor(ring), gap = row > 0. && row < 12. ? smoothstep(.20, .14, abs(mod(a + hash(vec2(row, 7.)) * 4.712 + 1., 3.1416) - 1.5708) * r) : 0.; s.base = mix(vec3(.50,.46,.38), vec3(.09,.09,.10), r < 5.3 ? line * (1. - gap) : step(r, 5.5)); j *= .2; }   // The labyrinth.
      float worn = grain_(q * .8) * .5 + grain_(q * 5.) * .5; s.rough = .20 + .22 * worn + .4 * j; s.base *= 1. - .5 * j; s.height = -j * .002; s.f0 = .045; }
    else { vec2 q = p.xz; float e = masonry(q, vec2(.34, .23), id), j = joint(e, .014, px); s.base *= (.50 + .46 * id) * (.78 + .36 * big); s.base = mix(s.base, vec3(.10,.095,.07), j * .8); float dome = clamp(e / .07, 0., 1.); s.height = sqrt(dome) * .011 * near; s.rough = mix(.62, .9, j) + .12 * grain_(q * 11.); }
  } else if (kind == LAND) {
    float flat_ = smoothstep(.72, .92, n.y), a = grain_(p.xz * .06), b = grain_(p.xz * .9), c = grain_(p.xz * 9.); vec3 grass = mix(vec3(.085,.125,.032), vec3(.19,.185,.065), a * .7 + b * .3) * (.72 + .5 * c); vec3 rock = vec3(.25,.23,.20) * (.55 + .7 * grain_(vec2(h.x * .5, p.y * 1.7))) * (.8 + .4 * c); s.base = mix(rock, grass, flat_);
    s.base = mix(s.base, vec3(.05,.085,.03) * (.6 + .7 * b), smoothstep(.55, .72, grain_(p.xz * .018 + 7.)) * flat_ * smoothstep(170., 300., length(p.xz - 80.)));   // Woods, far away.
    s.base = mix(s.base, vec3(.29,.25,.17) * (.8 + .3 * c), smoothstep(-19.5, -22.5, p.y)); s.rough = .95; s.height = c * .012 * near;
  } else if (kind == SLATE || kind == TILE) { vec2 q = h; float slope = max(length(vec2(n.x, n.z)), .25); q.y = p.y / slope; vec2 z = kind == SLATE ? vec2(.34, .30) : vec2(.21, .24); float e = masonry(q, z, id), lap = fract(q.y / z.y); s.base *= (.66 + .60 * id) * (.78 + .4 * big); s.base = mix(s.base, vec3(.13,.145,.07), smoothstep(.62, .9, grain_(q * .8 + 3.)) * .45); s.base *= mix(1., .55, joint(e, .012, px)); s.height = (1. - lap) * .016 * smoothstep(.05, .012, px); s.rough = kind == SLATE ? .46 + .25 * id : .82; }
  else if (kind == TIMBER) { vec3 q = p * 6.; float g = grain_(vec2(q.x + q.z, q.y * .35)) * .6 + grain_(vec2(q.x * 7. + q.z * 7., q.y * .8)) * .4; s.base *= .58 + .85 * g; s.height = g * .004 * near; s.rough = .62 + .2 * g; }
  else if (kind == PLASTER) { s.base *= .82 + .24 * big; s.base = mix(s.base, s.base * vec3(1.05,.92,.74), grain_(floor(p.xz / 7.) + 2.) * .8); float drip = grain_(vec2(h.x * 3., p.y * .5)); s.base *= 1. - .16 * smoothstep(.5, .9, drip); s.height = grain_(h * 14.) * .004 * near; }
  else if (kind == BARK) { float g = grain_(vec2(h.x * 9., p.y * 2.2)); s.base *= .55 + .9 * g; s.height = g * .02 * near; }
  else if (kind == LEAF || kind == TUFT) { float a = grain_(p.xz * .11 + p.y * .05), b = hash(floor(uv * 4.4) + floor(p.xz * 2.)); s.base = mix(vec3(.060,.115,.022), vec3(.15,.185,.045), a * .65 + b * .35); if (kind == TUFT) s.base = mix(s.base * .55, vec3(.20,.23,.075), uv.y * .75); s.rough = .62; s.kind = FLAG; }
  else if (kind == WATER) { s.rough = .05; s.f0 = .02; float a = grain_(p.xz * .55 + F.time * .35) + grain_(p.xz * 1.4 - F.time * vec2(.5, .3)) * .5 + grain_(p.xz * 4.3 + F.time * .9) * .16; s.height = a * .05 * smoothstep(.9, .05, px); }
  else if (kind == IRON) { s.metal = 0.; s.f0 = .09; s.rough = .5; } else if (kind == GILT) { s.metal = 1.; s.rough = .30; }
  else if (kind == CLOAK) { float a = grain_(vec2(atan(n.x, n.z) * 5., p.y * .8)); s.base *= (p.y > 1.9 && p.z > 20. && p.z < 24.5 && p.x < 54.) ? (mod(floor(p.x / .35), 2.) < 1. ? vec3(1.) : vec3(1.8, 7., 9.)) : vec3(.72 + .5 * a); s.kind = FABRIC; s.rough = .9; }
  else if (kind == WING) s.rough = .7;
  else if (kind == GLASS) { s.kind = GLOW; vec3 c = glass_at(p, n, 0.); float w = mod(h.y, .62), bar = joint(min(w, .62 - w), .016, px), bare = smoothstep(.03, .25, px); c = mix(c, glass_at(p, n, .02), bare * .5);
    if (indoors(p + V * .9) > .5) { vec3 d = -V; vec3 behind = d.y > .02 ? haze(d) : mix(F.airDown, haze(d), .5); s.glow = c * (behind * 1.30 + F.airUp * .55 + F.sunlit * pow(max(dot(d, F.sun.xyz), 0.), 30.) * .9 + vec3(.006)) * (1. - bar * .9); }
    else { vec3 R = reflect(-V, n); float f = .05 + .95 * pow(1. - max(dot(n, V), 0.), 5.); s.glow = (c * .030 + .012) * F.airUp + haze(vec3(R.x, max(R.y, .02), R.z)) * f * (.5 + .9 * hash(floor(h * 5.))) * .55 + c * F.day.y * vec3(1.,.62,.34) * .36 * (1. - bar); } }
  else if (kind == WINDOW) { s.kind = GLOW; float n1 = floor(uv.x), a = hash(vec2(n1, 11.)), b = hash(vec2(n1, 23.)), hr = F.day.x, on = max(smoothstep(.0, .02, hr - (17.9 + a * 1.1)) * smoothstep(.02, 0., hr - (20.3 + 3.4 * b * b + a)), smoothstep(0., .02, hr - (4.9 + 1.2 * a)) * smoothstep(.02, 0., hr - (6.2 + .6 * b))) * step(.24, hash(vec2(n1, 5.)));
    vec2 q = vec2(fract(uv.x) * 4., uv.y * 6.) ; vec2 k = vec2(q.x + q.y, q.x - q.y); vec2 f = min(fract(k), 1. - fract(k)); float lead = smoothstep(.10, .05, min(f.x, f.y)) * near; vec3 R = reflect(-V, n); float fr = .06 + .94 * pow(1. - max(dot(n, V), 0.), 5.);
    s.glow = (haze(vec3(R.x, max(R.y, .03), R.z)) * fr * (.6 + .7 * hash(floor(k))) + F.airUp * .018 + on * vec3(1.25,.62,.20) * (.55 + .6 * uv.y) * (.8 + .3 * grain_(q * .7 + n1))) * (1. - .8 * lead); }
  else if (kind == LAMP) { s.kind = GLOW; s.glow = F.airUp * .10 + vec3(5.2,2.6,.85) * F.day.y * (.92 + .08 * sin(F.time * 11. + p.x * 3.)); }
  else if (kind == FLAME) { s.kind = GLOW; bool always = p.y < 3.4; s.glow = always || F.day.y > .03 ? vec3(7.,3.3,.9) * (.85 + .15 * sin(F.time * 13. + p.x * 19. + p.z * 7.)) * (always ? 1. : F.day.y) : vec3(.02); }
  else if (kind == SPARK) { s.kind = GLOW; s.glow = vec3(1.6,3.2,.35) * smoothstep(.1, .9, sin(F.time * 1.9 + floor(p.x * .5) * 2.1 + floor(p.z * .5))); }
  return s;
}
