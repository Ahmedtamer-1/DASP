//! The character creator: what the panels hold, and what they change.
use crate::{
    character::{colors, dial, options, presets, Character, Dial, Dye, Pick},
    render::PLACES,
    shots::framing,
    store::Store,
    ui::{from_hsv, id, ink, rect, shade, to_hsv, Moved, Ui, Weight},
};
use Weight::*;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Tab {
    People,
    Body,
    Face,
    Skin,
    Hair,
    Makeup,
    Top,
    Bottom,
    Shoes,
}
const TABS: [(Tab, &str, &str, &str); 9] = [
    (Tab::People, "people", "Characters", "full"),
    (Tab::Body, "body", "Body", "full"),
    (Tab::Face, "face", "Face", "face"),
    (Tab::Skin, "skin", "Skin", "face"),
    (Tab::Hair, "hair", "Hair", "face"),
    (Tab::Makeup, "makeup", "Makeup", "face"),
    (Tab::Top, "top", "Top", "upper"),
    (Tab::Bottom, "bottom", "Bottom", "legs"),
    (Tab::Shoes, "shoes", "Legs and shoes", "feet"),
];
pub const PACES: [f32; 4] = [0.0, 1.45, 3.8, 6.8];
/// What the creator asks of the program.
#[derive(Default)]
pub struct Asks {
    pub play: bool,
    pub photo: bool,
    pub settings: bool,
}
pub struct Thumbs {
    pub tex: u32,
    pub names: Vec<String>, // "tee_f", and so on, in rows of `across`.
    pub across: usize,
    pub _image: crate::vk::Image, // Lives as long as it may be drawn.
}
impl Thumbs {
    fn find(&self, name: &str) -> Option<[f32; 4]> {
        let i = self.names.iter().position(|n| n == name)?;
        let (x, y, rows) = (i % self.across, i / self.across, self.names.len().div_ceil(self.across));
        let (w, h) = (1.0 / self.across as f32, 1.0 / rows as f32);
        Some([x as f32 * w, y as f32 * h, (x + 1) as f32 * w, (y + 1) as f32 * h])
    }
}
pub struct Creator {
    pub c: Character,
    past: Vec<Character>,
    future: Vec<Character>,
    before: Option<Character>, // As it was when a dial was taken hold of.
    pub tab: Tab,
    pub yaw: f32,
    pub pitch: f32,
    pub height: f32,
    pub dist: f32,
    goal: [f32; 2],
    spin: f32,
    pub pace: usize,
    pub hidden: bool,
    hsv: [(u64, [f32; 3]); 1],
    open: u64, // The color that is being mixed.
    note: (String, f32),
    luck: u32,
    grab: bool,
    pub sideways: f32,
    pub touched: f32, // Seconds since anything changed or moved.
}
struct Page<'a> {
    ui: &'a mut Ui,
    x: f32,
    y: f32,
    w: f32,
}

