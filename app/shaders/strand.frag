#version 460
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"
layout(constant_id = 0) const int SHADE = 0;
layout(buffer_reference, scalar) readonly buffer Brows { vec4 v[]; };
layout(location = 0) in vec3 T; layout(location = 1) in vec3 away; layout(location = 2) flat in vec3 facts; layout(location = 3) in vec2 way; layout(location = 4) in vec4 now; layout(location = 5) in vec4 old;
layout(location = 0) out vec4 outBase; layout(location = 1) out vec4 outN; layout(location = 2) out vec4 outMore; layout(location = 3) out vec4 outGeo; layout(location = 4) out vec2 outMove;
void main() {
  float dice = facts.y, age = way.x; vec3 tint = P.d == 2 ? P.v.yzw : F.hairTint;
  if (P.d == 3 && F.brow < 0.) tint = Brows(uint64_t(F.brows)).v[4].rgb;   // Brows may have a color of their own.
  vec3 base = tint * (.55 + .95 * dice) * mix(.72, 1.25, age); if (P.d != 2) base = mix(base, base * vec3(1.25, 1.02, .82), smoothstep(.5, 1., age) * .35); if (P.d == 1) base = mix(vec3(.010, .007, .005), tint * .30, .10) * (.85 + .30 * dice);   // Lashes stay dark whatever the hair is dyed.
  if (P.d == 3) base = mix(F.tan * vec3(.20, .11, .07), base, mix(.80, 1., way.y));   // A little skin shows through brow hairs finer than a pixel.
  if (P.d == 0 && F.grain > 0. && fract(dice * 53.7) < F.grain) base = vec3(.55, .56, .58) * (.8 + .4 * dice);   // Grey hairs among the others.
  outBase = vec4(base, float(HAIR)); outN = vec4(normalize(T), P.w.w); outMore = vec4(facts.z, dice, facts.x, age); outGeo = vec4(normalize(away), 1.);
  outMove = (now.xy / now.w - old.xy / old.w) * vec2(.5, -.5);
}
