// Shared by every program: what a frame knows, how meshes are stored, and small helpers.
#extension GL_EXT_buffer_reference2 : require
#extension GL_EXT_scalar_block_layout : require
#extension GL_EXT_nonuniform_qualifier : require
#extension GL_EXT_shader_explicit_arithmetic_types_int64 : require
#extension GL_EXT_shader_image_load_formatted : require
#extension GL_EXT_samplerless_texture_functions : require

const int BONES = 22;
// What a pixel shows.
const int NOTHING = 0, SKIN = 1, EYE = 2, FABRIC = 3, HAIR = 4, SOLID = 5, GLOW = 6, FLOOR = 7, FLAG = 8;

// A point as it was made. `at` is where patterns are measured, `shaped` where the sculpted body has it.
struct Rest { vec3 at; float arm; vec4 info; uint dye, marks, bone, share; vec3 shaped; vec3 nrm; uint map, boneToo, shareToo; };
// The same point in this frame.
struct Live { vec3 pos; vec3 nrm; float strain; float damage; };
layout(buffer_reference, scalar) readonly buffer Rests { Rest v[]; };
layout(buffer_reference, scalar) buffer Lives { Live v[]; };
layout(buffer_reference, scalar) buffer Ints { uint v[]; };
layout(buffer_reference, scalar) buffer Points { vec4 v[]; };

// `mode`: 0 body, 1 fixed to the bones, 2 simulated, 3 scenery, 4 flag, 5 floor, 6 hair for rays.
struct Mesh {
  Rests rest; Lives live; Lives was; Ints index;
  mat4 model, modelWas;
  vec3 tint; int mode; vec3 accent; int cut; int stuff, art, tex, creases; float tuck, pull, behind, sheer; vec3 glow; float metal; float rough; int flags; vec2 spare;
};
layout(buffer_reference, scalar) readonly buffer Meshes { Mesh v[]; };
struct Lamp { vec3 dir; float size; vec3 color; float tall; };   // `dir` points to it. `size` and `tall` are half its width and height as seen from here.

/* How far an expression moves a point, and how it turns its normal. */
layout(buffer_reference, scalar) readonly buffer Shifts { uvec3 v[]; };
layout(buffer_reference, scalar) readonly buffer Frame {
  Meshes meshes; Points guides; Points brows; Ints roots; Lives body, bodyWas; Ints bodyIndex; Rests bodyRest; Ints moody; Shifts moods, hairMoods;   // Which points of the body have expressions, and those.
  mat4 vp, vpFlat, vpWas, inv, lightVp, model, modelWas;
  vec4 bones[66], bonesWas[66];
  vec3 eye; float time; vec3 eyeWas; float pixel;
  Lamp lamps[3];
  vec3 up; float exposure; vec3 down; float fog; vec3 back; int scene;      // 0 studio, 1 the course under the evening sky
  ivec2 size; uint count; uint samples; vec2 jitter; int lights; int frameSlot; // lights: 0 fast, 1 ray traced, 2 path traced
  vec3 tan; float freckles; vec3 lipTint; float moles; vec3 iris; float blush; vec3 hairTint; float scar;
  vec4 eyes[2]; vec2 gaze; float scalp, stubble; float brow, pores, age, oil; vec3 shadeTint; float shadeAmount; float liner, gloss, flush, veins;
  vec3 sway[2]; vec3 swayWas[2]; vec3 skull[2]; float spin, spinWas; float still, grain; int skinTex, shadowTex; float floorY, glare; float mood[16], moodWas[16]; vec4 motion[2]; vec4 skinControls;
  vec4 air[32], sun, moon, day; vec3 airUp; float pad0; vec3 airDown; int glowCount; vec3 sunlit; float pad1; vec4 glows[32]; mat4 lightVpFar; ivec4 shadowFar; vec4 look[3], finger[10], knuckle[10], muscle[6], limb[6];   // What one step to the right, up, and ahead is on the screen. Then how depth is stored.
   // day: the hour, lamps, stars, how used the eye is to the dark. glows: place and reach, color and whether inside.
};
layout(push_constant, scalar) uniform Push { Frame F; uint a, b, c, d; vec4 v, w; uint64_t p, q, r; } P;
#define F P.F
layout(set = 0, binding = 0) uniform sampler2D tex[];
layout(set = 0, binding = 0) uniform sampler2DArray texArray[];
layout(set = 0, binding = 1) uniform image2D img[];

