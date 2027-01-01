//! A dressed character: body, clothes, hair, and how they move and lie on the card.
use crate::{
    character::{dyed, light, Character, Dial, Dye, Pick},
    pack::{numbers, picture, Pack},
    render::{still_mesh, MeshData, Piece, BODY, CLOTH, NEVER},
    shape::Shape,
    sim::{Clip, Look, Pose, Rig, RECORD},
    vk::{Buffer, Filter, Image, G},
};
use ash::vk;
use glam::{vec3, Mat3, Vec3};
use rayon::prelude::*;
use std::{
    cell::RefCell,
    collections::HashMap,
    rc::Rc,
    sync::{Arc, Condvar, Mutex},
};

pub mod face;
use face::{Feel, Mind, Moods};

/// A point as it was made, the same as `Rest` in common.glsl.
#[repr(C)]
#[derive(Clone, Copy, bytemuck::Pod, bytemuck::Zeroable)]
pub struct Rest {
    pub at: [f32; 3],
    pub arm: f32,
    pub info: [f32; 4],
    pub dye: u32,
    pub marks: u32,
    pub bone: [u8; 4],
    pub share: [u8; 4],
    pub shaped: [f32; 3],
    pub nrm: [f32; 3],
}
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Slot {
    Top,
    Bottom,
    Legs,
    Shoes,
}
pub struct Garment {
    pub name: String,
    pub slot: Slot,
    bit: u32,
    moving: bool,
    pub tex: Option<String>,
    pub seams: Arc<crate::render::Seams>,
    verts: Vec<f32>,
    drape: Vec<f32>,
    tris: Vec<u32>,
    seen: Option<Vec<u32>>,
    bones: Vec<[u8; 8]>,
    normals: Vec<Vec3>,
    waist: f32,
    sleeves: Vec<(Vec<u32>, Vec<u32>)>, // See `sleeves_of`.
}
pub struct Body {
    at: Vec<f32>,
    normal: Vec<Vec3>,
    color: Vec<u32>,
    marks: Vec<u32>,
    pub tris: Vec<u32>,
    hidden: Vec<u32>,
    bones: Vec<[u8; 8]>,
    skin: Vec<f32>,
    skin_tris: Vec<u32>,
    skin_bones: Vec<[u8; 8]>,
    pub eyes: [[f32; 4]; 2],
    moods: Option<Moods>,
    sole: f32,
    joints: Vec<f32>,
    soles: Vec<f32>,
    clips: Vec<(f32, f32, Vec<f32>, Vec<f32>, Vec<f32>)>,
    face: Hair,
    brows: usize,
    garments: Vec<(String, Slot, u32, bool, Option<String>)>,
}
pub struct Hair {
    pub points: usize,
    pub guides: usize,
    at: Vec<f32>,
    bury: Vec<f32>,
}
type Picture = (u32, u32, Vec<u8>);

