//! The simulation: movement, skeleton, cloth, and the course, written in Blood (`dasp/src`, `play/src`).
#![allow(clippy::too_many_arguments)]
use std::os::raw::c_uint;

extern "C" {
    fn look_new(body: *const f32, body_len: usize, tris: *const u32, tris_len: usize, binds: *const f32, binds_len: usize, room: f32) -> u64;
    fn look_wear(look: u64, v: *const f32, vl: usize, t: *const u32, tl: usize, b: *const f32, bl: usize, fabric: c_uint, is_top: bool, tucked: bool, bare: bool) -> bool;
    fn look_carry(to: u64, from: u64, piece: c_uint) -> bool;
    fn look_size(look: u64) -> c_uint;
    fn look_frame(look: u64, r: *const f32, rl: usize, blend: f32, wx: f32, wy: f32, wz: f32, out: *mut f32, ol: usize) -> c_uint;
    fn look_indices(look: u64, piece: c_uint, open: bool, out: *mut u32, ol: usize) -> c_uint;
    fn look_rip(look: u64, slide: bool, side: f32, size: f32) -> c_uint;
    fn look_freshen(look: u64);
    fn look_free(look: u64);
    fn rig_new(j: *const f32, jl: usize, s: *const f32, sl: usize) -> u64;
    fn rig_clip(rig: u64, kind: c_uint, time: f32, speed: f32, r: *const f32, rl: usize, h: *const f32, hl: usize, d: *const f32, dl: usize) -> bool;
    fn rig_stand(rig: u64, scale: f32, sole: f32) -> bool;
    fn rig_size(rig: u64, scale: f32, sole: f32);
    fn rig_walk(rig: u64, dt: f32, speed: f32, x: f32, y: f32, z: f32, out: *mut f32, ol: usize) -> c_uint;
    fn rig_free(rig: u64);
    fn play_new() -> u64;
    fn play_free(g: u64);
    fn play_scene(g: u64, out: *mut f32, ol: usize) -> c_uint;
    fn play_frame(g: u64, dt: f32, aspect: f32, buttons: c_uint, mx: f32, mz: f32, lx: f32, ly: f32, out: *mut f32, ol: usize) -> c_uint;
    fn play_body(g: u64, rig: u64, scale: f32, sole: f32) -> bool;
    fn play_pose(g: u64, out: *mut f32, ol: usize) -> c_uint;
}

pub const RECORD: usize = 272;
const HEAD: usize = 288;

/// Where a character stands, its bones, and one record per step for the clothes.
#[derive(Clone)]
pub struct Pose {
    pub steps: usize,
    pub blend: f32,
    /// Which part of each foot stands: 0 none, 1 heel, 2 ball.
    #[cfg_attr(not(test), allow(dead_code))]
    pub held: [u32; 2],
    pub model: [f32; 16],
    pub bones: Vec<f32>,
    pub records: Vec<f32>,
}
fn pose(f: &[f32], n: usize) -> Option<Pose> {
    (n >= HEAD).then(|| {
        let steps = f[0] as usize;
        Pose { steps, blend: f[1], held: [f[2] as u32, f[3] as u32], model: f[8..24].try_into().unwrap(), bones: f[24..HEAD].to_vec(), records: f[HEAD..HEAD + steps * RECORD].to_vec() }
    })
}

pub struct Rig(u64, Vec<f32>);
pub struct Clip {
    pub time: f32,
    pub speed: f32,
    pub rot: Vec<f32>,
    pub hips: Vec<f32>,
    pub down: Vec<f32>,
}
impl Rig {
    pub fn new(joints: &[f32], soles: &[f32], clips: &[Clip], scale: f32, sole: f32) -> Rig {
        unsafe {
            let h = rig_new(joints.as_ptr(), joints.len(), soles.as_ptr(), soles.len());
            for (k, c) in clips.iter().enumerate() {
                rig_clip(h, k as u32, c.time, c.speed, c.rot.as_ptr(), c.rot.len(), c.hips.as_ptr(), c.hips.len(), c.down.as_ptr(), c.down.len());
            }
            assert!(rig_stand(h, scale, sole), "the skeleton could not be built");
            Rig(h, vec![0.0; HEAD + 8 * RECORD])
        }
    }
    pub fn resize(&self, scale: f32, sole: f32) {
        unsafe { rig_size(self.0, scale, sole) }
    }
    /// Walks on the spot, looking along `look`.
    pub fn walk(&mut self, dt: f32, speed: f32, look: [f32; 3]) -> Pose {
        let n = unsafe { rig_walk(self.0, dt, speed, look[0], look[1], look[2], self.1.as_mut_ptr(), self.1.len()) };
        pose(&self.1, n as usize).expect("a pose")
    }
}
impl Drop for Rig {
    fn drop(&mut self) {
        unsafe { rig_free(self.0) }
    }
}

