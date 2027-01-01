#version 460
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"
layout(constant_id = 0) const int SHADE = 0;   // 1 while drawing the shadow map.
layout(location = 0) out vec3 world; layout(location = 1) out vec3 n; layout(location = 2) out vec3 home; layout(location = 3) out vec3 homeN; layout(location = 4) out vec4 info;
layout(location = 5) out vec4 dye; layout(location = 6) out vec4 marks; layout(location = 7) out vec2 wear; layout(location = 8) out vec4 now; layout(location = 9) out vec4 old; layout(location = 10) out mat3 turn;
void main() {
  Mesh m = F.meshes.v[P.a]; Rest r = m.rest.v[gl_VertexIndex]; Live l = m.live.v[gl_VertexIndex]; vec3 was = m.was.v[gl_VertexIndex].pos;
  if (m.mode < 3) { world = l.pos; n = l.nrm; mat3x4 b = bones_of(r, false); turn = mat3(F.model) * transpose(mat3(b[0].xyz, b[1].xyz, b[2].xyz)); }
  else { world = (m.model * vec4(l.pos, 1.)).xyz; was = (m.modelWas * vec4(was, 1.)).xyz; n = transpose(inverse(mat3(m.model))) * l.nrm; turn = mat3(m.model); }
  home = m.mode < 3 ? r.at : r.at * vec3(length(m.model[0].xyz), length(m.model[1].xyz), length(m.model[2].xyz)); homeN = m.mode < 3 ? transpose(turn) * n : r.nrm; info = r.info; dye = four(r.dye); marks = four(r.marks); wear = vec2(l.strain, l.damage);
  if (SHADE == 1) { gl_Position = F.lightVp * vec4(world, 1.); return; }
  now = F.vpFlat * vec4(world, 1.); old = F.vpWas * vec4(was, 1.); gl_Position = F.vp * vec4(world, 1.);
  if (m.behind != 0.) { // Sorts the layers around the hips without moving them on screen.
    float much = smoothstep(-.36, -.27, r.at.y) * (1. - smoothstep(.26, .38, r.at.y)) * (m.mode < 2 ? 1. - r.arm : 1.); vec4 o = F.vp * vec4(world + normalize(world - F.eye) * m.behind * much, 1.); gl_Position.z = o.z / o.w * gl_Position.w; }
}
