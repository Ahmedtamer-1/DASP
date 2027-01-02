// Skin and eyes: the colors painted on the body, scaled to the chosen tone, and everything those are too coarse for.
struct Look { vec3 base; vec3 N; float rough, f0, sheen, extra; int kind; };
/* Tilts a normal by a height in metres. */
vec3 bump(vec3 N, vec3 world, float h) { vec3 x = dFdx(world), y = dFdy(world), a = cross(y, N), b = cross(N, x); float d = dot(x, a); return normalize(abs(d) * N - sign(d) * (dFdx(h) * a + dFdy(h) * b) + N * 1e-12); }
float gauss(vec2 p, vec2 c, vec2 r) { vec2 q = (p - c) / r; return exp(-dot(q, q)); }
/* Height, slope along the three axes of the resting body, and how rough the slopes are that are too small to see. */
struct Relief { float h; vec3 slope; float fuzz; };
void carve(inout Relief r, vec3 at, vec3 n, float tile, float deep, int layer, float much) {
  if (much < .004) return; if (layer < 2) tile *= F.skinControls.x; vec3 w = pow(abs(n), vec3(5.)); w /= w.x + w.y + w.z; int t = F.skinTex;
  for (int i = 0; i < 3; i++) { if (w[i] < .02) continue; vec2 uv = (i == 0 ? at.zy : i == 1 ? at.xz : at.xy) / tile;
    vec4 s = texture(texArray[t], vec3(uv, layer)); float k = much * w[i] * deep / tile; r.h += much * w[i] * s.x * deep;
    r.slope += k * (i == 0 ? vec3(0, s.z, s.y) : i == 1 ? vec3(s.y, 0, s.z) : vec3(s.y, s.z, 0)); r.fuzz += much * w[i] * max(s.w - dot(s.yz, s.yz), 0.) * deep * deep / (tile * tile); }
}
/* The brows of the app in Blood, which tells their shape in the guide before theirs; see brows.blood, whose `Cut.middle` and
   `Cut.tall` this follows. `F.brow` is then below zero. */
layout(buffer_reference, scalar) readonly buffer Brows { vec4 v[]; };
vec3 brow_shade(vec3 base, vec2 p, float px) {
  Brows b = Brows(uint64_t(F.brows)); vec4 span = b.v[0], line = b.v[1], tall = b.v[2]; float shade = b.v[3].x;
  float u = (p.x - span.x) / (span.y - span.x), k = clamp(u, 0., 1.), peak = span.z;
  if (shade <= 0. || u < -.08 || u > 1.08 || p.y < 0. || p.y > .045) return base;
  float s = k < peak ? k / peak : (k - peak) / (1. - peak);
  float y = k < peak ? mix(line.x, line.y, 1. - pow(max(1. - s, 0.), line.w)) : mix(line.y, line.z, pow(s, tall.w));
  float h = k < peak ? mix(tall.x, tall.y, s) * mix(.72, 1., min(k / .12, 1.)) : mix(tall.y, tall.z, pow(s, 1.25));
  float d = p.y - y, soft = max(.0011, px);
  float cover = (1. - smoothstep(h * .5 - soft, h * .5 + soft * .6, abs(d))) * smoothstep(-.06, .14, u) * smoothstep(1.05, .88, u);
  // Close by it is streaked as the hairs lie, and lighter, since they are drawn over it. Far away it stands for them.
  float way = mix(1.2, .05, smoothstep(0., .45, k)), near = 1. - smoothstep(.00020, .00065, px);
  vec2 q = mat2(cos(way), -sin(way), sin(way), cos(way)) * vec2(p.x, d);
  float streak = mix(1., .35 + 1.3 * noise(q * vec2(700., 3200.)), near);
  return mix(base, b.v[4].rgb * .62 + base * .22, clamp(cover * shade * streak * mix(1.75, 1.05, near), 0., .92));
}
/* A fold: a groove along a curve, `d` away from it. */
float fold(float d, float w) { return -exp(-d * d / (w * w)); }

