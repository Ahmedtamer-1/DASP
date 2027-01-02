#version 460
// One strand per instance, which turns its flat side to the viewer. 0 head and face hair, 1 the same for the shadow map.
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"
#include "grow.glsl"
layout(constant_id = 0) const int SHADE = 0;
layout(location = 0) out vec3 T; layout(location = 1) out vec3 away; layout(location = 2) flat out vec3 facts; layout(location = 3) out vec2 way; layout(location = 4) out vec4 now; layout(location = 5) out vec4 old;
void main() {
  Style s = Style(int(P.a), int(P.b), int(P.c), P.v.x, P.v.y, P.v.z, P.v.w, P.w.x, P.w.y); bool face = P.w.z < 1.; int i = gl_InstanceIndex, rows = (gl_VertexIndex >> 1); float side = float(gl_VertexIndex & 1) * 2. - 1., t = float(rows) / float(face ? s.points - 1 : s.points * 2 - 2);
  Points guides = face ? F.brows : F.guides; Strand h = grow(guides, s, i, t, false, face, P.d == 1u); vec3 r2 = any3(float(i) + 5071.5), V = SHADE == 1 ? F.lamps[0].dir : F.eye - h.at; float far = length(V);
  // Strands thinner than a pixel are drawn a pixel wide, and as many fewer of them.
  float half_ = s.thick * (.75 + .5 * r2.z) * mix(1., .14, t * t) * min(1., .55 + t * 9.), least = SHADE == 1 ? 0. : far * F.pixel * .50, wide = max(half_, least); if (SHADE == 0 && fract(r2.z * 7.31 + F.time * 0.) > 1.7 * half_ / wide && wide > half_) wide = 0.;
  vec3 world = h.at + normalize(cross(h.along, V) + 1e-7) * side * wide; T = h.along; away = h.away; facts = vec3(h.buried, face ? r2.x : mix(r2.x, any3(float((i * 7919) % s.count) + 377.5).x, .5), P.w.z); way = vec2(t, face ? clamp(1.25 * half_ / wide, 0., 1.) : 1.);   // How much of its width on the screen a hair of the face fills.
  if (SHADE == 1) { gl_Position = F.lightVp * vec4(world, 1.); return; }
  Strand o = grow(guides, s, i, t, true, face, P.d == 1u); now = F.vpFlat * vec4(h.at, 1.); old = F.vpWas * vec4(o.at, 1.); gl_Position = F.vp * vec4(world, 1.);
  if (h.chest > 0.) { vec4 near = F.vp * vec4(world - V / far * .03 * h.chest, 1.); gl_Position.z = near.z / near.w * gl_Position.w; }   // Over the clothes on the shoulders.
}
