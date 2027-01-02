#version 460
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"
layout(constant_id = 0) const int SHADE = 0;   // 1 while drawing the shadow map.
layout(location = 0) out vec3 world; layout(location = 1) out vec3 n; layout(location = 2) out vec3 home; layout(location = 3) out vec3 homeN; layout(location = 4) out vec4 info;
layout(location = 5) out vec4 dye; layout(location = 6) out vec4 marks; layout(location = 7) out vec2 wear; layout(location = 8) out vec4 now; layout(location = 9) out vec4 old; layout(location = 10) out mat3 turn; layout(location = 13) out vec3 chart;
void main() {
  Mesh m = F.meshes.v[P.a]; Rest r = m.rest.v[gl_VertexIndex]; Live l = m.live.v[gl_VertexIndex]; vec3 was = m.was.v[gl_VertexIndex].pos;
  if (m.mode < 3) { world = l.pos; n = l.nrm; mat3x4 b = bones_of(r, false); turn = mat3(F.model) * transpose(mat3(b[0].xyz, b[1].xyz, b[2].xyz)); }
  else { world = (m.model * vec4(l.pos, 1.)).xyz; was = (m.modelWas * vec4(was, 1.)).xyz; n = transpose(inverse(mat3(m.model))) * l.nrm; turn = mat3(m.model); }
  if (m.mode == 3 && m.stuff > 0) { // Leaves and grass stir, and birds beat their wings.
    vec2 uv = r.info.xy; if (m.stuff == LEAF) { float a = F.time * 1.5 + world.x * .35 + world.z * .27; vec3 o = vec3(sin(a), .4 * sin(a * 1.7 + 1.), cos(a * .8)) * .035 + vec3(sin(a * 3.1 + world.y * 2.), cos(a * 3.7), sin(a * 2.9)) * .012; world += o; was += o; }
    if (m.stuff == TUFT) { vec3 o = vec3(sin(F.time * 1.8 + world.x * .6 + world.z * .3), 0., cos(F.time * 1.3 + world.z * .5)) * .05 * uv.y; world += o; was += o; }
    if (m.stuff == WING) { float a = sin(F.time * uv.y + m.model[3].x * .15 + float(P.a)) * (.35 + .65 * smoothstep(-.4, .6, sin(F.time * .9 + float(P.a) * 2.))); world += m.model[1].xyz * abs(l.pos.x) * a * uv.x; was += m.model[1].xyz * abs(l.pos.x) * a * uv.x; }
  }
  home = m.mode < 3 ? r.at : r.at * vec3(length(m.model[0].xyz), length(m.model[1].xyz), length(m.model[2].xyz)); homeN = m.mode < 3 ? transpose(turn) * n : r.nrm; info = r.info; dye = four(r.dye); marks = four(r.marks); wear = vec2(l.strain, l.damage); chart = r.map == ~0u ? vec3(0.) : vec3(unpackUnorm2x16(r.map), 1.);
  if (SHADE == 1) { gl_Position = (P.b == 1u ? F.lightVpFar : F.lightVp) * vec4(world, 1.); gl_Position.z = max(gl_Position.z, 0.); return; }   // What is nearer to the sun than the map reaches still gives shade.
  now = F.vpFlat * vec4(world, 1.); old = F.vpWas * vec4(was, 1.); gl_Position = F.vp * vec4(world, 1.);
  if (m.behind != 0. || m.flags != 0 || m.sheer > 0. || m.spare.x > 0.) { // Sorts the layers around the hips without moving them on screen, below a top those on the chest, tights over a bent knee, and shoes, where they face the camera, over the foot in them.
    float much = smoothstep(-.36, -.27, r.at.y) * (1. - smoothstep(.26, .38, r.at.y)) * (m.mode < 2 ? 1. - r.arm : 1.), chest = float(m.flags) * .016 * smoothstep(.20, .30, r.at.y) * (1. - smoothstep(.47, .53, r.at.y)) * (1. - (m.mode == 0 ? r.arm : r.info.w));
    vec4 o = F.vp * vec4(world + normalize(world - F.eye) * (m.behind * much + chest * (1. - much) - (m.sheer > 0. ? .012 * smoothstep(-.70, -.60, r.at.y) * (1. - smoothstep(-.24, -.14, r.at.y)) : 0.) - m.spare.x * smoothstep(0., .35, dot(normalize(n), normalize(F.eye - world)))), 1.); gl_Position.z = o.z / o.w * gl_Position.w; }
}
