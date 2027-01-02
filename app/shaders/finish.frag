#version 460
// The last step: glow, lens flare, and the range of a screen.
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"
layout(location = 0) in vec2 uv; layout(location = 0) out vec4 color;
vec3 tone(vec3 x) { x *= F.exposure; return pow(clamp(x*(2.51*x+.03)/(x*(2.43*x+.59)+.14), 0., 1.), vec3(1./2.2)); }
/* Light scattered in the lens. `s` is where the sun is in the picture. */
vec3 flare(vec2 p, vec2 s) {
  vec2 d = p - s; float r = length(d), a = atan(d.y, d.x); vec3 c = vec3(1.,.74,.46) * (.17 * exp(-r * r * 9.) + .07 * exp(-r * 1.7));
  c += vec3(1.,.80,.58) * exp(-r * 3.6) * .13 * (pow(abs(cos(a * 3. + .4)), 40.) + .5 * pow(abs(cos(a * 7. + 1.1)), 26.)); c += vec3(1.,.56,.40) * exp(-abs(d.y) * 90.) * exp(-abs(d.x) * 1.5) * .11;
  const float at[5] = float[5](-.28, -.52, .42, -.95, -1.35), wide[5] = float[5](.05, .11, .035, .20, .09); const vec3 tint[5] = vec3[5](vec3(1.,.62,.35), vec3(.42,.75,.62), vec3(1.,.85,.6), vec3(.55,.45,.9), vec3(1.,.5,.42));
  for (int i = 0; i < 5; i++) { float l = length(p - s * at[i]), big = wide[i]; c += tint[i] * smoothstep(big, big * .82, l) * (.35 + .65 * l / big) * .045; }   // Reflections between the lenses.
  float ring = length(p + s * .15) - .92; c += vec3(exp(-pow((ring - .02) * 30., 2.)), exp(-pow(ring * 30., 2.)), exp(-pow((ring + .02) * 30., 2.))) * .018 * smoothstep(1.6, .2, r); return c;
}
void main() {
  vec3 c = textureLod(tex[P.a], uv, 0.).rgb; if (P.v.y < 1.) c = mix(textureLod(tex[P.d], uv, 0.).rgb, c, P.v.y); if (P.v.x > 0.) { vec2 e = P.v.x / vec2(textureSize(tex[P.a], 0)); vec3 n = textureLod(tex[P.a], uv + vec2(e.x, 0), 0.).rgb + textureLod(tex[P.a], uv - vec2(e.x, 0), 0.).rgb + textureLod(tex[P.a], uv + vec2(0, e.y), 0.).rgb + textureLod(tex[P.a], uv - vec2(0, e.y), 0.).rgb; c = max(c + clamp((c - n * .25) * .35, -.12 * c, .2 * c + .01), 0.); }
  c = mix(c, textureLod(tex[P.b], uv, 0.).rgb, .045); c = tone(c); float wide = float(F.size.x) / float(F.size.y); vec2 q = uv - .5; c *= 1. - .26 * dot(q, q);
  if (F.glare > 0. && (F.scene == 0 || F.sunlit.r > .02)) { vec4 s = F.vpFlat * vec4(F.eye + (F.scene == 1 ? F.sun.xyz : F.lamps[0].dir) * 500., 1.); if (s.w > 0.) { vec2 at = s.xy / s.w; float seen = 0.; for (int i = 0; i < 9; i++) { float a = float(i) * 2.4, r = sqrt(float(i) / 9.) * .028; vec2 o = (at + vec2(cos(a) / wide, sin(a)) * r) * vec2(.5, -.5) + .5; if (all(greaterThan(o, vec2(0.))) && all(lessThan(o, vec2(1.)))) seen += step(1., textureLod(tex[P.c], o, 0.).r) / 9.; }
    seen *= clamp((1.15 - max(abs(at.x), abs(at.y))) * 4., 0., 1.); if (seen > 0.) c += flare(vec2((uv.x * 2. - 1.) * wide, 1. - uv.y * 2.), vec2(at.x * wide, at.y)) * seen * F.glare; } }
  color = vec4(c + (hash(gl_FragCoord.xy + float(F.count % 64u) * 3.) - .5) / 255., 1.);
}
