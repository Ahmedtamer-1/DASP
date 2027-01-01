//! Expressions. Each of them is how far every point of the resting face goes at its strongest. The card adds them up
//! before the head turns, see `mood_at` in common.glsl. `Mind` decides how strong each one is from moment to moment.
use super::{shares, Body, Rest, Shape};
use glam::{vec2, vec3, Mat3, Vec2, Vec3};
use rayon::prelude::*;
use std::collections::HashMap;

pub const WAYS: usize = 16;
/// How teeth and gums are marked among the colors of the body.
pub const TOOTH: u32 = 0x03a2_b8c6;
pub const GUM: u32 = 0x032c_3468;
/// The names of the expressions, in the order the card knows them.
#[allow(dead_code)] // The right one is found by counting from the left one.
#[derive(Clone, Copy, PartialEq, Debug)]
#[repr(usize)]
pub enum Way {
    BlinkLeft,
    BlinkRight,
    /// Lids slide over the ball in an arc. These hold what a straight line misses halfway.
    ArcLeft,
    ArcRight,
    Squint,
    Wide,
    BrowsWorry,
    BrowsDown,
    BrowsUp,
    Smile,
    Sad,
    Jaw,
    Press,
    Pucker,
    Grit,
    Flare,
}
use Way::*;

fn smooth(a: f32, b: f32, x: f32) -> f32 {
    let t = ((x - a) / (b - a)).clamp(0.0, 1.0);
    t * t * (3.0 - 2.0 * t)
}
fn spot(p: Vec2, x: f32, y: f32, w: f32, h: f32) -> f32 {
    (-((p - vec2(x, y)) / vec2(w, h)).length_squared()).exp()
}
/// Points in the same place, which move together.
fn same_place(at: &[Vec3]) -> (Vec<u32>, usize) {
    let mut first = HashMap::new();
    let ids = at.iter().map(|p| { let n = first.len() as u32; *first.entry(p.to_array().map(|x| (x * 2e4).round() as i32)).or_insert(n) }).collect();
    let n = first.len();
    (ids, n)
}

/// An eye: the middle of the ball, and the edges of the lids as angles around it, from one corner to the other.
struct Lids {
    mid: Vec3,
    ball: f32,
    from: f32,
    to: f32,
    edge: [Vec<f32>; 2], // Upper, lower.
}
impl Lids {
    fn angle(&self, p: Vec3) -> f32 {
        (p.y - self.mid.y).atan2(self.mid.z - p.z)
    }
    fn turn(&self, p: Vec3, a: f32) -> Vec3 {
        let (s, c) = a.sin_cos();
        let (y, z) = (p.y - self.mid.y, p.z - self.mid.z);
        vec3(p.x, self.mid.y + y * c - z * s, self.mid.z + y * s + z * c)
    }
    fn edges(&self, x: f32) -> [f32; 2] {
        let t = ((x - self.from) / (self.to - self.from)).clamp(0.0, 1.0) * (self.edge[0].len() - 1) as f32;
        let (i, f) = ((t as usize).min(self.edge[0].len() - 2), t - (t as usize).min(self.edge[0].len() - 2) as f32);
        [0, 1].map(|k| self.edge[k][i] + (self.edge[k][i + 1] - self.edge[k][i]) * f)
    }
    /// How far a point of the skin turns around the ball for the upper and the lower lid to move by a share of the
    /// opening between them. `upper` says which lid it is on, if that is known.
    fn share(&self, p: Vec3, upper: Option<bool>) -> [f32; 2] {
        if p.x < self.from - 0.004 || p.x > self.to + 0.004 {
            return [0.0; 2];
        }
        let [up, low] = self.edges(p.x);
        let (a, gap) = (self.angle(p), (up - low).max(0.0));
        let on_upper = upper.unwrap_or(a > (up + low) * 0.5);
        let past = if on_upper { a - up } else { low - a };
        // The lid is stiff near its edge, and folds away under the brow or into the cheek.
        let far = vec2(p.y - self.mid.y, p.z - self.mid.z).length() / self.ball;
        let w = if upper.is_some() { 1.0 } else { smooth(if on_upper { 1.05 } else { 0.95 }, 0.22, past) * smooth(2.3, 1.45, far) * smooth(0.55, 0.75, far) * if on_upper { smooth(0.0165, 0.0095, p.y - self.mid.y) } else { 1.0 } };
        let w = w * gap * smooth(self.from - 0.004, self.from + 0.0015, p.x) * smooth(self.to + 0.004, self.to - 0.0015, p.x);
        if on_upper {
            [w, 0.0]
        } else {
            [0.0, w]
        }
    }
}

