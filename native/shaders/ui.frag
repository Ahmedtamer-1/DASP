#version 460
// The interface: frosted glass, plain shapes, letters, lines, pictures, and color fields.
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"
struct Quad { vec4 box, clip, from, to, uv; float radius, width, kind, more; };
layout(buffer_reference, scalar) readonly buffer Quads { Quad v[]; };
layout(location = 0) in vec2 at; layout(location = 1) flat in int which; layout(location = 0) out vec4 color;
vec3 tone(vec3 x) { x *= F.exposure; return pow(clamp(x*(2.51*x+.03)/(x*(2.43*x+.59)+.14), 0., 1.), vec3(1./2.2)); }
float shape(vec2 p, vec2 b, float r) { vec2 q = abs(p) - b + r; return length(max(q, 0.)) + min(max(q.x, q.y), 0.) - r; }
vec3 hue(float h) { return clamp(abs(fract(h + vec3(0., 2. / 3., 1. / 3.)) * 6. - 3.) - 1., 0., 1.); }
void main() {
  Quad q = Quads(P.p).v[which]; if (at.x < q.clip.x || at.y < q.clip.y || at.x > q.clip.z || at.y > q.clip.w) discard; vec2 half_ = q.box.zw * .5, p = at - q.box.xy - half_, k = (at - q.box.xy) / q.box.zw; int kind = int(q.kind); float unit = P.v.z;
  if (kind == 2) { float a = textureLod(tex[P.a], mix(q.uv.xy, q.uv.zw, k), 0.).r; if (any(lessThan(k, vec2(0.))) || any(greaterThan(k, vec2(1.)))) a = 0.; color = q.from * a; return; }
  if (kind == 3) { vec2 a = q.uv.xy - at, b = q.uv.zw - q.uv.xy; float t = clamp(-dot(a, b) / max(dot(b, b), 1e-6), 0., 1.); color = q.from * smoothstep(.6, -.6, length(a + b * t) - q.width * .5); return; }   // A line with round ends.
  float d = shape(p, half_, min(q.radius, min(half_.x, half_.y))), in_ = smoothstep(.6, -.6, d);
  if (kind == 1) { // Glass: what is behind it, blurred, bent at the rim, and lit from above.
    float rim = smoothstep(-14. * unit, 0., d); vec2 n = normalize(vec2(shape(p + vec2(1,0), half_, q.radius) - d, shape(p + vec2(0,1), half_, q.radius) - d) + 1e-5), uv = (at - n * rim * rim * 22. * unit) / P.v.xy;
    vec3 b = tone(textureLod(tex[P.b], clamp(uv, .002, .998), 0.).rgb); float g = lum(b); b = vec3(g) * mix(1., .9, q.more); vec3 c = mix(b * .62, q.from.rgb, q.from.a); c += .055 * (1. - k.y) + (hash(at) - .5) * .012;
    float edge = smoothstep(-1.5 * unit, -.3, d) * in_, up = .5 - .5 * n.y; c += edge * mix(.07, .50, up * up) * mix(1., .55, abs(k.x - .5) * 2.); float shade = (1. - in_) * .34 * exp(-max(shape(p - vec2(0., 9. * unit), half_, q.radius), 0.) / (13. * unit)); color = vec4(c * in_, in_ + shade * (1. - in_)); return;
  }
  if (kind == 4) { vec4 t = textureLod(tex[int(q.more)], mix(q.uv.xy, q.uv.zw, clamp(k, 0., 1.)), 0.); color = vec4(t.rgb, t.a) * q.from.a * in_; color.rgb *= q.from.rgb; return; }   // A picture, already multiplied with its alpha.
  if (kind == 5) { vec3 c = mix(vec3(1.), hue(q.more), clamp(k.x, 0., 1.)) * (1. - clamp(k.y, 0., 1.)); color = vec4(c, 1.) * in_; return; }
  if (kind == 6) { color = vec4(hue(clamp(k.x, 0., 1.)), 1.) * in_; return; }
  vec4 c = mix(q.from, q.to, clamp(k.y, 0., 1.)); if (q.width > 0.) in_ *= smoothstep(-q.width - .6, -q.width + .6, d); color = c * in_;
}
