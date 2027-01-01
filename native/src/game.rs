//! The course: what it is made of, what happened in a frame, and what is written over it.
use crate::{
    character::Dial,
    person::{face::Feel, Hero},
    render::{still_mesh, Light, MeshData, Piece, View, THINGS},
    sim,
    sound::Sound,
    ui::{ink, rect, shade, Ui, Weight},
    vk::G,
};
use glam::{Mat4, Vec3, Vec4};

const HEAD: usize = 32;
pub const JUMP: u32 = 1;
pub const SPRINT: u32 = 2;
pub const CROUCH: u32 = 4;
pub const WALK: u32 = 8;

pub struct Course {
    sim: sim::Game,
    pub things: Vec<Piece>,
    cloths: Vec<(usize, usize)>, // The piece, and how many points.
    size: usize,
    orbs: f32,
    note: (String, f32),
    hurt: bool,
}
pub fn clock(s: f32) -> String {
    if s < 60.0 {
        format!("{s:.1}")
    } else {
        format!("{}:{:04.1}", (s / 60.0) as u32, s % 60.0)
    }
}
impl Course {
    pub fn new(g: &G) -> Course {
        let sim = sim::Game::new();
        let f = sim.scene();
        let mut at = 0;
        let mut take = |n: usize| {
            at += n;
            &f[at - n..at]
        };
        let meshes: Vec<(Vec<f32>, Vec<u32>)> = (0..take(1)[0] as usize)
            .map(|_| {
                let (v, n) = (take(1)[0] as usize, take(1)[0] as usize);
                (take(v * 8).to_vec(), take(n).iter().map(|i| *i as u32).collect())
            })
            .collect();
        let count = take(1)[0] as usize;
        let (mut things, mut cloths) = (vec![], vec![]);
        for i in 0..count {
            let e = take(10);
            let (m, cloth) = (&meshes[e[0] as usize], e[1]);
            let mesh = MeshData { mode: 3, tint: [e[2], e[3], e[4]], glow: [e[5], e[6], e[7]], metal: e[8], rough: e[9], ..still_mesh() };
            let mut p = Piece::scenery(g, &m.0, &m.1, cloth >= 0.0, mesh);
            p.mask = THINGS;
            if cloth >= 0.0 {
                let k = cloth as usize;
                if cloths.len() <= k {
                    cloths.resize(k + 1, (0, 0));
                }
                cloths[k] = (i, m.0.len() / 8);
            }
            things.push(p);
        }
        let size = HEAD + count * 16 + cloths.iter().map(|c| c.1 * 6).sum::<usize>();
        Course { sim, things, cloths, size, orbs: 0.0, note: (String::new(), 0.0), hurt: false }
    }
    pub fn embody(&self, h: &Hero) {
        self.sim.embody(&h.rig, h.c.get(Dial::Height), h.sole);
    }
    pub fn restart(&mut self, h: &mut Hero) {
        self.sim = sim::Game::new();
        self.orbs = 0.0;
        self.embody(h);
        h.freshen();
        self.say("Go", 2.0);
    }
    pub fn say(&mut self, s: impl Into<String>, long: f32) {
        self.note = (s.into(), long);
    }
    /// One frame. With `dt` 0 everything rests.
    pub fn step(&mut self, h: &mut Hero, dt: f32, aspect: f32, buttons: u32, go: [f32; 2], look: [f32; 2], sound: &Sound) {
        self.sim.frame(self.size, dt, aspect, buttons, go, look);
        let n = self.things.len();
        let f = &self.sim.1;
        for (i, p) in self.things.iter_mut().enumerate() {
            let m = &f[HEAD + i * 16..][..16];
            p.mesh.model_was = p.mesh.model;
            p.mesh.model = m.try_into().unwrap();
            p.hidden = m[0] == 0.0 && m[1] == 0.0 && m[2] == 0.0 || i + 3 >= n; // The last three are the plain figure.
        }
        let mut at = HEAD + n * 16;
        for (i, points) in &self.cloths {
            let p = &mut self.things[*i];
            p.next.clear();
            p.next.extend(f[at..at + points * 6].chunks_exact(6).flat_map(|v| [v[0], v[1], v[2], v[3], v[4], v[5], 0.0, 0.0]));
            at += points * 6;
        }
        let f: [f32; HEAD] = f[..HEAD].try_into().unwrap();
        if dt > 0.0 {
            let bits = f[27] as u32;
            h.feel = Feel { speed: f[22], air: f[23] == 1.0, slide: f[23] == 2.0, jumped: bits & (1 | 32) != 0, landed: if bits & 64 != 0 { f[28] } else { 0.0 }, joy: f[24] > self.orbs, shock: bits & 128 != 0 };
            h.watch = Some(Vec3::new(f[29], f[30] * 0.3, f[31]));   // Mostly along the horizon.
            if let Some(p) = self.sim.pose() {
                h.step(p, [0.0; 3]);
            }
            let (bits, impact) = (f[27] as u32, f[28]);
            self.hurt = bits & 128 != 0;
            let fell = if bits & 64 != 0 && !self.hurt { impact } else { 0.0 };
            if h.strain(f[23] == 2.0, fell, dt) > 0 {
                sound.hush(2600.0, 0.18, 0.3);
            }
            if f[24] > self.orbs {
                self.orbs = f[24];
                sound.tone(660.0, 1320.0, 0.25, 0.12, false);
                if f[24] == f[25] {
                    self.say(format!("Finished in {}", clock(f[26])), 8.0);
                }
            }
            if bits & 1 != 0 {
                sound.tone(190.0, 340.0, 0.12, 0.08, false);
            }
            if bits & 16 != 0 {
                sound.hush(500.0, 0.5, 0.25);
            }
            if bits & 32 != 0 {
                sound.tone(140.0, 200.0, 0.15, 0.08, true);
            }
            if bits & 64 != 0 {
                sound.tone(110.0, 45.0, 0.12, (impact / 90.0).min(0.25), false);
            }
            if self.hurt {
                self.say("Back to the last platform", 1.4);
            }
            self.note.1 -= dt;
        }
    }
    pub fn view(&self, light: Light, time: f32, still: bool, flare: f32) -> View {
        let f = &self.sim.1;
        // The course counts depth from -1, the card from 0.
        let m = Mat4::from_cols_slice(&f[..16]);
        let fix = Mat4::from_cols(Vec4::X, Vec4::Y, Vec4::new(0.0, 0.0, 0.5, 0.0), Vec4::new(0.0, 0.0, 0.5, 1.0));
        let up = m.row(1).truncate().length();
        let feet = Vec3::new(f[19], f[20], f[21]);
        View { vp: fix * m, eye: Vec3::new(f[16], f[17], f[18]), fov_scale: 1.0 / up, light, place: None, focus: feet + Vec3::Y * 0.9, time, flare, still, cut: self.hurt, hair: 0.6 }
    }
    pub fn show(&mut self, ui: &mut Ui, playing: bool) {
        let f = &self.sim.1;
        let (speed, got, all, time) = (f[22], f[24], f[25], f[26]);
        if playing {
            let r = rect(20.0, 20.0, 190.0, 58.0);
            ui.glass(r, 18.0);
            ui.text(r.x + 20.0, r.y + 23.0, 17.0, Weight::Bold, ink(0.95), &format!("{got:.0} / {all:.0}"));
            ui.right(r.x + r.w - 20.0, r.y + 23.0, 17.0, Weight::Medium, ink(0.80), &clock(time));
            ui.fill(rect(r.x + 20.0, r.y + 41.0, r.w - 40.0, 3.0), 1.5, ink(0.15));
            ui.fill(rect(r.x + 20.0, r.y + 41.0, (r.w - 40.0) * (speed / 10.0).clamp(0.02, 1.0), 3.0), 1.5, ink(0.9));
        }
        let a = (self.note.1 * 3.0).clamp(0.0, 1.0);
        if a > 0.0 {
            let s = self.note.0.clone();
            let w = ui.width(&s, 22.0, Weight::Bold) + 56.0;
            let r = rect((ui.w - w) * 0.5, ui.h * 0.22, w, 52.0);
            ui.fill(r, 26.0, shade(0.0, 0.30 * a));
            ui.centered(ui.w * 0.5, r.y + 26.0, 22.0, Weight::Bold, ink(a), &s);
        }
    }
}
