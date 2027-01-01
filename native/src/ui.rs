//! The interface: frosted panels, text, sliders, and the rest, drawn anew every frame. All sizes are in points,
//! which `unit` turns into pixels.
use crate::vk::{Filter, Image, G};
use ash::vk;
use fontdue::{Font, FontSettings};
use std::collections::HashMap;

/// The same as `Quad` in ui.frag.
#[repr(C)]
#[derive(Clone, Copy, bytemuck::Pod, bytemuck::Zeroable, Default)]
pub struct Quad {
    b: [f32; 4],
    clip: [f32; 4],
    from: [f32; 4],
    to: [f32; 4],
    uv: [f32; 4],
    radius: f32,
    width: f32,
    kind: f32,
    more: f32,
}
#[derive(Clone, Copy, PartialEq, Debug, Default)]
pub struct Rect {
    pub x: f32,
    pub y: f32,
    pub w: f32,
    pub h: f32,
}
pub const fn rect(x: f32, y: f32, w: f32, h: f32) -> Rect {
    Rect { x, y, w, h }
}
impl Rect {
    pub fn has(&self, p: [f32; 2]) -> bool {
        p[0] >= self.x && p[1] >= self.y && p[0] < self.x + self.w && p[1] < self.y + self.h
    }
    pub fn inset(&self, d: f32) -> Rect {
        rect(self.x + d, self.y + d, self.w - 2.0 * d, self.h - 2.0 * d)
    }
    pub fn mid(&self) -> [f32; 2] {
        [self.x + self.w * 0.5, self.y + self.h * 0.5]
    }
}
#[derive(Clone, Copy, PartialEq, Eq, Hash)]
pub enum Weight {
    Regular,
    Medium,
    Bold,
}
pub const WHITE: [f32; 4] = [1.0, 1.0, 1.0, 1.0];
/// White with this much cover.
pub const fn ink(a: f32) -> [f32; 4] {
    [1.0, 1.0, 1.0, a]
}
pub const fn shade(l: f32, a: f32) -> [f32; 4] {
    [l, l, l, a]
}
fn lay(c: [f32; 4]) -> [f32; 4] {
    [c[0] * c[3], c[1] * c[3], c[2] * c[3], c[3]]
}

#[derive(Default, Clone)]
pub struct Input {
    pub mouse: [f32; 2], // In pixels.
    pub down: bool,
    pub pressed: bool,
    pub released: bool,
    pub double: bool,
    pub wheel: f32,
    pub text: String,
    pub erase: u32,
    pub enter: bool,
    pub escape: bool,
}
struct Glyph {
    uv: [f32; 4],
    w: f32,
    h: f32,
    dx: f32,
    dy: f32,
}
pub struct Ui {
    fonts: [Font; 3],
    glyphs: HashMap<(Weight, char, u32), Glyph>,
    atlas: Vec<u8>,
    image: Option<Image>,
    pen: [usize; 3],
    dirty: bool,
    pub quads: Vec<Quad>,
    clip: Vec<[f32; 4]>,
    pub input: Input,
    pub unit: f32,
    pub w: f32,
    pub h: f32,
    dt: f32,
    at: [f32; 2],
    /// What the pointer holds.
    pub held: u64,
    pub typing: u64,
    glow: HashMap<u64, f32>,
    scroll: HashMap<u64, (f32, f32)>,
    fade: f32,
    /// Something of the interface is under the pointer.
    pub covered: bool,
    pub shield: bool,
}
const ATLAS: usize = 2048;
pub fn id(s: &str) -> u64 {
    s.bytes().fold(0xcbf29ce484222325, |h, b| (h ^ b as u64).wrapping_mul(0x100000001b3))
}
#[derive(Clone, Copy, Default, PartialEq)]
pub struct Moved {
    pub now: bool,
    pub begun: bool,
    pub ended: bool,
}

