// Grows one strand from a guide hair, at one moment. Used for drawing and for the structure rays meet.
struct Style { int points, first, count; float thick, spread, tip, frizz, loose, ragged; };
struct Strand { vec3 at, along, away; float buried, chest; };
/* A point of a guide. Brows and lashes go along with the face. */
vec4 guide(Points guides, int i, bool was, bool face) { vec4 p = guides.v[i]; if (face) { vec3 n = vec3(0.); mood_at(true, uint(i), was, p.xyz, n); } return p; }
Strand grow(Points guides, Style s, int which, float t01, bool was, bool face, bool lash) {
  int g = s.first + (face ? which : (which * 7919) % s.count), last = s.points - 1; vec3 r = any3(float(which) + .5), r2 = any3(float(which) + 5071.5);
  // No two strands end at the same height.
  float t = t01 * (1. - s.ragged * r2.y * r2.y), f = t * float(last); int k = min(int(f), last - 1), at = g * s.points; f -= float(k);
  vec4 one = guide(guides, at + k, was, face), two = guide(guides, at + k + 1, was, face), here = mix(one, two, f); vec3 a = guide(guides, at + max(k - 1, 0), was, face).xyz, b = guide(guides, at + min(k + 2, last), was, face).xyz, along = normalize(mix(two.xyz - a, b - one.xyz, f) + 1e-7), u = (two.xyz - a) * .5, v = (b - one.xyz) * .5; float ff = f * f, fff = ff * f;
  vec3 p = one.xyz * (2. * fff - 3. * ff + 1.) + u * (fff - 2. * ff + f) + two.xyz * (3. * ff - 2. * fff) + v * (fff - ff);   // A curve through the points of the guide.
  if (lash) { vec3 root = guide(guides, at, was, face).xyz; p = root + (p - root) * s.loose; }
  // Neighbours of the guide: spread at the root, drawn together towards the tip, and never quite straight.
  vec3 off = r * 2. - 1.; off -= along * dot(off, along); p += off * s.spread * mix(1., s.tip, t) + s.frizz * t * t * vec3(sin(t * 17. + r.x * 40.), sin(t * 13. + r.y * 40.), sin(t * 15. + r.z * 40.));
  if (!face) { vec3 lock = any3(float(g) + 911.5) * 6.283; p += s.frizz * 1.6 * smoothstep(.15, 1., t) * vec3(sin(t * 5. + lock.x), .3 * sin(t * 4. + lock.y), sin(t * 6. + lock.z)); }   // Locks bend a little, each its own way.
  if (!face && r2.z > .955) p += off * s.spread * 2.6 * t;   // A few fly away.
  float w = !face && s.loose < 1. ? pow(smoothstep(s.loose, 1., t), 1.3) : 0.; w *= .8 + .4 * r2.y; vec3 c = F.skull[0], move = (was ? mix(F.swayWas[0], F.swayWas[1], t) : mix(F.sway[0], F.sway[1], t)) * w;
  move += vec3(p.z - c.z, 0., -(p.x - c.x)) * (was ? F.spinWas : F.spin) * w;
  if (p.y < c.y - .12) { vec3 away = normalize(vec3(p.x, 0., p.z - .03)); move -= away * min(dot(move, away), 0.) * .9; }   // Not into the back.
  p += move; if (w > 0.) { vec3 q = (p - c) / F.skull[1]; float l = length(q); if (l < 1.02 && p.y > c.y - .05) p = c + q / l * 1.02 * F.skull[1]; }
  // The head carries it, and further down the chest.
  float chest = face ? 0. : 1. - smoothstep(c.y - .30, c.y - .13, p.y); mat3x4 m = was ? mat3x4(mix(F.bonesWas[15], F.bonesWas[9], chest), mix(F.bonesWas[16], F.bonesWas[10], chest), mix(F.bonesWas[17], F.bonesWas[11], chest)) : mat3x4(mix(F.bones[15], F.bones[9], chest), mix(F.bones[16], F.bones[10], chest), mix(F.bones[17], F.bones[11], chest));
  vec3 o = here.xyz - vec3(c.x, min(here.y, c.y), c.z); mat4 body = was ? F.modelWas : F.model;
  return Strand((body * vec4(through(m, vec4(p, 1.)), 1.)).xyz, normalize(mat3(body) * through(m, vec4(along, 0.))), normalize(mat3(body) * through(m, vec4(o, 0.)) + 1e-6), here.w, chest);
}