impl Creator {
    pub fn new(c: Character) -> Creator {
        let (h, d) = framing("full");
        Creator { c, past: vec![], future: vec![], before: None, tab: Tab::People, yaw: 0.30, pitch: 0.04, height: h, dist: d * 1.5, goal: [h, d], spin: 0.0, pace: 0, hidden: false, hsv: [(0, [0.0; 3])], open: 0, note: (String::new(), 0.0), luck: std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map_or(1, |t| t.subsec_nanos() | 1), grab: false, sideways: 0.0, touched: 0.0 }
    }
    pub fn say(&mut self, s: impl Into<String>) {
        self.note = (s.into(), 3.0);
    }
    /// Takes over a changed character, and remembers the old one.
    fn change(&mut self, to: Character) {
        if to != self.c {
            self.past.push(std::mem::replace(&mut self.c, to));
            if self.past.len() > 200 {
                self.past.remove(0);
            }
            self.future.clear();
            self.touched = 0.0;
        }
    }
    /// While a dial is held only its end is remembered.
    fn during(&mut self, m: Moved, to: Character) {
        if m.begun && self.before.is_none() {
            self.before = Some(self.c.clone());
        }
        if m.now {
            self.c = to;
            self.touched = 0.0;
        }
        if m.ended {
            if let Some(b) = self.before.take().filter(|b| *b != self.c) {
                self.past.push(b);
                self.future.clear();
            }
        }
    }
    pub fn undo(&mut self) {
        if let Some(c) = self.past.pop() {
            self.future.push(std::mem::replace(&mut self.c, c));
            self.touched = 0.0;
        }
    }
    pub fn redo(&mut self) {
        if let Some(c) = self.future.pop() {
            self.past.push(std::mem::replace(&mut self.c, c));
            self.touched = 0.0;
        }
    }
    fn dice(&mut self) -> f32 {
        self.luck ^= self.luck << 13;
        self.luck ^= self.luck >> 17;
        self.luck ^= self.luck << 5;
        self.luck as f32 / u32::MAX as f32
    }
    /// A new person, or only new clothes or a new face, depending on what is being looked at.
    fn shuffle(&mut self) {
        let mut c = self.c.clone();
        let clothes = matches!(self.tab, Tab::Top | Tab::Bottom | Tab::Shoes | Tab::People);
        let face = matches!(self.tab, Tab::Face | Tab::Skin | Tab::Hair | Tab::Makeup | Tab::People);
        let one = |me: &mut Self, c: &mut Character, p: Pick| {
            let o = options(p);
            let k = (me.dice() * o.len() as f32) as usize % o.len();
            c.choose(p, o[k].0);
        };
        let dye = |me: &mut Self, c: &mut Character, d: Dye| {
            let o = colors(d);
            let k = (me.dice() * o.len() as f32) as usize % o.len();
            c.set_dye(d, crate::character::hex(o[k]).unwrap());
        };
        if clothes {
            for p in [Pick::Top, Pick::Bottom, Pick::Shoes, Pick::Print, Pick::Tuck, Pick::Legs, Pick::Rips] {
                one(self, &mut c, p);
            }
            for (p, v) in [(Pick::Top, "tee"), (Pick::Bottom, "jeans"), (Pick::Shoes, "sneakers")] {
                if matches!(c.pick(p), "none" | "bare") {
                    c.choose(p, v);
                }
            }
            c.choose(Pick::TopStuff, "auto");
            c.choose(Pick::BottomStuff, "auto");
            for d in [Dye::Top, Dye::Bottom, Dye::Shoes, Dye::Accent] {
                dye(self, &mut c, d);
            }
        }
        if face {
            for d in &Dial::ALL[Dial::Long as usize..=Dial::Ears as usize] {
                let v = (self.dice() + self.dice() + self.dice() - 1.5) * 0.75;
                c.set(*d, v);
            }
            for p in [Pick::Hair, Pick::Moles] {
                one(self, &mut c, p);
            }
            for d in [Dye::Skin, Dye::Hair, Dye::Eye] {
                dye(self, &mut c, d);
            }
            let f = (self.dice() - 0.5).max(0.0) * 1.8;
            c.set(Dial::Freckles, f);
        }
        if matches!(self.tab, Tab::Body | Tab::People) {
            for d in &Dial::ALL[Dial::Weight as usize..=Dial::Legs as usize] {
                let v = (self.dice() + self.dice() - 1.0) * 0.55;
                c.set(*d, v);
            }
            let v = 0.95 + 0.10 * self.dice();
            c.set(Dial::Height, v);
        }
        self.change(c);
    }

    /// Moves the camera. Call before drawing.
    pub fn aim(&mut self, ui: &Ui, dt: f32, pixels: [f32; 2], covered: bool) {
        let i = &ui.input;
        if i.pressed && !covered {
            self.grab = true;
        }
        if !i.down {
            self.grab = false;
        }
        if self.grab {
            self.spin = -pixels[0] * 0.006 / dt.max(0.004);
            self.yaw += -pixels[0] * 0.006;
            self.pitch = (self.pitch + pixels[1] * 0.004).clamp(-0.45, 1.1);
            self.touched = if pixels != [0.0; 2] { 0.0 } else { self.touched };
        } else {
            self.spin *= (-dt * 5.0).exp();
            if self.spin.abs() < 0.02 {
                self.spin = 0.0;
            }
            self.yaw += self.spin * dt;
        }
        if !covered && i.wheel != 0.0 {
            self.goal[1] = (self.goal[1] * (-i.wheel * 0.12).exp()).clamp(0.28, 6.5);
            self.touched = 0.0;
        }
        let k = 1.0 - (-dt * 7.0).exp();
        for (v, g) in [(&mut self.height, self.goal[0]), (&mut self.dist, self.goal[1])] {
            let d = g - *v;
            *v += if d.abs() < 0.0008 { d } else { d * k };
            if d.abs() > 0.0008 {
                self.touched = 0.0;
            }
        }
        if self.spin != 0.0 {
            self.touched = 0.0;
        }
        self.touched += dt;
        self.note.1 -= dt;
    }
    pub fn look_at(&mut self, view: &str) {
        let (h, d) = framing(view);
        self.goal = [h, d];
    }
    pub fn go(&mut self, tab: Tab) {
        self.tab = tab;
        self.open = 0;
        self.look_at(TABS.iter().find(|t| t.0 == tab).unwrap().3);
    }