impl Ui {
    pub fn new() -> Ui {
        let font = |b: &[u8]| Font::from_bytes(b, FontSettings { scale: 32.0, ..Default::default() }).expect("the font");
        Ui {
            fonts: [font(include_bytes!("../assets/Inter-Regular.otf")), font(include_bytes!("../assets/Inter-Medium.otf")), font(include_bytes!("../assets/Inter-SemiBold.otf"))],
            glyphs: HashMap::new(),
            atlas: vec![0; ATLAS * ATLAS],
            image: None,
            pen: [1, 1, 0],
            dirty: true,
            quads: vec![],
            clip: vec![],
            input: Input::default(),
            unit: 1.0,
            w: 0.0,
            h: 0.0,
            dt: 0.0,
            at: [-1.0; 2],
            held: 0,
            typing: 0,
            glow: HashMap::new(),
            scroll: HashMap::new(),
            fade: 1.0,
            covered: false,
            shield: false,
        }
    }
    pub fn begin(&mut self, input: Input, w: u32, h: u32, unit: f32, dt: f32) {
        self.quads.clear();
        self.clip.clear();
        (self.unit, self.dt) = (unit, dt);
        (self.w, self.h) = (w as f32 / unit, h as f32 / unit);
        self.at = [input.mouse[0] / unit, input.mouse[1] / unit];
        self.input = input;
        self.covered = false;
        self.shield = false;
        self.fade = 1.0;
        if self.input.pressed {
            self.typing = 0;
        }
    }
    pub fn end(&mut self) {
        if !self.input.down {
            self.held = 0;
        }
    }
    pub fn pointer(&self) -> [f32; 2] {
        self.at
    }
    pub fn faded(&mut self, a: f32) {
        self.fade = a;
    }
    /// Sends new letters to the card. Returns the place of the letters among the textures.
    pub fn letters(&mut self, g: &G) -> u32 {
        if self.image.is_none() {
            self.image = Some(g.texture(ATLAS as u32, ATLAS as u32, vk::Format::R8_UNORM, &self.atlas, Filter::Clamp, false));
        } else if self.dirty {
            g.fill(self.image.as_ref().unwrap(), &self.atlas);
        }
        self.dirty = false;
        self.image.as_ref().unwrap().tex
    }
    fn push(&mut self, r: Rect, mut q: Quad) {
        let u = self.unit;
        q.b = [r.x * u, r.y * u, r.w * u, r.h * u];
        q.clip = self.clip.last().copied().unwrap_or([-1e6, -1e6, 1e6, 1e6]);
        q.radius *= u;
        q.width *= u;
        if self.fade < 1.0 {
            if q.kind == 1.0 {
                return;
            }
            q.from = q.from.map(|x| x * self.fade);
            q.to = q.to.map(|x| x * self.fade);
        }
        self.quads.push(q);
    }
    pub fn clip_to(&mut self, r: Rect) {
        let u = self.unit;
        let c = self.clip.last().copied().unwrap_or([-1e6, -1e6, 1e6, 1e6]);
        self.clip.push([c[0].max(r.x * u), c[1].max(r.y * u), c[2].min((r.x + r.w) * u), c[3].min((r.y + r.h) * u)]);
    }
    pub fn unclip(&mut self) {
        self.clip.pop();
    }
    pub fn over(&mut self, r: Rect) -> bool {
        let u = self.unit;
        let seen = self.clip.last().is_none_or(|c| self.at[0] * u >= c[0] && self.at[1] * u >= c[1] && self.at[0] * u < c[2] && self.at[1] * u < c[3]);
        seen && !self.shield && r.has(self.at)
    }
    /// Eases towards `goal`, remembered under a name.
    pub fn ease(&mut self, id: u64, goal: f32) -> f32 {
        let k = 1.0 - (-self.dt * 14.0).exp();
        let v = self.glow.entry(id).or_insert(goal);
        *v += (goal - *v) * k;
        *v
    }

