//! Sculpting. One smooth change of space moves skin, clothes, hair, and joints, so everything keeps fitting.
use crate::character::{Character, Dial};
use glam::{vec2, vec3, Vec2, Vec3};

pub const BONES: usize = 22;
const HEAD: usize = 5;
/// Bones along a limb, each with the joint at its far end.
const LIMBS: [(usize, usize, bool); 8] = [(7, 8, true), (8, 9, true), (11, 12, true), (12, 13, true), (14, 15, false), (15, 16, false), (18, 19, false), (19, 20, false)];

pub struct Shape {
    d: [f32; Dial::ALL.len()],
    joints: Vec<Vec3>,
    eyes: [Vec3; 2],
    pub plain: bool,
}
fn smooth(a: f32, b: f32, x: f32) -> f32 {
    let t = ((x - a) / (b - a)).clamp(0.0, 1.0);
    t * t * (3.0 - 2.0 * t)
}
fn bell(x: f32, at: f32, wide: f32) -> f32 {
    (-((x - at) / wide).powi(2)).exp()
}
fn spot(p: Vec2, at: Vec2, wide: Vec2) -> f32 {
    (-((p - at) / wide).length_squared()).exp()
}
impl Shape {
    pub fn new(c: &Character, joints: &[f32], eyes: [Vec3; 2]) -> Shape {
        let mut d = [0.0; Dial::ALL.len()];
        for k in Dial::ALL {
            d[*k as usize] = c.get(*k);
        }
        let first = Dial::Weight as usize;
        let plain = d[first..=Dial::Ears as usize].iter().all(|x| x.abs() < 1e-4);
        Shape { d, joints: joints.chunks_exact(3).map(Vec3::from_slice).collect(), eyes, plain }
    }
    pub fn same(&self, o: &Shape) -> bool {
        self.d[Dial::Weight as usize..=Dial::Ears as usize] == o.d[Dial::Weight as usize..=Dial::Ears as usize]
    }
    fn get(&self, d: Dial) -> f32 {
        self.d[d as usize]
    }
    /// How far arms hang from where they were: wider shoulders and a wider body push them out.
    fn arms_out(&self) -> f32 {
        0.020 * self.get(Dial::Shoulders) + 0.010 * self.get(Dial::Weight).max(0.0) + 0.006 * self.get(Dial::Muscle) + 0.005 * self.get(Dial::Chest).max(0.0) + 0.006 * self.get(Dial::Hips).max(0.0)
    }
    pub fn rest_joint(&self, i: usize) -> Vec3 {
        self.joints[i]
    }
    pub fn joints(&self) -> Vec<f32> {
        let mut out = self.joints.clone();
        for (i, j) in out.iter_mut().enumerate() {
            if matches!(i, 7..=9 | 11..=13) {
                j.x += self.arms_out() * j.x.signum();
            }
        }
        out.iter().flat_map(|j| j.to_array()).collect()
    }
    /// Where a point goes that follows `bones` by `share`.
    pub fn bend(&self, p: Vec3, bones: [u8; 4], share: [f32; 4]) -> Vec3 {
        if self.plain {
            return p;
        }
        use Dial::*;
        let mut part = [0.0f32; BONES];
        for k in 0..4 {
            part[bones[k] as usize % BONES] += share[k];
        }
        let (weight, muscle) = (self.get(Weight), self.get(Muscle));
        let mut o = p;
        // Limbs get thicker around their bones, in the middle more than at the joints.
        for (b, end, arm) in LIMBS {
            if part[b] > 0.0 {
                let (a, e) = (self.joints[b], self.joints[end]);
                let along = e - a;
                let t = ((p - a).dot(along) / along.length_squared()).clamp(-0.1, 1.1);
                let belly = bell(t, if arm { 0.45 } else { 0.38 }, 0.42);
                let much = if arm { 0.20 * self.get(Arms) + 0.16 * weight + 0.17 * muscle * belly } else { 0.15 * self.get(Legs) + 0.15 * weight + 0.10 * muscle * belly };
                let end = smooth(1.05, 0.72, t);
                o += (p - a - along * t) * much * part[b] * (0.35 + 0.65 * end);
            }
        }
        let arm: f32 = (7..=9).chain(11..=13).map(|b| part[b]).sum();
        let clavicle = part[6] + part[10];
        o.x += p.x.signum() * self.arms_out() * (arm + clavicle * smooth(0.04, 0.17, p.x.abs()));
        // The trunk, by height.
        let trunk: f32 = part[0] + part[1] + part[2] + part[3] + clavicle + 0.75 * (part[14] + part[18]) * smooth(-0.16, 0.06, p.y);
        if trunk > 0.0 {
            let (y, c) = (p.y, vec2(0.0, 0.050));
            let wide = 0.15 * self.get(Waist) * bell(y, 0.215, 0.085) + 0.12 * self.get(Hips) * bell(y, 0.045, 0.11) + 0.10 * self.get(Chest) * bell(y, 0.40, 0.11) + 0.07 * self.get(Shoulders) * bell(y, 0.49, 0.08) + weight * (0.10 + 0.10 * bell(y, 0.17, 0.13)) * smooth(0.60, 0.50, y) + 0.06 * muscle * bell(y, 0.42, 0.12);
            let thick = 0.10 * self.get(Waist) * bell(y, 0.215, 0.085) + 0.07 * self.get(Hips) * bell(y, 0.045, 0.11) + 0.11 * self.get(Chest) * bell(y, 0.40, 0.11) + weight * (0.10 + if p.z < c.y { 0.20 } else { 0.04 } * bell(y, 0.17, 0.12)) * smooth(0.60, 0.50, y) + 0.07 * muscle * bell(y, 0.42, 0.11);
            o.x += p.x * wide * trunk;
            o.z += (p.z - c.y) * thick * trunk;
        }
        if part[4] > 0.0 {
            let much = (0.14 * self.get(Neck) + 0.08 * weight + 0.08 * muscle) * part[4];
            o.x += p.x * much;
            o.z += (p.z - 0.060) * much;
        }
        if p.y > 0.55 {
            let head = part[HEAD].max(smooth(0.62, 0.66, p.y));
            o += (self.face(p) - p) * head;
            o = o.lerp(vec3(0.0, 0.60, 0.050) + (o - vec3(0.0, 0.60, 0.050)) * (1.0 + 0.07 * self.get(Head)), head);
        }
        o
    }
    fn face(&self, p: Vec3) -> Vec3 {
        use Dial::*;
        let g = |d| self.get(d);
        let (up, side) = (self.eyes[0].y, p.x.signum());
        let f = vec3(p.x.abs(), p.y - up, p.z);
        let (q, mut o) = (vec2(f.x, f.y), f);
        let front = smooth(0.03, -0.03, f.z);
        // Broad forms first.
        o.y += g(Long) * 0.10 * (f.y + 0.01).min(0.0) * smooth(0.06, -0.01, f.z);
        o.x *= 1.0 + 0.13 * g(Jaw) * bell(f.y, -0.082, 0.032) * smooth(0.055, 0.0, f.z) + 0.05 * g(Weight) * bell(f.y, -0.060, 0.045);
        o.y -= 0.0085 * g(Chin) * smooth(-0.072, -0.104, f.y) * front;
        o.z -= 0.0035 * g(Chin) * smooth(-0.072, -0.098, f.y) * front;
        let cheek = spot(q, vec2(0.050, -0.026), vec2(0.018, 0.018)) * front;
        o.x += 0.0050 * g(Cheeks) * cheek;
        o.z -= 0.0026 * g(Cheeks) * cheek;
        let full = spot(q, vec2(0.046, -0.058), vec2(0.020, 0.022)) * front;
        o.x += 0.0050 * g(Weight) * full;
        o.z -= 0.0030 * g(Weight) * full;
        // Eyes, with the ball, lids, and lashes.
        let e = vec2(self.eyes[1].x.abs(), 0.0);
        let r = (q - e).length();
        let (core, rim) = (smooth(0.031, 0.016, r) * front, smooth(0.042, 0.018, r) * front);
        let v = q - e;
        let size = 0.13 * g(EyeSize) * core;
        let turn = 0.16 * g(EyeTilt) * core * smooth(0.009, 0.015, v.x.abs());
        o.x += v.x * size + 0.0042 * g(EyeGap) * rim;
        o.y += v.y * size + v.x * turn;
        o.z += (f.z - self.eyes[0].z) * size;
        o.y += 0.0055 * g(BrowHeight) * bell(f.y, 0.021, 0.011) * smooth(0.075, 0.055, f.x) * front;
        // Nose.
        let n = smooth(0.026, 0.008, f.x) * front;
        let low = bell(f.y, -0.043, 0.017);
        o.x += f.x * 0.34 * g(NoseWide) * low * n;
        o.z -= 0.0095 * g(NoseLong) * bell(f.y, -0.037, 0.021) * smooth(0.018, 0.0, f.x) * smooth(-0.070, -0.094, f.z);
        o.y += 0.0055 * g(NoseTip) * bell(f.y, -0.044, 0.010) * smooth(0.016, 0.0, f.x) * smooth(-0.078, -0.094, f.z);
        // Mouth.
        let m = smooth(0.044, 0.018, f.x) * front;
        let line = f.y + 0.0605;
        o.y += line * 0.45 * g(LipFull) * bell(line, 0.0, 0.0125) * m;
        o.z -= 0.0026 * g(LipFull) * bell(line, 0.0, 0.0095) * smooth(0.028, 0.006, f.x) * front;
        o.x += f.x * 0.17 * g(Mouth) * bell(line, 0.0, 0.016) * smooth(0.050, 0.026, f.x) * front;
        let ear = smooth(0.066, 0.076, f.x) * smooth(-0.02, 0.01, f.z) * bell(f.y, -0.012, 0.035);
        o.x += 0.010 * g(Ears) * ear;
        vec3(o.x * side, o.y + up, o.z)
    }
    /// The same for a direction standing on the surface.
    pub fn bend_normal(&self, p: Vec3, n: Vec3, bones: [u8; 4], share: [f32; 4]) -> Vec3 {
        if self.plain {
            return n;
        }
        let t = if n.x.abs() < 0.8 { Vec3::X.cross(n) } else { Vec3::Y.cross(n) }.normalize_or_zero();
        let b = n.cross(t);
        let e = 0.0006;
        let at = self.bend(p, bones, share);
        let (u, v) = (self.bend(p + t * e, bones, share) - at, self.bend(p + b * e, bones, share) - at);
        u.cross(v).try_normalize().unwrap_or(n)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn joints() -> Vec<f32> {
        let p = crate::pack::Pack::open("rig_f").unwrap();
        crate::pack::numbers(&p.head["joints"])
    }
    const EYES: [Vec3; 2] = [vec3(-0.0336, 0.7323, -0.057), vec3(0.0336, 0.7323, -0.057)];
    #[test]
    fn untouched_dials_change_nothing() {
        let s = Shape::new(&Character::default(), &joints(), EYES);
        let p = vec3(0.1, 0.2, 0.0);
        assert!(s.plain && s.bend(p, [0; 4], [1.0, 0.0, 0.0, 0.0]) == p);
    }
    #[test]
    fn every_dial_moves_something_a_little_and_never_folds_the_face() {
        for d in &Dial::ALL[Dial::Weight as usize..=Dial::Ears as usize] {
            for v in [-1.0, 1.0] {
                let mut c = Character::default();
                c.set(*d, v);
                let s = Shape::new(&c, &joints(), EYES);
                let mut most = 0.0f32;
                for x in -40..=40 {
                    for y in -60..=95 {
                        for (z, bones) in [(-0.085, [5u8, 0, 0, 0]), (0.0, [2, 0, 0, 0]), (0.05, [14, 0, 0, 0]), (0.03, [7, 0, 0, 0]), (0.05, [4, 0, 0, 0])] {
                            let p = vec3(x as f32 * 0.005, y as f32 * 0.01, z);
                            let w = [1.0, 0.0, 0.0, 0.0];
                            let moved = (s.bend(p, bones, w) - p).length();
                            most = most.max(moved);
                            if bones[0] == 5 && y > 62 {
                                // Left stays left of right, and low stays below high.
                                let e = 0.0005;
                                assert!(s.bend(p + Vec3::X * e, bones, w).x > s.bend(p, bones, w).x, "{d:?} {v} folds at {p}");
                                assert!(s.bend(p + Vec3::Y * e, bones, w).y > s.bend(p, bones, w).y, "{d:?} {v} folds at {p}");
                            }
                        }
                    }
                }
                assert!(most > 0.0015 && most < 0.14, "{d:?} moves {most}");
            }
        }
    }
}