    // --- The screen ---
    pub fn show(&mut self, ui: &mut Ui, store: &mut Store, thumbs: Option<&Thumbs>, rays: bool, status: &str) -> Asks {
        let mut asks = Asks::default();
        let m = 20.0;
        if self.hidden {
            self.sideways = 0.0;
            if ui.icon_key("show", rect(ui.w - m - 40.0, m, 40.0, 40.0), "eye", false, true) {
                self.hidden = false;
            }
            return asks;
        }
        // The rail with what there is to change.
        let rail = rect(m, (ui.h - 9.0 * 50.0 - 14.0) * 0.5, 58.0, 9.0 * 50.0 + 14.0);
        ui.glass(rail, 20.0);
        for (k, (tab, icon, title, _)) in TABS.iter().enumerate() {
            let r = rect(rail.x + 7.0, rail.y + 7.0 + k as f32 * 50.0 + 2.0, 44.0, 46.0);
            if ui.icon_key(title, r, icon, self.tab == *tab, true) {
                self.go(*tab);
                ui.scroll_to("page", 0.0);
            }
            ui.hint(r, title, false);
        }
        // The page.
        let panel = rect(rail.x + rail.w + 12.0, m, 336.0, ui.h - 2.0 * m);
        ui.glass(panel, 24.0);
        self.sideways = (panel.x + panel.w) / ui.w;
        let title = TABS.iter().find(|t| t.0 == self.tab).unwrap().2;
        ui.text(panel.x + 24.0, panel.y + 34.0, 21.0, Bold, ink(0.96), title);
        let inner = rect(panel.x + 24.0, panel.y + 64.0, panel.w - 48.0, panel.h - 80.0);
        let view = rect(inner.x - 8.0, inner.y, inner.w + 16.0, inner.h);
        let down = ui.scrolling("page", view);
        let mut p = Page { x: inner.x, y: inner.y - down + 4.0, w: inner.w, ui };
        self.page(&mut p, store, thumbs);
        let tall = p.y + down - inner.y + 12.0;
        ui.scrolled("page", view, tall);

        // Name, and going back and forth.
        let mid = (panel.x + panel.w + ui.w) * 0.5;
        let bar = rect(mid - 236.0, m, 472.0, 52.0);
        ui.glass(bar, 26.0);
        let key = |k: f32| rect(bar.x + 8.0 + k * 40.0, bar.y + 7.0, 38.0, 38.0);
        let (can_undo, can_redo) = (!self.past.is_empty(), !self.future.is_empty());
        for (k, name, icon, on) in [(0.0, "Undo", "undo", can_undo), (1.0, "Redo", "redo", can_redo), (2.0, "Surprise me", "dice", true)] {
            ui.faded(if on { 1.0 } else { 0.35 });
            if ui.icon_key(name, key(k), icon, false, true) && on {
                match icon {
                    "undo" => self.undo(),
                    "redo" => self.redo(),
                    _ => self.shuffle(),
                }
            }
            ui.faded(1.0);
        }
        let mut c = self.c.clone();
        let moved = ui.field("name", rect(bar.x + 134.0, bar.y + 9.0, bar.w - 268.0, 34.0), &mut c.name, 24, 16.0);
        self.during(moved, c);
        let end = bar.x + bar.w - 8.0;
        if ui.icon_key("photo", rect(end - 118.0, bar.y + 7.0, 38.0, 38.0), "photo", false, true) {
            asks.photo = true;
        }
        if ui.icon_key("hide", rect(end - 78.0, bar.y + 7.0, 38.0, 38.0), "eye", false, true) {
            self.hidden = true;
        }
        if ui.icon_key("save", rect(end - 38.0, bar.y + 7.0, 38.0, 38.0), "save", false, true) {
            if self.c.name.trim().is_empty() {
                self.c.name = "Unnamed".into();
            }
            let r = store.keep(&self.c);
            self.say(r.map_or_else(|e| format!("Could not save: {e}"), |_| format!("{} is saved", self.c.name)));
        }

        // Light and movement.
        let low = rect((mid - 318.0).min(ui.w - m - 148.0 - 14.0 - 636.0), ui.h - m - 62.0, 636.0, 62.0);
        ui.glass(low, 31.0);
        let names = ["Fast", "Ray traced", "Path traced"];
        if let Some(k) = ui.segments("light", rect(low.x + 12.0, low.y + 12.0, 272.0, 38.0), &names, if rays { store.set.light } else { 0 }) {
            if k > 0 && !rays {
                self.say("This graphics card cannot trace rays");
            } else {
                store.set.light = k;
                self.touched = 0.0;
            }
        }
        for (k, place) in PLACES.iter().enumerate() {
            let r = rect(low.x + 300.0 + k as f32 * 36.0, low.y + 15.0, 32.0, 32.0);
            let (over, hit) = ui.press(id(place.name), r);
            let (glow, lit) = (ui.ease(id(place.name), over as u32 as f32), ui.ease(id(place.name) ^ 1, (store.set.place == k) as u32 as f32));
            // Each is a small ball in its light.
            let [a, b] = [[0.96, 0.16], [0.98, 0.62], [0.52, 0.02], [0.86, 0.30], [0.44, 0.06]][k];
            let d = r.inset(7.0 - 2.0 * lit - glow);
            ui.fade_fill(d, d.w * 0.5, shade(a, 1.0), shade(b, 1.0));
            ui.ring(d, d.w * 0.5, 1.0, ink(0.28));
            if lit > 0.02 {
                ui.ring(r.inset(1.0), 15.0, 1.5, ink(0.85 * lit));
            }
            if hit {
                store.set.place = k;
                self.touched = 0.0;
            }
            if over {
                ui.centered(r.x + 16.0, low.y - 16.0, 12.0, Medium, ink(0.85), place.name);
            }
        }
        if let Some(k) = ui.segments("pace", rect(low.x + low.w - 148.0, low.y + 12.0, 136.0, 38.0), &["Stand", "Walk"], (self.pace > 0) as usize) {
            self.pace = k;
            self.touched = 0.0;
        }
        // Views, on the right.
        let side = rect(ui.w - m - 52.0, (ui.h - 210.0) * 0.5, 52.0, 206.0);
        ui.glass(side, 20.0);
        for (k, (label, v)) in [("All", "full"), ("Face", "face"), ("Top", "upper"), ("Legs", "legs"), ("Feet", "feet")].iter().enumerate() {
            let r = rect(side.x + 4.0, side.y + 4.0 + k as f32 * 39.8, 44.0, 38.0);
            let (over, hit) = ui.press(id(label) ^ 77, r);
            let g = ui.ease(id(label) ^ 77, over as u32 as f32);
            ui.fill(r, 14.0, ink(0.09 * g));
            ui.centered(r.x + 22.0, r.y + 19.0, 11.5, Medium, ink(0.62 + 0.38 * g), label);
            if hit {
                self.look_at(v);
            }
        }
        // Play.
        let go = rect(ui.w - m - 148.0, ui.h - m - 56.0, 148.0, 56.0);
        let (over, hit) = ui.press(id("play"), go);
        let g = ui.ease(id("play"), over as u32 as f32);
        ui.tinted(go.inset(-1.0 - g), 29.0 + g, shade(0.94, 0.90));
        ui.icon("play", [go.x + 42.0, go.y + 28.0], 17.0, shade(0.05, 1.0));
        ui.text(go.x + 62.0, go.y + 28.0, 17.0, Bold, shade(0.05, 1.0), "Play");
        asks.play = hit;
        let cog = rect(ui.w - m - 52.0, m, 52.0, 52.0);
        ui.glass(cog, 20.0);
        let (over, hit) = ui.press(id("settings"), cog);
        let g = ui.ease(id("settings"), over as u32 as f32);
        for (k, x) in [(0.0, 0.3), (1.0, 0.7), (2.0, 0.45)] {
            let y = cog.y + 19.0 + k * 7.0;
            ui.line([cog.x + 17.0, y], [cog.x + 35.0, y], 1.5, ink(0.45 + 0.4 * g));
            ui.fill(rect(cog.x + 17.0 + 18.0 * x - 2.5, y - 2.5, 5.0, 5.0), 2.5, ink(0.75 + 0.25 * g));
        }
        asks.settings = hit;
        let a = self.note.1.clamp(0.0, 1.0);
        let line = if a > 0.0 { self.note.0.clone() } else { status.to_string() };
        if !line.is_empty() {
            ui.centered(mid, low.y - 24.0 - if a > 0.0 { 0.0 } else { 14.0 }, 12.5, Medium, ink(if a > 0.0 { a } else { 0.45 }), &line);
        }
        asks
    }