    // --- Shapes ---
    /// A sheet of frosted glass.
    pub fn glass(&mut self, r: Rect, radius: f32) {
        self.tinted(r, radius, shade(0.05, 0.32));
    }
    pub fn tinted(&mut self, r: Rect, radius: f32, tint: [f32; 4]) {
        if self.over(r) {
            self.covered = true;
        }
        self.push(r, Quad { from: tint, radius, kind: 1.0, more: 0.0, ..Default::default() });
    }
    pub fn fill(&mut self, r: Rect, radius: f32, c: [f32; 4]) {
        self.push(r, Quad { from: lay(c), to: lay(c), radius, ..Default::default() });
    }
    pub fn fade_fill(&mut self, r: Rect, radius: f32, top: [f32; 4], bottom: [f32; 4]) {
        self.push(r, Quad { from: lay(top), to: lay(bottom), radius, ..Default::default() });
    }
    pub fn ring(&mut self, r: Rect, radius: f32, width: f32, c: [f32; 4]) {
        self.push(r, Quad { from: lay(c), to: lay(c), radius, width, ..Default::default() });
    }
    pub fn line(&mut self, a: [f32; 2], b: [f32; 2], width: f32, c: [f32; 4]) {
        let (u, w) = (self.unit, width);
        let r = rect(a[0].min(b[0]) - w, a[1].min(b[1]) - w, (a[0] - b[0]).abs() + 2.0 * w, (a[1] - b[1]).abs() + 2.0 * w);
        self.push(r, Quad { from: lay(c), uv: [a[0] * u, a[1] * u, b[0] * u, b[1] * u], width, kind: 3.0, ..Default::default() });
    }
    pub fn picture(&mut self, r: Rect, radius: f32, tex: u32, uv: [f32; 4], alpha: f32) {
        self.push(r, Quad { from: [1.0, 1.0, 1.0, alpha], uv, radius, kind: 4.0, more: tex as f32, ..Default::default() });
    }

    // --- Text ---
    pub fn width(&self, s: &str, size: f32, weight: Weight) -> f32 {
        let px = size * self.unit;
        s.chars().map(|c| self.fonts[weight as usize].metrics(c, px).advance_width).sum::<f32>() / self.unit
    }
    /// `y` is the middle of the line of text.
    pub fn text(&mut self, x: f32, y: f32, size: f32, weight: Weight, c: [f32; 4], s: &str) -> f32 {
        let px = (size * self.unit * 4.0).round() / 4.0;
        let mut pen = x * self.unit;
        let base = (y * self.unit + px * 0.363).round();
        for ch in s.chars() {
            let key = (weight, ch, (px * 4.0) as u32);
            if !self.glyphs.contains_key(&key) {
                let (m, bits) = self.fonts[weight as usize].rasterize(ch, px);
                if self.pen[0] + m.width + 2 > ATLAS {
                    self.pen = [1, self.pen[1] + self.pen[2] + 1, 0];
                }
                if self.pen[1] + m.height + 2 > ATLAS {
                    self.glyphs.clear(); // Full: begin again. This can only happen after many changes of size.
                    self.atlas.fill(0);
                    self.pen = [1, 1, 0];
                }
                let [ax, ay, _] = self.pen;
                for r in 0..m.height {
                    self.atlas[(ay + r) * ATLAS + ax..][..m.width].copy_from_slice(&bits[r * m.width..(r + 1) * m.width]);
                }
                self.pen = [ax + m.width + 2, ay, self.pen[2].max(m.height + 1)];
                self.dirty |= m.width > 0;
                let a = ATLAS as f32;
                let uv = [ax as f32 / a, ay as f32 / a, (ax + m.width) as f32 / a, (ay + m.height) as f32 / a];
                self.glyphs.insert(key, Glyph { uv, w: m.width as f32, h: m.height as f32, dx: m.xmin as f32, dy: -(m.ymin as f32) - m.height as f32 });
            }
            let g = &self.glyphs[&key];
            let (uv, b) = (g.uv, [(pen + g.dx).round(), base + g.dy, g.w, g.h]);
            if b[2] > 0.0 {
                let u = self.unit;
                self.push(rect(b[0] / u, b[1] / u, b[2] / u, b[3] / u), Quad { from: lay(c), uv, kind: 2.0, ..Default::default() });
            }
            pen += self.fonts[weight as usize].metrics(ch, px).advance_width;
        }
        pen / self.unit - x
    }
    pub fn centered(&mut self, x: f32, y: f32, size: f32, weight: Weight, c: [f32; 4], s: &str) {
        let w = self.width(s, size, weight);
        self.text(x - w * 0.5, y, size, weight, c, s);
    }
    pub fn right(&mut self, x: f32, y: f32, size: f32, weight: Weight, c: [f32; 4], s: &str) {
        let w = self.width(s, size, weight);
        self.text(x - w, y, size, weight, c, s);
    }

