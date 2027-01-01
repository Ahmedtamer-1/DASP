//! Draws a frame: points are moved on the card, drawn into a few pictures, lit in one of three ways, and finished.
use crate::{
    character::{dyed, light, Dial, Dye, Pick},
    person::{Hero, FACE_STYLE},
    ui::Quad,
    vk::{Accel, Buffer, Filter, Gpu, Image, Slot, Swap, FRAMES, G},
};
use ash::vk;
use glam::{vec3, Mat4, Vec3};
use std::{collections::HashMap, rc::Rc, sync::Arc};

pub const BODY: u8 = 1;
pub const CLOTH: u8 = 2;
pub const MANE: u8 = 4;
pub const THINGS: u8 = 8;
/// Rays do not meet it.
pub const NEVER: u8 = 0;

/// The same as `Mesh` in common.glsl.
#[repr(C)]
#[derive(Clone, Copy, bytemuck::Pod, bytemuck::Zeroable)]
pub struct MeshData {
    pub rest: u64,
    pub live: u64,
    pub was: u64,
    pub index: u64,
    pub model: [f32; 16],
    pub model_was: [f32; 16],
    pub tint: [f32; 3],
    pub mode: i32,
    pub accent: [f32; 3],
    pub cut: i32,
    pub stuff: i32,
    pub art: i32,
    pub tex: i32,
    pub creases: i32,
    pub tuck: f32,
    pub pull: f32,
    pub behind: f32,
    pub sheer: f32,
    pub glow: [f32; 3],
    pub metal: f32,
    pub rough: f32,
    pub flags: i32,
    pub spare: [f32; 2],
}
pub fn still_mesh() -> MeshData {
    let one = Mat4::IDENTITY.to_cols_array();
    MeshData { model: one, model_was: one, tuck: -9.0, rough: 0.8, ..bytemuck::Zeroable::zeroed() }
}
#[repr(C)]
#[derive(Clone, Copy, bytemuck::Pod, bytemuck::Zeroable, Default)]
pub struct Lamp {
    pub dir: [f32; 3],
    pub size: f32,
    pub color: [f32; 3],
    pub tall: f32,
}
#[repr(C)]
#[derive(Clone, Copy, bytemuck::Pod, bytemuck::Zeroable)]
struct FrameData {
    meshes: u64,
    guides: u64,
    brows: u64,
    roots: u64,
    body: u64,
    body_was: u64,
    body_index: u64,
    body_rest: u64,
    moody: u64,
    moods: u64,
    hair_moods: u64,
    vp: [f32; 16],
    vp_flat: [f32; 16],
    vp_was: [f32; 16],
    inv: [f32; 16],
    light_vp: [f32; 16],
    model: [f32; 16],
    model_was: [f32; 16],
    bones: [[f32; 4]; 66],
    bones_was: [[f32; 4]; 66],
    eye: [f32; 3],
    time: f32,
    eye_was: [f32; 3],
    pixel: f32,
    lamps: [Lamp; 3],
    up: [f32; 3],
    exposure: f32,
    down: [f32; 3],
    fog: f32,
    back: [f32; 3],
    scene: i32,
    size: [i32; 2],
    count: u32,
    samples: u32,
    jitter: [f32; 2],
    lights: i32,
    frame_slot: i32,
    tan: [f32; 3],
    freckles: f32,
    lip_tint: [f32; 3],
    moles: f32,
    iris: [f32; 3],
    blush: f32,
    hair_tint: [f32; 3],
    scar: f32,
    eyes: [[f32; 4]; 2],
    gaze: [f32; 2],
    scalp: f32,
    stubble: f32,
    brow: f32,
    pores: f32,
    age: f32,
    oil: f32,
    shade_tint: [f32; 3],
    shade_amount: f32,
    liner: f32,
    gloss: f32,
    flush: f32,
    veins: f32,
    sway: [[f32; 3]; 2],
    sway_was: [[f32; 3]; 2],
    skull: [[f32; 3]; 2],
    spin: f32,
    spin_was: f32,
    still: f32,
    grain: f32,
    skin_tex: i32,
    shadow_tex: i32,
    floor_y: f32,
    glare: f32,
    mood: [f32; 16],
    mood_was: [f32; 16],
}
#[repr(C)]
#[derive(Clone, Copy, bytemuck::Pod, bytemuck::Zeroable, Default)]
struct Push {
    frame: u64,
    i: [u32; 4],
    v: [f32; 4],
    w: [f32; 4],
    p: u64,
    q: u64,
    r: u64,
}