    fn page(&mut self, p: &mut Page, store: &mut Store, thumbs: Option<&Thumbs>) {
        match self.tab {
            Tab::People => {
                let mut gone = None;
                for (head, list, mine) in [("Saved", store.saved.clone(), true), ("Ready made", presets(), false)] {
                    p.title(head);
                    if list.is_empty() {
                        p.ui.text(p.x, p.y + 8.0, 12.5, Regular, ink(0.45), "Characters you save are kept here.");
                        p.y += 34.0;
                    }
                    for (k, c) in list.iter().enumerate() {
                        let r = rect(p.x, p.y, p.w, 52.0);
                        let name = format!("{head}{k}");
                        let (over, hit) = p.ui.press(id(&name), r);
                        let (g, l) = (p.ui.ease(id(&name), over as u32 as f32), p.ui.ease(id(&name) ^ 1, (c.name == self.c.name) as u32 as f32));
                        p.ui.fill(r, 14.0, ink(0.045 + 0.06 * g + 0.07 * l));
                        p.ui.ring(r, 14.0, 1.0, ink(0.07 + 0.35 * l));
                        let size = |i: f32| rect(r.x + 14.0 + i * 15.0, r.y + 15.0, 22.0, 22.0);
                        for (i, d) in [Dye::Bottom, Dye::Top, Dye::Hair].iter().enumerate() {
                            let f = c.dye(*d).map(|x| x as f32 / 255.0);
                            p.ui.fill(size(i as f32), 11.0, [f[0], f[1], f[2], 1.0]);
                            p.ui.ring(size(i as f32), 11.0, 1.25, ink(0.30));
                        }
                        p.ui.text(r.x + 80.0, r.y + 26.0, 14.0, Medium, ink(0.92), &c.name);
                        let bin = rect(r.x + r.w - 44.0, r.y + 8.0, 36.0, 36.0);
                        let on_bin = mine && p.ui.icon_key(&format!("{name}bin"), bin, "bin", false, true);
                        if on_bin {
                            gone = Some(k);
                        } else if hit {
                            self.change(c.clone());
                        }
                        p.y += 60.0;
                    }
                    p.y += 8.0;
                }
                if let Some(k) = gone {
                    let c = store.saved.remove(k);
                    let r = store.write();
                    self.say(r.map_or_else(|e| format!("Could not save: {e}"), |_| format!("{} is deleted", c.name)));
                }
            }
            Tab::Body => {
                self.words(p, "Body", Pick::Body);
                p.title("Build");
                self.dials(p, &[Dial::Height, Dial::Weight, Dial::Muscle]);
                p.title("Shape");
                self.dials(p, &[Dial::Shoulders, Dial::Chest, Dial::Waist, Dial::Hips, Dial::Arms, Dial::Legs, Dial::Neck]);
                self.dye(p, "Base layer", Dye::Base);
                self.reset(p, Dial::Height, Dial::Neck);
            }
            Tab::Face => {
                self.words(p, "Expression", Pick::Mood);
                p.title("Head");
                self.dials(p, &[Dial::Head, Dial::Long, Dial::Jaw, Dial::Chin, Dial::Cheeks, Dial::Ears]);
                p.title("Eyes");
                self.dials(p, &[Dial::EyeSize, Dial::EyeGap, Dial::EyeTilt, Dial::BrowHeight]);
                self.dye(p, "Eye color", Dye::Eye);
                p.title("Nose");
                self.dials(p, &[Dial::NoseWide, Dial::NoseLong, Dial::NoseTip]);
                p.title("Mouth");
                self.dials(p, &[Dial::LipFull, Dial::Mouth]);
                self.reset(p, Dial::Head, Dial::Ears);
            }
            Tab::Skin => {
                self.dye(p, "Tone", Dye::Skin);
                p.title("Surface");
                self.dials(p, &[Dial::Pores, Dial::Oil, Dial::Flush, Dial::Veins, Dial::Age]);
                p.title("Small hairs");
                self.dials(p, &[Dial::Down, Dial::BodyHair]);
                p.title("Marks");
                self.dials(p, &[Dial::Freckles]);
                self.words(p, "Moles", Pick::Moles);
                self.words(p, "Scar", Pick::Scar);
            }
            Tab::Hair => {
                self.cards(p, "Style", Pick::Hair, thumbs);
                self.dye(p, "Hair color", Dye::Hair);
                p.title("Shape");
                self.dials(p, &[Dial::HairLength, Dial::HairBody, Dial::Curl, Dial::Grey]);
                p.title("Face");
                self.dials(p, &[Dial::Brows, Dial::Stubble]);
            }
            Tab::Makeup => {
                p.title("Eyes");
                self.dials(p, &[Dial::Liner, Dial::Shadow]);
                self.dye(p, "Eyeshadow color", Dye::Shade);
                self.words(p, "Lips", Pick::Lips);
                if self.c.pick(Pick::Lips) == "own" {
                    self.dye(p, "Lip color", Dye::Lip);
                }
                self.dials(p, &[Dial::Gloss]);
                p.title("Cheeks");
                self.dials(p, &[Dial::Blush]);
            }
            Tab::Top => {
                self.cards(p, "", Pick::Top, thumbs);
                if self.c.pick(Pick::Top) != "none" {
                    self.dye(p, "Color", Dye::Top);
                    if self.c.can_print() {
                        self.words(p, "Print", Pick::Print);
                        if self.c.pick(Pick::Print) != "plain" {
                            self.dye(p, "Print color", Dye::Accent);
                        }
                    }
                    if self.c.can_tuck() {
                        self.words(p, "Hem", Pick::Tuck);
                    }
                    self.words(p, "Fabric", Pick::TopStuff);
                }
                self.undress(p);
            }
            Tab::Bottom => {
                self.cards(p, "", Pick::Bottom, thumbs);
                if self.c.pick(Pick::Bottom) != "none" {
                    self.dye(p, "Color", Dye::Bottom);
                    if self.c.can_rip() {
                        self.words(p, "Wear", Pick::Rips);
                    }
                    self.words(p, "Fabric", Pick::BottomStuff);
                }
                self.undress(p);
            }
            Tab::Shoes => {
                self.cards(p, "Shoes", Pick::Shoes, thumbs);
                if self.c.pick(Pick::Shoes) != "bare" {
                    self.dye(p, "Color", Dye::Shoes);
                    if self.c.pick(Pick::Shoes) == "sneakers" {
                        self.dye(p, "Stripe", Dye::Accent);
                    }
                }
                self.words(p, "Tights", Pick::Legs);
                if !self.c.can_tights() && self.c.pick(Pick::Legs) != "bare" {
                    p.ui.text(p.x, p.y, 12.0, Regular, ink(0.45), "Seen under skirts, shorts, or on their own.");
                    p.y += 26.0;
                }
                self.undress(p);
            }
        }
    }
    fn undress(&mut self, p: &mut Page) {
        p.y += 6.0;
        if p.ui.key("undress", rect(p.x, p.y, p.w, 40.0), "Take everything off", false) {
            let mut c = self.c.clone();
            c.undress();
            self.change(c);
            self.look_at("full");
        }
        p.y += 52.0;
    }
    fn reset(&mut self, p: &mut Page, from: Dial, to: Dial) {
        if p.ui.key("reset", rect(p.x, p.y, p.w, 40.0), "Back to usual", false) {
            let mut c = self.c.clone();
            for d in &Dial::ALL[from as usize..=to as usize] {
                c.set(*d, dial(*d).3);
            }
            self.change(c);
        }
        p.y += 52.0;
    }
    fn dials(&mut self, p: &mut Page, list: &[Dial]) {
        for d in list {
            let (title, lo, hi, usual) = dial(*d);
            let mut v = self.c.get(*d);
            let m = p.ui.slider(d.key(), rect(p.x, p.y, p.w, 46.0), title, &mut v, lo, hi, usual);
            let mut c = self.c.clone();
            c.set(*d, v);
            self.during(m, c);
            p.y += 52.0;
        }
        p.y += 6.0;
    }
    fn words(&mut self, p: &mut Page, title: &str, pick: Pick) {
        p.title(title);
        let (mut x, now) = (p.x, self.c.pick(pick));
        for (v, label) in options(pick) {
            let w = p.ui.width(label, 12.5, Medium) + 28.0;
            if x + w > p.x + p.w {
                x = p.x;
                p.y += 40.0;
            }
            if p.ui.key(&format!("{}{v}", pick.key()), rect(x, p.y, w, 34.0), label, now == *v) {
                let mut c = self.c.clone();
                c.choose(pick, v);
                self.change(c);
            }
            x += w + 7.0;
        }
        p.y += 52.0;
    }
    /// Pictures to choose from, three in a row.
    fn cards(&mut self, p: &mut Page, title: &str, pick: Pick, thumbs: Option<&Thumbs>) {
        if !title.is_empty() {
            p.title(title);
        }
        let (w, h) = ((p.w - 16.0) / 3.0, 112.0);
        for (k, (v, label)) in options(pick).iter().enumerate() {
            let r = rect(p.x + (k % 3) as f32 * (w + 8.0), p.y + (k / 3) as f32 * (h + 8.0), w, h);
            let i = id(pick.key()) ^ id(v);
            let (over, hit) = p.ui.press(i, r);
            let (g, l) = (p.ui.ease(i, over as u32 as f32), p.ui.ease(i ^ 1, (self.c.pick(pick) == *v) as u32 as f32));
            p.ui.fade_fill(r, 14.0, ink(0.10 + 0.07 * g + 0.08 * l), ink(0.035 + 0.05 * g + 0.05 * l));
            let sex = self.c.pick(Pick::Body);
            let (pic, mid) = (rect(r.x + 6.0, r.y + 4.0, r.w - 12.0, 82.0), rect(r.x, r.y, r.w, 86.0).mid());
            match thumbs.and_then(|t| t.find(&format!("{v}_{sex}")).map(|uv| (t.tex, uv))) {
                Some((tex, uv)) => {
                    let s = pic.h.min(pic.w);
                    p.ui.picture(rect(pic.x + (pic.w - s) * 0.5, pic.y + (pic.h - s) * 0.5, s, s), 0.0, tex, uv, 0.84 + 0.16 * g.max(l));
                }
                None => p.ui.icon("none", mid, 26.0, ink(0.45 + 0.4 * g.max(l))),
            }
            p.ui.centered(r.x + r.w * 0.5, r.y + h - 15.0, 11.0, Medium, ink(0.66 + 0.34 * g.max(l)), label);
            p.ui.ring(r, 14.0, 1.0 + 0.75 * l, ink(0.08 + 0.10 * g + 0.72 * l));
            if hit {
                let mut c = self.c.clone();
                c.choose(pick, v);
                self.change(c);
            }
        }
        p.y += options(pick).len().div_ceil(3) as f32 * (h + 8.0) + 12.0;
    }
    /// A row of colors, and a palette for any other.
    fn dye(&mut self, p: &mut Page, title: &str, d: Dye) {
        p.title(title);
        let (now, i) = (self.c.dye(d), id(d.key()));
        let (size, gap) = (27.0, 6.0);
        let (mut x, mut any) = (p.x, false);
        for h in colors(d) {
            if x + size > p.x + p.w {
                x = p.x;
                p.y += size + gap;
            }
            let c = crate::character::hex(h).unwrap();
            any |= c == now;
            if p.ui.swatch(&format!("{}{h}", d.key()), rect(x, p.y, size, size), c, c == now) {
                let mut to = self.c.clone();
                to.set_dye(d, c);
                self.change(to);
                self.hsv[0].0 = 0;
            }
            x += size + gap;
        }
        if x + size > p.x + p.w {
            x = p.x;
            p.y += size + gap;
        }
        // The last one opens the palette.
        let r = rect(x, p.y, size, size);
        let (over, hit) = p.ui.press(i, r);
        let g = p.ui.ease(i, (over || self.open == i) as u32 as f32);
        if !any {
            let f = now.map(|x| x as f32 / 255.0);
            p.ui.fill(r.inset(3.0), size * 0.5, [f[0], f[1], f[2], 1.0]);
        }
        p.ui.ring(r, size * 0.5, if any { 1.0 } else { 1.75 }, ink(if any { 0.30 + 0.5 * g } else { 1.0 }));
        let (m, dark) = (r.mid(), !any && to_hsv(now)[2] > 0.7);
        let c = shade(if dark { 0.0 } else { 1.0 }, 0.6 + 0.4 * g);
        p.ui.line([m[0] - 5.0, m[1]], [m[0] + 5.0, m[1]], 1.5, c);
        p.ui.line([m[0], m[1] - 5.0], [m[0], m[1] + 5.0], 1.5, c);
        if hit {
            self.open = if self.open == i { 0 } else { i };
        }
        p.y += size + 14.0;
        if self.open == i {
            if self.hsv[0].0 != i || from_hsv(self.hsv[0].1) != now {
                self.hsv[0] = (i, to_hsv(now));
            }
            let mut hsv = self.hsv[0].1;
            let m = p.ui.palette(d.key(), rect(p.x, p.y, p.w, 168.0), &mut hsv);
            self.hsv[0].1 = hsv;
            let mut to = self.c.clone();
            to.set_dye(d, from_hsv(hsv));
            self.during(Moved { now: m.now && to != self.c, ..m }, to);
            p.y += 182.0;
        }
        p.y += 6.0;
    }
}
impl Page<'_> {
    fn title(&mut self, s: &str) {
        self.ui.text(self.x, self.y + 8.0, 12.0, Bold, ink(0.50), s);
        self.y += 26.0;
    }
}
/// A sheet in the middle for settings. Gives whether it was closed.
pub fn settings(ui: &mut Ui, store: &mut Store, rays: bool, card: &str, fps: f32, scale: f32) -> bool {
    let r = rect((ui.w - 440.0) * 0.5, (ui.h - 440.0) * 0.5, 440.0, 440.0);
    ui.shield = false;
    ui.fill(rect(0.0, 0.0, ui.w, ui.h), 0.0, shade(0.0, 0.30));
    ui.tinted(r, 26.0, shade(0.05, 0.55));
    ui.covered = true;
    ui.text(r.x + 28.0, r.y + 40.0, 21.0, Bold, ink(0.96), "Settings");
    let mut close = ui.icon_key("close", rect(r.x + r.w - 58.0, r.y + 20.0, 38.0, 38.0), "close", false, true);
    let mut y = r.y + 84.0;
    let mut row = |ui: &mut Ui, title: &str, on: &mut bool| {
        ui.text(r.x + 28.0, y + 18.0, 14.0, Medium, ink(0.86), title);
        if let Some(k) = ui.segments(title, rect(r.x + r.w - 148.0, y, 120.0, 36.0), &["Off", "On"], *on as usize) {
            *on = k == 1;
        }
        y += 50.0;
    };
    row(ui, "Full screen", &mut store.set.full);
    row(ui, "Wait for the screen (no tearing)", &mut store.set.sync);
    row(ui, "Ray traced light in the game", &mut store.set.game_rays);
    row(ui, "Lens flare", &mut store.set.flare);
    row(ui, "Sound", &mut store.set.sound);
    ui.text(r.x + 28.0, y + 18.0, 14.0, Medium, ink(0.86), "Sharpness");
    let steps = [0, 10, 7, 5];
    if let Some(k) = ui.segments("sharp", rect(r.x + r.w - 268.0, y, 240.0, 36.0), &["Auto", "Full", "70%", "50%"], steps.iter().position(|s| *s == store.set.scale).unwrap_or(0)) {
        store.set.scale = steps[k];
    }
    ui.text(r.x + 28.0, r.y + r.h - 26.0, 11.5, Regular, ink(0.45), &format!("{card}{} · {fps:.0} frames a second · {:.0}%", if rays { "" } else { " · no ray tracing" }, scale * 100.0));
    close |= ui.input.escape || ui.input.pressed && !r.has(ui.pointer());
    close
}