/// Everything read from the disk, which other threads unpack ahead of time.
#[derive(Default)]
pub struct Library {
    bodies: Shelf<Body>,
    garments: Shelf<Garment>,
    hair: Shelf<Hair>,
    pictures: Shelf<Picture>,
}
struct Shelf<T>(Mutex<HashMap<String, Option<Arc<T>>>>, Condvar);
impl<T> Default for Shelf<T> {
    fn default() -> Self {
        Shelf(Mutex::new(HashMap::new()), Condvar::new())
    }
}
impl<T> Shelf<T> {
    fn has(&self, key: &str) -> bool {
        matches!(self.0.lock().unwrap().get(key), Some(Some(_)))
    }
    /// Reads it, or waits for the thread that is reading it.
    fn get(&self, key: &str, read: impl FnOnce() -> Result<T, String>) -> Result<Arc<T>, String> {
        let mut m = self.0.lock().unwrap();
        loop {
            match m.get(key) {
                Some(Some(v)) => return Ok(v.clone()),
                Some(None) => m = self.1.wait(m).unwrap(),
                None => break,
            }
        }
        m.insert(key.into(), None);
        drop(m);
        let v = read().map(Arc::new);
        let mut m = self.0.lock().unwrap();
        match &v {
            Ok(v) => m.insert(key.into(), Some(v.clone())),
            Err(_) => m.remove(key),
        };
        self.1.notify_all();
        v
    }
}
fn eights(v: Vec<i32>) -> Vec<[u8; 8]> {
    v.chunks_exact(8).map(|c| std::array::from_fn(|i| c[i] as u8)).collect()
}
fn packed(v: Vec<i32>) -> Vec<u32> {
    v.chunks_exact(4).map(|c| u32::from_le_bytes(std::array::from_fn(|i| c[i] as u8))).collect()
}
fn hair_of(p: &Pack) -> Hair {
    let at = p.floats(&p.head["at"]);
    let n = at.len() / 3;
    let bury = if p.head["bury"].is_array() { p.ints(&p.head["bury"]).iter().map(|x| *x as f32 / 255.0).collect() } else { vec![0.0; n] };
    Hair { points: p.head["points"].as_u64().unwrap() as usize, guides: p.head["guides"].as_u64().unwrap() as usize, at, bury }
}
impl Library {
    pub fn body(&self, sex: &str) -> Result<Arc<Body>, String> {
        self.bodies.get(sex, || {
            let (p, (r, f)) = rayon::join(|| Pack::open(&format!("body_{sex}")), || rayon::join(|| Pack::open(&format!("rig_{sex}")), || Pack::open(&format!("face_{sex}"))));
            let (p, r, f) = (p?, r?, f?);
            let h = &p.head;
            let eye = |i: usize| {
                let (e, at) = (&h["eyes"][i], numbers(&h["eyes"][i]["at"]));
                [at[0], at[1], at[2], e["iris"].as_f64().unwrap() as f32]
            };
            let slot = |s: &str| match s {
                "top" => Some(Slot::Top),
                "bottom" => Some(Slot::Bottom),
                "legs" => Some(Slot::Legs),
                "shoes" => Some(Slot::Shoes),
                _ => None,
            };
            let mut body = Body {
                at: p.floats(&h["at"]),
                normal: p.ints(&h["normal"]).chunks_exact(3).map(|n| vec3(n[0] as f32, n[1] as f32, n[2] as f32).normalize_or_zero()).collect(),
                color: packed(p.ints(&h["color"])),
                marks: packed(p.ints(&h["marks"])),
                tris: p.whole(&h["tris"]),
                hidden: p.whole(&h["hidden"]),
                bones: eights(p.ints(&h["bones"])),
                skin: p.floats(&h["skin"]),
                skin_tris: p.whole(&h["skinTris"]),
                skin_bones: eights(r.ints(&r.head["skins"]["shape"])),
                eyes: [eye(0), eye(1)],
                sole: h["sole"].as_f64().unwrap() as f32,
                joints: numbers(&r.head["joints"]),
                soles: numbers(&r.head["soles"]),
                clips: ["idle", "walk", "run"]
                    .iter()
                    .map(|k| {
                        let c = r.head["clips"].as_array().unwrap().iter().find(|c| c["name"] == *k).unwrap();
                        (c["time"].as_f64().unwrap() as f32, c["speed"].as_f64().unwrap() as f32, r.ints(&c["rot"]).iter().map(|x| *x as f32 / 32767.0).collect(), r.floats(&c["hips"]), r.ints(&c["down"]).iter().map(|x| *x as f32).collect())
                    })
                    .collect(),
                moods: None,
                brows: f.head["brows"].as_u64().unwrap() as usize,
                face: hair_of(&f),
                garments: h["garments"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .filter_map(|g| {
                        let (name, slot) = (g["name"].as_str().unwrap(), slot(g["slot"].as_str().unwrap())?);
                        let moving = g["moving"].as_bool().unwrap_or(slot == Slot::Bottom || slot == Slot::Top && name != "tank");
                        Some((name.to_string(), slot, 1 << g["bit"].as_u64().unwrap(), moving, g["tex"].as_str().map(String::from)))
                    })
                    .collect(),
            };
            // Short sleeves are open at the end, so the arm inside them has to stay.
            let short = body.garments.iter().filter(|g| matches!(&*g.0, "tee" | "crop" | "oversized")).fold(0, |b, g| b | g.2);
            for i in 0..body.hidden.len() {
                if on_arm(&body.bones[i]) > 0.5 && body.color[i] >> 24 != 4 && body.at[i * 4 + 1] < 0.36 {
                    body.hidden[i] &= !short;
                }
            }
            stiffen_skull(&mut body);
            clean_nape(&mut body);
            color_teeth(&mut body, if sex == "f" { 0.0 } else { 0.0015 });
            let (rims, lids) = grow_lashes(&mut body, sex == "f");
            if sex == "f" {
                plain_layer(&mut body);
            }
            let moods = Moods::new(&body, &rims, &lids);
            body.tris = body.tris.chunks_exact(3).zip(&moods.apart).filter(|t| !t.1).flat_map(|t| t.0).copied().collect();
            body.moods = Some(moods);
            Ok(body)
        })
    }
    pub fn garment(&self, name: &str, sex: &str) -> Result<Arc<Garment>, String> {
        let body = self.body(sex)?;
        let key = format!("{name}_{sex}");
        self.garments.get(&key, || {
            let p = Pack::open(&key)?;
            let (name, slot, bit, moving, tex) = body.garments.iter().find(|g| g.0 == name).ok_or("an unknown garment")?.clone();
            let verts = p.floats(&p.head["verts"]);
            let tris = p.whole(&p.head["tris"]);
            let mut y: Vec<f32> = verts.chunks_exact(6).map(|v| v[1]).collect();
            y.sort_by(f32::total_cmp);
            let points: Vec<Vec3> = verts.chunks_exact(6).map(Vec3::from_slice).collect();
            let mut drape = p.floats(&p.head["drape"]);
            let bones = eights(p.ints(&p.head["bones"]));
            untangle(&name, &mut drape, &points, &tris, &bones);
            Ok(Garment {
                sleeves: if slot == Slot::Top && moving { sleeves_of(&points, &tris, &bones) } else { vec![] },
                waist: y[(y.len() as f32 * 0.985) as usize],
                normals: point_normals(&points, &tris),
                seams: Arc::new(crate::render::Seams::new(&points.iter().map(|p| p.to_array()).collect::<Vec<_>>(), &tris)),
                seen: p.head["seen"].is_array().then(|| p.whole(&p.head["seen"])),
                drape,
                bones,
                name,
                slot,
                bit,
                moving,
                tex,
                verts,
                tris,
            })
        })
    }
    pub fn hair(&self, name: &str, sex: &str) -> Result<Option<Arc<Hair>>, String> {
        if matches!(name, "shaved" | "bald") {
            return Ok(None);
        }
        let key = format!("hair_{name}_{sex}");
        self.hair.get(&key, || Ok(hair_of(&Pack::open(&key)?))).map(Some)
    }
    fn picture(&self, name: &str) -> Result<Arc<Picture>, String> {
        self.pictures.get(name, || picture(name))
    }
    /// Whether everything a character wears has been read, so that dressing it takes no time.
    pub fn ready(&self, c: &Character) -> bool {
        let sex = c.pick(Pick::Body);
        self.bodies.has(sex) && c.worn().iter().all(|n| self.garments.has(&format!("{n}_{sex}"))) && (matches!(c.pick(Pick::Hair), "shaved" | "bald") || self.hair.has(&format!("hair_{}_{sex}", c.pick(Pick::Hair))))
    }
    /// Reads what a character needs, and then everything else.
    pub fn read_ahead(self: &Arc<Self>, c: &Character) {
        let (me, c) = (self.clone(), c.clone());
        std::thread::spawn(move || {
            let sex = c.pick(Pick::Body);
            let fetch = |name: &str, sex: &str| {
                if let Ok(g) = me.garment(name, sex) {
                    if let Some(t) = &g.tex {
                        rayon::join(|| me.picture(t).ok(), || me.picture(&format!("{t}_n")).ok());
                    }
                }
            };
            c.worn().par_iter().for_each(|n| fetch(n, sex));
            me.hair(c.pick(Pick::Hair), sex).ok();
            for sex in [sex, if sex == "f" { "m" } else { "f" }] {
                let Ok(b) = me.body(sex) else { return };
                for (h, _) in crate::character::options(Pick::Hair) {
                    me.hair(h, sex).ok();
                }
                for g in &b.garments {
                    fetch(&g.0, sex);
                }
            }
        });
    }
}
/// Normals where points that lie on each other count as one.
fn point_normals(at: &[Vec3], tris: &[u32]) -> Vec<Vec3> {
    let mut first = HashMap::new();
    let same: Vec<usize> = at.iter().enumerate().map(|(i, p)| *first.entry((*p * 1e5).round().as_ivec3()).or_insert(i)).collect();
    let mut n = vec![Vec3::ZERO; at.len()];
    for t in tris.chunks_exact(3) {
        let [a, b, c] = [t[0], t[1], t[2]].map(|i| at[i as usize]);
        let f = (b - a).cross(c - a);
        t.iter().for_each(|i| n[same[*i as usize]] += f);
    }
    (0..at.len()).map(|i| n[same[i]].normalize_or_zero()).collect()
}
fn bend(s: &Shape, p: Vec3, b: &[u8; 8]) -> Vec3 {
    s.bend(p, [b[0], b[1], b[2], b[3]], shares(b))
}
fn shares(b: &[u8; 8]) -> [f32; 4] {
    std::array::from_fn(|i| b[4 + i] as f32 / 255.0)
}
fn binds(b: &[[u8; 8]]) -> Vec<f32> {
    b.iter().flat_map(|b| (0..8).map(|i| if i < 4 { b[i] as f32 } else { b[i] as f32 / 255.0 })).collect()
}

/// How a garment is cut, for the fabric shader. From 30 on it has a texture.
pub fn cut_of(name: &str) -> i32 {
    match name {
        "cargo" => 2,
        "shorts" => 3,
        "joggers" => 4,
        "skirt" | "midi" => 5,
        "hoodie" => 11,
        "tank" => 12,
        "sneakers" => 20,
        "boots" => 21,
        "baggy" | "jeans" | "slim" => 30,
        "wide" | "trousers" | "track" | "shirt" | "striped" | "jacket" | "suit" => 31,
        "oversized" | "crop" | "tee" | "longsleeve" => 32,
        "leather" => 33,
        _ => 0,
    }
}
fn stuff_number(name: &str) -> Option<u32> {
    ["denim", "jersey", "fleece", "twill", "wool", "poplin", "nylon", "leather", "crepe"].iter().position(|s| *s == name).map(|x| x as u32)
}
pub fn stuff_of(name: &str) -> u32 {
    stuff_number(match name {
        "baggy" | "jeans" | "slim" => "denim",
        "cargo" | "shorts" | "jacket" | "skirt" => "twill",
        "wide" | "trousers" | "suit" => "wool",
        "joggers" | "hoodie" => "fleece",
        "track" => "nylon",
        "midi" => "crepe",
        "shirt" | "striped" => "poplin",
        "leather" | "boots" => "leather",
        _ => "jersey",
    })
    .unwrap()
}
fn stuff_in(c: &Character, g: &Garment) -> u32 {
    let own = match g.slot {
        Slot::Top => c.pick(Pick::TopStuff),
        Slot::Bottom => c.pick(Pick::BottomStuff),
        _ => "auto",
    };
    stuff_number(own).unwrap_or(stuff_of(&g.name))
}

/// How a hairstyle is made of its guides: where strands swing freely, and how fast.
#[derive(Clone, Copy)]
pub struct Style {
    pub ragged: f32,
    pub spread: f32,
    pub tip: f32,
    pub frizz: f32,
    pub loose: f32,
    pub rate: f32,
    pub reach: f32,
    pub rough: f32,
}
const fn style(ragged: f32, spread: f32, tip: f32, frizz: f32, loose: f32, rate: f32, reach: f32, rough: f32) -> Style {
    Style { ragged, spread, tip, frizz, loose, rate, reach, rough }
}
pub const FACE_STYLE: Style = style(0.3, 0.0004, 0.6, 0.0001, 1.0, 20.0, 0.0, 0.5);
fn style_of(name: &str) -> Style {
    match name {
        "bob" => style(0.16, 0.0040, 0.56, 0.0009, 0.28, 13.0, 0.55, 0.25),
        "curly" => style(0.35, 0.0046, 0.42, 0.0034, 0.22, 19.0, 0.30, 0.75),
        "long" => style(0.30, 0.0044, 0.50, 0.0016, 0.30, 8.5, 1.0, 0.30),
        "ponytail" => style(0.26, 0.0032, 0.58, 0.0012, 0.46, 7.5, 1.25, 0.25),
        _ => style(0.10, 0.0028, 0.90, 0.0008, 1.0, 20.0, 0.0, 0.25),
    }
}
/// Hair lags behind the head and swings back: two springs, a slow one for the tips, and one for turning.
#[derive(Clone, Default)]
pub struct Sway {
    pub at: [Vec3; 2],
    speed: [Vec3; 2],
    pub spin: f32,
    turn: f32,
    head: Option<(Vec3, f32, Vec3, f32)>,
}
impl Sway {
    fn step(&mut self, s: &Style, pose: &Pose) {
        if s.reach == 0.0 {
            return;
        }
        let dt = 1.0 / 60.0;
        for k in pose.steps.saturating_sub(3)..pose.steps {
            let r = &pose.records[k * RECORD..(k + 1) * RECORD];
            let m = &r[60..72];
            let at = Vec3::from_array(std::array::from_fn(|i| m[i * 4 + 1] * 0.72 + m[i * 4 + 2] * 0.03 + m[i * 4 + 3]));
            let yaw = m[2].atan2(m[10]) + pose.model[8].atan2(pose.model[10]);
            let old = self.head;
            let Some((p, y, v0, w0)) = old else {
                self.head = Some((at, yaw, Vec3::ZERO, 0.0));
                continue;
            };
            let v = (at - p) / dt;
            let w = (yaw - y).sin().atan2((yaw - y).cos()) / dt;
            self.head = Some((at, yaw, v, w));
            let push = (Vec3::from_slice(&r[264..267]) + Vec3::Y * 9.81 - (v - v0) / dt * 0.7 + Vec3::from_slice(&r[267..270]) * 0.9).clamp(Vec3::splat(-28.0), Vec3::splat(28.0));
            for j in 0..2 {
                let w = s.rate * if j == 1 { 0.72 } else { 1.0 };
                let lim = 0.075 * s.reach;
                for i in 0..3 {
                    self.speed[j][i] += (push[i] * s.reach * 0.42 - w * w * self.at[j][i] - 0.62 * w * self.speed[j][i]) * dt;
                    self.at[j][i] += self.speed[j][i] * dt;
                    if self.at[j][i].abs() > lim {
                        self.at[j][i] = lim.copysign(self.at[j][i]);
                        self.speed[j][i] *= 0.3;
                    }
                }
            }
            let f = s.rate * 0.8;
            self.turn += (-(w - w0) / dt * 0.5 - f * f * self.spin - 0.6 * f * self.turn) * dt;
            self.spin = (self.spin + self.turn * dt).clamp(-0.7, 0.7);
        }
    }
}

/// Fine hair, rooted on the body: a triangle, where on it, and how long.
struct Down {
    buffer: Buffer,
    face: u32,
    body: u32,
}
pub struct HairOnCard {
    pub guides: Buffer,
    pub points: u32,
    pub count: u32,
}
struct Part {
    g: Arc<Garment>,
    sim: Option<(u32, usize)>, // Number in the simulation, and where its points start in a frame of it.
    /// What sculpting has moved since the cloth was hung, in the resting body.
    drift: Vec<Vec3>,
    /// Points that go along with the skin: how much, and where they are on the resting body. See `worn_of`.
    worn: Vec<(u32, f32, Vec3, Vec3)>,
}
pub struct Hero {
    pub c: Character,
    pub body: Arc<Body>,
    gpu: G,
    shape: Shape,
    pub rig: Rig,
    look: Look,
    hung: bool,
    parts: Vec<Part>,
    pub pieces: Vec<Piece>, // The body, and then one for each part.
    pub body_index: Buffer,
    body_rest: Vec<Rest>,
    pub pose: Pose,
    pub bones_was: Vec<f32>,
    pub model_was: [f32; 16],
    pub sway: Sway,
    pub sway_was: Sway,
    pub style: Style,
    pub hair: Option<HairOnCard>,
    hair_from: Option<Arc<Hair>>,
    pub brows: HairOnCard,
    pub brow_guides: u32,
    down: Option<Down>,
    pub skull: [[f32; 3]; 2],
    pub mind: Mind,
    /// What the character goes through, and the direction in which it looks, both told from outside.
    pub feel: Feel,
    pub watch: Option<Vec3>,
    /// See `Frame` in common.glsl.
    pub moods: [Buffer; 3],
    version: f32,
    torn: bool,
    pub sole: f32,
    pub stale: f32, // Seconds since sculpting, until the clothes are hung anew.
    pub changed: bool,
    pub bare: bool, // Only the clothes are drawn: no brows, lashes, or small hairs.
    slid: f32,
}
/// Textures on the card, shared by everyone.
#[derive(Default)]
pub struct Wardrobe(RefCell<HashMap<String, Rc<Image>>>);
impl Wardrobe {
    fn get(&self, gpu: &G, lib: &Library, name: &str) -> Result<Rc<Image>, String> {
        if let Some(i) = self.0.borrow().get(name) {
            return Ok(i.clone());
        }
        let p = lib.picture(name)?;
        let im = Rc::new(gpu.texture(p.0, p.1, vk::Format::R8G8B8A8_UNORM, &p.2, Filter::Repeat, true));
        self.0.borrow_mut().insert(name.into(), im.clone());
        Ok(im)
    }
}

impl Hero {
    /// Dresses a character. Clothes it shares with `from` are handed over as they hang, so nothing jumps.
    pub fn new(gpu: &G, lib: &Library, wardrobe: &Wardrobe, c: &Character, mut from: Option<&mut Hero>) -> Result<Hero, String> {
        let known = from.is_some(); // Seen already: a shorter wait is worth more than clothes that hang at once.
        let sex = c.pick(Pick::Body);
        let body = lib.body(sex)?;
        let eyes = body.eyes.map(|e| vec3(e[0], e[1], e[2]));
        let shape = Shape::new(c, &body.joints, eyes);
        let same = from.as_ref().is_some_and(|f| Arc::ptr_eq(&f.body, &body));
        let sole = if c.pick(Pick::Shoes) == "bare" { 0.0 } else { body.sole };
        let garments = c.worn().iter().map(|n| lib.garment(n, sex)).collect::<Result<Vec<_>, _>>()?;

        let mut rig = new_rig(&body, &shape, c.get(Dial::Height), sole);
        let pose = match &from {
            Some(f) if same => f.pose.clone(),
            _ => rig.walk(1.0 / 60.0, 0.0, [0.0; 3]),
        };
        let body_rest = rest_of_body(&body, &shape);
        let mut pieces = vec![Piece::new(gpu, bytemuck::cast_slice(&body_rest), body_rest.len() as u32, &body.tris, false, BODY, MeshData { mode: 0, ..still_mesh() })];
        let mut look = Look::new(&skin_of(&body, &shape, sole > 0.0), &body.skin_tris, &binds(&body.skin_bones), room_for(c, &garments));
        let hand = from.as_deref().is_some_and(|f| same && f.shape.same(&shape) && f.c.tucked() == c.tucked() && f.sole == sole && f.hung);
        let (mut parts, mut at, mut count, mut fresh) = (vec![], 8usize, 0u32, false);
        for g in &garments {
            let n = g.verts.len() / 6;
            let sim = if g.moving {
                let old = from.as_deref_mut().filter(|_| hand).and_then(|f| f.hand_over(g, stuff_in(c, g)));
                let carried = old.is_some_and(|k| look.carry(&mut from.as_mut().unwrap().look, k));
                if !carried {
                    let v = hang(g, &shape);
                    if !look.wear(&v, &g.tris, &binds(&g.bones), stuff_in(c, g), g.slot == Slot::Top, c.tucked()) {
                        return Err(format!("{} could not be put on", g.name));
                    }
                    fresh = true;
                }
                count += 1;
                at += n * 8;
                Some((count - 1, at - n * 8))
            } else {
                None
            };
            let rest = rest_of(g, &shape);
            let tex = |s: &str| g.tex.as_ref().map_or(Ok(None), |t| wardrobe.get(gpu, lib, &format!("{t}{s}")).map(Some));
            let (a, b) = (tex("")?, tex("_n")?);
            let mesh = MeshData { mode: if sim.is_some() { 2 } else { 1 }, cut: cut_of(&g.name), tex: a.as_ref().map_or(0, |i| i.tex as i32), creases: b.as_ref().map_or(0, |i| i.tex as i32), ..still_mesh() };
            let mask = if g.slot == Slot::Legs { NEVER } else { CLOTH };
            let seen = g.seen.as_ref().unwrap_or(&g.tris);
            let mut piece = Piece::new(gpu, bytemuck::cast_slice(&rest), n as u32, seen, sim.is_some(), mask, mesh);
            if g.slot != Slot::Legs {
                piece.refine(gpu, &rest, &g.seams, seen);
            }
            piece.keep = a.into_iter().chain(b).collect();
            pieces.push(piece);
            parts.push(Part { g: g.clone(), sim, drift: vec![], worn: if sim.is_some() { worn_of(g, &shape) } else { vec![] } });
        }
        let hair_name = c.pick(Pick::Hair);
        let hair_from = lib.hair(hair_name, sex)?;
        let face_points = body.face.points as u32;
        let mut h = Hero {
            brows: HairOnCard { guides: gpu.fixed(&guides_of(&body.face, &shape)), points: face_points, count: body.face.guides as u32 },
            brow_guides: body.brows as u32,
            hair: hair_from.as_ref().map(|h| HairOnCard { guides: gpu.fixed(&cut_guides(h, &shape, c)), points: h.points as u32, count: h.guides as u32 }),
            hair_from,
            body_index: gpu.fixed(&body.tris),
            skull: skull_of(&body, &shape),
            bones_was: pose.bones.clone(),
            model_was: pose.model,
            sway: from.as_ref().filter(|f| f.c.pick(Pick::Hair) == hair_name).map(|f| f.sway.clone()).unwrap_or_default(),
            sway_was: Sway::default(),
            style: style_of(hair_name),
            down: None,
            mind: from.as_ref().map(|f| f.mind.clone()).unwrap_or_default(),
            feel: Feel::default(),
            watch: None,
            moods: moods_of(gpu, &body, &body_rest, &shape),
            version: -1.0,
            torn: false,
            stale: -1.0,
            changed: true, bare: false,
            slid: 0.0,
            hung: true,
            gpu: gpu.clone(),
            c: c.clone(),
            body,
            shape,
            rig,
            look,
            parts,
            pieces,
            body_rest,
            pose,
            sole,
        };
        h.sway_was = h.sway.clone();
        h.paint(c);
        h.cover();
        if fresh || from.as_ref().is_none_or(|f| f.c.pick(Pick::Rips) != c.pick(Pick::Rips)) {
            h.freshen();
        }
        // Each garment was hung alone. Layers push each other a little, which is over before anyone looks.
        let mut p = h.pose.clone();
        if p.steps > 0 {
            p.records = p.records[(p.steps - 1) * RECORD..].to_vec();
            p.steps = 1;
            for _ in 0..if fresh && !known { 3 } else { 1 } {
                h.clothe(&p, [0.0; 3]);
            }
        }
        h.grow_down();
        Ok(h)
    }
    /// The simulated piece another character may take over.
    fn hand_over(&mut self, g: &Arc<Garment>, stuff: u32) -> Option<u32> {
        let i = self.parts.iter().position(|p| Arc::ptr_eq(&p.g, g) && p.sim.is_some())?;
        if stuff_in(&self.c, g) != stuff {
            return None;
        }
        let k = self.parts[i].sim.take()?.0;
        // Those after it move up.
        for p in &mut self.parts {
            if let Some(s) = &mut p.sim {
                s.0 -= (s.0 > k) as u32;
            }
        }
        self.hung = self.parts.iter().any(|p| p.sim.is_some());
        Some(k)
    }
    /// Changes what needs no new clothes: colors, prints, and the face.
    pub fn paint(&mut self, c: &Character) {
        self.c = c.clone();
        let (tucked, base_top, has_top) = (c.tucked(), c.pick(Pick::Top) == "none", c.pick(Pick::Top) != "none" || c.female());
        let over = !tucked && has_top && !base_top && c.pick(Pick::Top) != "shirt";
        let waist = self.parts.iter().find(|p| p.g.slot == Slot::Bottom).map(|p| p.g.waist);
        let base = &mut self.pieces[0].mesh;
        base.tint = dyed(c.dye(Dye::Base));
        base.flags = c.female() as i32;
        base.behind = if c.is_skirt() {
            0.115
        } else if over {
            0.085
        } else {
            0.0
        };
        for (i, p) in self.parts.iter().enumerate() {
            let m = &mut self.pieces[i + 1].mesh;
            m.tint = match p.g.slot {
                Slot::Top => dyed(c.dye(if base_top { Dye::Base } else { Dye::Top })),
                Slot::Bottom => dyed(c.dye(Dye::Bottom)),
                Slot::Shoes => dyed(c.dye(Dye::Shoes)),
                Slot::Legs => [0.018, 0.016, 0.022],
            };
            m.accent = dyed(c.dye(Dye::Accent));
            m.stuff = stuff_in(c, &p.g) as i32;
            m.art = if p.g.slot == Slot::Top && c.can_print() { ["plain", "stripes", "band", "sun", "check", "dots"].iter().position(|x| *x == c.pick(Pick::Print)).unwrap_or(0) as i32 } else { 0 };
            m.tuck = match p.g.slot {
                Slot::Top if tucked => waist.map_or(-9.0, |w| w - 0.03),
                Slot::Legs => -0.05,
                _ => -9.0,
            };
            m.pull = match p.g.slot {
                Slot::Bottom if over => 0.006,
                Slot::Bottom if has_top => -0.006,
                _ => 0.0,
            };
            m.behind = match p.g.slot {
                Slot::Bottom if over => 0.045,
                Slot::Bottom => -0.030,
                Slot::Legs => (base_behind(c, over) - 0.003).max(0.0),
                _ => 0.0,
            };
            m.sheer = if p.g.slot == Slot::Legs { if c.pick(Pick::Legs) == "sheer" { 0.52 } else { 0.90 } } else { 0.0 };
        }
        self.changed = true;
    }
    /// Applies new dials at once. The clothes follow along until they are hung anew, see `settle`.
    pub fn sculpt(&mut self, c: &Character) {
        let eyes = self.body.eyes.map(|e| vec3(e[0], e[1], e[2]));
        let shape = Shape::new(c, &self.body.joints, eyes);
        if c.get(Dial::Height) != self.c.get(Dial::Height) {
            self.rig.resize(c.get(Dial::Height), self.sole);
        }
        if c.get(Dial::HairLength) != self.c.get(Dial::HairLength) {
            if let (Some(h), Some(f)) = (&mut self.hair, &self.hair_from) {
                h.guides = self.gpu.fixed(&cut_guides(f, &self.shape, c));
            }
        }
        if !shape.same(&self.shape) {
            let old = std::mem::replace(&mut self.shape, shape);
            self.rig = new_rig(&self.body, &self.shape, c.get(Dial::Height), self.sole);
            self.body_rest = rest_of_body(&self.body, &self.shape);
            self.pieces[0].resculpt(&self.gpu, &self.body_rest);
            for (i, p) in self.parts.iter_mut().enumerate() {
                self.pieces[i + 1].resculpt(&self.gpu, &rest_of(&p.g, &self.shape));
                if p.sim.is_some() {
                    p.worn = worn_of(&p.g, &self.shape);
                    let step: Vec<Vec3> = p.g.bones.par_iter().enumerate().map(|(k, b)| { let v = Vec3::from_slice(&p.g.verts[k * 6..]); bend(&self.shape, v, b) - bend(&old, v, b) }).collect();
                    if p.drift.is_empty() {
                        p.drift = step;
                    } else {
                        p.drift.iter_mut().zip(step).for_each(|(a, b)| *a += b);
                    }
                }
            }
            if let (Some(h), Some(f)) = (&mut self.hair, &self.hair_from) {
                h.guides = self.gpu.fixed(&cut_guides(f, &self.shape, c));
            }
            self.brows.guides = self.gpu.fixed(&guides_of(&self.body.face, &self.shape));
            self.skull = skull_of(&self.body, &self.shape);
            self.moods = moods_of(&self.gpu, &self.body, &self.body_rest, &self.shape);
            self.stale = 0.0;
        }
        self.paint(c);
    }
    /// True when the clothes should be hung on the new shape.
    pub fn settle(&mut self, dt: f32) -> bool {
        if self.stale >= 0.0 {
            self.stale += dt;
        }
        self.stale > 0.35
    }
    /// Leaves out the skin that clothes cover for good, so it can never show through. A tear brings it back.
    fn cover(&mut self) {
        let bits = self.parts.iter().fold(0, |b, p| b | p.g.bit);
        let bottom = self.parts.iter().find(|p| p.g.slot == Slot::Bottom).map_or(0, |p| p.g.bit);
        let b = &self.body;
        let open = |i: u32| b.hidden[i as usize] & if self.torn && b.at[i as usize * 4 + 1] < -0.24 { bits & !bottom } else { bits };
        let keep: Vec<u32> = b.tris.chunks_exact(3).filter(|t| open(t[0]) & open(t[1]) & open(t[2]) == 0).flatten().copied().collect();
        self.pieces[0].set_index(&self.gpu, &keep);
        for (i, p) in self.parts.iter().enumerate() {
            let tuck = self.pieces[i + 1].mesh.tuck;
            if p.sim.is_none() && tuck > -9.0 && p.g.slot == Slot::Top {
                let v = &p.g.verts;
                let keep: Vec<u32> = p.g.seen.as_ref().unwrap_or(&p.g.tris).chunks_exact(3).filter(|t| t.iter().any(|i| v[*i as usize * 6 + 1] > tuck || on_arm(&p.g.bones[*i as usize]) > 0.3)).flatten().copied().collect();
                self.pieces[i + 1].set_index(&self.gpu, &keep);
            }
        }
    }
    /// Roots for fine hair wherever skin is bare.
    fn grow_down(&mut self) {
        let b = &self.body;
        let bits = self.parts.iter().filter(|p| p.g.slot != Slot::Legs).fold(0, |x, p| x | p.g.bit);
        let (up, man) = (b.eyes[0][1], !self.c.female());
        let mut luck = 1u32;
        let mut dice = || {
            luck ^= luck << 13;
            luck ^= luck >> 17;
            luck ^= luck << 5;
            luck as f32 / u32::MAX as f32
        };
        let (mut face, mut body): (Vec<[u32; 3]>, Vec<[u32; 3]>) = (vec![], vec![]);
        for (k, t) in b.tris.chunks_exact(3).enumerate() {
            let t = [t[0] as usize, t[1] as usize, t[2] as usize];
            // Kind 0 is skin. Hands, soles, lips, and the scalp stay smooth.
            if t.iter().any(|i| b.color[*i] >> 24 != 0 || b.hidden[*i] & bits != 0) {
                continue;
            }
            let p = t.map(|i| Vec3::from_slice(&b.at[i * 4..]));
            let (mid, area) = ((p[0] + p[1] + p[2]) / 3.0, (p[1] - p[0]).cross(p[2] - p[0]).length() * 0.5);
            let m = b.marks[t[0]].to_le_bytes();
            let (lip, scalp) = (m[0], m[2]);
            let f = vec3(mid.x.abs(), mid.y - up, mid.z);
            let smooth = |a: f32, b: f32, x: f32| ((x - a) / (b - a)).clamp(0.0, 1.0);
            let (list, density, long) = if mid.y > 0.57 {
                if lip > 20 || scalp > 60 || ((f.x - 0.034).powi(2) + (f.y - 0.002).powi(2)).sqrt() < 0.021 && mid.z < 0.0 || f.z < -0.088 && f.x < 0.014 {
                    continue;
                }
                // Longest along the jaw and beside the ears.
                (&mut face, 5.5e5 * smooth(-0.13, -0.08, f.y), 0.0011 + 0.0016 * smooth(0.035, 0.065, f.x))
            } else {
                let arm = b.at[t[0] * 4 + 3];
                let (d, l) = if arm > 0.5 {
                    (smooth(0.36, 0.24, mid.y) * smooth(0.02, 0.07, mid.y) + 0.12, 0.0075)
                } else if mid.y < -0.16 {
                    (smooth(-0.16, -0.42, mid.y) * smooth(-0.80, -0.74, mid.y), 0.0085)
                } else if man && mid.z < 0.02 && mid.y > -0.02 && mid.y < 0.50 {
                    (0.9 * (-(f.x / 0.085).powi(2) - ((mid.y - 0.41) / 0.055).powi(2)).exp() + 0.7 * (-(f.x / 0.016).powi(2)).exp() * smooth(0.24, 0.12, mid.y), 0.011)
                } else {
                    (0.06, 0.003)
                };
                (&mut body, if man { 9.0e4 } else { 5.0e4 } * d, if man { l } else { l * 0.6 })
            };
            let n = area * density;
            for _ in 0..n as u32 + (dice() < n.fract()) as u32 {
                let (mut u, mut v) = (dice(), dice());
                if u + v > 1.0 {
                    (u, v) = (1.0 - u, 1.0 - v);
                }
                list.push([k as u32, (u * 65535.0) as u32 | ((v * 65535.0) as u32) << 16, (long * (0.7 + 0.6 * dice())).to_bits()]);
            }
        }
        // In random order, so that any number of them is spread evenly.
        let shuffle = |v: &mut Vec<[u32; 3]>| {
            let mut s = 99u64;
            for i in (1..v.len()).rev() {
                s = s.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
                v.swap(i, (s >> 33) as usize % (i + 1));
            }
        };
        shuffle(&mut face);
        shuffle(&mut body);
        let counts = (face.len() as u32, body.len() as u32);
        face.append(&mut body);
        face.push([0; 3]);
        self.down = Some(Down { buffer: self.gpu.fixed(&face), face: counts.0, body: counts.1 });
    }
    /// Roots, how many on the face, and how many on the body.
    pub fn fine_hair(&self) -> (u64, u32, u32) {
        self.down.as_ref().map_or((0, 0, 0), |d| (d.buffer.at, d.face, d.body))
    }
    /// `pose` comes from the rig, or from the game. The clothes make the same steps, so they fit the body as it is drawn.
    pub fn step(&mut self, pose: Pose, wind: [f32; 3]) {
        self.sway_was = self.sway.clone();
        self.model_was = self.pose.model;
        self.bones_was = std::mem::replace(&mut self.pose, pose).bones;
        self.sway.step(&self.style, &self.pose);
        let ahead = self.watch.map_or(Vec3::NEG_Z, |d| face::from_head(&self.pose.model, &self.pose.bones, d));
        self.mind.step(self.pose.steps as f32 / 60.0, self.c.pick(Pick::Mood), &self.feel, ahead);
        let p = self.pose.clone();
        self.clothe(&p, wind);
    }
    /// Has been drawn. Until the next step, nothing moves.
    pub fn rest(&mut self) {
        self.bones_was.clone_from(&self.pose.bones);
        self.model_was = self.pose.model;
        self.sway_was = self.sway.clone();
        self.mind.was = self.mind.now;
    }
    fn clothe(&mut self, pose: &Pose, wind: [f32; 3]) {
        if !self.parts.iter().any(|p| p.sim.is_some()) {
            return;
        }
        let f = self.look.frame(&pose.records, pose.blend, wind);
        let (torn, version) = (f[2] > 0.0, f[3]);
        for (i, p) in self.parts.iter().enumerate() {
            if let Some((_, at)) = p.sim {
                let out = &mut self.pieces[i + 1].next;
                out.clear();
                out.extend_from_slice(&f[at..at + p.g.verts.len() / 6 * 8]);
                // Thin sleeves end in a few points that flutter on their own. Nobody sees the cloth that would hold them.
                for _ in 0..3 {
                    let to: Vec<Vec3> = p.g.sleeves.iter().map(|(_, n)| n.iter().map(|j| Vec3::from_slice(&out[*j as usize * 8..])).sum::<Vec3>() / n.len() as f32).collect();
                    for ((own, _), to) in p.g.sleeves.iter().zip(to) {
                        let at = Vec3::from_slice(&out[own[0] as usize * 8..]).lerp(to, 0.5);
                        own.iter().for_each(|i| out[*i as usize * 8..][..3].copy_from_slice(&at.to_array()));
                    }
                }
                // Cloth that is caught between arm and chest has nowhere to go. There, and where it lies on the shoulders, it
                // goes along with the skin instead.
                for (i, much, at, n) in &p.worn {
                    let k = *i as usize;
                    let (b, s) = (&p.g.bones[k], shares(&p.g.bones[k]));
                    let (mut to, mut nrm) = (Vec3::ZERO, Vec3::ZERO);
                    for j in 0..4 {
                        let m = &pose.bones[b[j] as usize * 12..][..12];
                        let row = |v: Vec3, w: f32| vec3(m[0] * v.x + m[1] * v.y + m[2] * v.z + m[3] * w, m[4] * v.x + m[5] * v.y + m[6] * v.z + m[7] * w, m[8] * v.x + m[9] * v.y + m[10] * v.z + m[11] * w);
                        to += row(*at, 1.0) * s[j];
                        nrm += row(*n, 0.0) * s[j];
                    }
                    let o = &mut out[k * 8..][..8];
                    let (at, n) = (Vec3::from_slice(o).lerp(to, *much), Vec3::from_slice(&o[3..]).lerp(nrm.normalize_or_zero(), *much).normalize_or_zero());
                    o[..3].copy_from_slice(&at.to_array());
                    o[3..6].copy_from_slice(&n.to_array());
                }
                if !p.drift.is_empty() {
                    let m: Vec<Mat3> = pose.bones.chunks_exact(12).map(|b| Mat3::from_cols_array(&[b[0], b[4], b[8], b[1], b[5], b[9], b[2], b[6], b[10]])).collect();
                    out.chunks_exact_mut(8).zip(&p.drift).zip(&p.g.bones).for_each(|((o, d), b)| {
                        let s = shares(b);
                        let moved: Vec3 = (0..4).map(|k| m[b[k] as usize] * *d * s[k]).sum();
                        (0..3).for_each(|k| o[k] += moved[k]);
                    });
                }
            }
        }
        if version != self.version {
            self.version = version;
            for (i, p) in self.parts.iter().enumerate() {
                if let Some((k, _)) = p.sim.filter(|_| p.g.seen.is_none()) {
                    let mut t = self.look.triangles(k, false, p.g.tris.len());
                    t.extend(self.look.triangles(k, true, p.g.tris.len()));
                    let tuck = self.pieces[i + 1].mesh.tuck;
                    if p.g.slot == Slot::Top && tuck > -9.0 {
                        t = t.chunks_exact(3).filter(|t| t.iter().any(|i| p.g.verts[*i as usize * 6 + 1] > tuck || on_arm(&p.g.bones[*i as usize]) > 0.3)).flatten().copied().collect();
                    }
                    self.pieces[i + 1].set_index(&self.gpu, &t);
                }
            }
        }
        if torn != self.torn {
            self.torn = torn;
            self.cover();
        }
    }
    pub fn rip(&mut self, slide: bool, side: f32, size: f32) -> u32 {
        if self.c.can_rip() && self.parts.iter().any(|p| p.sim.is_some()) {
            self.look.rip(slide, side, size)
        } else {
            0
        }
    }
    /// Sliding wears trousers through, and a hard landing splits a knee. Returns the threads that broke.
    pub fn strain(&mut self, sliding: bool, landed: f32, dt: f32) -> u32 {
        let mut n = 0;
        self.slid = if sliding { self.slid + dt } else { 0.0 };
        if self.slid > 0.33 {
            self.slid -= 0.33;
            n += self.rip(true, 0.0, 0.022);
        }
        if landed > 7.5 {
            n += self.rip(false, 0.0, (0.022 + (landed - 7.5) * 0.0015).min(0.035));
        }
        n
    }
    /// Back to how the character was made, ripped knees included.
    pub fn freshen(&mut self) {
        if !self.parts.iter().any(|p| p.sim.is_some()) {
            return;
        }
        self.look.freshen();
        if self.c.pick(Pick::Rips) == "knees" && self.c.can_rip() {
            self.look.rip(false, 1.0, 0.030);
            self.look.rip(false, -1.0, 0.024);
        }
    }
    /// Colors of the tone, hair, and so on, as light.
    pub fn tan(&self) -> [f32; 3] {
        let c = self.c.dye(Dye::Skin);
        if c == [0xe1, 0xaa, 0x90] {
            return [1.0; 3]; // The painted skin's own color.
        }
        let l = light(c);
        [l[0] * 0.62 / 0.47, l[1] * 0.62 / 0.255, l[2] * 0.62 / 0.175]
    }
}
fn base_behind(c: &Character, over: bool) -> f32 {
    if c.is_skirt() {
        0.115
    } else if over {
        0.085
    } else {
        0.0
    }
}
fn new_rig(body: &Body, shape: &Shape, height: f32, sole: f32) -> Rig {
    let clips: Vec<Clip> = body.clips.iter().map(|c| Clip { time: c.0, speed: c.1, rot: c.2.clone(), hips: c.3.clone(), down: c.4.clone() }).collect();
    Rig::new(&shape.joints(), &body.soles, &clips, height, sole)
}
/// The skeleton alone, with where its joints and soles are.
#[cfg(test)]
pub fn bare_rig(lib: &Library, c: &Character) -> Result<(Rig, Vec<f32>, Vec<f32>), String> {
    let body = lib.body(c.pick(Pick::Body))?;
    let shape = Shape::new(c, &body.joints, body.eyes.map(|e| vec3(e[0], e[1], e[2])));
    Ok((new_rig(&body, &shape, 1.0, 0.0), shape.joints(), body.soles.clone()))
}
fn rest_of_body(b: &Body, s: &Shape) -> Vec<Rest> {
    (0..b.color.len())
        .into_par_iter()
        .map(|i| {
            let (at, n, k) = (Vec3::from_slice(&b.at[i * 4..]), b.normal[i], b.bones[i]);
            let (bone, share) = ([k[0], k[1], k[2], k[3]], [k[4], k[5], k[6], k[7]]);
            Rest { at: at.into(), arm: b.at[i * 4 + 3], info: [b.at[i * 4 + 3], -9.0, 0.0, 0.0], dye: b.color[i], marks: b.marks[i], bone, share, shaped: bend(s, at, &k).into(), nrm: s.bend_normal(at, n, bone, shares(&k)).into() }
        })
        .collect()
}
/// How much of a point moves with the arms.
fn on_arm(k: &[u8; 8]) -> f32 {
    (0..4).filter(|i| matches!(k[*i], 7..=9 | 11..=13)).map(|i| k[i + 4] as f32 / 255.0).sum()
}
fn rest_of(g: &Garment, s: &Shape) -> Vec<Rest> {
    (0..g.bones.len())
        .into_par_iter()
        .map(|i| {
            let (v, k) = (&g.verts[i * 6..i * 6 + 6], g.bones[i]);
            let at = Vec3::from_slice(v);
            let (bone, share) = ([k[0], k[1], k[2], k[3]], [k[4], k[5], k[6], k[7]]);
            Rest { at: at.into(), arm: if g.tex.is_some() && g.slot == Slot::Top { v[5] } else { 0.0 }, info: [v[3], v[4], v[5], on_arm(&k)], dye: 0, marks: 0, bone, share, shaped: bend(s, at, &k).into(), nrm: s.bend_normal(at, g.normals[i], bone, shares(&k)).into() }
        })
        .collect()
}
/// Evens out part of a surface. `much` is how much each point takes part, from 0 to 1, sideways and in height.
fn even(at: &mut [f32], wide: usize, tris: &[u32], much: &[[f32; 2]], rounds: usize) {
    let mut next = vec![vec![]; much.len()];
    for t in tris.chunks_exact(3) {
        for (a, b) in [(t[0], t[1]), (t[1], t[2]), (t[2], t[0])] {
            next[a as usize].push(b as usize);
            next[b as usize].push(a as usize);
        }
    }
    for _ in 0..rounds {
        let was = at.to_vec();
        for (i, m) in much.iter().enumerate().filter(|(i, m)| m[0] > 0.0 && !next[*i].is_empty()) {
            for a in 0..3 {
                let mean = next[i].iter().map(|j| was[j * wide + a]).sum::<f32>() / next[i].len() as f32;
                at[i * wide + a] += (mean - was[i * wide + a]) * m[(a == 1) as usize];
            }
        }
    }
}
/// The places on the sleeves of a simulated top: the points that share each, and a point of every neighbour. At
/// an open edge only the neighbours along the edge count, so evening it out never shortens the sleeve.
fn sleeves_of(points: &[Vec3], tris: &[u32], bones: &[[u8; 8]]) -> Vec<(Vec<u32>, Vec<u32>)> {
    let mut first = HashMap::new();
    let same: Vec<u32> = points.iter().enumerate().map(|(i, p)| *first.entry(p.to_array().map(|x| (x * 2e4).round() as i32)).or_insert(i as u32)).collect();
    let mut edges: HashMap<(u32, u32), u32> = HashMap::new();
    for t in tris.chunks_exact(3) {
        for (a, b) in [(t[0], t[1]), (t[1], t[2]), (t[2], t[0])] {
            let (a, b) = (same[a as usize], same[b as usize]);
            *edges.entry((a.min(b), a.max(b))).or_default() += 1;
        }
    }
    let mut next = vec![(vec![], vec![]); points.len()];
    for ((a, b), n) in &edges {
        for (a, b) in [(*a, *b), (*b, *a)] {
            let l = &mut next[a as usize];
            if *n == 1 { l.1.push(b) } else { l.0.push(b) }
        }
    }
    let mut out = vec![(vec![], vec![]); points.len()];
    for (i, s) in same.iter().enumerate() {
        out[*s as usize].0.push(i as u32);
    }
    for (i, (inner, edge)) in next.into_iter().enumerate() {
        out[i].1 = if edge.len() > 1 { edge } else { inner };
    }
    // Only near the open end. At the shoulder cloth lies on the skin and has to stay there.
    let arm = |i: usize| on_arm(&bones[i]) > 0.15;
    let low = (0..points.len()).filter(|i| arm(*i)).map(|i| points[i].y).fold(f32::MAX, f32::min);
    out.retain(|(own, next)| !own.is_empty() && !next.is_empty() && arm(own[0] as usize) && points[own[0] as usize].y < low + 0.13);
    out
}
/// Takes out folds where cloth had tangled when it was first hung: the hem of skirts, and sleeves beside the chest.
fn untangle(name: &str, at: &mut [f32], sewn: &[Vec3], tris: &[u32], bones: &[[u8; 8]]) {
    let low = at.chunks_exact(3).map(|p| p[1]).fold(f32::MAX, f32::min);
    let much: Vec<[f32; 2]> = match name {
        // Edges keep their height, or the hem would creep upwards.
        "midi" | "skirt" | "mini" => at.chunks_exact(3).map(|p| ((low + 0.22 - p[1]) / 0.10).clamp(0.0, 1.0)).map(|k| [k * 0.6, k * 0.15]).collect(),
        "oversized" | "tee" | "crop" => bones.iter().map(|k| ((on_arm(k) - 0.15) * 3.0).clamp(0.0, 1.0)).map(|k| [k * 0.6, k * 0.3]).collect(),
        _ => return,
    };
    // Back to how it was sewn there, which has no folds at all. The midi skirt keeps its own.
    if name != "midi" {
        for (i, m) in much.iter().enumerate() {
            let p = Vec3::from_slice(&at[i * 3..]).lerp(sewn[i], (m[0] / 0.6).min(1.0));
            at[i * 3..i * 3 + 3].copy_from_slice(&p.to_array());
        }
    }
    even(at, 3, tris, &much, if name == "midi" { 80 } else { 4 });
}
/// A skull does not bend. Hair, brows, and lashes follow the head alone, so the skin they grow on has to as well.
fn stiffen_skull(b: &mut Body) {
    let up = b.eyes[0][1];
    for (at, k) in b.at.chunks_exact(4).zip(&mut b.bones) {
        // The jaw is part of it in front, and behind it ends above the neck.
        let back = ((at[2] + 0.03) / 0.07).clamp(0.0, 1.0);
        let (lo, hi) = (-0.125 + 0.065 * back, -0.070 + 0.065 * back);
        let t = ((at[1] - up - lo) / (hi - lo)).clamp(0.0, 1.0);
        let stiff = t * t * (3.0 - 2.0 * t);
        if stiff == 0.0 || !(0..4).any(|i| k[i] == 5) {
            continue;
        }
        let head: f32 = (0..4).filter(|i| k[*i] == 5).map(|i| k[i + 4] as f32).sum();
        let keep = (255.0 - head.max(255.0 * stiff)) / (255.0 - head).max(1.0);
        let mut rest = 0;
        for i in 0..4 {
            if k[i] != 5 {
                k[i + 4] = (k[i + 4] as f32 * keep) as u8;
                rest += k[i + 4] as u32;
            }
        }
        let first = (0..4).find(|i| k[*i] == 5).unwrap();
        for i in 0..4 {
            if k[i] == 5 {
                k[i + 4] = 0;
            }
        }
        k[first + 4] = 255 - rest as u8;
    }
}
/// The back of the neck was painted with the hair of whoever it was taken from. It gets the color of the skin below it,
/// and is marked as scalp instead.
fn clean_nape(b: &mut Body) {
    let up = b.eyes[0][1];
    let part = |b: &Body, i: usize, lo: f32, hi: f32| { let p = &b.at[i * 4..]; b.color[i] >> 24 == 0 && p[2] > 0.035 && p[1] > up + lo && p[1] < up + hi };
    let bright = |c: [u8; 4]| c[0] as f32 * 0.3 + c[1] as f32 * 0.6 + c[2] as f32 * 0.1;
    let (mut sum, mut n) = ([0.0f32; 3], 0.0f32);
    for i in (0..b.color.len()).filter(|i| part(b, *i, -0.085, -0.055)) {
        let c = b.color[i].to_le_bytes();
        (0..3).for_each(|k| sum[k] += c[k] as f32);
        n += 1.0;
    }
    let skin = sum.map(|x| x / n.max(1.0));
    let usual = bright([skin[0] as u8, skin[1] as u8, skin[2] as u8, 0]);
    for i in 0..b.color.len() {
        if part(b, i, -0.075, 0.03) {
            let c = b.color[i].to_le_bytes();
            let dark = ((0.92 - bright(c) / usual) / 0.25).clamp(0.0, 1.0);
            let mix = |k: usize| (c[k] as f32 + (skin[k] - c[k] as f32) * dark) as u8;
            b.color[i] = u32::from_le_bytes([mix(0), mix(1), mix(2), 0]);
            let mut m = b.marks[i].to_le_bytes();
            m[2] = m[2].max((dark * 255.0) as u8);
            b.marks[i] = u32::from_le_bytes(m);
        }
    }
}
/// The body comes with teeth and gums in one piece and one color. Teeth stand in an arch.
fn color_teeth(b: &mut Body, off: f32) {
    const ARCH: [[f32; 2]; 7] = [[0.0, -0.0685], [0.006, -0.0675], [0.011, -0.0650], [0.0155, -0.0585], [0.019, -0.050], [0.022, -0.040], [0.0235, -0.028]];
    for i in 0..b.color.len() {
        if b.color[i] >> 24 != 3 {
            continue;
        }
        let (p, y) = (glam::vec2(b.at[i * 4].abs(), b.at[i * 4 + 2] + off), b.at[i * 4 + 1] - b.eyes[0][1] + off * 1.3);
        let far = ARCH.windows(2).map(|w| (glam::Vec2::from(w[0]), glam::Vec2::from(w[1]))).map(|(a, c)| p.distance(a.lerp(c, ((p - a).dot(c - a) / (c - a).length_squared()).clamp(0.0, 1.0)))).fold(1.0, f32::min);
        let gum = -0.0575 + 0.10 * (p.y + 0.0685); // Gums are higher towards the back.
        // The tongue faces outwards from inside the arch.
        let out = glam::vec2(p.x * 0.8, p.y + 0.045).normalize_or_zero();
        let n = b.normal[i];
        let inside = (1..7).any(|k| { let (a, c) = (glam::Vec2::from(ARCH[k - 1]), glam::Vec2::from(ARCH[k])); let t = (p - a).dot(c - a) / (c - a).length_squared(); (0.0..=1.0).contains(&t) && (c - a).perp_dot(p - a) > 0.0010 * (c - a).length() });
        let tongue = inside && glam::vec2(n.x * b.at[i * 4].signum(), n.z).dot(out) > 0.1;
        b.color[i] = if !tongue && far < 0.0042 && y < gum && y > -0.0715 { face::TOOTH } else { face::GUM };
    }
}
/// Lashes along the edges of the lids, in place of the few in the model, which stood off the skin. The edge is where
/// the eye stops being what is seen first from the front.
fn grow_lashes(b: &mut Body, woman: bool) -> ([[Vec<Vec3>; 2]; 2], Vec<Option<(usize, bool)>>) {
    let mut rims: [[Vec<Vec3>; 2]; 2] = Default::default();
    let mut lids = vec![None; b.brows];
    let h = &mut b.face;
    let mut dice = 7u32;
    let mut any = || {
        dice ^= dice << 13;
        dice ^= dice >> 17;
        dice ^= dice << 5;
        dice as f32 / u32::MAX as f32
    };
    let mut new: Vec<f32> = vec![];
    for (k, e) in b.eyes.into_iter().enumerate() {
        let near: Vec<([Vec3; 3], bool)> = b
            .tris
            .chunks_exact(3)
            .map(|t| (t, [0, 1, 2].map(|k| Vec3::from_slice(&b.at[t[k] as usize * 4..]))))
            .filter(|(_, p)| p.iter().any(|p| (p.x - e[0]).abs() < 0.026 && (p.y - e[1]).abs() < 0.022 && p.z < e[2] + 0.004))
            .map(|(t, p)| (p, b.color[t[0] as usize] >> 24 == 0))
            .collect();
        // The first thing seen from the front at a place: how deep it is, and whether it is skin.
        let first = |x: f32, y: f32| {
            let mut best: Option<(f32, bool)> = None;
            for (p, skin) in &near {
                let (a, c, d) = (p[1].truncate() - p[0].truncate(), p[2].truncate() - p[0].truncate(), glam::vec2(x, y) - p[0].truncate());
                let k = a.perp_dot(c);
                let (u, v) = (d.perp_dot(c) / k, a.perp_dot(d) / k);
                if k.abs() > 1e-12 && u >= 0.0 && v >= 0.0 && u + v <= 1.0 {
                    let z = p[0].z + u * (p[1].z - p[0].z) + v * (p[2].z - p[0].z);
                    if best.is_none_or(|b| z < b.0) {
                        best = Some((z, *skin));
                    }
                }
            }
            best
        };
        for up in [1.0f32, -1.0] {
            let mut rim: Vec<Vec3> = vec![];
            for i in 0..61 {
                let x = e[0] + (i as f32 / 60.0 - 0.5) * 0.040;
                let eye = (0..30).map(|k| e[1] + up * (k as f32 * 0.0005 - 0.005)).filter(|y| first(x, *y).is_some_and(|f| !f.1)).last();
                if let Some(mut y) = eye {
                    for _ in 0..12 {
                        if first(x, y).is_some_and(|f| f.1) {
                            break;
                        }
                        y += up * 0.0001;
                    }
                    if let Some((z, _)) = first(x, y) {
                        rim.push(vec3(x, y, z));
                    }
                }
            }
            if rim.len() < 8 {
                continue;
            }
            for _ in 0..3 {
                let was = rim.clone();
                (1..rim.len() - 1).for_each(|i| rim[i] = (was[i - 1] + was[i] * 2.0 + was[i + 1]) / 4.0);
            }
            rims[k][(up < 0.0) as usize] = rim.clone();
            let n = if up > 0.0 { 110 } else { 60 };
            lids.extend((0..n).map(|_| Some((k, up > 0.0))));
            let (from, to) = (rim[0].x, rim[rim.len() - 1].x);
            for i in 0..n {
                let f = ((i as f32 + any()) / n as f32).clamp(0.0, 0.999) * (rim.len() - 1) as f32;
                let root = rim[f as usize].lerp(rim[f as usize + 1], f.fract());
                let side = (root.x - (from + to) * 0.5) / ((to - from) * 0.5); // From -1 to 1 across the eye.
                let outer = side * e[0].signum();
                let long = (if up > 0.0 { 0.0070 } else { 0.0036 }) * if woman { 1.15 } else { 0.72 } * (0.75 + 0.3 * outer) * (1.0 - 0.45 * side.abs().powi(6)) * (0.75 + 0.4 * any());
                let fan = side * 0.55 + (any() - 0.5) * 0.25;
                for k in 0..h.points {
                    let t = k as f32 / (h.points - 1) as f32;
                    let rise = if up > 0.0 { -0.12 * t + 0.72 * t * t } else { -0.55 * t + 0.12 * t * t };
                    new.extend((root + vec3(fan * t, rise, -0.80 * t - 0.02) * long).to_array());
                }
            }
        }
    }
    h.at.truncate(b.brows * h.points * 3);
    h.at.extend(new);
    h.guides = h.at.len() / 3 / h.points;
    h.bury.resize(h.at.len() / 3, 0.0);
    (rims, lids)
}
/// Her base layer is the fitted tank, see `Character::worn`, and plain shorts, which are drawn on the body, see
/// `layer_edge` in common.glsl. What they cover is as smooth as fitted cloth would be.
fn plain_layer(b: &mut Body) {
    let n = b.color.len();
    let old = |i: u32| b.color[i as usize] >> 24 == 4;
    b.tris = b.tris.chunks_exact(3).filter(|t| !t.iter().all(|i| old(*i) && b.at[*i as usize * 4 + 1] < 0.15)).flatten().copied().collect();
    // Points in the same place move together.
    let mut first = HashMap::new();
    let same: Vec<u32> = (0..n).map(|i| *first.entry([0, 1, 2].map(|a| (b.at[i * 4 + a] * 2e4).round() as i32)).or_insert(i as u32)).collect();
    let tris: Vec<u32> = b.tris.iter().map(|i| same[*i as usize]).collect();
    let much: Vec<[f32; 2]> = (0..n)
        .map(|i| {
            let (y, arm) = (b.at[i * 4 + 1], b.at[i * 4 + 3]);
            let up = |a: f32, b: f32| ((y - a) / (b - a)).clamp(0.0, 1.0);
            [0.6 * up(-0.20, -0.16) * up(0.125, 0.09) * (arm < 0.3) as u32 as f32; 2]
        })
        .collect();
    even(&mut b.at, 4, &tris, &much, 60);
    let points: Vec<Vec3> = b.at.chunks_exact(4).map(Vec3::from_slice).collect();
    let fresh = point_normals(&points, &tris);
    for i in 0..n {
        let k = same[i] as usize;
        for a in 0..3 {
            b.at[i * 4 + a] = points[k][a];
        }
        if much[k][0] > 0.02 {
            b.normal[i] = fresh[k];
        }
    }
}
/// Where a top goes along with the skin: in the armpits, down short sleeves, and on the shoulders.
fn worn_of(g: &Garment, s: &Shape) -> Vec<(u32, f32, Vec3, Vec3)> {
    if g.slot != Slot::Top {
        return vec![];
    }
    let arm = s.rest_joint(7);
    let smooth = |a: f32, b: f32, x: f32| { let t = ((x - a) / (b - a)).clamp(0.0, 1.0); t * t * (3.0 - 2.0 * t) };
    (0..g.bones.len() as u32)
        .filter_map(|i| {
            let (v, b) = (Vec3::from_slice(&g.verts[i as usize * 6..]), &g.bones[i as usize]);
            let (x, y) = (v.x.abs() - arm.x.abs(), v.y - arm.y);
            let pit = smooth(0.135, 0.050, vec3(x + 0.015, y + 0.105, (v.z - arm.z) * 0.6).length());
            let sleeve = 0.97 * smooth(0.15, 0.55, on_arm(b)) * smooth(-0.27, -0.16, y);
            let shoulder = 0.85 * smooth(-0.075, -0.015, y);
            let much = pit.max(sleeve).max(shoulder);
            // Muscles swell a little when they bend.
            let out = g.normals[i as usize] * 0.007 * smooth(0.0, 0.4, on_arm(b)).max(smooth(-0.10, -0.03, y) * smooth(0.075, 0.115, v.x.abs()));
            (much > 0.01).then(|| (i, much, bend(s, v, b) + out, g.normals[i as usize]))
        })
        .collect()
}
/// What the simulation needs to know of a garment: where it is sewn, what is held, and how it hangs at rest.
fn hang(g: &Garment, s: &Shape) -> Vec<f32> {
    (0..g.bones.len())
        .into_par_iter()
        .flat_map_iter(|i| {
            let v = &g.verts[i * 6..i * 6 + 6];
            // A waistband or a collar stays where it was sewn. So does a hood, which is marked by a negative value.
            let held = if g.tex.is_some() {
                v[5] > 0.5
            } else if g.slot == Slot::Bottom {
                v[5] < 0.006
            } else {
                v[5] < 0.012 || v[3] < 0.0
            };
            let (a, d) = (bend(s, Vec3::from_slice(v), &g.bones[i]), bend(s, Vec3::from_slice(&g.drape[i * 3..]), &g.bones[i]));
            [a.x, a.y, a.z, held as u32 as f32, d.x, d.y, d.z]
        })
        .collect()
}
/// The coarse skin cloth rests on. Shoes are thicker than feet, and trousers fall over them.
fn skin_of(b: &Body, s: &Shape, shod: bool) -> Vec<f32> {
    let at: Vec<Vec3> = b.skin.chunks_exact(4).zip(&b.skin_bones).map(|(p, k)| bend(s, Vec3::from_slice(p), k)).collect();
    let n = if shod { point_normals(&at, &b.skin_tris) } else { vec![Vec3::ZERO; at.len()] };
    (0..at.len())
        .flat_map(|i| {
            let p = at[i] + n[i] * 0.017 * ((-0.70 - b.skin[i * 4 + 1]) / 0.08).clamp(0.0, 1.0);
            [p.x, p.y, p.z, b.skin[i * 4 + 3]]
        })
        .collect()
}
/// Tops are worn over trousers, which make the hips this much wider.
fn room_for(c: &Character, worn: &[Arc<Garment>]) -> f32 {
    match worn.iter().find(|g| g.slot == Slot::Bottom && g.moving) {
        Some(g) if !c.tucked() => match g.name.as_str() {
            "slim" | "track" => 0.009,
            "jeans" | "trousers" => 0.012,
            "wide" => 0.014,
            "skirt" => 0.016,
            "baggy" => 0.030,
            "cargo" => 0.028,
            _ => 0.018,
        },
        _ => 0.0,
    }
}
/// Guides cut to a share of their length, and bent with the head.
fn cut_guides(h: &Hair, s: &Shape, c: &Character) -> Vec<[f32; 4]> {
    let long = if matches!(c.pick(Pick::Hair), "bun") { 1.0 } else { c.get(Dial::HairLength) };
    let all = guides_of(h, s);
    if long > 0.999 {
        return all;
    }
    all.par_chunks_exact(h.points)
        .flat_map_iter(|g| {
            (0..g.len()).map(move |k| {
                let t = k as f32 * long;
                let (i, f) = (t as usize, t.fract());
                let (a, b) = (g[i], g[(i + 1).min(g.len() - 1)]);
                [0, 1, 2, 3].map(|j| a[j] + (b[j] - a[j]) * f)
            })
        })
        .collect()
}
fn guides_of(h: &Hair, s: &Shape) -> Vec<[f32; 4]> {
    h.at.par_chunks_exact(3)
        .zip(&h.bury)
        .map(|(p, b)| {
            let p = Vec3::from_slice(p);
            let head = ((p.y - 0.52) / 0.08).clamp(0.0, 1.0);
            let q = s.bend(p, [5, 3, 0, 0], [head, 1.0 - head, 0.0, 0.0]);
            [q.x, q.y, q.z, *b]
        })
        .collect()
}
fn moods_of(gpu: &G, b: &Body, rest: &[Rest], s: &Shape) -> [Buffer; 3] {
    let m = b.moods.as_ref().unwrap();
    let (body, hairs) = m.fit(b, rest, s);
    let mut which = vec![u32::MAX; rest.len()];
    m.points.iter().enumerate().for_each(|(k, i)| which[*i as usize] = k as u32);
    [gpu.fixed(&which), gpu.fixed(&body), gpu.fixed(&hairs)]
}
fn skull_of(b: &Body, s: &Shape) -> [[f32; 3]; 2] {
    let c = vec3(0.0, b.eyes[0][1] + 0.018, 0.012);
    let at = |p| s.bend(p, [5, 0, 0, 0], [1.0, 0.0, 0.0, 0.0]);
    let (m, side, top, back) = (at(c), at(c + Vec3::X * 0.083), at(c + Vec3::Y * 0.110), at(c + Vec3::Z * 0.102));
    [[0.0, m.y, m.z], [side.x - m.x, top.y - m.y, back.z - m.z]]
}
