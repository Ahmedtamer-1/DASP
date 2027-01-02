// Fabrics: what each garment is made of, and how it is cut and sewn. Threads are sized in metres, so that
// every garment is woven on the same scale.
void weave(int stuff, vec3 at, inout vec3 base, inout float h, inout float rough, inout float f0, inout float sheen) {
  vec3 n = abs(normalize(cross(dFdx(at), dFdy(at)) + 1e-12)); vec2 q = n.y > .75 ? at.xz : n.x > n.z ? at.zy : at.xy; float px = length(fwidth(q));
  #define SEEN(f) (1. - smoothstep(.22, .75, px * f))
  if (stuff == 0) { // Denim: blue threads slant over white ones, uneven along their length.
    float f = 1050., a = (q.x + q.y) * f, ridge = sin(a * 6.2832), yarn = noise(vec2(floor(a) * 3.7, (q.x - q.y) * 420.)), slub = (noise(vec2(q.x * 1500., q.y * 45.)) + noise(vec2(q.x * 330., q.y * 1700.)) - 1.) * SEEN(900.), see = SEEN(f);
    base *= 1. + .11 * slub + .30 * (yarn - .5) * see; base = mix(base, base * .45 + vec3(.26, .29, .32), .30 * mix(.22, smoothstep(.2, 1., -ridge) * (.5 + yarn), see)); h += .000065 * ridge * see + .000035 * slub; rough = .82; sheen = .12;
  } else if (stuff == 1) { // Jersey: columns of small V stitches.
    float f = 1150., c = q.x * f, v = abs(fract(c) - .5) * 2., row = q.y * f * 1.1 + v * .55, see = SEEN(f); h += (.00007 * (1. - v * v) + .00003 * sin(row * 6.2832)) * see;
    base *= 1. + (.10 * (.5 - v) + .05 * sin(row * 6.2832)) * see + .07 * (noise(q * vec2(1200., 260.)) - .5) * SEEN(1200.); rough = .83; sheen = .28;
  } else if (stuff == 2) { // Fleece: brushed, so light catches in the fuzz.
    float a = cloud(at * 900.), b = cloud(at * 2300.); base *= 1. + .20 * (a - .5) * SEEN(500.) + .10 * (b - .5) * SEEN(1400.); h += (.00012 * a * SEEN(500.) + .00005 * b * SEEN(1400.)); rough = .96; f0 = .02; sheen = .75;
  } else if (stuff == 3) { // Cotton twill: a steep, even slant.
    float f = 1000., r = sin((q.x * 1.7 + q.y) * f * 6.2832 * .6), see = SEEN(f); base *= 1. + .11 * r * see + .10 * (noise(vec2(q.x * 700., q.y * 60.)) - .5) * SEEN(700.); h += .00007 * r * see; rough = .86; sheen = .10;
  } else if (stuff == 4) { // Worsted wool: smooth, of mixed fibers.
    float f = 1900., r = sin((q.x + q.y) * f * 6.2832), m = noise(vec2(q.x * 2600., q.y * 210.)) - .5, see = SEEN(f); base *= 1. + .10 * r * see + .26 * m * SEEN(1300.); h += .00003 * r * see; rough = .68; f0 = .03; sheen = .30;
  } else if (stuff == 5) { // Poplin: plain weave, crisp.
    float f = 1500., see = SEEN(f); vec2 w = sin(q * f * 6.2832); base *= 1. + .07 * w.x * w.y * see + .05 * (noise(vec2(q.x * 1500., q.y * 90.)) + noise(vec2(q.x * 90., q.y * 1500.)) - 1.) * see; h += .00003 * w.x * w.y * see; rough = .74; sheen = .08;
  } else if (stuff == 6) { // Nylon: tight and slippery.
    float f = 1700., see = SEEN(f); h += .00002 * sin(q.x * f * 6.2832) * see; rough = .42; f0 = .045; sheen = .15;
  } else if (stuff == 7) { // Leather: a grain of small cells, creased where it bends.
    vec4 g = specks(at * 620.); float see = SEEN(620.), crease = noise(q * 60.) * noise(q * vec2(35., 190.)); h += (.00016 * (1. - smoothstep(.05, .62, g.x)) - .00012 * crease) * see; base *= 1. - .22 * smoothstep(.35, .7, g.x) * see; rough = .40 + .14 * crease; f0 = .05;
  } else { // Crepe: dull and pebbled, falls softly.
    float c = cloud(at * 1500.); h += .00005 * c * SEEN(900.); base *= 1. + .08 * (c - .5) * SEEN(900.); rough = .62; f0 = .035; sheen = .20;
  }
}
float band(float d, float w) { float a = fwidth(d) + 1e-5; return 1. - smoothstep(w - a, w + a, abs(d)); }
float stitch(float d, float s) { return band(d, .0007) * smoothstep(.15, .3, abs(fract(s * 300.) - .5) + smoothstep(.2, .6, fwidth(s * 300.)) * .25); }
float box(vec2 p, vec2 b, float r) { vec2 q = abs(p) - b + r; return length(max(q, 0.)) + min(max(q.x, q.y), 0.) - r; }
void trousers(int cut, vec3 home, vec3 facts, inout vec3 c, inout float dent, vec3 thread) {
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
void shirt(int cut, int art, vec3 accent, vec3 home, vec3 facts, inout vec3 c, inout float dent) {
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
void shoe(int cut, vec3 accent, vec3 facts, inout vec3 c, inout float dent, inout float shine) {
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

/* Clothes with colours of their own. The second picture holds where the surface leans, how rough it is, and what is metal. */
Look own_look(Mesh m, vec2 uv, vec3 N, vec3 world, bool back) {
  vec4 t = texture(tex[m.tex], uv), k = texture(tex[m.creases], uv); if (t.a < .4) discard;
  vec3 dx = dFdx(world), dy = dFdy(world); vec2 ux = dFdx(uv), uy = dFdy(uv); float d = ux.x * uy.y - ux.y * uy.x;
  if (abs(d) > 1e-14) { vec3 T = normalize((dx * uy.y - dy * ux.y) / d), B = -normalize((dy * ux.x - dx * uy.x) / d); vec2 s = (k.xy - .502) * 2.; if (dot(s, s) < .95) N = normalize(N * sqrt(1. - dot(s, s)) + T * s.x + B * s.y); }
  vec3 base = t.rgb * t.rgb; if (back) base *= .6;
  if (k.a > .5) return Look(base, N, clamp(k.b, .12, 1.), lum(base), 1., 0., SOLID);
  return Look(base, N, clamp(k.b, .2, 1.), .04, .06 * smoothstep(.5, .9, k.b), 0., FABRIC);
}
Look fabric_look(Mesh m, vec3 home, vec3 facts, vec4 marks, vec2 uv, vec2 wear, vec3 N, vec3 world, bool back) {
  vec3 base = m.tint; float dent = 0., shine = 1., rough = .8, f0 = .04, sheen = 0., h = 0.; int cut = m.cut;
  if (cut >= 20 && cut < 30) { shoe(cut, m.accent, facts, base, dent, shine); rough = cut == 21 ? .38 : .55; if (cut == 21 && shine > .9) weave(m.stuff, home, base, h, rough, f0, sheen); }
  else {
    vec2 q = cut >= 30 && cut < 32 ? vec2(home.x + home.z, home.y) : cut < 10 ? vec2(facts.x * .62, home.y) : vec2(home.x + home.z, home.y);
    if (cut >= 30) { // The texture shades the chosen colour, or keeps its own.
      vec3 t = texture(tex[m.tex], uv).rgb, k = texture(tex[m.creases], uv).rgb; rough = .9;
      vec3 dx = dFdx(world), dy = dFdy(world); vec2 ux = dFdx(uv), uy = dFdy(uv); float d = ux.x * uy.y - ux.y * uy.x;
      if (abs(d) > 1e-12) { vec3 T = normalize((dx * uy.y - dy * ux.y) / d), B = -normalize((dy * ux.x - dx * uy.x) / d); vec2 s = (k.xy - .502) * 2.; s = sign(s) * max(abs(s) - .025, 0.); if (dot(s, s) < .9) N = normalize(N + (T * s.x + B * s.y) * 1.1); }
      float shade = t.r / .86; vec3 dyed = m.tint * shade * shade; if (cut == 30) dyed = mix(m.tint * shade, vec3(.42, .47, .53), .30 * smoothstep(.95, 1.30, shade));
      base = mix(t * t, dyed, k.z);
      if (m.art > 0 && cut != 30 && cut != 33) { float inked = 0.; // Prints go on any top.
        if (m.art == 1) inked = smoothstep(-.02, .02, sin(home.y * 6.283 / .042) - .25);
        if (m.art == 2) inked = band(home.y - .335, .040);
        if (m.art == 3 && home.z < .045) { vec2 p = home.xy - vec2(0., .345); float r = length(p), a = fwidth(r); inked = (1. - smoothstep(.068 - a, .068 + a, r)) * (1. - step(p.y, .012) * step(.55 + p.y * 5., fract(p.y * 62.))); }
        if (m.art == 4) { vec2 p = abs(fract(vec2(home.x + home.z, home.y) / .05) - .5); inked = .55 * (smoothstep(.20, .22, p.x) + smoothstep(.20, .22, p.y)); }
        if (m.art == 5) { vec2 p = fract(vec2(home.x + home.z, home.y) / .030 + vec2(0., .5 * step(.5, fract((home.x + home.z) / .060)))) - .5; inked = 1. - smoothstep(.20, .24, length(p)); }
        base = mix(base, m.accent, inked * k.z); }
      if (cut == 33) dent = home.y < -.898 ? .3 : 0.;
    }
    else if (cut <= 2) { // Denim: a diagonal weave over white, washed out where it rubs.
      float wash = noise(q * vec2(38., 9.)) * .5 + noise(q * 150.) * .25; base *= .92 + .16 * wash;
    } else base *= .94 + .10 * noise(q * 60.);
    weave(m.stuff, home, base, h, rough, f0, sheen);
    if (cut >= 30) {} else if (cut < 10) trousers(cut, home, facts, base, dent, base * 1.5 + .02); else if (cut < 13) { shirt(cut, m.art, m.accent, home, facts, base, dent); }
    if (wear.y > .02) { // Torn cloth frays white, and cross threads stay in the hole.
      float gone = smoothstep(.10, .115, wear.y + .02 * noise(q * 500.)), fray = smoothstep(.02, .10, wear.y);
      float row = q.y * 420. + .8 * noise(q * 60.), id = floor(row), thread = step(abs(fract(row) - .5), .20) * step(.42 + .5 * smoothstep(.45, 1., wear.y), hash(vec2(id, floor(q.x * 22.))));
      base = mix(base, vec3(.70, .71, .70), max(fray * .6, gone)); if (gone > .5 && thread < .5) discard;
    }
    bool fold = abs(home.x) < .07 && home.z > 0. && abs(home.y) < .16;   // A small fold in the seat's seam can turn over. It is no lining.
    if (back && !fold) base = m.stuff == 0 ? mix(base, vec3(.50, .53, .58), .65) : base * .75;   // Denim shows its white threads on the inside.
  }
  if (cut == 14 || cut == 15) { // Underwear. `facts.x` is how far it is to the nearest edge, `facts.y` the way around the body.
    float deep = facts.x, along = home.x + home.y + home.z;
    if (cut == 15) { // A knitted tube: ribs all the way up, finer ones in the band at either end, and a groove where that is joined on.
      float pitch = deep < .013 ? .0025 : .0050, u = facts.y / pitch, fine = smoothstep(.42, .14, fwidth(u)), rib = .5 + .5 * cos(u * 6.2832); h += .00055 * (pitch / .0050) * sqrt(rib) * fine; base *= 1. - .22 * (1. - rib) * fine; base *= 1. - .28 * band(deep - .0131, .0007);
    } else { float sewn = stitch(deep - .0070, along) + stitch(deep - .0095, along + .0013); base *= 1. - .30 * min(sewn, 1.) - .10 * band(deep - .0108, .0006); h += .0005 * smoothstep(.0112, .0100, deep) - .0004 * min(sewn, 1.); }
    sheen = max(sheen, .25);
  }
  N = bump(N, world, h - min(dent, .8) * .0012);
  return Look(base * (1. - min(dent, .8) * .8), N, rough, f0 * shine, sheen, 0., FABRIC);
}