pub struct Moods {
    /// The points of the body that take part, and where each goes, in the resting body.
    pub points: Vec<u32>,
    far: Vec<[Vec3; WAYS]>,
    /// The same for every point of brows and lashes.
    hairs: Vec<[Vec3; WAYS]>,
    tris: Vec<[u32; 3]>, // Of the places below.
    place: Vec<u32>,
    places: usize,
    /// Triangles that an open mouth would tear.
    pub apart: Vec<bool>,
}
/// What the card reads: an offset and a change of the normal.
#[repr(C)]
#[derive(Clone, Copy, bytemuck::Pod, bytemuck::Zeroable)]
pub struct Shift([u32; 3]);
fn half(x: f32) -> u32 {
    // Small numbers only: nothing here is above 2 or needs to be exact below a hundredth of a millimetre.
    let b = x.to_bits();
    let (s, e, m) = (b >> 16 & 0x8000, (b >> 23 & 255) as i32 - 112, b >> 13 & 0x3ff);
    if e <= 0 { s } else { s | (e as u32) << 10 | m }
}
fn pack(d: Vec3, n: Vec3) -> Shift {
    Shift([half(d.x) | half(d.y) << 16, half(d.z) | half(n.x) << 16, half(n.y) | half(n.z) << 16])
}

impl Moods {
    /// `rims` are the edges of the lids, left then right, upper then lower. `lashes` tells for each strand of the face
    /// which eye and lid it grows on, or nothing for the brows.
    pub(super) fn new(b: &Body, rims: &[[Vec<Vec3>; 2]; 2], lashes: &[Option<(usize, bool)>]) -> Moods {
        let at: Vec<Vec3> = b.at.chunks_exact(4).map(Vec3::from_slice).collect();
        let kind = |i: usize| b.color[i] >> 24;
        let up = b.eyes[0][1];
        let lids: Vec<Lids> = (0..2)
            .map(|k| {
                let e = b.eyes[k];
                let ball = at.iter().enumerate().filter(|(i, p)| kind(*i) == 2 && (p.x < 0.0) == (e[0] < 0.0) && p.y > 0.6);
                let (lo, hi) = ball.fold((Vec3::MAX, Vec3::MIN), |(a, z), (_, p)| (a.min(*p), z.max(*p)));
                let r = (hi - lo).truncate().max_element() * 0.5;
                let mid = vec3((lo.x + hi.x) * 0.5, (lo.y + hi.y) * 0.5, lo.z + r);
                let mut l = Lids { mid, ball: r, from: 0.0, to: 0.0, edge: [vec![], vec![]] };
                l.from = rims[k][0][0].x.min(rims[k][1][0].x);
                l.to = rims[k][0].last().unwrap().x.max(rims[k][1].last().unwrap().x);
                for s in 0..2 {
                    let rim = &rims[k][s];
                    l.edge[s] = (0..33)
                        .map(|i| {
                            let x = (l.from + (l.to - l.from) * i as f32 / 32.0).clamp(rim[0].x, rim[rim.len() - 1].x);
                            let j = rim.windows(2).position(|w| x <= w[1].x).unwrap_or(rim.len() - 2);
                            l.angle(rim[j].lerp(rim[j + 1], ((x - rim[j].x) / (rim[j + 1].x - rim[j].x).max(1e-6)).clamp(0.0, 1.0)))
                        })
                        .collect();
                }
                // Where one lid ends before the other, the eye is closed already.
                for i in 0..33 {
                    if l.edge[0][i] < l.edge[1][i] {
                        let m = (l.edge[0][i] + l.edge[1][i]) * 0.5;
                        (l.edge[0][i], l.edge[1][i]) = (m, m);
                    }
                }
                l
            })
            .collect();

        // The mouth: how far the corners are out, the line where the lips meet, and the edges of the red of the lips.
        let (mut wide, mut low, mut high, mut line) = (0.0f32, 0.0f32, -1.0f32, (0.0, 0.0));
        for t in b.tris.chunks_exact(3) {
            let (a, z) = (t.iter().any(|i| kind(*i as usize) == 0), t.iter().any(|i| kind(*i as usize) == 3));
            for p in t.iter().filter(|i| kind(**i as usize) == 0).map(|i| (at[*i as usize], b.marks[*i as usize] & 255)) {
                if p.1 > 128 && p.0.y > up - 0.1 {
                    (wide, low, high) = (wide.max(p.0.x.abs()), low.min(p.0.y - up), high.max(p.0.y - up));
                }
                if a && z {
                    line = (line.0 + p.0.y - up, line.1 + 1.0);
                }
            }
        }
        let line = line.0 / line.1;

        // How much each point follows the jaw: all of the lower lip, nothing of the upper one, and evenly in between.
        let head: Vec<u32> = (0..at.len() as u32).filter(|i| at[*i as usize].y > up - 0.19 && kind(*i as usize) != 2 && kind(*i as usize) != 4).collect();
        let (place, places) = same_place(&at);
        let tris: Vec<[u32; 3]> = b.tris.chunks_exact(3).filter(|t| t.iter().all(|i| at[*i as usize].y > up - 0.19 && kind(*i as usize) != 2)).map(|t| [0, 1, 2].map(|k| place[t[k] as usize])).collect();
        let mut next: Vec<Vec<u32>> = vec![vec![]; places];
        for t in &tris {
            for (i, j) in [(0, 1), (1, 2), (2, 0)] {
                next[t[i] as usize].push(t[j]);
                next[t[j] as usize].push(t[i]);
            }
        }
        let (mut jaw, mut fixed, mut edge, mut spots) = (vec![0.0f32; places], vec![true; places], vec![false; places], vec![Vec3::ZERO; places]);
        for i in &head {
            let (p, k) = (at[*i as usize], place[*i as usize] as usize);
            let f = vec3(p.x.abs(), p.y - up, p.z);
            let (above, below) = (line + 0.45 * (high - line), line + 0.45 * (low - line));
            let free = kind(*i as usize) == 3 || f.x < wide + 0.006 && f.y > below && f.y < above && f.z < -0.03;
            // Cheeks stretch. The throat and what is behind the ears stay.
            let cheek = smooth(-0.040, -0.088, f.y) * smooth(0.030, -0.020, f.z);
            let chin = smooth(-0.140, -0.108, f.y + 0.25 * (f.z + 0.065).max(0.0));
            let lower = smooth(above, below, f.y);
            let mix = smooth(wide + 0.018, wide + 0.002, f.x) * smooth(-0.02, -0.05, f.z);
            jaw[k] = (cheek + (lower - cheek) * mix) * chin;
            fixed[k] = !free;
            edge[k] = !free && f.x < wide + 0.006 && f.z < -0.03 && f.y > low && f.y < high + 0.004;
            spots[k] = p;
        }
        // In between, what counts is which side is nearer along the skin, and through the mouth. Lips that touch part this way.
        let way = |from: fn(f32) -> bool| {
            let mut d = vec![f32::MAX; places];
            let mut list: std::collections::BinaryHeap<(std::cmp::Reverse<u32>, u32)> = (0..places).filter(|i| edge[*i] && from(jaw[*i])).map(|i| (std::cmp::Reverse(0), i as u32)).collect();
            list.iter().for_each(|(_, i)| d[*i as usize] = 0.0);
            while let Some((std::cmp::Reverse(far), i)) = list.pop() {
                let far = f32::from_bits(far);
                if far > d[i as usize] {
                    continue;
                }
                for j in &next[i as usize] {
                    let to = far + spots[i as usize].distance(spots[*j as usize]);
                    if to < d[*j as usize] && !fixed[*j as usize] {
                        d[*j as usize] = to;
                        list.push((std::cmp::Reverse(to.to_bits()), *j));
                    }
                }
            }
            d
        };
        let (up_there, down_there) = (way(|j| j < 0.5), way(|j| j >= 0.5));
        for i in &head {
            let k = place[*i as usize] as usize;
            if !fixed[k] && (up_there[k] < 1.0 || down_there[k] < 1.0) {
                let (high, low) = (up_there[k].min(1.0), down_there[k].min(1.0));
                let t = high / (high + low).max(1e-6);
                // Teeth are either upper or lower ones.
                jaw[k] = if b.color[*i as usize] == TOOTH { (t > 0.5) as u32 as f32 } else { smooth(0.18, 0.82, t) };
            }
        }

        // Molars are made in one piece, above and below.
        let apart: Vec<bool> = b.tris.chunks_exact(3).map(|t| t.iter().all(|i| kind(*i as usize) == 3) && { let j = [0, 1, 2].map(|k| jaw[place[t[k] as usize] as usize]); j[0].max(j[1]).max(j[2]) - j[0].min(j[1]).min(j[2]) > 0.6 }).collect();

        let one = |p: Vec3, jaw: f32, inside: bool, lash: Option<(usize, bool)>, root: Vec3| -> [Vec3; WAYS] {
            let mut o = [Vec3::ZERO; WAYS];
            let (side, r) = (root.x.signum(), vec3(root.x.abs(), root.y - up, root.z));
            let q = vec2(r.x, r.y);
            let front = smooth(0.005, -0.035, r.z);
            let k = (root.x > 0.0) as usize;
            let l = &lids[k];
            if !inside {
                let [a, b] = l.share(root, lash.map(|l| l.1));
                let to = |up: f32, low: f32| if a > 0.0 { l.turn(p, a * up) - p } else if b > 0.0 { l.turn(p, b * low) - p } else { Vec3::ZERO };
                let shut = to(-0.90, 0.13);
                o[BlinkLeft as usize + k] = shut;
                o[ArcLeft as usize + k] = to(-0.45, 0.065) - shut * 0.5;
                o[Squint as usize] = to(-0.14, 0.20);
                o[Wide as usize] = to(0.20, -0.03);
            }
            // The lids hang on below the brows and do not go along.
            let skin = !inside as u32 as f32 * if lash.is_some() { 0.0 } else { 1.0 };
            let clear = smooth(0.006, 0.014, r.y).max(smooth(0.030, 0.045, (r.x - 0.034).abs() + 0.03)) * skin * front;
            let mut add = |w: Way, v: Vec3| o[w as usize] += vec3(v.x * side, v.y, v.z);
            let (inner, outer) = (spot(q, 0.012, 0.024, 0.013, 0.017), spot(q, 0.046, 0.022, 0.017, 0.018));
            add(BrowsWorry, vec3(-0.0012, 0.0062, 0.0) * inner * clear - vec3(0.0, 0.0012, 0.0) * outer * clear);
            add(BrowsDown, vec3(-0.0036, -0.0058, -0.0010) * spot(q, 0.017, 0.020, 0.016, 0.014) * clear - vec3(0.0, 0.0022, 0.0) * outer * clear);
            add(BrowsUp, vec3(0.0004, 0.0062, 0.0) * (outer + 0.55 * spot(q, 0.026, 0.026, 0.016, 0.016)).min(1.0) * clear);
            // Around the mouth, the teeth and the throat stay where they are, and the inside of the lips goes along.
            let lips = front * if inside { smooth(-0.064, -0.070, r.z) } else { skin };
            let m = vec2(r.x, r.y - line); // Measured from the middle of the mouth.
            let corner = spot(m, wide + 0.001, 0.0, 0.0105, 0.0095);
            let around = (-(m.y / 0.0135).powi(2)).exp() * smooth(wide + 0.022, wide - 0.002, r.x);
            let pull = (r.x / wide).min(1.0);
            let cheek = spot(q, 0.040, -0.033, 0.017, 0.017);
            let thin = vec3(0.0, -0.24 * m.y, 0.0) * spot(m, 0.0, 0.0, wide * 1.1, 0.011); // Stretched lips are thinner.
            add(Smile, (vec3(0.0062, 0.0, 0.0) * around * pull + vec3(0.0006, 0.0066, 0.0036) * corner + vec3(0.0006, 0.0042, -0.0028) * cheek + vec3(0.0, 0.0008, 0.0016) * around * (1.0 - pull) + thin) * lips);
            add(Squint, vec3(0.0, 0.0018, -0.0006) * cheek * lips);
            add(Sad, (vec3(-0.0006, -0.0048, 0.0006) * corner + vec3(0.0, 0.0022, -0.0012) * spot(m, 0.0, low - line - 0.008, 0.016, 0.010) + vec3(0.0, 0.0010, -0.0004) * around * (1.0 - pull)) * lips);
            let lip = if jaw > 0.5 { 1.0 } else { -1.0 };
            add(Press, (vec3(0.0, 0.0, 0.0020) * spot(m, 0.0, 0.0, wide, 0.006) + vec3(0.0010, 0.0, 0.0012) * corner + thin * 1.5) * lips);
            add(Pucker, (vec3(-0.32 * r.x, 0.0, 0.0) * around + vec3(0.0, 0.0, -0.0046) * spot(m, 0.0, 0.0, 0.019, 0.012)) * lips);
            add(Grit, (vec3(0.0040, 0.0, 0.0026) * corner + vec3(0.0026, 0.0, 0.0) * around * pull + vec3(0.0, -0.0030 * lip, 0.0004) * spot(m, 0.008, 0.0, 0.015, 0.010) + thin + vec3(0.0, 0.0016, 0.0) * spot(q, 0.015, -0.038, 0.010, 0.011)) * lips);
            add(Flare, vec3(0.0021, 0.0005, 0.0) * spot(q, 0.0145, -0.0440, 0.0065, 0.0075) * skin * front);
            // The jaw turns in front of the ears.
            if jaw > 0.0 {
                let (hinge, a) = (vec2(up - 0.030, 0.004), 0.19 * jaw);
                let (s, c) = a.sin_cos();
                let (y, z) = (p.y - hinge.x, p.z - hinge.y);
                o[Jaw as usize] += vec3(0.0, hinge.x + y * c + z * s, hinge.y - y * s + z * c) - vec3(0.0, p.y, p.z);
            }
            o
        };
        let all: Vec<(u32, [Vec3; WAYS])> = head.par_iter().map(|i| { let p = at[*i as usize]; (*i, one(p, jaw[place[*i as usize] as usize], kind(*i as usize) == 3, None, p)) }).filter(|(_, o)| o.iter().any(|v| v.length_squared() > 1e-12)).collect();
        let hairs = b.face.at.chunks_exact(b.face.points * 3).zip(lashes).flat_map(|(s, l)| { let root = Vec3::from_slice(s); s.chunks_exact(3).map(move |p| (Vec3::from_slice(p), *l, root)).collect::<Vec<_>>() }).map(|(p, l, root)| one(p, 0.0, false, l, root)).collect();
        // Only what is near a moving point needs new normals.
        let mut moves = vec![false; places];
        all.iter().for_each(|(i, _)| moves[place[*i as usize] as usize] = true);
        let tris = tris.into_iter().filter(|t| t.iter().any(|i| moves[*i as usize])).collect();
        Moods { points: all.iter().map(|a| a.0).collect(), far: all.into_iter().map(|a| a.1).collect(), hairs, tris, place, places, apart }
    }
    /// Offsets for the card, for a body of this shape: `WAYS` for each of `points`, and then for each point of a hair.
    pub(super) fn fit(&self, b: &Body, rest: &[Rest], s: &Shape) -> (Vec<Shift>, Vec<Shift>) {
        let moved: Vec<[Vec3; WAYS]> = self
            .points
            .par_iter()
            .zip(&self.far)
            .map(|(i, far)| {
                let (at, k) = (Vec3::from_slice(&b.at[*i as usize * 4..]), &b.bones[*i as usize]);
                let here = Vec3::from(rest[*i as usize].shaped);
                far.map(|d| if d == Vec3::ZERO { d } else if s.plain { d } else { s.bend(at + d, [k[0], k[1], k[2], k[3]], shares(k)) - here })
            })
            .collect();
        let mut base = vec![Vec3::ZERO; self.places];
        rest.iter().zip(&self.place).for_each(|(r, p)| base[*p as usize] = r.shaped.into());
        let normals = |at: &[Vec3]| {
            let mut n = vec![Vec3::ZERO; self.places];
            for t in &self.tris {
                let [a, b, c] = t.map(|i| at[i as usize]);
                let f = (b - a).cross(c - a);
                t.iter().for_each(|i| n[*i as usize] += f);
            }
            n.iter_mut().for_each(|n| *n = n.normalize_or_zero());
            n
        };
        let still = normals(&base);
        let turned: Vec<Vec<Vec3>> = (0..WAYS)
            .into_par_iter()
            .map(|w| {
                let mut at = base.clone();
                self.points.iter().zip(&moved).for_each(|(i, m)| { let k = self.place[*i as usize] as usize; at[k] = base[k] + m[w] });
                let n = normals(&at);
                self.points.iter().map(|i| { let k = self.place[*i as usize] as usize; n[k] - still[k] }).collect()
            })
            .collect();
        let body = moved.iter().enumerate().flat_map(|(i, m)| (0..WAYS).map(move |w| (i, w, m[w]))).map(|(i, w, m)| pack(m, turned[w][i])).collect();
        let head = ([5, 3, 0, 0], [1.0, 0.0, 0.0, 0.0]);
        let hairs = b.face.at.chunks_exact(3).zip(&self.hairs).flat_map(|(p, far)| { let p = Vec3::from_slice(p); let here = s.bend(p, head.0, head.1); far.map(|d| pack(if d == Vec3::ZERO { d } else { s.bend(p + d, head.0, head.1) - here }, Vec3::ZERO)) }).collect();
        (body, hairs)
    }
}

