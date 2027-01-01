#version 460
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"
struct Quad { vec4 box, clip, from, to, uv; float radius, width, kind, more; };
layout(buffer_reference, scalar) readonly buffer Quads { Quad v[]; };
layout(location = 0) out vec2 at; layout(location = 1) flat out int which;
void main() {
  Quad q = Quads(P.p).v[gl_InstanceIndex]; vec2 k = vec2(gl_VertexIndex & 1, gl_VertexIndex >> 1); float grow = q.kind == 1. ? 46. : 1.5; at = mix(q.box.xy - grow, q.box.xy + q.box.zw + grow, k); which = gl_InstanceIndex;
  vec2 p = at / P.v.xy * 2. - 1.; gl_Position = vec4(p.x, -p.y, 0., 1.);
}