const float PI = 3.14159265;
float hash(vec2 p) { vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
vec3 hash3(vec3 p) { p = fract(p * vec3(.1031, .1030, .0973)); p += dot(p, p.yxz + 33.33); return fract((p.xxy + p.yxx) * p.zyx); }
vec3 any3(float n) { vec3 p = fract(vec3(n) * vec3(.1031, .1030, .0973)); p += dot(p, p.yzx + 33.33); return fract((p.xxy + p.yzz) * p.zyx); }
float noise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f*f*(3.-2.*f); return mix(mix(hash(i), hash(i+vec2(1,0)), f.x), mix(hash(i+vec2(0,1)), hash(i+vec2(1,1)), f.x), f.y); }
float cloud(vec3 p) { vec3 i = floor(p), f = fract(p); f = f*f*(3.-2.*f); float r = 0.; for (int k = 0; k < 8; k++) { vec3 o = vec3(k & 1, (k >> 1) & 1, k >> 2); vec3 w = mix(1. - f, f, o); r += hash3(i + o + 7.).x * w.x * w.y * w.z; } return r; }
/* Distance to the nearest of the points strewn one per unit cube, and random numbers that belong to it. */
vec4 specks(vec3 p) { vec3 b = floor(p - .5); vec4 best = vec4(9.); for (int k = 0; k < 8; k++) { vec3 c = b + vec3(k & 1, (k >> 1) & 1, k >> 2), h = hash3(c + 3.); float d = length(p - c - .15 - .7 * h); if (d < best.x) best = vec4(d, hash3(c + 91.)); } return best; }
float lum(vec3 c) { return dot(c, vec3(.2126, .7152, .0722)); }
mat3 basis(vec3 n) { float s = n.z >= 0. ? 1. : -1., a = -1. / (s + n.z), b = n.x * n.y * a; return mat3(vec3(1. + s * n.x * n.x * a, s * b, -s * n.x), vec3(b, s + n.y * n.y * a, -n.y), n); }

uint seed;
void sow(ivec2 at, uint n) { seed = uint(at.x) * 1973u + uint(at.y) * 9277u + n * 26699u | 1u; seed ^= seed << 13; seed ^= seed >> 17; seed ^= seed << 5; }
float any1() { seed = seed * 747796405u + 2891336453u; uint w = ((seed >> ((seed >> 28) + 4u)) ^ seed) * 277803737u; return float((w >> 22) ^ w) / 4294967296.; }
vec2 any2() { return vec2(any1(), any1()); }

vec4 four(uint x) { return unpackUnorm4x8(x); }
void mood_at(bool hair, uint i, bool was, inout vec3 at, inout vec3 n) {
  for (int k = 0; k < 16; k++) { float w = was ? F.moodWas[k] : F.mood[k]; if (w == 0.) continue; uvec3 s = hair ? F.hairMoods.v[i * 16u + uint(k)] : F.moods.v[i * 16u + uint(k)]; vec2 a = unpackHalf2x16(s.x), b = unpackHalf2x16(s.y), c = unpackHalf2x16(s.z); at += w * vec3(a, b.x); n += w * vec3(b.y, c); }
}
mat3x4 bones_of(Rest r, bool was) {
  mat3x4 m = mat3x4(0.); vec4 share = four(r.share);
  for (int i = 0; i < 4; i++) { int k = int((r.bone >> (8 * i)) & 255u) * 3; if (was) m += mat3x4(F.bonesWas[k], F.bonesWas[k + 1], F.bonesWas[k + 2]) * share[i]; else m += mat3x4(F.bones[k], F.bones[k + 1], F.bones[k + 2]) * share[i]; }
  if (r.shareToo != 0u) { share = four(r.shareToo); for (int i = 0; i < 4; i++) { int k = int((r.boneToo >> (8 * i)) & 255u) * 3; if (was) m += mat3x4(F.bonesWas[k], F.bonesWas[k + 1], F.bonesWas[k + 2]) * share[i]; else m += mat3x4(F.bones[k], F.bones[k + 1], F.bones[k + 2]) * share[i]; } }
  return m;
}
vec3 through(mat3x4 m, vec4 p) { return vec3(dot(m[0], p), dot(m[1], p), dot(m[2], p)); }
// Not by the inverse of the matrix: that is off by centimeters far away, and a wall that is off shades itself.
vec3 place(vec2 uv, float depth) { return F.eye + (F.look[2].xyz + F.look[0].xyz * (uv.x * 2. - 1.) + F.look[1].xyz * (1. - uv.y * 2.)) * (F.look[1].w / (F.look[0].w - depth)); }