/// Clothes hanging on a body.
pub struct Look(u64, Vec<f32>);
impl Look {
    pub fn new(body: &[f32], tris: &[u32], binds: &[f32], room: f32) -> Look {
        let h = unsafe { look_new(body.as_ptr(), body.len(), tris.as_ptr(), tris.len(), binds.as_ptr(), binds.len(), room) };
        assert!(h != 0, "the body could not be built");
        Look(h, vec![])
    }
    pub fn wear(&mut self, verts: &[f32], tris: &[u32], binds: &[f32], fabric: u32, top: bool, tucked: bool) -> bool {
        unsafe { look_wear(self.0, verts.as_ptr(), verts.len(), tris.as_ptr(), tris.len(), binds.as_ptr(), binds.len(), fabric, top, tucked, false) }
    }
    /// Takes a garment over from another look as it hangs.
    pub fn carry(&mut self, from: &mut Look, piece: u32) -> bool {
        unsafe { look_carry(self.0, from.0, piece) }
    }
    /// Header of 8, then 8 floats per point of each garment.
    pub fn frame(&mut self, records: &[f32], blend: f32, wind: [f32; 3]) -> &[f32] {
        unsafe {
            self.1.resize(look_size(self.0) as usize, 0.0);
            look_frame(self.0, records.as_ptr(), records.len(), blend, wind[0], wind[1], wind[2], self.1.as_mut_ptr(), self.1.len());
        }
        &self.1
    }
    pub fn triangles(&self, piece: u32, open: bool, most: usize) -> Vec<u32> {
        let mut out = vec![0; most];
        let n = unsafe { look_indices(self.0, piece, open, out.as_mut_ptr(), most) };
        out.truncate(n as usize);
        out
    }
    pub fn rip(&mut self, slide: bool, side: f32, size: f32) -> u32 {
        unsafe { look_rip(self.0, slide, side, size) }
    }
    pub fn freshen(&mut self) {
        unsafe { look_freshen(self.0) }
    }
}
impl Drop for Look {
    fn drop(&mut self) {
        unsafe { look_free(self.0) }
    }
}

/// The course.
pub struct Game(u64, pub Vec<f32>, Vec<f32>);
impl Game {
    pub fn new() -> Game {
        let h = unsafe { play_new() };
        assert!(h != 0, "the course could not be built");
        Game(h, vec![], vec![0.0; HEAD + 8 * RECORD])
    }
    pub fn scene(&self) -> Vec<f32> {
        unsafe {
            let n = play_scene(self.0, std::ptr::NonNull::<f32>::dangling().as_ptr(), 0) as usize;
            let mut out = vec![0.0; n];
            play_scene(self.0, out.as_mut_ptr(), n);
            out
        }
    }
    pub fn frame(&mut self, size: usize, dt: f32, aspect: f32, buttons: u32, go: [f32; 2], look: [f32; 2]) {
        self.1.resize(size, 0.0);
        unsafe { play_frame(self.0, dt, aspect, buttons, go[0], go[1], look[0], look[1], self.1.as_mut_ptr(), size) };
    }
    pub fn embody(&self, rig: &Rig, scale: f32, sole: f32) -> bool {
        unsafe { play_body(self.0, rig.0, scale, sole) }
    }
    pub fn pose(&mut self) -> Option<Pose> {
        let n = unsafe { play_pose(self.0, self.2.as_mut_ptr(), self.2.len()) };
        pose(&self.2, n as usize)
    }
}
impl Drop for Game {
    fn drop(&mut self) {
        unsafe { play_free(self.0) }
    }
}