/// One mesh on the card.
pub struct Piece {
    rest: Buffer,
    live: [Buffer; 2],
    index: Buffer,
    pub tris: u32,
    pub count: u32,
    posed: bool,
    sim: bool,
    up: [Option<Buffer>; FRAMES],
    /// What the simulation made of it, 8 numbers a point.
    pub next: Vec<f32>,
    pub mesh: MeshData,
    pub mask: u8,
    pub hidden: bool,
    pub keep: Vec<Rc<Image>>,
    accel: Option<Accel>,
    usage: vk::BufferUsageFlags,
    fine: Option<Fine>,
}
/// How the triangles of a garment are split: a new point on every edge, and the neighbours that shape it.
pub struct Seams {
    edges: HashMap<(u32, u32), u32>,
    links: Vec<[u32; 4]>, // First one for each old point, then one for each edge.
}
impl Seams {
    /// Points in the same place count as one.
    pub fn new(rest: &[[f32; 3]], index: &[u32]) -> Seams {
        let n = rest.len() as u32;
        let mut first = HashMap::new();
        let same: Vec<u32> = rest.iter().enumerate().map(|(i, r)| *first.entry(r.map(|x| (x * 1e5).round() as i32)).or_insert(i as u32)).collect();
        let key = |a: u32, b: u32| (a.min(b), a.max(b));
        let mut uses: HashMap<(u32, u32), u32> = HashMap::new();
        for t in index.chunks_exact(3) {
            for (a, b) in [(t[0], t[1]), (t[1], t[2]), (t[2], t[0])] {
                *uses.entry(key(same[a as usize], same[b as usize])).or_default() += 1;
            }
        }
        // Who follows whom along the open edges.
        let mut next: HashMap<u32, Vec<u32>> = HashMap::new();
        for (&(a, b), _) in uses.iter().filter(|(_, n)| **n == 1) {
            next.entry(a).or_default().push(b);
            next.entry(b).or_default().push(a);
        }
        let at = |i: u32| Vec3::from(rest[i as usize]);
        let beyond = |a: u32, b: u32| {
            let l = next.get(&a)?;
            let c = *l.iter().find(|c| **c != b).filter(|_| l.len() == 2)?;
            // Corners stay corners.
            ((at(a) - at(c)).normalize_or_zero().dot((at(b) - at(a)).normalize_or_zero()) > 0.5).then_some(c)
        };
        let (mut edges, mut links): (HashMap<(u32, u32), u32>, Vec<[u32; 4]>) = (HashMap::new(), vec![]);
        for t in index.chunks_exact(3) {
            for (a, b) in [(t[0], t[1]), (t[1], t[2]), (t[2], t[0])] {
                edges.entry(key(a, b)).or_insert_with(|| {
                    let (x, y) = (same[a as usize], same[b as usize]);
                    let curve = if uses[&key(x, y)] == 1 { beyond(x, y).zip(beyond(y, x)) } else { None };
                    links.push(curve.map_or([a, b, u32::MAX, u32::MAX], |(c, d)| [a, b, c, d]));
                    n + links.len() as u32 - 1
                });
            }
        }
        let ends = |i: u32| {
            let l = next.get(&same[i as usize]).filter(|l| l.len() == 2)?;
            let (p, a, b) = (at(i), at(l[0]), at(l[1]));
            ((p - a).normalize_or_zero().dot((b - p).normalize_or_zero()) > 0.5).then_some((l[0], l[1]))
        };
        let all: Vec<[u32; 4]> = (0..n).map(|i| ends(i).map_or([i, i, u32::MAX, u32::MAX], |(a, b)| [i, i, a, b])).chain(links.iter().copied()).collect();
        Seams { edges, links: all }
    }
}
/// A rounder copy of a garment. See refine.comp.
struct Fine {
    coarse: Buffer,
    links: Buffer,
    seams: Arc<Seams>,
    count: u32, // Points of the coarse garment.
}
impl Piece {
    /// Adds the rounder copy.
    pub fn refine(&mut self, g: &G, rest: &[crate::person::Rest], seams: &Arc<Seams>, seen: &[u32]) {
        let n = rest.len() as u32;
        self.count = n + seams.edges.len() as u32;
        self.live = [0, 1].map(|_| g.buffer(self.count as u64 * 32, self.usage, false));
        self.fine = Some(Fine { coarse: g.buffer(n as u64 * 32, self.usage, false), links: g.fixed(&seams.links), seams: seams.clone(), count: n });
        self.reshape(g, rest, &seams.links[n as usize..]);
        self.set_index(g, seen);
    }
    fn reshape(&mut self, g: &G, rest: &[crate::person::Rest], links: &[[u32; 4]]) {
        let mut all = rest.to_vec();
        for l in links {
            let (a, b) = (rest[l[0] as usize], rest[l[1] as usize]);
            let mid = |x: [f32; 3], y: [f32; 3]| [0, 1, 2].map(|i| (x[i] + y[i]) * 0.5);
            let info = [0, 1, 2, 3].map(|i| if (a.info[i] - b.info[i]).abs() > 1e3 { a.info[i] } else { (a.info[i] + b.info[i]) * 0.5 });
            all.push(crate::person::Rest { at: mid(a.at, b.at), shaped: mid(a.shaped, b.shaped), nrm: mid(a.nrm, b.nrm), arm: (a.arm + b.arm) * 0.5, info, ..a });
        }
        self.rest = g.fixed(&all);
    }
    /// A piece of a character, moved by its bones or by the simulation.
    pub fn new(g: &G, rest: &[u8], count: u32, index: &[u32], sim: bool, mask: u8, mesh: MeshData) -> Piece {
        let usage = g.geometry_usage();
        let live = [0, 1].map(|_| g.buffer(count as u64 * 32, usage, false));
        Piece { rest: g.fixed(rest), live, index: g.fixed(index), tris: index.len() as u32 / 3, count, posed: true, sim, up: [None, None], next: vec![], mesh, mask, hidden: false, keep: vec![], accel: None, usage, fine: None }
    }
    /// Scenery: points, normals, and texture places, eight numbers a point. `cloth` is streamed every frame.
    pub fn scenery(g: &G, points: &[f32], index: &[u32], cloth: bool, mesh: MeshData) -> Piece {
        let rest: Vec<crate::person::Rest> = points
            .chunks_exact(8)
            .map(|p| crate::person::Rest { at: [p[0], p[1], p[2]], info: [p[6], p[7], 0.0, 0.0], shaped: [p[0], p[1], p[2]], nrm: [p[3], p[4], p[5]], ..bytemuck::Zeroable::zeroed() })
            .collect();
        let live: Vec<f32> = points.chunks_exact(8).flat_map(|p| [p[0], p[1], p[2], p[3], p[4], p[5], 0.0, 0.0]).collect();
        let usage = g.geometry_usage();
        let live_on = [0, 1].map(|_| if cloth { g.buffer(live.len() as u64 * 4, usage, true) } else { g.fixed(&live) });
        Piece { rest: g.fixed(&rest), live: live_on, index: g.fixed(index), tris: index.len() as u32 / 3, count: rest.len() as u32, posed: false, sim: cloth, up: [None, None], next: live, mesh, mask: THINGS, hidden: false, keep: vec![], accel: None, usage, fine: None }
    }
    pub fn resculpt(&mut self, g: &G, rest: &[crate::person::Rest]) {
        match &self.fine {
            // The patterns stay where they were, so only the pose of fixed pieces needs the new shape.
            Some(f) => {
                let (seams, n) = (f.seams.clone(), f.count as usize);
                self.reshape(g, rest, &seams.links[n..]);
            }
            None => self.rest = g.fixed(rest),
        }
    }
    pub fn set_index(&mut self, g: &G, index: &[u32]) {
        let split: Vec<u32>;
        let mut index = index;
        if let Some(f) = &self.fine {
            let e = |a: u32, b: u32| f.seams.edges[&(a.min(b), a.max(b))];
            split = index
                .chunks_exact(3)
                .flat_map(|t| {
                    let [a, b, c] = [t[0], t[1], t[2]];
                    let (x, y, z) = (e(a, b), e(b, c), e(c, a));
                    [a, x, z, x, b, y, z, y, c, x, y, z]
                })
                .collect();
            index = &split;
        }
        self.index = g.fixed(if index.is_empty() { &[0, 0, 0] } else { index });
        self.tris = index.len() as u32 / 3;
        self.accel = None;
    }
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Light {
    Fast,
    Traced,
    Path,
}
/// A place to stand in: three lamps, what comes from everywhere, and the wall behind.
#[derive(Clone, Copy)]
pub struct Place {
    pub name: &'static str,
    lamps: [Lamp; 3],
    up: [f32; 3],
    down: [f32; 3],
    back: [f32; 3],
    floor: f32,
    exposure: f32,
}
const fn lamp(dir: [f32; 3], size: f32, tall: f32, color: [f32; 3]) -> Lamp {
    Lamp { dir, size, color, tall }
}
pub const PLACES: [Place; 5] = [
    Place { name: "Studio", lamps: [lamp([-0.55, 0.62, -0.78], 0.30, 0.30, [1.30, 1.25, 1.20]), lamp([0.90, 0.20, -0.55], 0.55, 0.70, [0.15, 0.16, 0.18]), lamp([0.60, 0.55, 0.85], 0.25, 0.60, [0.90, 0.93, 1.00])], up: [0.17, 0.176, 0.19], down: [0.10, 0.096, 0.092], back: [0.150, 0.152, 0.158], floor: 0.20, exposure: 0.86 },
    Place { name: "Soft", lamps: [lamp([-0.12, 0.42, -1.0], 0.85, 0.65, [1.20, 1.18, 1.16]), lamp([0.95, 0.10, 0.10], 0.50, 0.90, [0.30, 0.30, 0.31]), lamp([-0.95, 0.20, 0.35], 0.45, 0.90, [0.34, 0.34, 0.35])], up: [0.42, 0.43, 0.44], down: [0.28, 0.275, 0.27], back: [0.52, 0.525, 0.53], floor: 0.55, exposure: 0.92 },
    Place { name: "Rim", lamps: [lamp([0.92, 0.35, 0.62], 0.16, 0.75, [2.30, 2.32, 2.40]), lamp([-0.95, 0.30, 0.45], 0.16, 0.75, [1.55, 1.58, 1.65]), lamp([-0.30, 0.45, -0.90], 0.25, 0.25, [0.30, 0.29, 0.28])], up: [0.055, 0.057, 0.06], down: [0.030, 0.030, 0.030], back: [0.022, 0.022, 0.024], floor: 0.10, exposure: 1.15 },
    Place { name: "Golden", lamps: [lamp([0.85, 0.34, -0.55], 0.045, 0.045, [2.35, 1.50, 0.84]), lamp([-0.70, 0.40, -0.60], 0.70, 0.60, [0.17, 0.22, 0.34]), lamp([-0.55, 0.35, 0.90], 0.20, 0.50, [0.62, 0.45, 0.34])], up: [0.22, 0.24, 0.31], down: [0.20, 0.145, 0.10], back: [0.34, 0.235, 0.165], floor: 0.24, exposure: 0.95 },
    Place { name: "Night", lamps: [lamp([-0.72, 0.42, -0.62], 0.10, 0.50, [0.42, 0.62, 1.15]), lamp([0.90, 0.10, 0.40], 0.10, 0.80, [1.60, 0.52, 0.72]), lamp([0.10, 0.90, 0.30], 0.50, 0.50, [0.22, 0.26, 0.42])], up: [0.07, 0.085, 0.14], down: [0.045, 0.04, 0.06], back: [0.030, 0.034, 0.055], floor: 0.10, exposure: 1.10 },
];
impl Place {
    pub fn floor(&self) -> [f32; 3] {
        let l = self.back[0].max(0.02) * 1.15 + self.floor * 0.25;
        [l, l, l * 1.01]
    }
}

/// What one frame should show.
#[derive(Clone, Copy)]
pub struct View {
    pub vp: Mat4, // Without the shift that smooths edges.
    pub eye: Vec3,
    pub fov_scale: f32, // Height of the view at a distance of 1, halved.
    pub light: Light,
    /// A studio, or the course with its evening sky.
    pub place: Option<usize>,
    pub focus: Vec3,
    pub time: f32,
    pub flare: f32,
    /// Nothing moves, so that frames may be averaged for long.
    pub still: bool,
    /// Start over: the view jumped.
    pub cut: bool,
    pub hair: f32,
}

struct Targets {
    w: u32,
    h: u32,
    base: Image,
    normal: Image,
    more: Image,
    geo: Image,
    motion: Image,
    depth: Image,
    light: [[Image; 2]; 4], // Diffuse and shiny: fresh, smoothed over time (two in turns), smoothed over space.
    extra: [Image; 2],
    past: [Image; 2], // Depth and kind.
    hdr: Image,
    steady: [Image; 2],
    sum: Image,
    blur: Vec<Image>,
}
struct Slots {
    flat: [Slot; 6],
    light: [[Slot; 2]; 4],
    extra: [Slot; 2],
    past: [Slot; 2],
    hdr: Slot,
    steady: [Slot; 2],
    sum: Slot,
    blur: [Slot; 6],
}
struct Turn {
    cmd: vk::CommandBuffer,
    fence: vk::Fence,
    acquired: vk::Semaphore,
    frames: Buffer,
    meshes: Buffer,
    instances: Option<Buffer>,
    quads: Buffer,
    scene: Option<Accel>,
}
struct Programs {
    pose: vk::Pipeline,
    refine: vk::Pipeline,
    mane: vk::Pipeline,
    light: [vk::Pipeline; 3],
    smooth: [vk::Pipeline; 2],
    compose: vk::Pipeline,
    steady: vk::Pipeline,
    blur: [vk::Pipeline; 2],
    mesh: vk::Pipeline,
    mesh_shade: vk::Pipeline,
    strand: vk::Pipeline,
    strand_shade: vk::Pipeline,
    down: vk::Pipeline,
}
struct Mane {
    points: [Buffer; 2],
    index: Buffer,
    tris: u32,
    count: u32,
    rows: u32,
    accel: Option<Accel>,
    guides: u64,
}
const MANE_STRANDS: u32 = 1500;
const MOST_SAMPLES: usize = 8;
pub const MOST_QUADS: usize = 12000;
const MOST_MESHES: usize = 512;

pub struct Renderer {
    pub gpu: G,
    programs: Programs,
    finish: vk::Pipeline,
    ui: vk::Pipeline,
    format: vk::Format,
    slots: Slots,
    t: Option<Targets>,
    relief: Image,
    shadow: Image,
    turns: Vec<Turn>,
    done: Vec<vk::Semaphore>,
    pub swap: Option<Swap>,
    shot: Option<Image>,
    times: vk::QueryPool,
    period: f32,
    pub gpu_ms: f32,
    asked: [bool; FRAMES],
    pub count: u32,
    pub samples: u32,
    pub per_frame: u32,
    vp_was: Mat4,
    eye_was: Vec3,
    mane: Option<Mane>,
    shown: Light,
    last_quick: usize,
    pub scale: f32,
    fresh: bool,
    /// Another color behind everything, and no floor to be seen. For pictures that are cut out.
    pub backdrop: Option<[f32; 3]>,
    pub atlas: u32,
}
macro_rules! spv {
    ($n:literal) => {
        include_bytes!(concat!(env!("OUT_DIR"), "/", $n, ".spv"))
    };
}
const G_FORMATS: [vk::Format; 5] = [vk::Format::R16G16B16A16_SFLOAT, vk::Format::R16G16B16A16_SFLOAT, vk::Format::R16G16B16A16_SFLOAT, vk::Format::R16G16B16A16_SFLOAT, vk::Format::R16G16_SFLOAT];
const HDR: vk::Format = vk::Format::R16G16B16A16_SFLOAT;
const SHADE: u32 = 2048;

impl Renderer {
    pub fn new(gpu: G, format: vk::Format) -> Renderer {
        let g = &gpu;
        let light_rays: &[u8] = spv!("light.comp.rays");
        let l = |m| if g.rays.is_some() { g.compute(light_rays, m) } else { vk::Pipeline::null() };
        let programs = Programs {
            pose: g.compute(spv!("pose.comp"), 0),
            refine: g.compute(spv!("refine.comp"), 0),
            mane: g.compute(spv!("mane.comp"), 0),
            light: [g.compute(spv!("light.comp"), 0), l(1), l(2)],
            smooth: [0, 1].map(|m| g.compute(spv!("smooth.comp"), m)),
            compose: g.compute(spv!("compose.comp"), 0),
            steady: g.compute(spv!("steady.comp"), 0),
            blur: [0, 1].map(|m| g.compute(spv!("blur.comp"), m)),
            mesh: g.draw(spv!("mesh.vert"), Some(spv!("mesh.frag")), &G_FORMATS, true, false, false, 0),
            mesh_shade: g.draw(spv!("mesh.vert"), Some(spv!("mesh.frag")), &[], true, false, false, 1),
            strand: g.draw(spv!("strand.vert"), Some(spv!("strand.frag")), &G_FORMATS, true, true, false, 0),
            strand_shade: g.draw(spv!("strand.vert"), None, &[], true, true, false, 1),
            down: g.draw(spv!("down.vert"), Some(spv!("strand.frag")), &G_FORMATS, true, true, false, 0),
        };
        let slots = Slots {
            flat: [0; 6].map(|_| g.slot()),
            light: [0; 4].map(|_| [g.slot(), g.slot()]),
            extra: [g.slot(), g.slot()],
            past: [g.slot(), g.slot()],
            hdr: g.slot(),
            steady: [g.slot(), g.slot()],
            sum: g.slot(),
            blur: [0; 6].map(|_| g.slot()),
        };
        let side = 1024;
        let relief = g.image(side, side, HDR, 11, 4, g.slot(), Filter::Repeat, true);
        let make = g.compute(spv!("relief.comp"), 0);
        g.now(|c| {
            g.bind(c);
            g.dispatch(c, make, &Push { i: [relief.store, 0, 0, 0], ..Default::default() }, side / 8, side / 8, 4);
            g.barrier(c);
            g.mipmap(c, &relief);
        });
        let shadow = g.target(SHADE, SHADE, vk::Format::D32_SFLOAT, g.slot(), Filter::Nearest);
        let turns = (0..FRAMES)
            .map(|_| unsafe {
                Turn {
                    cmd: g.dev.allocate_command_buffers(&vk::CommandBufferAllocateInfo::default().command_pool(g.pool).command_buffer_count(1)).unwrap()[0],
                    fence: g.dev.create_fence(&vk::FenceCreateInfo::default().flags(vk::FenceCreateFlags::SIGNALED), None).unwrap(),
                    acquired: g.dev.create_semaphore(&Default::default(), None).unwrap(),
                    frames: g.buffer((MOST_SAMPLES * std::mem::size_of::<FrameData>()) as u64, vk::BufferUsageFlags::empty(), true),
                    meshes: g.buffer((MOST_MESHES * std::mem::size_of::<MeshData>()) as u64, vk::BufferUsageFlags::empty(), true),
                    instances: g.rays.is_some().then(|| g.buffer((MOST_MESHES * 64) as u64, vk::BufferUsageFlags::ACCELERATION_STRUCTURE_BUILD_INPUT_READ_ONLY_KHR, true)),
                    quads: g.buffer((MOST_QUADS * std::mem::size_of::<Quad>()) as u64, vk::BufferUsageFlags::empty(), true),
                    scene: None,
                }
            })
            .collect();
        let period = unsafe { g.inst.get_physical_device_properties(g.phys).limits.timestamp_period };
        let times = unsafe { g.dev.create_query_pool(&vk::QueryPoolCreateInfo::default().query_type(vk::QueryType::TIMESTAMP).query_count(2 * FRAMES as u32), None).unwrap() };
        Renderer {
            finish: g.draw(spv!("finish.vert"), Some(spv!("finish.frag")), &[format], false, false, false, 0),
            ui: g.draw(spv!("ui.vert"), Some(spv!("ui.frag")), &[format], false, true, true, 0),
            format,
            programs,
            slots,
            t: None,
            relief,
            shadow,
            turns,
            done: vec![],
            swap: None,
            shot: None,
            times,
            period,
            gpu_ms: 0.0,
            asked: [false; FRAMES],
            count: 0,
            samples: 0,
            per_frame: 1,
            vp_was: Mat4::IDENTITY,
            eye_was: Vec3::ZERO,
            mane: None,
            shown: Light::Fast,
            last_quick: 0,
            scale: 1.0,
            fresh: true,
            atlas: 0,
            backdrop: None,
            gpu,
        }
    }
    pub fn resize(&mut self, w: u32, h: u32, sync: bool) {
        self.gpu.idle();
        let old = self.swap.take();
        self.swap = Swap::new(&self.gpu, w, h, sync, old);
        if let Some(s) = &self.swap {
            while self.done.len() < s.images.len() {
                self.done.push(unsafe { self.gpu.dev.create_semaphore(&Default::default(), None).unwrap() });
            }
            if s.format != self.format {
                self.format = s.format;
                self.finish = self.gpu.draw(spv!("finish.vert"), Some(spv!("finish.frag")), &[s.format], false, false, false, 0);
                self.ui = self.gpu.draw(spv!("ui.vert"), Some(spv!("ui.frag")), &[s.format], false, true, true, 0);
            }
        }
    }
    fn targets(&mut self, w: u32, h: u32) {
        if self.t.as_ref().is_some_and(|t| t.w == w && t.h == h) {
            return;
        }
        self.gpu.idle();
        self.t = None;
        let (g, s) = (&self.gpu, &self.slots);
        let near = |f, s| g.target(w, h, f, s, Filter::Nearest);
        let soft = |f, s| g.target(w, h, f, s, Filter::Clamp);
        let pair = |s: [Slot; 2]| s.map(|s| near(HDR, s));
        self.t = Some(Targets {
            w,
            h,
            base: near(G_FORMATS[0], s.flat[0]),
            normal: near(G_FORMATS[1], s.flat[1]),
            more: near(G_FORMATS[2], s.flat[2]),
            geo: near(G_FORMATS[3], s.flat[3]),
            motion: near(G_FORMATS[4], s.flat[4]),
            depth: near(vk::Format::D32_SFLOAT, s.flat[5]),
            light: s.light.map(pair),
            extra: pair(s.extra),
            past: s.past.map(|s| near(vk::Format::R32G32_SFLOAT, s)),
            hdr: soft(HDR, s.hdr),
            steady: s.steady.map(|s| soft(HDR, s)),
            sum: soft(vk::Format::R32G32B32A32_SFLOAT, s.sum),
            blur: (0..6).map(|i| g.target((w >> (i + 1)).max(4), (h >> (i + 1)).max(4), HDR, s.blur[i], Filter::Clamp)).collect(),
        });
        self.fresh = true;
    }
    /// Draws a frame into the window. Gives false when the window has to be measured again.
    pub fn window(&mut self, view: &View, hero: Option<&mut Hero>, things: &mut [Piece], quads: &[Quad], unit: f32) -> bool {
        let g = self.gpu.clone();
        let Some(swap) = &self.swap else { return false };
        let (w, h, raw) = (swap.w, swap.h, swap.raw);
        let k = self.count as usize % FRAMES;
        unsafe {
            g.dev.wait_for_fences(&[self.turns[k].fence], true, u64::MAX).unwrap();
            let Ok((i, _)) = g.swap.acquire_next_image(raw, u64::MAX, self.turns[k].acquired, vk::Fence::null()) else { return false };
            let (image, iv) = swap.images[i as usize];
            let c = self.record(view, hero, things, quads, unit, w, h, |g, c| g.relayout(c, image, vk::ImageAspectFlags::COLOR, vk::ImageLayout::UNDEFINED, vk::ImageLayout::GENERAL), iv);
            g.relayout(c, image, vk::ImageAspectFlags::COLOR, vk::ImageLayout::GENERAL, vk::ImageLayout::PRESENT_SRC_KHR);
            g.dev.end_command_buffer(c).unwrap();
            let (wait, signal) = ([self.turns[k].acquired], [self.done[i as usize]]);
            g.dev.reset_fences(&[self.turns[k].fence]).unwrap();
            g.dev.queue_submit(g.queue, &[vk::SubmitInfo::default().command_buffers(&[c]).wait_semaphores(&wait).wait_dst_stage_mask(&[vk::PipelineStageFlags::ALL_COMMANDS]).signal_semaphores(&signal)], self.turns[k].fence).unwrap();
            self.after();
            matches!(g.swap.queue_present(g.queue, &vk::PresentInfoKHR::default().wait_semaphores(&signal).swapchains(&[raw]).image_indices(&[i])), Ok(false))
        }
    }
    /// Draws a frame into a picture, and gives its pixels when asked to.
    pub fn picture(&mut self, view: &View, hero: Option<&mut Hero>, things: &mut [Piece], quads: &[Quad], unit: f32, w: u32, h: u32, read: bool) -> Vec<u8> {
        let g = self.gpu.clone();
        if self.shot.as_ref().is_none_or(|s| s.w != w || s.h != h) {
            g.idle();
            let slot = self.shot.as_ref().map_or_else(|| g.slot(), |s| Slot(s.tex, s.store));
            self.shot = None;
            self.shot = Some(g.target(w, h, self.format, slot, Filter::Clamp));
        }
        let k = self.count as usize % FRAMES;
        unsafe { g.dev.wait_for_fences(&[self.turns[k].fence], true, u64::MAX).unwrap() };
        let (raw, iv) = self.shot.as_ref().map(|s| (s.raw, s.view)).unwrap();
        let c = self.record(view, hero, things, quads, unit, w, h, |_, _| (), iv);
        let mut back = read.then(|| g.readback(w as u64 * h as u64 * 4));
        unsafe {
            if let Some(b) = &back {
                g.barrier(c);
                let sub = vk::ImageSubresourceLayers { aspect_mask: vk::ImageAspectFlags::COLOR, mip_level: 0, base_array_layer: 0, layer_count: 1 };
                g.dev.cmd_copy_image_to_buffer(c, raw, vk::ImageLayout::GENERAL, b.raw, &[vk::BufferImageCopy { image_subresource: sub, image_extent: vk::Extent3D { width: w, height: h, depth: 1 }, ..Default::default() }]);
            }
            g.dev.end_command_buffer(c).unwrap();
            g.dev.reset_fences(&[self.turns[k].fence]).unwrap();
            g.dev.queue_submit(g.queue, &[vk::SubmitInfo::default().command_buffers(&[c])], self.turns[k].fence).unwrap();
            if read {
                g.dev.wait_for_fences(&[self.turns[k].fence], true, u64::MAX).unwrap();
            }
        }
        self.after();
        let mut out = back.as_mut().map(|b| b.bytes()[..(w * h * 4) as usize].to_vec()).unwrap_or_default();
        if self.format == vk::Format::B8G8R8A8_UNORM {
            out.chunks_exact_mut(4).for_each(|p| p.swap(0, 2));
        }
        out
    }
    fn after(&mut self) {
        self.count += 1;
        *self.gpu.clock.borrow_mut() += 1;
        self.gpu.sweep(false);
    }
    #[allow(clippy::too_many_arguments)]
    fn record(&mut self, view: &View, mut hero: Option<&mut Hero>, things: &mut [Piece], quads: &[Quad], unit: f32, ow: u32, oh: u32, ready: impl FnOnce(&Gpu, vk::CommandBuffer), out: vk::ImageView) -> vk::CommandBuffer {
        let g = self.gpu.clone();
        let light = if g.rays.is_some() { view.light } else { Light::Fast };
        let (w, h) = (((ow as f32 * self.scale) as u32).max(16), ((oh as f32 * self.scale) as u32).max(16));
        self.targets(w, h);
        let k = self.count as usize % FRAMES;
        let (now, past) = (self.count as usize % 2, (self.count as usize + 1) % 2);
        // Path tracing averages while nothing moves. Until then, and while it starts, the ray traced picture stays.
        let paths = light == Light::Path && view.still;
        if !paths || view.cut || self.fresh {
            self.samples = 0;
        }
        let how = if light == Light::Path { Light::Traced } else { light };
        let quick = !paths || self.samples < 24;
        if how != self.shown {
            self.fresh = true;
            self.shown = how;
        }
        let fresh = self.fresh || view.cut;
        if fresh {
            self.vp_was = view.vp;
            self.eye_was = view.eye;
        }
        // The card's time for the frame before the last.
        if self.asked[k] {
            let mut t = [0u64; 2];
            if unsafe { g.dev.get_query_pool_results(self.times, k as u32 * 2, &mut t, vk::QueryResultFlags::TYPE_64) }.is_ok() {
                let ms = t[1].saturating_sub(t[0]) as f32 * self.period * 1e-6;
                self.gpu_ms += (ms - self.gpu_ms) * if self.gpu_ms == 0.0 { 1.0 } else { 0.1 };
                if paths && self.samples > 0 {
                    self.per_frame = if ms < 9.0 { (self.per_frame + 1).min(MOST_SAMPLES as u32) } else if ms > 15.0 { (self.per_frame - 1).max(1) } else { self.per_frame };
                }
            }
        }
        self.asked[k] = true;
        let rounds = if paths && self.samples > 0 && self.samples < 4096 { self.per_frame as usize } else { 1 };
        let traced = how != Light::Fast;

        let c = self.turns[k].cmd;
        unsafe {
            g.dev.begin_command_buffer(c, &vk::CommandBufferBeginInfo::default().flags(vk::CommandBufferUsageFlags::ONE_TIME_SUBMIT)).unwrap();
            g.dev.cmd_reset_query_pool(c, self.times, k as u32 * 2, 2);
            g.dev.cmd_write_timestamp2(c, vk::PipelineStageFlags2::TOP_OF_PIPE, self.times, k as u32 * 2);
        }
        g.bind(c);
        g.barrier(c);

        // --- What the frame is about ---
        let mane_wanted = traced && hero.as_ref().is_some_and(|h| h.hair.is_some());
        if let Some(h) = hero.as_deref().filter(|_| mane_wanted) {
            self.prepare_mane(h);
        }
        let mut list: Vec<(&mut Piece, bool)> = vec![];
        let mut f = self.about(view, hero.as_deref(), w, h, light, k);
        f.still = if fresh {
            -1.0
        } else if view.still {
            1.0
        } else {
            0.0
        };
        let mut hair_info = None;
        if let Some(h) = hero.as_deref_mut() {
            hair_info = (!h.bare).then(|| HairInfo::new(h, view, oh as f32 * self.scale));
            h.changed = false;
            list.extend(h.pieces.iter_mut().filter(|p| !p.hidden).map(|p| (p, true)));
        }
        let heroes = list.len();
        list.extend(things.iter_mut().filter(|p| !p.hidden).map(|p| (p, false)));
        assert!(list.len() < MOST_MESHES);
        let frame_at = self.turns[k].frames.at;
        f.meshes = self.turns[k].meshes.at;
        let push = Push { frame: frame_at, ..Default::default() };

        // --- Points ---
        let frozen = paths && self.samples > 0;
        let mut data = vec![];
        for (p, _) in list.iter_mut() {
            if p.posed {
                if !p.next.is_empty() && p.sim {
                    let size = p.next.len() as u64 * 4;
                    let up = p.up[k].get_or_insert_with(|| g.buffer(size, p.usage, true));
                    up.write(0, &p.next);
                }
            } else if p.sim {
                p.live[now].write(0, &p.next);
            }
            let mut m = p.mesh;
            let still = !p.posed && !p.sim;
            m.rest = p.rest.at;
            m.live = p.live[if still { 0 } else { now }].at;
            m.was = p.live[if still { 0 } else { past }].at;
            m.index = p.index.at;
            if fresh {
                m.was = m.live;
                m.model_was = m.model;
            }
            data.push(m);
        }
        if let Some(m) = self.mane.as_ref().filter(|_| mane_wanted) {
            data.push(MeshData { mode: 6, live: m.points[now].at, was: m.points[now].at, rest: m.points[now].at, index: m.index.at, ..still_mesh() });
        }
        self.turns[k].meshes.write(0, &data);
        if heroes > 0 {
            f.body = data[0].live;
            f.body_was = data[0].was;
            f.body_rest = data[0].rest;
        }
        // Several frames' worth of chance for path tracing, otherwise one.
        for r in 0..rounds {
            let n = self.count.wrapping_mul(MOST_SAMPLES as u32).wrapping_add(r as u32);
            let i = if paths { self.samples + r as u32 } else { self.count };
            let j = [halton(i % 1024 + 1, 2) - 0.5, halton(i % 1024 + 1, 3) - 0.5];
            let shift = Mat4::from_translation(vec3(2.0 * j[0] / w as f32, -2.0 * j[1] / h as f32, 0.0));
            let vp = shift * view.vp;
            let one = FrameData { jitter: j, vp: vp.to_cols_array(), inv: vp.inverse().to_cols_array(), count: n, samples: self.samples + r as u32, ..f };
            self.turns[k].frames.write(r * std::mem::size_of::<FrameData>(), &[one]);
        }
        for (p, _) in list.iter().filter(|(p, _)| p.posed) {
            let from = if p.sim { p.up[k].as_ref().map_or(0, |b| b.at) } else { 0 };
            if p.sim && from == 0 {
                continue;
            }
            let (n, to) = p.fine.as_ref().map_or((p.count, p.live[now].at), |f| (f.count, f.coarse.at));
            g.dispatch(c, self.programs.pose, &Push { i: [n, if p.sim { 2 } else { (p.mask == BODY) as u32 }, 0, 0], v: [p.mesh.pull, if p.mask == CLOTH && p.mesh.cut >= 30 { p.mesh.tuck } else { -9.0 }, 0.0, 0.0], p: p.rest.at, q: to, r: from, ..push }, n.div_ceil(64), 1, 1);
        }
        g.barrier(c);
        for (p, _) in &list {
            if let Some(f) = p.fine.as_ref().filter(|_| !p.sim || p.up[k].is_some()) {
                g.dispatch(c, self.programs.refine, &Push { i: [f.count, p.count, 0, 0], p: f.coarse.at, q: p.live[now].at, r: f.links.at, ..push }, p.count.div_ceil(64), 1, 1);
            }
        }
        if let (Some(m), Some(i), false) = (&self.mane, &hair_info, frozen) {
            if mane_wanted {
                g.dispatch(c, self.programs.mane, &Push { i: [i.points, 0, i.guides, m.rows], v: [0.0016, i.spread, i.tip, i.frizz], w: [i.loose, i.ragged, 0.0, 0.0], p: m.points[now].at, q: m.count as u64, ..push }, m.count.div_ceil(64), 1, 1);
            }
        }
        g.barrier(c);

        // --- What rays meet ---
        if traced && !frozen {
            let mut instances: Vec<[u32; 16]> = vec![];
            let mut add = |m: &[f32; 16], i: usize, mask: u8, at: u64| {
                let mut o = [0u32; 16];
                for r in 0..3 {
                    for col in 0..4 {
                        o[r * 4 + col] = m[col * 4 + r].to_bits();
                    }
                }
                o[12] = i as u32 | (mask as u32) << 24;
                o[13] = vk::GeometryInstanceFlagsKHR::TRIANGLE_FACING_CULL_DISABLE.as_raw() << 24;
                o[14] = at as u32;
                o[15] = (at >> 32) as u32;
                instances.push(o);
            };
            for (i, (p, _)) in list.iter_mut().enumerate() {
                if p.mask == NEVER || p.tris == 0 || p.posed && p.sim && p.next.is_empty() {
                    continue;
                }
                let moving = p.posed || p.sim;
                if moving || p.accel.is_none() {
                    g.mesh_accel(c, &mut p.accel, p.live[if moving { now } else { 0 }].at, p.count, 32, p.index.at, p.tris, moving);
                }
                add(&p.mesh.model, i, p.mask, p.accel.as_ref().unwrap().at);
            }
            if let Some(m) = self.mane.as_mut().filter(|_| mane_wanted) {
                g.mesh_accel(c, &mut m.accel, m.points[now].at, m.count, 32, m.index.at, m.tris, true);
                add(&still_mesh().model, list.len(), MANE, m.accel.as_ref().unwrap().at);
            }
            let n = instances.len() as u32;
            g.barrier(c);
            let t = &mut self.turns[k];
            t.instances.as_mut().unwrap().write(0, &instances);
            let at = t.instances.as_ref().unwrap().at;
            g.scene_accel(c, &mut t.scene, at, n, MOST_MESHES as u32, k as u32);
            g.barrier(c);
        }

        let draw_all = |c: vk::CommandBuffer, push: Push, shade: bool| unsafe {
            g.dev.cmd_bind_pipeline(c, vk::PipelineBindPoint::GRAPHICS, if shade { self.programs.mesh_shade } else { self.programs.mesh });
            for (i, (p, _)) in list.iter().enumerate() {
                if p.tris == 0 || p.posed && p.sim && p.next.is_empty() {
                    continue;
                }
                g.push(c, &Push { i: [i as u32, 0, 0, 0], ..push });
                g.dev.cmd_bind_index_buffer(c, p.index.raw, 0, vk::IndexType::UINT32);
                g.dev.cmd_draw_indexed(c, p.tris * 3, 1, 0, 0, 0);
            }
        };
        let strands = |c: vk::CommandBuffer, push: Push, shade: bool| unsafe {
            let Some(i) = &hair_info else { return };
            g.dev.cmd_bind_pipeline(c, vk::PipelineBindPoint::GRAPHICS, if shade { self.programs.strand_shade } else { self.programs.strand });
            for d in i.draws.iter().filter(|d| !shade || d.head) {
                let (n, thick) = if shade { (d.strands / 4, d.v[0] * 2.5) } else { (d.strands, d.v[0]) };
                g.push(c, &Push { i: d.i, v: [thick, d.v[1], d.v[2], d.v[3]], w: d.w, ..push });
                g.dev.cmd_draw(c, d.i[0] * 2, n, 0, 0);
            }
        };

        // --- Shadow map ---
        if how == Light::Fast {
            g.begin(c, &[], Some(&self.shadow), SHADE, SHADE);
            draw_all(c, push, true);
            strands(c, push, true);
            unsafe { g.dev.cmd_end_rendering(c) };
            g.barrier(c);
        }
        // --- Surfaces and light ---
        let t = self.t.as_ref().unwrap();
        let (gx, gy) = (w.div_ceil(8), h.div_ceil(8));
        let none = Some([0.0; 4]);
        for r in 0..rounds {
            let push = Push { frame: frame_at + (r * std::mem::size_of::<FrameData>()) as u64, ..push };
            if paths && self.samples >= 4096 {
                break;
            }
            g.begin(c, &[(t.base.view, none), (t.normal.view, none), (t.more.view, none), (t.geo.view, none), (t.motion.view, none)], Some(&t.depth), w, h);
            draw_all(c, push, false);
            strands(c, push, false);
            if let Some(i) = &hair_info {
                unsafe {
                    g.dev.cmd_bind_pipeline(c, vk::PipelineBindPoint::GRAPHICS, self.programs.down);
                    for d in &i.down {
                        g.push(c, &Push { i: [0, 0, 0, 2], v: d.v, w: d.w, ..push });
                        g.dev.cmd_draw(c, 10, d.strands, 0, d.first);
                    }
                }
            }
            unsafe { g.dev.cmd_end_rendering(c) };
            g.barrier(c);
            let lit = Push { i: [t.base.tex, t.normal.tex, t.more.tex, t.depth.tex], v: [t.geo.tex as f32, t.light[0][0].store as f32, t.light[0][1].store as f32, t.sum.store as f32], ..push };
            if r == 0 && quick {
                g.dispatch(c, self.programs.light[how as usize], &lit, gx, gy, 1);
                g.barrier(c);
                let (mut d, mut s) = (&t.light[0][0], &t.light[0][1]);
                if traced {
                    let over = &t.light[1 + now];
                    let before = &t.light[1 + past];
                    g.dispatch(
                        c,
                        self.programs.smooth[0],
                        &Push { i: [t.depth.tex, t.normal.tex, t.motion.tex, t.base.tex], v: [d.tex as f32, s.tex as f32, over[0].store as f32, over[1].store as f32], w: [before[0].tex as f32, before[1].tex as f32, t.past[past].tex as f32, 0.0], ..push },
                        gx,
                        gy,
                        1,
                    );
                    g.barrier(c);
                    (d, s) = (&over[0], &over[1]);
                    for (n, step) in [1.0, 2.0, 4.0, 1.0].into_iter().enumerate() {
                        let o = if n % 2 == 0 { &t.light[3] } else { &t.extra };
                        g.dispatch(c, self.programs.smooth[1], &Push { i: [t.depth.tex, t.normal.tex, t.motion.tex, t.base.tex], v: [d.tex as f32, s.tex as f32, o[0].store as f32, o[1].store as f32], w: [0.0, 0.0, 0.0, step], ..push }, gx, gy, 1);
                        g.barrier(c);
                        (d, s) = (&o[0], &o[1]);
                    }
                }
                g.dispatch(c, self.programs.compose, &Push { i: [t.base.tex, t.normal.tex, t.depth.tex, t.hdr.store], v: [d.tex as f32, s.tex as f32, t.more.tex as f32, t.past[now].store as f32], ..push }, gx, gy, 1);
                g.barrier(c);
                g.dispatch(c, self.programs.steady, &Push { i: [t.hdr.tex, t.steady[past].tex, t.steady[now].store, t.motion.tex], v: [t.depth.tex as f32, 0.0, 0.0, 0.0], ..push }, gx, gy, 1);
                g.barrier(c);
            }
            if paths {
                g.dispatch(c, self.programs.light[2], &lit, gx, gy, 1);
                g.barrier(c);
            }
        }
        if paths {
            self.samples = (self.samples + rounds as u32).min(4096);
        }
        // While only paths are traced, the quick picture stays where it was last written.
        let shown = if quick {
            now
        } else {
            self.last_quick
        };
        if quick {
            self.last_quick = now;
        }
        let (main, mix) = if paths { (t.sum.tex, ((self.samples as f32 - 4.0) / 28.0).clamp(0.0, 1.0)) } else { (t.steady[shown].tex, 1.0) };
        let source = if mix > 0.5 { main } else { t.steady[shown].tex };
        // --- Glow, and the blur behind glass ---
        for (i, b) in t.blur.iter().enumerate() {
            g.dispatch(c, self.programs.blur[0], &Push { i: [if i == 0 { source } else { t.blur[i - 1].tex }, b.store, (i == 0) as u32, 0], ..push }, b.w.div_ceil(8), b.h.div_ceil(8), 1);
            g.barrier(c);
        }
        for i in (0..t.blur.len() - 1).rev() {
            let b = &t.blur[i];
            g.dispatch(c, self.programs.blur[1], &Push { i: [t.blur[i + 1].tex, b.store, 0, 0], v: [0.72, 0.0, 0.0, 0.0], ..push }, b.w.div_ceil(8), b.h.div_ceil(8), 1);
            g.barrier(c);
        }
        // --- The screen ---
        ready(&g, c);
        g.begin(c, &[(out, none)], None, ow, oh);
        unsafe {
            g.dev.cmd_bind_pipeline(c, vk::PipelineBindPoint::GRAPHICS, self.finish);
            let sharp = if paths && mix >= 1.0 { 0.0 } else { 1.0 };
            g.push(c, &Push { i: [main, t.blur[0].tex, t.depth.tex, t.steady[shown].tex], v: [sharp, mix, 0.0, 0.0], ..push });
            g.dev.cmd_draw(c, 3, 1, 0, 0);
            if !quads.is_empty() {
                let n = quads.len().min(MOST_QUADS);
                self.turns[k].quads.write(0, &quads[..n]);
                g.dev.cmd_bind_pipeline(c, vk::PipelineBindPoint::GRAPHICS, self.ui);
                g.push(c, &Push { i: [self.atlas, t.blur[2].tex, 0, 0], v: [ow as f32, oh as f32, unit, 0.0], p: self.turns[k].quads.at, ..push });
                g.dev.cmd_draw(c, 4, n as u32, 0, 0);
            }
            g.dev.cmd_end_rendering(c);
            g.dev.cmd_write_timestamp2(c, vk::PipelineStageFlags2::ALL_COMMANDS, self.times, k as u32 * 2 + 1);
        }
        g.barrier(c);
        self.vp_was = view.vp;
        self.eye_was = view.eye;
        self.fresh = false;
        if let Some(h) = hero {
            h.rest();
        }
        c
    }
    fn prepare_mane(&mut self, h: &Hero) {
        let hair = h.hair.as_ref().unwrap();
        if self.mane.as_ref().is_some_and(|m| m.guides == hair.guides.at) {
            return;
        }
        let (rows, g) = (hair.points.min(10), &self.gpu);
        let count = MANE_STRANDS * rows * 4;
        let mut index = vec![];
        for s in 0..MANE_STRANDS {
            for r in 0..rows - 1 {
                for band in [0, 2] {
                    let a = (s * rows + r) * 4 + band;
                    index.extend([a, a + 1, a + 4, a + 1, a + 5, a + 4]);
                }
            }
        }
        self.mane = Some(Mane { points: [0, 1].map(|_| g.buffer(count as u64 * 32, g.geometry_usage(), false)), index: g.fixed(&index), tris: index.len() as u32 / 3, count, rows, accel: None, guides: hair.guides.at });
    }
    fn about(&self, view: &View, hero: Option<&Hero>, w: u32, h: u32, light_mode: Light, k: usize) -> FrameData {
        let mut f: FrameData = bytemuck::Zeroable::zeroed();
        f.vp_flat = view.vp.to_cols_array();
        f.vp_was = self.vp_was.to_cols_array();
        f.eye = view.eye.into();
        f.eye_was = self.eye_was.into();
        f.time = view.time;
        f.pixel = 2.0 * view.fov_scale / h as f32;
        f.size = [w as i32, h as i32];
        f.lights = light_mode as i32;
        f.frame_slot = k as i32;
        f.skin_tex = self.relief.tex as i32;
        f.shadow_tex = self.shadow.tex as i32;
        f.glare = view.flare;
        let (extent, deep, mut sun);
        match view.place {
            Some(p) => {
                let p = &PLACES[p % PLACES.len()];
                f.lamps = p.lamps;
                (f.up, f.down, f.back, f.exposure) = (p.up, p.down, p.back, p.exposure);
                f.back = self.backdrop.unwrap_or(f.back);
                (extent, deep) = (1.25, 4.0);
                sun = Vec3::from(p.lamps[0].dir).normalize();
            }
            None => {
                sun = vec3(-0.44, 0.44, -0.86).normalize();
                f.lamps[0] = Lamp { dir: sun.into(), size: 0.020, color: [2.6, 1.95, 1.35], tall: 0.020 };
                f.lamps[1].dir = [0.0, 1.0, 0.0];
                f.lamps[2].dir = [0.0, 1.0, 0.0];
                (f.scene, f.fog, f.exposure) = (1, 0.0075, 1.0);
                (extent, deep) = (24.0, 60.0);
            }
        }
        for l in &mut f.lamps {
            l.dir = Vec3::from(l.dir).normalize().into();
        }
        // Snapped to whole points, so that shadow edges do not crawl.
        if sun.y > 0.99 {
            sun = vec3(0.01, 1.0, 0.0).normalize();
        }
        let x = Vec3::Y.cross(sun).normalize();
        let y = sun.cross(x);
        let texel = 2.0 * extent / SHADE as f32;
        let snap = |a: Vec3| (a.dot(view.focus) / texel).round() * texel;
        let at = x * snap(x) + y * snap(y) + sun * sun.dot(view.focus);
        f.light_vp = (Mat4::orthographic_rh(-extent, extent, -extent, extent, 0.0, deep * 2.0) * Mat4::look_at_rh(at + sun * deep, at, y)).to_cols_array();
        f.model = Mat4::IDENTITY.to_cols_array();
        f.model_was = f.model;
        let Some(h) = hero else { return f };
        let c = &h.c;
        f.model = h.pose.model;
        f.model_was = h.model_was;
        f.bones = bytemuck::cast_slice::<f32, [f32; 4]>(&h.pose.bones).try_into().unwrap();
        f.bones_was = bytemuck::cast_slice::<f32, [f32; 4]>(&h.bones_was).try_into().unwrap();
        f.guides = h.hair.as_ref().map_or(0, |x| x.guides.at);
        f.brows = h.brows.guides.at;
        f.roots = h.fine_hair().0;
        f.body_index = h.body_index.at;
        f.tan = h.tan();
        f.lip_tint = match c.pick(Pick::Lips) {
            "rose" => [0.44, 0.13, 0.15],
            "nude" => [0.42, 0.20, 0.14],
            "red" => [0.45, 0.025, 0.03],
            "plum" => [0.17, 0.03, 0.07],
            "own" => light(c.dye(Dye::Lip)),
            _ => [-1.0; 3],
        };
        f.iris = light(c.dye(Dye::Eye));
        f.hair_tint = dyed(c.dye(Dye::Hair));
        f.shade_tint = light(c.dye(Dye::Shade));
        f.moles = ["none", "one", "some"].iter().position(|x| *x == c.pick(Pick::Moles)).unwrap_or(0) as f32;
        f.scar = ["none", "brow", "cheek", "lip"].iter().position(|x| *x == c.pick(Pick::Scar)).unwrap_or(0) as f32;
        f.scalp = match c.pick(Pick::Hair) {
            "bald" => 0.0,
            "shaved" => 1.0,
            _ => 2.0,
        };
        f.freckles = c.get(Dial::Freckles);
        f.blush = c.get(Dial::Blush);
        f.stubble = c.get(Dial::Stubble);
        f.brow = c.get(Dial::Brows);
        f.pores = c.get(Dial::Pores);
        f.age = c.get(Dial::Age);
        f.oil = c.get(Dial::Oil);
        f.shade_amount = c.get(Dial::Shadow);
        f.liner = c.get(Dial::Liner);
        f.gloss = c.get(Dial::Gloss);
        f.flush = c.get(Dial::Flush);
        f.veins = c.get(Dial::Veins);
        f.grain = c.get(Dial::Grey);
        f.eyes = h.body.eyes;
        f.gaze = h.mind.gaze;
        (f.mood, f.mood_was) = (h.mind.now, h.mind.was);
        [f.moody, f.moods, f.hair_moods] = [0, 1, 2].map(|i| h.moods[i].at);
        f.sway = h.sway.at.map(|v| v.into());
        f.sway_was = h.sway_was.at.map(|v| v.into());
        (f.spin, f.spin_was) = (h.sway.spin, h.sway_was.spin);
        f.skull = h.skull;
        f
    }
}
fn halton(mut i: u32, base: u32) -> f32 {
    let (mut f, mut r) = (1.0, 0.0);
    while i > 0 {
        f /= base as f32;
        r += f * (i % base) as f32;
        i /= base;
    }
    r
}

struct Draw {
    i: [u32; 4],
    v: [f32; 4],
    w: [f32; 4],
    strands: u32,
    head: bool,
}
struct DownDraw {
    v: [f32; 4],
    w: [f32; 4],
    first: u32,
    strands: u32,
}
struct HairInfo {
    draws: Vec<Draw>,
    down: Vec<DownDraw>,
    points: u32,
    guides: u32,
    spread: f32,
    tip: f32,
    frizz: f32,
    loose: f32,
    ragged: f32,
}
impl HairInfo {
    /// How many strands there are depends on how large the head is on the screen.
    fn new(h: &Hero, view: &View, rows: f32) -> HairInfo {
        let (c, s, b) = (&h.c, &h.style, &h.pose.bones);
        let m = Mat4::from_cols_array(&h.pose.model);
        let at = |bone: usize, p: Vec3| m.transform_point3(Vec3::from_array(std::array::from_fn(|i| b[bone * 12 + i * 4] * p.x + b[bone * 12 + i * 4 + 1] * p.y + b[bone * 12 + i * 4 + 2] * p.z + b[bone * 12 + i * 4 + 3])));
        let pixel = 2.0 * view.fov_scale / rows;
        let size = 0.25 / (at(5, vec3(0.0, 0.74, 0.0)).distance(view.eye).max(0.2) * pixel);
        let detail = (size / 560.0).clamp(0.08, 1.0) * view.hair;
        let (volume, frizz) = (c.get(Dial::HairBody), c.get(Dial::Curl));
        let mut out = HairInfo { draws: vec![], down: vec![], points: 0, guides: 0, spread: s.spread * volume, tip: s.tip, frizz: s.frizz * frizz, loose: s.loose, ragged: s.ragged };
        if let Some(x) = &h.hair {
            (out.points, out.guides) = (x.points, x.count);
            out.draws.push(Draw { i: [x.points, 0, x.count, 0], v: [0.000105 / detail.powf(0.7), out.spread, s.tip, out.frizz], w: [s.loose, s.ragged, 1.0, s.rough], strands: (42000.0 * detail.powf(0.8)) as u32, head: true });
        }
        if size > 40.0 {
            let (f, full, thin) = (&FACE_STYLE, c.get(Dial::Brows), (size / 300.0).min(1.0));
            let w = [f.loose, f.ragged, 0.12, f.rough];
            let (brows, lashes) = (h.brow_guides, h.brows.count - h.brow_guides);
            out.draws.push(Draw { i: [h.brows.points, 0, brows, 3], v: [0.00006 * (0.8 + 0.2 * full) / thin.powf(0.7), 0.0014 * full, f.tip, f.frizz], w, strands: (brows as f32 * 5.0 * full * thin.sqrt()) as u32, head: false });
            out.draws.push(Draw { i: [h.brows.points, brows, lashes, 1], v: [0.00005 / thin.powf(0.7), 0.0003, f.tip, f.frizz], w, strands: (lashes as f32 * 1.6 * thin) as u32, head: false });
        }
        let (_, face, body) = h.fine_hair();
        let (tan, hair) = (h.tan(), dyed(c.dye(Dye::Hair)));
        let skin = [0.47 * tan[0], 0.255 * tan[1], 0.175 * tan[2]];
        let mix = |k: f32, up: f32| [0, 1, 2].map(|i| (hair[i] * k + skin[i] * (1.0 - k)) * up);
        // Down is pale and only seen where light grazes it. Each amount is a share of the same roots.
        let near = ((size - 260.0) / 500.0).clamp(0.0, 1.0);
        let n = (face as f32 * c.get(Dial::Down) * near) as u32;
        if n > 0 {
            let t = mix(0.10, 1.25);
            out.down.push(DownDraw { v: [0.000015, t[0], t[1], t[2]], w: [0.0, 0.0, 0.10, 0.5], first: 0, strands: n });
        }
        let far = [at(8, vec3(0.24, 0.17, 0.05)), at(15, vec3(0.16, -0.58, 0.04)), at(3, vec3(0.0, 0.4, 0.0))].iter().map(|p| p.distance(view.eye)).fold(9.0, f32::min).max(0.2);
        let near = ((0.25 / (far * pixel) - 90.0) / 200.0).clamp(0.0, 1.0);
        let n = (body as f32 * c.get(Dial::BodyHair) * near) as u32;
        if n > 0 {
            let t = mix(0.72, 0.9);
            out.down.push(DownDraw { v: [0.000024, t[0], t[1], t[2]], w: [0.0, 0.0, 0.16, 0.5], first: face, strands: n });
        }
        out
    }
}