// Shared surface parameters for rasterization, screen-space diffusion and secondary rays.
const vec3 SKIN_DEPTH = vec3(.00175, .00072, .00042);
float skinZone(vec3 p) {
  vec2 q = vec2(abs(p.x), p.y - F.eyes[0].y);
  return smoothstep(-.15, -.10, q.y) * (1. - smoothstep(-.01, .03, p.z));
}
vec2 irisCoord(vec3 at, vec4 eye) {
  vec2 local = (at.xy - eye.xy) / max(eye.w * .77, 1e-5);
  vec2 gaze = F.gaze / max(eye.w * .77, 1e-5);
  vec2 axis = gaze / max(length(gaze), 1e-5);
  vec2 q = local - gaze;
  return q + axis * dot(axis, q) * min(.18, dot(gaze, gaze) * .22);
}
// --- Surroundings ------------------------------------------------------------------------------------
#include "world.glsl"
vec3 evening(vec3 d) { return haze(d); }
float within = 0.;   // How much the place that is lit is inside of the cathedral.
/* How much of a lamp is seen in a direction. */
float lamp_seen(Lamp l, vec3 d, float soft) {
  float z = dot(d, l.dir); if (z <= 0.) return 0.; vec3 r = normalize(cross(vec3(0,1,0), l.dir) + 1e-5), u = cross(l.dir, r); vec2 q = abs(vec2(dot(d, r), dot(d, u)) / z) - vec2(l.size, l.tall);
  return smoothstep(soft, -soft, q.x) * smoothstep(soft, -soft, q.y);
}
/* Light that comes from everywhere. `lamps` also shows the lamps, for reflections. */
vec3 around(vec3 d, bool lamps, float rough) {
  if (F.scene == 1) return mix(mix(evening(d), mix(F.airDown, F.airUp, .7), smoothstep(.05, .6, rough)) * .8, (F.airUp * .16 + vec3(.05,.027,.011) * F.day.y) * (.5 + .9 * smoothstep(-.1, .8, d.y)), within);
  vec3 c = mix(F.down, F.up, smoothstep(-1., 1., d.y));
  if (lamps) for (int i = 0; i < 3; i++) { Lamp l = F.lamps[i]; float area = max(4. * l.size * l.tall, .003); c += l.color * min(PI / area, 14.) * lamp_seen(l, d, .02 + rough * .5); }
  return c;
}
vec3 ambient(vec3 n) { return F.scene == 1 ? mix(F.airDown, F.airUp, n.y * .5 + .5) : mix(F.down, F.up, n.y * .5 + .5); }
vec3 sky(vec3 d) { return heavens(d); }
/* Whether the sun or moon reaches a place, by the near shadow map, or around it by the far one. */
float lit_at(vec3 p) {
  vec4 l = F.lightVp * vec4(p, 1.); vec2 uv = l.xy * vec2(.5, -.5) + .5; if (all(lessThan(abs(uv - .5), vec2(.499)))) return step(l.z - .001, textureLod(tex[F.shadowTex], uv, 0.).r);
  l = F.lightVpFar * vec4(p, 1.); uv = l.xy * vec2(.5, -.5) + .5; return all(lessThan(abs(uv - .5), vec2(.499))) ? step(l.z - .0008, textureLod(tex[F.shadowFar.x], uv, 0.).r) : 1. - indoors(p);
}
/* What the camera sees behind everything. */
vec3 backdrop(vec3 d, vec2 uv) {
  if (F.scene == 1) return sky(d);
  float r = length((uv - vec2(.5, .42)) * vec2(1.1 * float(F.size.x) / float(F.size.y) * .62, 1.)); return F.back * mix(1.25, .38, smoothstep(0., .95, r));
}