    // --- Things to press ---
    /// Gives whether the pointer is over it, and whether it was clicked.
    pub fn press(&mut self, id: u64, r: Rect) -> (bool, bool) {
        let over = self.over(r);
        self.covered |= over;
        if over && self.input.pressed {
            self.held = id;
        }
        (over && (self.held == 0 || self.held == id), over && self.input.released && self.held == id)
    }
    /// A key with a word on it. `on` marks the chosen one.
    pub fn key(&mut self, name: &str, r: Rect, label: &str, on: bool) -> bool {
        let i = id(name);
        let (over, hit) = self.press(i, r);
        let (glow, lit) = (self.ease(i, over as u32 as f32), self.ease(i ^ 1, on as u32 as f32));
        let radius = (r.h * 0.5).min(11.0);
        self.fill(r, radius, ink(0.055 + 0.07 * glow + 0.80 * lit));
        self.ring(r, radius, 1.0, ink(0.10 + 0.10 * glow));
        let l = 1.0 - 0.94 * lit;
        self.centered(r.x + r.w * 0.5, r.y + r.h * 0.5, 12.5, Weight::Medium, shade(l, 0.74 + 0.2 * glow.max(lit)), label);
        hit
    }
    pub fn icon_key(&mut self, name: &str, r: Rect, icon: &str, on: bool, bare: bool) -> bool {
        let i = id(name);
        let (over, hit) = self.press(i, r);
        let (glow, lit) = (self.ease(i, over as u32 as f32), self.ease(i ^ 1, on as u32 as f32));
        let radius = (r.h * 0.5).min(13.0);
        self.fill(r, radius, ink(if bare { 0.0 } else { 0.055 } + 0.08 * glow + 0.84 * lit));
        self.icon(icon, r.mid(), r.h.min(r.w) * 0.46, shade(1.0 - 0.94 * lit, 0.62 + 0.38 * glow.max(lit)));
        hit
    }
    /// A hint beside the pointer.
    pub fn hint(&mut self, r: Rect, s: &str, left: bool) {
        if self.over(r) && !self.input.down {
            let w = self.width(s, 12.0, Weight::Medium) + 22.0;
            let b = if left { rect(r.x - w - 10.0, r.y + r.h * 0.5 - 14.0, w, 28.0) } else { rect(r.x + r.w + 10.0, r.y + r.h * 0.5 - 14.0, w, 28.0) };
            self.tinted(b, 9.0, shade(0.02, 0.72));
            self.centered(b.x + w * 0.5, b.y + 14.0, 12.0, Weight::Medium, ink(0.92), s);
        }
    }
    /// A dial: a title, its value, and a track. A double click puts it back to where it usually is.
    pub fn slider(&mut self, name: &str, r: Rect, title: &str, v: &mut f32, lo: f32, hi: f32, usual: f32) -> Moved {
        let i = id(name);
        let track = rect(r.x, r.y + 24.0, r.w, 20.0);
        let (over, _) = self.press(i, rect(track.x - 6.0, track.y - 4.0, track.w + 12.0, track.h + 8.0));
        let mut m = Moved::default();
        let holds = self.held == i;
        if holds {
            let t = ((self.at[0] - track.x - 8.0) / (track.w - 16.0)).clamp(0.0, 1.0);
            let mut to = lo + (hi - lo) * t;
            if (to - usual).abs() < (hi - lo) * 0.018 {
                to = usual;
            }
            if self.input.double {
                to = usual;
            }
            m = Moved { now: to != *v, begun: self.input.pressed, ended: false };
            if self.input.double && !self.input.pressed {
                m.now = false;
            } else {
                *v = to;
            }
        }
        m.ended = self.input.released && holds;
        let glow = self.ease(i, (over || holds) as u32 as f32);
        self.text(r.x, r.y + 9.0, 12.5, Weight::Medium, ink(0.78 + 0.18 * glow), title);
        let percent = if lo < 0.0 { format!("{:+.0}", *v / hi * 100.0) } else if lo > 0.5 { format!("{:.0} cm", *v * 172.0) } else { format!("{:.0}", (*v - lo) / (hi - lo) * 100.0) };
        self.right(r.x + r.w, r.y + 9.0, 12.0, Weight::Regular, ink(0.42 + 0.3 * glow), if percent == "+0" || percent == "-0" { "0" } else { &percent });
        let (y, x) = (track.y + track.h * 0.5, |v: f32| track.x + 8.0 + (track.w - 16.0) * (v - lo) / (hi - lo));
        self.fill(rect(track.x, y - 2.0, track.w, 4.0), 2.0, ink(0.13));
        let (a, b) = (x(if lo < 0.0 || lo > 0.5 { usual } else { lo }), x(*v));
        self.fill(rect(a.min(b), y - 2.0, (a - b).abs(), 4.0), 2.0, ink(0.72 + 0.28 * glow));
        if lo < 0.0 {
            self.fill(rect(x(usual) - 0.75, y - 5.0, 1.5, 10.0), 0.75, ink(0.30));
        }
        let k = 7.0 + 1.6 * glow;
        self.fill(rect(b - k - 1.0, y - k + 1.0, 2.0 * k + 2.0, 2.0 * k + 2.0), k + 1.0, shade(0.0, 0.28));
        self.fade_fill(rect(b - k, y - k, 2.0 * k, 2.0 * k), k, WHITE, shade(0.82, 1.0));
        m
    }
    /// One of several words in a row that share a frame.
    pub fn segments(&mut self, name: &str, r: Rect, labels: &[&str], on: usize) -> Option<usize> {
        self.fill(r, r.h * 0.5, shade(0.0, 0.22));
        self.ring(r, r.h * 0.5, 1.0, ink(0.10));
        let w = r.w / labels.len() as f32;
        let at = self.ease(id(name), on as f32);
        self.fill(rect(r.x + at * w + 3.0, r.y + 3.0, w - 6.0, r.h - 6.0), r.h * 0.5 - 3.0, ink(0.90));
        let mut out = None;
        for (k, l) in labels.iter().enumerate() {
            let b = rect(r.x + k as f32 * w, r.y, w, r.h);
            let (over, hit) = self.press(id(name) ^ (k as u64 + 1) << 32, b);
            let near = 1.0 - (at - k as f32).abs().min(1.0);
            self.centered(b.x + w * 0.5, b.y + r.h * 0.5, 12.5, Weight::Medium, shade(1.0 - 0.95 * near, if over { 1.0 } else { 0.72 + 0.28 * near }), l);
            if hit {
                out = Some(k);
            }
        }
        out
    }
    /// A round spot of color.
    pub fn swatch(&mut self, name: &str, r: Rect, c: [u8; 3], on: bool) -> bool {
        let i = id(name);
        let (over, hit) = self.press(i, r);
        let (glow, lit) = (self.ease(i, over as u32 as f32), self.ease(i ^ 1, on as u32 as f32));
        let d = 3.0 * lit - 1.0 * glow;
        let b = r.inset(d.max(-1.0));
        let f = c.map(|x| x as f32 / 255.0);
        self.fade_fill(b, b.w * 0.5, [(f[0] * 1.06).min(1.0), (f[1] * 1.06).min(1.0), (f[2] * 1.06).min(1.0), 1.0], [f[0] * 0.90, f[1] * 0.90, f[2] * 0.90, 1.0]);
        self.ring(b, b.w * 0.5, 1.0, ink(0.20));
        if lit > 0.02 {
            self.ring(r.inset(-1.0), r.w * 0.5 + 1.0, 1.75, ink(lit));
        }
        hit
    }
    /// A field for any color: how strong and how light, and a strip for the hue. `hsv` belongs to the caller, so that
    /// the hue of grey is not forgotten.
    pub fn palette(&mut self, name: &str, r: Rect, hsv: &mut [f32; 3]) -> Moved {
        let (field, strip) = (rect(r.x, r.y, r.w, r.h - 24.0), rect(r.x, r.y + r.h - 14.0, r.w, 14.0));
        let (a, b) = (id(name), id(name) ^ 5);
        self.press(a, field);
        self.press(b, strip);
        let u = |x: f32, lo: f32, w: f32| ((x - lo) / w).clamp(0.0, 1.0);
        let at = self.at;
        if self.held == a {
            (hsv[1], hsv[2]) = (u(at[0], field.x, field.w), 1.0 - u(at[1], field.y, field.h));
        }
        if self.held == b {
            hsv[0] = u(at[0], strip.x + 7.0, strip.w - 14.0).min(0.999);
        }
        self.push(field, Quad { radius: 10.0, kind: 5.0, more: hsv[0], ..Default::default() });
        self.push(strip, Quad { radius: 7.0, kind: 6.0, ..Default::default() });
        self.ring(field, 10.0, 1.0, ink(0.16));
        let p = [field.x + hsv[1] * field.w, field.y + (1.0 - hsv[2]) * field.h];
        for (c, k, w) in [(p, 7.0, 2.0), ([strip.x + 7.0 + hsv[0] * (strip.w - 14.0), strip.y + 7.0], 7.0, 2.5)] {
            self.ring(rect(c[0] - k - 1.0, c[1] - k - 1.0, 2.0 * k + 2.0, 2.0 * k + 2.0), k + 1.0, w + 1.5, shade(0.0, 0.35));
            self.ring(rect(c[0] - k, c[1] - k, 2.0 * k, 2.0 * k), k, w, WHITE);
        }
        let mine = self.held == a || self.held == b;
        Moved { now: mine && self.input.down, begun: mine && self.input.pressed, ended: mine && self.input.released }
    }
    /// A line of text that can be changed.
    pub fn field(&mut self, name: &str, r: Rect, s: &mut String, most: usize, size: f32) -> Moved {
        let i = id(name);
        let (over, _) = self.press(i, r);
        let mut m = Moved::default();
        if over && self.input.pressed {
            self.typing = i;
            m.begun = true;
        }
        let on = self.typing == i;
        if on {
            for _ in 0..self.input.erase {
                m.now |= s.pop().is_some();
            }
            for c in self.input.text.clone().chars().filter(|c| !c.is_control()) {
                if s.chars().count() < most {
                    s.push(c);
                    m.now = true;
                }
            }
            if self.input.enter || self.input.escape {
                self.typing = 0;
                m.ended = true;
            }
        }
        let glow = self.ease(i, (over || on) as u32 as f32);
        self.fill(r, 10.0, ink(0.07 * glow));
        let w = self.width(s, size, Weight::Bold);
        self.centered(r.x + r.w * 0.5, r.y + r.h * 0.5, size, Weight::Bold, ink(0.95), s);
        if on {
            self.fill(rect(r.x + (r.w + w) * 0.5 + 2.0, r.y + r.h * 0.5 - size * 0.55, 1.5, size * 1.1), 0.75, ink(0.9));
        }
        m
    }
    /// Starts a part that scrolls. Gives how far down it is. Close it with `scrolled`, saying how tall it became.
    pub fn scrolling(&mut self, name: &str, r: Rect) -> f32 {
        let i = id(name);
        if self.over(r) && self.input.wheel != 0.0 {
            self.scroll.entry(i).or_default().0 -= self.input.wheel * 64.0;
        }
        self.clip_to(r);
        let goal = self.scroll.entry(i).or_default().0;
        self.ease(i, goal)
    }
    pub fn scrolled(&mut self, name: &str, r: Rect, tall: f32) {
        self.unclip();
        let i = id(name);
        let most = (tall - r.h).max(0.0);
        let s = self.scroll.entry(i).or_default();
        s.0 = s.0.clamp(0.0, most);
        s.1 = most;
        if most > 1.0 {
            let (now, h) = (self.glow.get(&i).copied().unwrap_or(0.0), (r.h * r.h / tall).max(28.0));
            self.fill(rect(r.x + r.w + 5.0, r.y + (r.h - h) * (now / most).clamp(0.0, 1.0), 3.0, h), 1.5, ink(0.22));
        }
    }
    pub fn scroll_to(&mut self, name: &str, y: f32) {
        self.scroll.entry(id(name)).or_default().0 = y;
        self.glow.insert(id(name), y);
    }

