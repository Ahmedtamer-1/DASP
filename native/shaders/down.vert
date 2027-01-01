#version 460
// The fine hair that grows out of skin: down on the face, longer hair on arms, legs, and chest. Each instance has a root
// on a triangle of the body, so it moves with it.
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"
layout(location = 0) out vec3 T; layout(location = 1) out vec3 away; layout(location = 2) flat out vec3 facts; layout(location = 3) out vec2 way; layout(location = 4) out vec4 now; layout(location = 5) out vec4 old;
void main() {
  uint k = gl_InstanceIndex * 3u, tri = F.roots.v[k], packed = F.roots.v[k + 1u]; float len = uintBitsToFloat(F.roots.v[k + 2u]); vec2 b = unpackUnorm2x16(packed); vec3 w = vec3(1. - b.x - b.y, b);
  uvec3 i = uvec3(F.bodyIndex.v[tri * 3u], F.bodyIndex.v[tri * 3u + 1u], F.bodyIndex.v[tri * 3u + 2u]); Live x = F.body.v[i.x], y = F.body.v[i.y], z = F.body.v[i.z];
  vec3 root = x.pos * w.x + y.pos * w.y + z.pos * w.z, n = normalize(x.nrm * w.x + y.nrm * w.y + z.nrm * w.z), was = F.bodyWas.v[i.x].pos * w.x + F.bodyWas.v[i.y].pos * w.y + F.bodyWas.v[i.z].pos * w.z, r = any3(float(gl_InstanceIndex) + .5), at = F.bodyRest.v[i.x].at;
  // It lies flat, mostly downwards, and on the face away from the nose.
  float face = step(.6, at.y); vec3 down = mix(vec3(0, -1, 0), normalize(vec3(sign(at.x) * 1.1, -.8, 1.2)), face); mat3 m = mat3(F.model); down = m * down; down += (r - .5) * 1.1; vec3 flat_ = normalize(down - n * dot(down, n) + 1e-5);
  int rows = gl_VertexIndex >> 1; float side = float(gl_VertexIndex & 1) * 2. - 1., t = float(rows) / 4., rise = mix(.55, .35, r.y); len *= .55 + .9 * r.z;
  vec3 p = root + (n * rise * (t - .55 * t * t) + flat_ * (t * .75 + .25 * t * t)) * len, along = normalize(n * rise * (1. - 1.1 * t) + flat_ * (.75 + .5 * t)), V = F.eye - p; float far = length(V), half_ = P.v.x * mix(1., .25, t), least = far * F.pixel * .5, wide = max(half_, least);
  if (fract(r.x * 91.7 + float(F.count & 1023u) * .61803) > 1.3 * half_ / wide && wide > half_) wide = 0.;
  vec3 world = p + normalize(cross(along, V) + 1e-7) * side * wide; T = along; away = n; facts = vec3(0., r.y, P.w.z); way = vec2(t, side); now = F.vpFlat * vec4(p, 1.); old = F.vpWas * vec4(was + p - root, 1.); gl_Position = F.vp * vec4(world, 1.);
}