/// What a character goes through during a step.
#[derive(Clone, Copy, Default)]
pub struct Feel {
    pub speed: f32,
    pub air: bool,
    pub slide: bool,
    pub jumped: bool,
    pub landed: f32,
    pub joy: bool,
    pub shock: bool,
}
/// Decides what the face does: a lasting mood, and over it breath, effort, blinks, and glances.
#[derive(Clone)]
pub struct Mind {
    pub now: [f32; WAYS],
    pub was: [f32; WAYS],
    pub gaze: [f32; 2],
    /// Set from outside, in place of everything else.
    pub held: Option<[f32; WAYS]>,
    base: [f32; WAYS],
    speed: [f32; WAYS],
    blink: f32, // Seconds since the lids began to close.
    next: f32,
    again: bool,
    glance: f32,
    aside: [f32; 2],
    tired: f32,
    breath: f32,
    time: f32,
    air: f32,
    jump: f32,
    hit: f32,
    joy: f32,
    shock: f32,
    luck: u32,
}
impl Default for Mind {
    fn default() -> Self {
        Mind { now: [0.0; WAYS], was: [0.0; WAYS], gaze: [0.0; 2], held: None, base: [0.0; WAYS], speed: [0.0; WAYS], blink: 9.0, next: 2.2, again: false, glance: 0.0, aside: [0.0; 2], tired: 0.0, breath: 0.0, time: 0.0, air: 0.0, jump: 0.0, hit: 0.0, joy: 0.0, shock: 0.0, luck: 7 }
    }
}
/// The moods that can be chosen, as they lie on the face all the time.
pub fn mood(name: &str) -> [f32; WAYS] {
    let list: &[(Way, f32)] = match name {
        "happy" => &[(Smile, 0.80), (Squint, 0.40), (BrowsUp, 0.15)],
        "focused" => &[(BrowsDown, 0.45), (Squint, 0.40), (Press, 0.45)],
        "sad" => &[(BrowsWorry, 0.90), (Sad, 0.80), (Squint, 0.10)],
        "angry" => &[(BrowsDown, 1.0), (Squint, 0.35), (Press, 0.55), (Flare, 0.7), (Sad, 0.25)],
        "surprised" => &[(Wide, 0.90), (BrowsWorry, 0.75), (BrowsUp, 0.90), (Jaw, 0.30)],
        "tired" => &[(BlinkLeft, 0.34), (BlinkRight, 0.34), (BrowsWorry, 0.20), (Sad, 0.30), (Jaw, 0.05)],
        _ => &[],
    };
    let mut o = [0.0; WAYS];
    list.iter().for_each(|(w, v)| o[*w as usize] = *v);
    o
}
impl Mind {
    fn dice(&mut self) -> f32 {
        self.luck = self.luck.wrapping_mul(747796405).wrapping_add(2891336453);
        (self.luck >> 16) as f32 / 65535.0
    }
    fn start_blink(&mut self) {
        if self.blink > 0.35 {
            self.blink = 0.0;
        }
    }
    /// One step of `dt` seconds. `ahead` is where the eyes want to look, seen from the head, which looks along -z.
    pub fn step(&mut self, dt: f32, name: &str, f: &Feel, ahead: Vec3) {
        self.time += dt;
        let fade = |x: &mut f32, rate: f32| *x *= (-rate * dt).exp();
        // Running hard makes breathless, and it takes a while to pass.
        let toil = smooth(4.0, 7.0, f.speed);
        self.tired += (toil - self.tired) * (1.0 - (-dt * if toil > self.tired { 0.28 } else { 0.14 }).exp());
        self.breath = (self.breath + dt * (0.24 + 0.50 * self.tired)).fract();
        self.air = if f.air { self.air + dt } else { 0.0 };
        [(&mut self.jump, 5.0), (&mut self.hit, 3.2), (&mut self.joy, 0.9), (&mut self.shock, 1.4)].into_iter().for_each(|(x, r)| fade(x, r));
        if f.jumped {
            self.jump = 1.0;
        }
        if f.joy {
            self.joy = 1.0;
        }
        if f.shock {
            self.shock = 1.0;
        }
        if f.landed > 4.5 {
            self.hit = self.hit.max(smooth(4.0, 11.0, f.landed));
            self.start_blink();
        }

        let mut to = mood(name);
        let mut add = |w: Way, v: f32| to[w as usize] += v;
        let (puff, air, slide) = (0.5 - 0.5 * (self.breath * std::f32::consts::TAU).cos(), smooth(0.35, 0.95, self.air), f.slide as u32 as f32);
        add(Jaw, self.tired * (0.10 + 0.26 * puff) + 0.16 * air + 0.20 * self.hit + 0.28 * self.shock);
        add(Flare, self.tired * (1.0 - puff) * 0.8 + self.jump * 0.4);
        add(Pucker, self.tired * puff * 0.18);
        add(BrowsDown, 0.30 * toil + 0.22 * self.tired + 0.40 * self.jump + 0.45 * self.hit + 0.35 * slide);
        add(Press, 0.55 * self.jump);
        add(Squint, 0.18 * toil + 0.55 * self.hit + 0.35 * slide + 0.35 * self.joy);
        add(Grit, 0.75 * self.hit + 0.50 * slide + 0.12 * toil);
        add(Wide, 0.55 * air + 0.90 * self.shock);
        add(BrowsUp, 0.45 * air + 0.80 * self.shock);
        add(BrowsWorry, 0.30 * air + 0.55 * self.shock);
        add(Smile, 0.80 * self.joy);
        // Nobody keeps their face perfectly still.
        let t = self.time;
        add(BrowsUp, 0.05 * (t * 0.43).sin() * (t * 0.31 + 1.0).sin());
        add(Smile, 0.05 * (t * 0.27 + 2.0).sin() * (t * 0.19).sin());
        add(Press, 0.06 * (t * 0.37 + 4.0).sin().max(0.0));

        // Eyes jump from spot to spot, and lids often close with a large jump.
        self.glance -= dt;
        if self.glance < 0.0 {
            self.glance = 0.5 + self.dice() * 2.2;
            let wide = if self.dice() < 0.28 { 0.0022 } else { 0.0005 };
            self.aside = [(self.dice() - 0.5) * 2.0 * wide, (self.dice() - 0.5) * wide];
            if wide > 0.001 && self.dice() < 0.4 {
                self.start_blink();
            }
        }
        let d = if ahead.z < -0.2 { ahead / -ahead.z } else { Vec3::NEG_Z };
        let want = [(d.x * 0.0105).clamp(-0.0040, 0.0040) + self.aside[0], (d.y * 0.0105).clamp(-0.0026, 0.0020) + self.aside[1]];
        let quick = 1.0 - (-45.0 * dt).exp();
        (0..2).for_each(|i| self.gaze[i] += (want[i] - self.gaze[i]) * quick);
        // Lids follow the eyes up and down.
        let down = (-self.gaze[1] / 0.0026).clamp(0.0, 1.0) * 0.28;
        add_both(&mut to, down);
        to[Wide as usize] += (self.gaze[1] / 0.0020).clamp(0.0, 1.0) * 0.35;

        self.next -= dt;
        if self.next < 0.0 {
            self.start_blink();
            self.next = if !self.again && self.dice() < 0.16 { 0.30 } else { 1.8 + 3.8 * self.dice() * self.dice().max(0.35) };
            self.again = self.next < 0.5;
        }
        self.blink += dt;
        let b = self.blink;
        let shut = if b < 0.07 { smooth(0.0, 0.07, b) } else if b < 0.10 { 1.0 } else { 1.0 - smooth(0.10, 0.28, b) };

        for (i, to) in to.iter().enumerate() {
            let rate = if i == Jaw as usize { 13.0 } else { 16.0 };
            self.speed[i] += (rate * rate * (to - self.base[i]) - 1.7 * rate * self.speed[i]) * dt;
            self.base[i] = (self.base[i] + self.speed[i] * dt).clamp(-0.15, 1.15);
        }
        self.was = self.now;
        self.now = lids(self.held.unwrap_or(self.base), if self.held.is_some() { 0.0 } else { shut });
    }
}
/// Closes the lids a share of the way that is left, along their arc.
fn lids(mut w: [f32; WAYS], shut: f32) -> [f32; WAYS] {
    for k in 0..2 {
        let v = w[BlinkLeft as usize + k].clamp(0.0, 1.0);
        let v = v + (1.0 - v) * shut;
        w[BlinkLeft as usize + k] = v;
        w[ArcLeft as usize + k] = 4.0 * v * (1.0 - v);
    }
    let open = 1.0 - w[BlinkLeft as usize].max(w[BlinkRight as usize]);
    w[Squint as usize] *= open.min(0.5) * 2.0;
    w[Wide as usize] *= open;
    w
}
fn add_both(to: &mut [f32; WAYS], v: f32) {
    to[BlinkLeft as usize] += v;
    to[BlinkRight as usize] += v;
}
/// Turns a direction in the world into one seen from the head.
pub fn from_head(model: &[f32; 16], bones: &[f32], dir: Vec3) -> Vec3 {
    let m = Mat3::from_cols_slice(&[model[0], model[1], model[2], model[4], model[5], model[6], model[8], model[9], model[10]]);
    let b = &bones[60..72];
    let h = Mat3::from_cols_slice(&[b[0], b[4], b[8], b[1], b[5], b[9], b[2], b[6], b[10]]);
    ((m * h).transpose() * dir).normalize_or(Vec3::NEG_Z)
}