    // --- Icons, drawn with lines on a field of 24 by 24 ---
    pub fn icon(&mut self, name: &str, c: [f32; 2], size: f32, ink: [f32; 4]) {
        let k = size / 20.0;
        let p = |x: f32, y: f32| [c[0] + (x - 12.0) * k, c[1] + (y - 12.0) * k];
        let w = (1.55 * k).max(1.05);
        let path = |me: &mut Ui, pts: &[f32]| {
            for q in pts.chunks_exact(2).collect::<Vec<_>>().windows(2) {
                me.line(p(q[0][0], q[0][1]), p(q[1][0], q[1][1]), w, ink);
            }
        };
        let ring = |me: &mut Ui, x: f32, y: f32, r: f32| me.ring(rect(p(x - r, y)[0], p(x, y - r)[1], 2.0 * r * k, 2.0 * r * k), r * k, w, ink);
        match name {
            "people" => {
                ring(self, 9.0, 8.0, 3.4);
                path(self, &[2.5, 20.0, 3.0, 16.5, 5.5, 14.3, 9.0, 13.8, 12.5, 14.3, 15.0, 16.5, 15.5, 20.0]);
                path(self, &[15.5, 5.0, 17.6, 6.0, 18.3, 8.0, 17.6, 10.0, 15.5, 11.0]);
                path(self, &[18.0, 14.2, 20.5, 16.3, 21.5, 20.0]);
            }
            "body" => {
                ring(self, 12.0, 4.6, 2.4);
                path(self, &[7.0, 14.0, 7.8, 9.6, 10.0, 8.6, 14.0, 8.6, 16.2, 9.6, 17.0, 14.0]);
                path(self, &[9.7, 9.0, 9.7, 14.5, 9.0, 21.5]);
                path(self, &[14.3, 9.0, 14.3, 14.5, 15.0, 21.5]);
            }
            "face" => {
                path(self, &[6.0, 8.0, 6.6, 15.0, 9.4, 19.6, 12.0, 21.0, 14.6, 19.6, 17.4, 15.0, 18.0, 8.0, 16.0, 4.4, 12.0, 3.0, 8.0, 4.4, 6.0, 8.0]);
                path(self, &[8.7, 10.6, 10.3, 10.6]);
                path(self, &[13.7, 10.6, 15.3, 10.6]);
                path(self, &[10.0, 16.4, 12.0, 17.0, 14.0, 16.4]);
            }
            "skin" => {
                path(self, &[12.0, 3.0, 17.0, 9.6, 18.4, 14.0, 17.0, 18.4, 12.0, 20.8, 7.0, 18.4, 5.6, 14.0, 7.0, 9.6, 12.0, 3.0]);
                path(self, &[9.0, 14.6, 10.0, 16.8, 12.0, 17.8]);
            }
            "hair" => {
                path(self, &[5.0, 20.0, 4.4, 11.0, 6.4, 6.0, 12.0, 3.4, 17.6, 6.0, 19.6, 11.0, 19.0, 20.0]);
                path(self, &[8.0, 20.0, 8.2, 12.0, 12.6, 8.4, 15.8, 12.0, 16.0, 20.0]);
            }
            "makeup" => {
                path(self, &[9.0, 11.0, 15.0, 11.0, 15.0, 21.0, 9.0, 21.0, 9.0, 11.0]);
                path(self, &[10.0, 11.0, 10.0, 6.0, 14.0, 3.0, 14.0, 11.0]);
                path(self, &[9.0, 14.0, 15.0, 14.0]);
            }
            "top" => path(self, &[8.6, 4.0, 10.0, 5.8, 12.0, 6.4, 14.0, 5.8, 15.4, 4.0, 21.0, 7.4, 19.0, 11.6, 16.6, 10.6, 16.6, 20.0, 7.4, 20.0, 7.4, 10.6, 5.0, 11.6, 3.0, 7.4, 8.6, 4.0]),
            "bottom" => {
                path(self, &[7.0, 3.0, 17.0, 3.0, 18.4, 21.0, 13.6, 21.0, 12.0, 9.0, 10.4, 21.0, 5.6, 21.0, 7.0, 3.0]);
                path(self, &[6.8, 6.0, 17.2, 6.0]);
            }
            "shoes" => {
                path(self, &[3.0, 7.0, 8.0, 7.0, 11.0, 11.0, 17.6, 13.2, 21.0, 15.4, 21.0, 18.0, 3.0, 18.0, 3.0, 7.0]);
                path(self, &[3.0, 15.6, 21.0, 15.6]);
                path(self, &[10.4, 12.6, 12.0, 10.8]);
                path(self, &[13.0, 13.4, 14.4, 11.8]);
            }
            "none" => {
                ring(self, 12.0, 12.0, 8.0);
                path(self, &[6.4, 17.6, 17.6, 6.4]);
            }
            "undo" => path(self, &[8.0, 5.0, 4.0, 9.0, 8.0, 13.0, 4.0, 9.0, 15.0, 9.0, 18.6, 10.6, 20.0, 14.0, 18.6, 17.4, 15.0, 19.0, 10.0, 19.0]),
            "redo" => path(self, &[16.0, 5.0, 20.0, 9.0, 16.0, 13.0, 20.0, 9.0, 9.0, 9.0, 5.4, 10.6, 4.0, 14.0, 5.4, 17.4, 9.0, 19.0, 14.0, 19.0]),
            "dice" => {
                path(self, &[4.5, 4.5, 19.5, 4.5, 19.5, 19.5, 4.5, 19.5, 4.5, 4.5]);
                for (x, y) in [(8.5, 8.5), (12.0, 12.0), (15.5, 15.5), (15.5, 8.5), (8.5, 15.5)] {
                    path(self, &[x - 0.25, y, x + 0.25, y]);
                }
            }
            "save" => {
                path(self, &[12.0, 4.0, 12.0, 15.0, 7.5, 10.5, 12.0, 15.0, 16.5, 10.5]);
                path(self, &[4.5, 16.0, 4.5, 20.0, 19.5, 20.0, 19.5, 16.0]);
            }
            "photo" => {
                path(self, &[3.5, 8.0, 7.6, 8.0, 9.2, 5.4, 14.8, 5.4, 16.4, 8.0, 20.5, 8.0, 20.5, 19.0, 3.5, 19.0, 3.5, 8.0]);
                ring(self, 12.0, 13.2, 3.5);
            }
            "eye" => {
                path(self, &[2.6, 12.0, 6.6, 7.4, 12.0, 5.6, 17.4, 7.4, 21.4, 12.0, 17.4, 16.6, 12.0, 18.4, 6.6, 16.6, 2.6, 12.0]);
                ring(self, 12.0, 12.0, 2.8);
            }
            "play" => path(self, &[7.5, 4.5, 19.0, 12.0, 7.5, 19.5, 7.5, 4.5]),
            "close" => {
                path(self, &[6.5, 6.5, 17.5, 17.5]);
                path(self, &[17.5, 6.5, 6.5, 17.5]);
            }
            "bin" => {
                path(self, &[4.5, 6.8, 19.5, 6.8]);
                path(self, &[9.2, 6.8, 9.8, 4.0, 14.2, 4.0, 14.8, 6.8]);
                path(self, &[6.4, 6.8, 7.4, 20.0, 16.6, 20.0, 17.6, 6.8]);
            }
            "walk" => {
                ring(self, 13.4, 4.4, 1.9);
                path(self, &[8.0, 12.0, 10.0, 8.8, 13.2, 8.4, 14.8, 11.4, 17.8, 12.8]);
                path(self, &[12.4, 9.0, 11.2, 14.4, 14.4, 17.0, 15.2, 21.2]);
                path(self, &[11.0, 14.6, 10.0, 18.0, 7.2, 21.0]);
            }
            _ => ring(self, 12.0, 12.0, 6.0),
        }
    }
}
/// Hue, strength, and lightness, each 0 to 1.
pub fn to_hsv(c: [u8; 3]) -> [f32; 3] {
    let [r, g, b] = c.map(|x| x as f32 / 255.0);
    let (hi, lo) = (r.max(g).max(b), r.min(g).min(b));
    let d = hi - lo;
    let h = if d == 0.0 {
        0.0
    } else if hi == r {
        ((g - b) / d).rem_euclid(6.0)
    } else if hi == g {
        (b - r) / d + 2.0
    } else {
        (r - g) / d + 4.0
    };
    [h / 6.0, if hi == 0.0 { 0.0 } else { d / hi }, hi]
}
pub fn from_hsv([h, s, v]: [f32; 3]) -> [u8; 3] {
    [0.0, 2.0 / 3.0, 1.0 / 3.0].map(|o| {
        let k = (((h + o).fract() * 6.0 - 3.0).abs() - 1.0).clamp(0.0, 1.0);
        (v * (1.0 - s + s * k) * 255.0).round() as u8
    })
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn colors_survive_the_palette() {
        for c in [[0, 0, 0], [255, 255, 255], [200, 30, 90], [12, 250, 3], [33, 80, 125], [128, 128, 128]] {
            assert_eq!(from_hsv(to_hsv(c)), c);
        }
    }
}
