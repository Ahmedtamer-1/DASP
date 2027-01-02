#version 460
#extension GL_GOOGLE_include_directive : require
#extension GL_EXT_demote_to_helper_invocation : require
#include "common.glsl"
layout(constant_id = 0) const int SHADE = 0;
#include "skin.glsl"
#include "fabric.glsl"
layout(location = 0) in vec3 world; layout(location = 1) in vec3 n; layout(location = 2) in vec3 home; layout(location = 3) in vec3 homeN; layout(location = 4) in vec4 info;
layout(location = 5) in vec4 dye; layout(location = 6) in vec4 marks; layout(location = 7) in vec2 wear; layout(location = 8) in vec4 now; layout(location = 9) in vec4 old; layout(location = 10) in mat3 turn; layout(location = 13) in vec3 chart;
layout(location = 0) out vec4 outBase; layout(location = 1) out vec4 outN; layout(location = 2) out vec4 outMore; layout(location = 3) out vec4 outGeo; layout(location = 4) out vec2 outMove;
float grid(vec2 p) { vec2 f = max(fwidth(p), 1e-4), g = abs(fract(p - .5) - .5) / f; return (1. - min(min(g.x, g.y), 1.)) * (1. - smoothstep(.1, .5, max(f.x, f.y))); }
void main() {
  Mesh m = F.meshes.v[P.a];
  if (m.mode == 1 || m.mode == 2) if (m.sheer <= 0. && (m.cut < 20 || m.cut >= 30) && home.y < m.tuck && (m.cut >= 30 ? info.w < .3 : info.x < .5)) discard;
  if (m.mode == 3 && (m.stuff == LEAF || m.stuff == TUFT) && cut_out(m.stuff, info.xy, home)) discard;
  if (SHADE == 1) { if (m.mode == 3 && (m.stuff == GLASS || m.stuff >= LAMP && m.stuff != CLOAK)) discard; if (wear.y > .11 || m.sheer > 0.) discard; return; }
  vec3 N = normalize(n + vec3(0, 1e-6, 0)), V = normalize(F.eye - world); bool back = dot(N, V) < 0.; if (back) N = -N; vec3 G = N; Look l;
  if (m.mode == 0) {
    float kind = dye.a * 255.; vec3 base = dye.rgb * dye.rgb; vec4 e = F.eyes[home.x > 0. ? 1 : 0];
    if (kind > 1.5 && kind < 2.5 && distance(home, e.xyz) < e.w * 2.6) l = eye_look(home, N);
    else if (kind < 1.5 || kind < 2.5 && home.y < .7) l = skin_look(base, marks, home, normalize(homeN + 1e-6), N, turn, world, chart, ivec3(m.tex, m.creases, m.art));
    else if (kind < 3.5) { float deep = smoothstep(-.048, -.070, home.z - .6 * max(abs(home.x) - .008, 0.)); l = Look(base * .85 * mix(.15, 1., deep), N, mix(.7, .34, deep), .03 * deep * deep, 0., 0., FABRIC); }   // Deep in the mouth it is dark.
    else { float h = 0., rough = .8, f0 = .04, sheen = .25; vec3 tint = m.tint; weave(1, home, tint, h, rough, f0, sheen); l = Look(tint, bump(N, world, h), rough, f0, sheen, 0., FABRIC); }   // The original underwear is part of the body.
  } else if (m.sheer > 0.) { // Tights. What shows through is decided by chance, pixel by pixel, and evens out over frames.
    if (home.y > m.tuck || back) discard; float ndv = clamp(dot(N, V), .06, 1.), panel = smoothstep(-.0012, .0012, max(home.y + .10, home.y < -.78 ? -.088 - home.z : -1.)), alpha = 1. - pow(1. - mix(m.sheer, .95, panel), 1. / mix(1., ndv, .9));
    vec3 base = m.tint; if (F.lights < 2) base = mix(m.accent, m.tint, 1. - pow(1. - alpha, 1.9)); else { sow(ivec2(gl_FragCoord.xy), F.count); if (any1() > alpha) discard; }   // In the game nothing keeps still, and chance would show as grain.
    l = Look(base, N, .55, .04, .5, 0., FABRIC);
  } else if (m.mode < 3) { vec2 uv = vec2(info.x, 1. - info.y); if (m.cut == 40) l = own_look(m, uv, N, world, back); else l = fabric_look(m, home, info.xyz, info, uv, wear, N, world, back); l.extra = back ? 1. : 0.; }
  else if (m.mode == 4) { // Flags and curtains, which light shines through.
    vec3 base = m.tint; vec2 e = min(info.xy, 1. - info.xy); base *= mix(.55, 1., smoothstep(.025, .035, min(e.x, e.y))); base *= .94 + .06 * sin(info.x * 260.) * sin(info.y * 260.); l = Look(base, N, .8, .04, .2, 0., FLAG);
  } else if (m.mode == 5) l = Look(m.tint, N, m.rough, .04, 0., 0., FLOOR);
  else if (lum(m.glow) > .05) l = Look(m.glow + m.tint * .2, N, 1., 0., 0., 0., GLOW);
  else if (m.stuff > 0) { Stuff s = stuff_of(m.stuff, m.tint, m.stuff == CLOAK || m.stuff == WING ? world : home, m.stuff == WATER ? vec3(0,1,0) : N, info.xy, V, length(fwidth(world)) * .7);
    if (s.kind == GLOW) l = Look(s.glow, N, 1., 0., 0., 0., GLOW); else { vec3 b = m.stuff == LEAF ? normalize(n) : m.stuff == TUFT ? vec3(0,1,0) : s.height != 0. ? bump(N, world, s.height) : N; l = Look(s.metal > .5 ? m.tint : s.base, b, clamp(s.rough, .03, 1.), s.metal > .5 ? .9 : s.f0, s.kind == FABRIC ? .25 : s.metal, 0., s.kind); } }
  else { vec3 base = m.tint; float rough = m.rough;
    if (m.metal < .3) { vec3 a = abs(homeN); vec2 g = a.y > .5 ? home.xz : a.x > .5 ? home.zy : home.xy; base *= 1. - .32 * grid(g) - .10 * grid(g * 4.); float s = noise(g * 9.) * .6 + noise(g * 41.) * .4; base *= .93 + .14 * s; rough = clamp(rough + (s - .5) * .25, .1, 1.); N = bump(N, world, noise(g * 240.) * .00035 * smoothstep(.02, .002, length(fwidth(g)))); }
    l = Look(base * (1. - m.metal), N, rough, mix(.04, lum(base), m.metal), m.metal, 0., SOLID); if (m.metal > .5) l.base = base; }
  outBase = vec4(l.base, float(l.kind)); outN = vec4(l.N, l.rough); outMore = vec4(l.f0, l.sheen, l.extra, m.mode == 1 || m.mode == 2 ? 1. + m.behind : 0.); outGeo = vec4(G, m.behind != 0. || m.flags != 0 || m.sheer > 0. || m.spare.x > 0. ? distance(place(gl_FragCoord.xy / vec2(F.size), gl_FragCoord.z), F.eye) - distance(world, F.eye) : 0.);   // How far its depth was moved.
  outMove = (now.xy / now.w - old.xy / old.w) * vec2(.5, -.5);
}