Look skin_look(vec3 base, vec4 mark, vec3 at, vec3 rn, vec3 N, mat3 turn, vec3 world, vec3 chart, ivec3 maps) {
  float px = length(fwidth(at)), near = 1. - smoothstep(.00025, .0011, px), lip = smoothstep(.0, .95, mark.x + .10 * (noise(at.xy * 900.) - .5) * step(.02, mark.x)), up = F.eyes[0].y; vec3 f = vec3(abs(at.x), at.y - up, at.z);   // Measured from the eyes.
  float face = skinZone(at), h = 0., rough = mix(.53, .57, face);   // Cheeks and jaw are matte.
  base *= F.tan; base = mix(vec3(lum(base)), base, .96);
  // A picture of real skin, as it differs from its own broad tones: freckles, pores, creases, and where it shines.
  float real = step(.999, chart.z); vec3 tone = texture(tex[nonuniformEXT(maps.x)], chart.xy).rgb * 2.; float grainy = 0., gleam = 0.;
  if (real > 0.) { base *= mix(vec3(1.), clamp(pow(max(tone, .01), vec3(1.55)), .5, 1.6), F.skinControls.z); grainy = (texture(tex[nonuniformEXT(maps.y)], chart.xy).r - .5) * F.pores; gleam = texture(tex[nonuniformEXT(maps.z)], chart.xy).r - .5; h += grainy * .00052; }
  // Blood shows in patches, more in cheeks, nose, ears, knuckles, and knees.
  float mottle = (cloud(at * 70.) - .5) * .50 + (cloud(at * 190.) - .5) * .30 * (1. - smoothstep(.001, .004, px)) + (cloud(at * 26.) - .5) * .20; mottle *= F.skinControls.z * mix(1., .55, real);
  base = mix(base, vec3(lum(base)) * vec3(1.30, .93, .73), .30 * real * face * (1. - lip) * smoothstep(.95, 1.25, base.r / max(base.g * 1.45, .001)));   // The cheeks are painted too red.
  float cheek = gauss(f.xy, vec2(.040, -.036), vec2(.021, .019)) * face, nose = gauss(f.xy, vec2(0., -.040), vec2(.014, .013)) * step(f.z, -.085);
  float joint = gauss(vec2(at.y, 0.), vec2(-.36, 0.), vec2(.045, 1.)) * step(at.z, .03) * step(abs(at.x), .2) + smoothstep(-.02, -.08, at.y) * smoothstep(.24, .27, f.x) * .8;
  base *= 1. + mottle * vec3(.085, .15, .13) * (1. - lip); base *= 1. - vec3(.0, .10, .09) * (cheek * .30 + nose * .55 + joint * .30) * (1. + F.flush);
  base = mix(base, base * vec3(1.06, .60, .62), clamp(F.blush * (cheek * .62 + nose * .12), 0., .9));
  // Veins under thin skin: inside of the arms, hands, and temples.
  if (F.veins > 0.) { vec3 q = at * vec3(46., 15., 46.); q += cloud(at * 30.) * 1.6; float v = 1. - smoothstep(.0, .09, abs(cloud(q) - .5)), where = smoothstep(.16, .2, f.x) * smoothstep(.05, -.05, at.y) + .35 * gauss(f.xy, vec2(.062, .02), vec2(.012, .03)); base *= mix(vec3(1.), vec3(.86, .95, .97), v * where * F.veins); h += v * where * F.veins * .00012; }
  if (F.freckles > 0.) { // Across the nose and cheeks, fewer on shoulders and arms.
    float where = face * exp(-pow(abs(f.y + .030) / .030, 2.4)) * smoothstep(.085, .035, f.x) + .30 * face * smoothstep(-.02, .03, f.y) + .28 * smoothstep(.10, .17, f.x) * smoothstep(-.42, -.25, f.y);
    for (int k = 0; k < 2; k++) { vec4 s = specks(at * (k == 0 ? 270. : 430.) + float(k) * 31.); float size = mix(.09, .36, s.y * s.y * s.y); base *= mix(vec3(1), mix(vec3(.86, .72, .60), vec3(.68, .50, .38), s.z), (1. - smoothstep(size * .30, size, s.x + .10 * (noise(at.xy * 3000.) - .5))) * step(s.w, where * F.freckles) * (1. - lip) * smoothstep(.0030, .0008, px)); }
  }
  if (F.moles > 0.) { vec4 s = specks(at * 34. + 5.); float size = mix(.030, .055, s.y), on = (1. - smoothstep(size * .7, size, s.x)) * step(s.w, .16) * step(1.5, F.moles);
    on = max(on, 1. - smoothstep(.0009, .0014, length(vec2(at.x - .0235, f.y + .058)) + step(-.05, at.z))); base *= mix(vec3(1), vec3(.30, .20, .16), on); h += on * .00025; }
  float scar = 0.;
  if (F.scar > .5) { vec2 a = F.scar < 1.5 ? vec2(.040, .036) : F.scar < 2.5 ? vec2(.050, -.026) : vec2(.013, -.050), b = F.scar < 1.5 ? vec2(.033, .010) : F.scar < 2.5 ? vec2(.030, -.052) : vec2(.009, -.074);
    vec2 p = vec2(at.x, f.y) - a, d = b - a; float t = clamp(dot(p, d) / dot(d, d), 0., 1.); scar = (1. - smoothstep(.0006, .0015, length(p - d * t) + .0004 * noise(vec2(t * 14., 2.)))) * step(at.z, -.04); base = mix(base, base * vec3(1.22, 1.02, 1.0) + .035, scar * .75); h -= scar * .00018; }
  // Make-up around the eyes.
  if (F.shadeAmount > 0.) { float lid = gauss(f.xy, vec2(.035, .009), vec2(.018, .0075)) * smoothstep(-.002, .003, f.y) * step(at.z, -.03); base = mix(base, F.shadeTint * (.5 + .7 * lum(base)), clamp(lid * 1.35 * F.shadeAmount, 0., .85)); rough -= lid * F.shadeAmount * .08; }
  if (F.liner > 0.) { float x = f.x - .0335, d = abs(f.y - (.0052 - x * x * 16. + max(x - .010, 0.) * .55)); base = mix(base, vec3(.012), (1. - smoothstep(.0006, .0015 + .0012 * smoothstep(-.01, .016, x), d)) * smoothstep(-.0155, -.010, x) * smoothstep(.0215, .016, x) * F.liner * step(at.z, -.03)); }
  // The scalp is seen between the hairs; a shaved head and a stubble are short ends of hair.
  float ends = 0.; vec4 e = specks(at * 1150.); float dots = (1. - smoothstep(.16, .34, e.x)) * near;
  float beard = F.stubble * smoothstep(-.036, -.056, f.y + .30 * max(f.x - .045, 0.)) * smoothstep(-.135, -.112, f.y) * smoothstep(.030, .0, at.z) * (1. - lip) * smoothstep(.0, .006, abs(f.y + .0585) + smoothstep(.028, .040, f.x) * .01);
  float shaved = smoothstep(.08, .75, mark.z) * step(F.scalp, 1.5) * step(.5, F.scalp); ends = max(beard, shaved);
  base = mix(base, base * .62 + F.hairTint * .10, max(beard * .62, shaved * .95)); base = mix(base, F.hairTint * .7, ends * dots * .75); h += ends * dots * .00006;
  if (F.scalp > 1.5) base = mix(base, F.hairTint * .55 + base * .06, smoothstep(.02, .95, mark.z + .34 * (noise(at.xy * 1400.) - .5) * smoothstep(0., .2, mark.z)) * .90);   // Runs out softly into the forehead.
  if (F.brow < 0.) { if (at.z < 0.) base = brow_shade(base, f.xy, px); }
  else base = mix(base, F.hairTint * .5 + base * .30, mark.w * min(F.brow * mix(.62, .95, smoothstep(.0005, .0017, px)), 1.));
  // The relief. Which kind lies where follows the anatomy: big pores beside the nose, none on the lids.
  float lids = face * gauss(f.xy, vec2(.034, .002), vec2(.022, .017)), t_zone = face * max(nose, max(gauss(f.xy, vec2(.016, -.036), vec2(.016, .020)), .75 * gauss(f.xy, vec2(0., .045), vec2(.035, .022)))), much = F.pores * (1. - lip) * mix(1., .45, real);
  Relief r = Relief(0., vec3(0.), 0.);
  carve(r, at, rn, .021, .000075 + .000070 * t_zone, 0, much * face * (1. - lids) * (.50 + .70 * t_zone));
  carve(r, at, rn, .028, mix(.000070, .000130, clamp(joint, 0., 1.)), 1, mix(1., .6, real) * F.pores * (1. - face) * (1. - lip));
  carve(r, at, rn, .018, .000045, 1, much * face * .55 * (1. - .65 * lids));
  carve(r, at, rn, .020, .00015, 2, lip);
  carve(r, at, rn, .026, .000085, 3, F.pores * (lids * .8 + .30 * (1. - face) * clamp(joint, 0., 1.)));
  float cavity = clamp(-r.h * 3500. - grainy * .9, 0., 1.);
  // Lines of the years: across the forehead, beside the eyes, from nose to mouth, and round the neck.
  float brows = .55 * F.mood[8] + .45 * F.mood[6], frown = .9 * F.mood[7] + .25 * F.mood[6], smile = .55 * F.mood[9] + .30 * F.mood[14], narrow = .35 * F.mood[4] + .25 * F.mood[9];   // Expressions fold the skin as well.
  if (F.age + max(max(brows, frown), max(smile, narrow)) > .01) { float w = .0011, wave = .002 * sin(f.x * 70.) + .0022 * (noise(at.xy * vec2(40., 90.)) - .5), l = 0.;
    for (int i = 0; i < 4; i++) l += fold(f.y - .038 - float(i) * .0095 - wave * (1. + float(i) * .3), w) * smoothstep(.050, .022, f.x) * (.7 + .3 * hash(vec2(i, 3))) * (F.age + max(brows, 0.));
    for (int i = 0; i < 4; i++) { float a = float(i) * .42 - .55; vec2 q = f.xy - vec2(.052, -.001), d = vec2(cos(a), sin(a)); float s = dot(q, d); l += .75 * fold(dot(q, vec2(-d.y, d.x)) + .003 * sin(s * 150.) * s * 20., .0008) * smoothstep(.001, .005, s) * smoothstep(.022, .011, s) * (F.age + max(narrow, 0.)); }
    l += 1.5 * fold(f.x - .0175 - (-.036 - f.y) * .52, .0019) * smoothstep(-.032, -.039, f.y) * smoothstep(-.072, -.058, f.y) * (F.age + max(smile, 0.)); l += (.5 * F.age + max(frown, 0.)) * fold(f.x - .0055 - .2 * (f.y - .02), .0009) * smoothstep(.012, .018, f.y) * smoothstep(.036, .028, f.y);
    l *= step(at.z, .0); for (int i = 0; i < 2; i++) l += .8 * F.age * fold(at.y - .575 - float(i) * .021 + .02 * f.x, .0012) * smoothstep(.06, .03, f.x) * step(at.z, .03);
    h += l * .00030; base *= 1. + l * .055 * vec3(.6, 1., 1.); cavity = max(cavity, clamp(-l, 0., 1.) * .5); }
  h += (cloud(at * 300.) - .5) * .000025 * near + (cloud(at * 120.) - .5) * .000045 * (1. - lip) * F.pores * (1. - smoothstep(.002, .006, px));
  base *= 1. - vec3(.10, .15, .14) * cavity * mix(1., .5, lip);
  vec3 redder = base * vec3(1.02, .80, .78); base = mix(base, mix(redder, F.lipTint * (.55 + .9 * dot(base, vec3(.35, .45, .2))), step(0., F.lipTint.x) * .72), lip);
  float oil = face * (exp(-pow(f.x / .016, 2.)) + smoothstep(.02, .05, f.y) * .8 + t_zone * .5); rough = mix(rough - (mix(.05, .17, face) + .16 * F.oil) * clamp(oil, 0., 1.) - .07 * F.oil + .06 * mottle, .29 - .13 * F.gloss, lip) + ends * .10 - scar * .08;
  // Slopes were measured on the resting body and turn with it.
  vec3 g = turn * r.slope; g -= N * dot(N, g); N = normalize(N - g * .85); N = bump(N, world, h);
  rough += gleam * .55 * (1. - lip);
  rough = clamp(sqrt(rough * rough + min(r.fuzz * .5, .06)) + cavity * .06 + F.skinControls.y * (1. - lip), .12, .95);
  // Where the light comes through: nose, lids, lips, and ears.
  float thin = max(max(nose, .8 * lids), max(.6 * lip, smoothstep(.066, .074, f.x) * smoothstep(-.045, -.03, f.y) * smoothstep(-.02, .0, at.z)));
  return Look(base, N, rough, mix(.034, .042, lip) * (1. - .20 * cavity), .0, thin, SKIN);
}
Look eye_look(vec3 at, vec3 N) {
  vec4 e = F.eyes[at.x > 0. ? 1 : 0]; vec2 q = irisCoord(at, e); float r = length(q), px = length(fwidth(q)); vec2 radial = q / max(r, .001);
  float thread = cloud(vec3(radial * 9.5, r * 2.2)) * .50 + cloud(vec3(radial * 26., r * 3.)) * .32 + cloud(vec3(radial * 60., r * 5.)) * .18, pupil = clamp(F.skinControls.w, .25, .55); thread = mix(thread, .5, smoothstep(.025, .12, px));
  vec3 color = mix(F.iris, vec3(dot(F.iris, vec3(.3, .5, .2))), .25) * .72 * (.35 + 1.30 * thread) * mix(1.35, .75, smoothstep(pupil, 1., r)); color = mix(color, F.iris.brg * .3 + vec3(.20, .11, .04), .35 * (1. - smoothstep(pupil, .62, r)));
  color *= 1. + .35 * smoothstep(.1, .9, -q.y) * (1. - smoothstep(.5, 1., r));   // Light gathered by the lens lands on the far side of the iris.
  color *= 1. - .65 * smoothstep(.84 - px, 1.02 + px, r);   // The dark ring around the iris.
  color = mix(vec3(.004), color, smoothstep(pupil - .03 - px, pupil + .03 + px, r));
  vec2 o = at.xy - e.xy; float corner = smoothstep(.007, .0135, abs(o.x)); float vein = smoothstep(.62, .95, noise(vec2(o.x * 700. + 4. * noise(o * 600.), o.y * 2400.))) * smoothstep(.0055, .0125, abs(o.x));
  vec3 white = mix(vec3(.395, .36, .33) * (.93 + .14 * noise(o * 420.)), vec3(.34, .15, .12), corner * .38 + vein * .26), base = mix(color, white, smoothstep(.91 - px, 1.10 + px, r));
  // The lids stand in front of the ball and shade it, wherever they are in a blink. Tears gather along the lower one.
  int side = at.x > 0. ? 1 : 0; float bow = o.x * o.x * 15., shut = clamp(F.mood[side] + .14 * F.mood[4] - .2 * F.mood[5], -.2, 1.), low = -.0052 + bow * .8 + .0014 * F.mood[4], high = mix(.0052 - bow, low, shut);
  float shade = mix(.26, 1., (1. - smoothstep(-.0046, -.0002, o.y - high))) * mix(.55, 1., smoothstep(.0, .0026, o.y - low)), tear = 1. - smoothstep(.0003, .0011, abs(o.y - low - .0006));
  return Look(base * shade + tear * .02, N, mix(.075, .035, tear), .035 * mix(.35, 1., shade) + .03 * tear, 0., 0., EYE);
}
