//! The window, and what happens in it: the creator, and the course.
use crate::{
    character::{presets, Character, Pick},
    creator::{settings, Asks, Creator, Thumbs, PACES},
    game::{Course, CROUCH, JUMP, SPRINT, WALK},
    person::{Hero, Library, Wardrobe},
    render::{Light, Piece, Renderer, View},
    shots::{camera, floor, save},
    sound::Sound,
    store::Store,
    ui::{id, ink, rect, shade, Input, Ui, Weight},
    vk::{Gpu, G},
};
use glam::vec3;
use std::{
    collections::HashSet,
    sync::Arc,
    time::{Duration, Instant},
};
use winit::{
    application::ApplicationHandler,
    event::*,
    event_loop::{ActiveEventLoop, ControlFlow, EventLoop},
    keyboard::{KeyCode, PhysicalKey},
    window::{CursorGrabMode, Fullscreen, Window, WindowId},
};

#[derive(PartialEq, Clone, Copy)]
enum Mode {
    Creator,
    Playing,
    Paused,
}
pub struct App {
    window: Option<Arc<Window>>,
    stage: Option<Stage>,
    frames: Option<(String, u32)>, // For checks: takes a picture after so many frames, and ends.
    script: Vec<(u32, String)>,
    size: (f64, f64),
    pub failed: Option<String>,
}
struct Stage {
    gpu: G,
    r: Renderer,
    lib: Arc<Library>,
    wardrobe: Wardrobe,
    hero: Hero,
    creator: Creator,
    store: Store,
    ui: Ui,
    thumbs: Option<Thumbs>,
    floors: Vec<Vec<Piece>>,
    course: Option<Course>,
    sound: Sound,
    pads: Option<gilrs::Gilrs>,
    mode: Mode,
    panel: bool, // Settings are open.
    size: [u32; 2],
    dirty: bool,
    input: Input,
    moved: [f32; 2],
    turn: [f32; 2],
    keys: HashSet<KeyCode>,
    walk: bool, // X changes between a jog and a walk.
    last: Instant,
    clicked: (Instant, [f32; 2]),
    time: f32,
    fps: f32,
    calm: f32, // Seconds since the scale changed.
    still: f32,
    photo: bool,
    was: (bool, bool),
    count: u32,
    error: String,
    quit: bool,
    seen: Option<(View, f32)>,
}
/// What cannot be changed while the clothes hang: these need a new fitting.
fn needs_fitting(a: &Character, b: &Character) -> bool {
    use Pick::*;
    [Body, Hair, Top, Tuck, Bottom, Rips, Legs, Shoes, TopStuff, BottomStuff].iter().any(|p| a.pick(*p) != b.pick(*p))
}

impl Stage {
    fn new(w: &Window) -> Result<Stage, String> {
        let gpu = Gpu::new(Some(w), std::env::var("DASP_RAYS").is_ok_and(|v| v == "off"))?;
        let mut r = Renderer::new(gpu.clone(), ash::vk::Format::B8G8R8A8_UNORM);
        let store = Store::open();
        let s = w.inner_size();
        r.resize(s.width, s.height, store.set.sync);
        let (lib, wardrobe) = (Arc::new(Library::default()), Wardrobe::default());
        let c = store.last.clone().unwrap_or_else(|| presets().remove(0));
        lib.read_ahead(&c);
        let hero = Hero::new(&gpu, &lib, &wardrobe, &c, None)?;
        let floors = (0..crate::render::PLACES.len()).map(|p| vec![floor(&gpu, p)]).collect();
        let thumbs = crate::shots::load_thumbs(&gpu);
        for c in presets().iter().chain(&store.saved) {
            lib.read_ahead(c);
        }
        let (sound, was) = (Sound::new(store.set.sound), (store.set.sync, false));
        let now = Instant::now();
        Ok(Stage { gpu, r, lib, wardrobe, hero, creator: Creator::new(c), store, ui: Ui::new(), thumbs, floors, course: None, sound, pads: gilrs::Gilrs::new().ok(), mode: Mode::Creator, panel: false, size: [s.width, s.height], dirty: false, input: Input::default(), moved: [0.0; 2], turn: [0.0; 2], keys: HashSet::new(), walk: false, last: now, clicked: (now, [-99.0; 2]), time: 0.0, fps: 60.0, calm: 0.0, still: 0.0, photo: false, was, count: 0, error: String::new(), quit: false, seen: None })
    }
    /// Lets the shown character follow the edited one.
    fn follow(&mut self, dt: f32) {
        let c = &self.creator.c;
        let settle = self.hero.settle(dt);
        if *c == self.hero.c && !settle {
            return;
        }
        if needs_fitting(c, &self.hero.c) || settle {
            if !self.lib.ready(c) {
                self.lib.read_ahead(c);
                return;
            }
            match Hero::new(&self.gpu, &self.lib, &self.wardrobe, c, Some(&mut self.hero)) {
                Ok(h) => self.hero = h,
                Err(e) => {
                    self.error = e;
                    self.creator.undo();
                }
            }
        } else {
            self.hero.sculpt(c);
        }
        self.creator.touched = 0.0;
    }
    fn play(&mut self, w: &Window) {
        self.store.last = Some(self.creator.c.clone());
        if let Err(e) = self.store.write() {
            eprintln!("{e}");
        }
        let fresh = self.course.is_none();
        let course = self.course.get_or_insert_with(|| Course::new(&self.gpu));
        if fresh {
            course.restart(&mut self.hero);
        } else {
            course.embody(&self.hero);
        }
        self.enter(w, Mode::Playing);
    }
    fn enter(&mut self, w: &Window, m: Mode) {
        self.mode = m;
        self.keys.clear();
        self.turn = [0.0; 2];
        let hold = m == Mode::Playing;
        if hold {
            w.set_cursor_grab(CursorGrabMode::Locked).or_else(|_| w.set_cursor_grab(CursorGrabMode::Confined)).ok();
        } else {
            w.set_cursor_grab(CursorGrabMode::None).ok();
        }
        w.set_cursor_visible(!hold);
    }
    fn controls(&mut self, dt: f32) -> (u32, [f32; 2], [f32; 2]) {
        use KeyCode::*;
        let on = |a: KeyCode, b: KeyCode| self.keys.contains(&a) || self.keys.contains(&b);
        let n = |x: bool| x as u32 as f32;
        let mut go = [n(on(KeyD, ArrowRight)) - n(on(KeyA, ArrowLeft)), n(on(KeyW, ArrowUp)) - n(on(KeyS, ArrowDown))];
        let mut b = n(self.keys.contains(&Space)) as u32 * JUMP | on(ShiftLeft, ShiftRight) as u32 * SPRINT | (on(ControlLeft, KeyC) as u32) * CROUCH | self.walk as u32 * WALK;
        let mut look = std::mem::take(&mut self.turn);
        if let Some(p) = &mut self.pads {
            while p.next_event().is_some() {}
            if let Some((_, p)) = p.gamepads().next() {
                use gilrs::{Axis::*, Button::*};
                let dead = |a| Some(p.value(a)).filter(|v: &f32| v.abs() > 0.15).unwrap_or(0.0);
                go = [go[0] + dead(LeftStickX), go[1] + dead(LeftStickY)];
                look = [look[0] + dead(RightStickX) * 1100.0 * dt, look[1] + dead(RightStickY) * 750.0 * dt];
                let any = |l: &[gilrs::Button]| l.iter().any(|x| p.is_pressed(*x)) as u32;
                b |= any(&[South]) * JUMP | any(&[LeftThumb, RightTrigger2]) * SPRINT | any(&[East, LeftTrigger2]) * CROUCH;
            }
        }
        (b, go.map(|x| x.clamp(-1.0, 1.0)), look)
    }
    fn key(&mut self, w: &Window, k: KeyCode) {
        use KeyCode::*;
        match (self.mode, k) {
            (_, F11) => self.store.set.full ^= true,
            (_, F2) => self.photo = true,
            (Mode::Playing, Escape | KeyP) => self.enter(w, Mode::Paused),
            (Mode::Paused, Escape | KeyP) if !self.panel => self.enter(w, Mode::Playing),
            (Mode::Playing, KeyR) => {
                if let Some(c) = &mut self.course {
                    c.restart(&mut self.hero);
                }
            }
            (Mode::Playing, KeyX) => {
                self.walk ^= true;
                let s = if self.walk { "Walking" } else { "Jogging" };
                if let Some(c) = &mut self.course {
                    c.say(s, 0.9);
                }
            }
            (Mode::Playing, KeyL) => {
                self.store.set.flare ^= true;
                let s = if self.store.set.flare { "Lens flare on" } else { "Lens flare off" };
                if let Some(c) = &mut self.course {
                    c.say(s, 1.2);
                }
            }
            (Mode::Creator, KeyH) if self.ui.typing == 0 => self.creator.hidden ^= true,
            (Mode::Creator, KeyZ | KeyY) if self.keys.contains(&ControlLeft) || self.keys.contains(&ControlRight) => {
                if k == KeyY || self.keys.contains(&ShiftLeft) {
                    self.creator.redo()
                } else {
                    self.creator.undo()
                }
            }
            _ => {}
        }
    }
    fn frame(&mut self, w: &Window) {
        let now = Instant::now();
        let dt = (now - self.last).as_secs_f32().min(0.1);
        self.last = now;
        self.time += dt;
        self.fps += (1.0 / dt.max(1e-4) - self.fps) * 0.05;
        let set = (self.store.set.sync, self.store.set.full);
        if set != self.was {
            if set.1 != self.was.1 {
                w.set_fullscreen(set.1.then_some(Fullscreen::Borderless(None)));
            }
            self.dirty = true;
            self.was = set;
        }
        self.sound.on = self.store.set.sound;
        if self.dirty && self.size[0] > 0 && self.size[1] > 0 {
            self.r.resize(self.size[0], self.size[1], self.store.set.sync);
            self.dirty = false;
        }
        let Some(swap) = &self.r.swap else { return };
        let (pw, ph) = (swap.w, swap.h);
        if self.size[0] == 0 || self.size[1] == 0 {
            std::thread::sleep(Duration::from_millis(30));
            return;
        }
        let aspect = pw as f32 / ph as f32;
        self.sharpness(dt);
        // Everything of the interface fits in the window, however small that is.
        let sf = w.scale_factor() as f32;
        let unit = sf * (ph as f32 / sf / 700.0).min(pw as f32 / sf / 1262.0).clamp(0.5, 1.0).max(if sf < 1.01 { (ph as f32 / 1250.0).min(2.0) } else { 0.0 });
        let input = std::mem::take(&mut self.input);
        let held = input.down;
        let (mouse, pressed) = (input.mouse, input.pressed);
        if pressed {
            let (t, at) = self.clicked;
            let twice = (now - t).as_secs_f32() < 0.35 && (at[0] - mouse[0]).abs() + (at[1] - mouse[1]).abs() < 8.0;
            self.clicked = (now, mouse);
            self.ui.begin(Input { double: twice, ..input }, pw, ph, unit, dt);
        } else {
            self.ui.begin(input, pw, ph, unit, dt);
        }
        self.input = Input { mouse, down: held, ..Input::default() };
        let moved = std::mem::take(&mut self.moved);

        let rays = self.gpu.rays.is_some();
        let light = [Light::Fast, Light::Traced, Light::Path][if rays { self.store.set.light } else { 0 }];
        let view;
        if self.mode == Mode::Creator {
            let mut asks = Asks::default();
            if self.panel {
                // Behind the sheet everything can be seen, but not pressed.
                self.ui.shield = true;
            }
            let waiting = if self.lib.ready(&self.creator.c) { String::new() } else { "Fetching".to_string() };
            if !self.error.is_empty() {
                self.creator.say(std::mem::take(&mut self.error));
            }
            let status = if light == Light::Path && self.r.samples > 0 { format!("{} samples", self.r.samples) } else { waiting };
            let shown = self.creator.show(&mut self.ui, &mut self.store, self.thumbs.as_ref(), rays, &status);
            if self.panel {
                if settings(&mut self.ui, &mut self.store, rays, &self.gpu.name, self.fps, self.r.scale) {
                    self.panel = false;
                    self.store.write().ok();
                }
            } else {
                asks = shown;
            }
            let covered = self.ui.covered || self.ui.held != 0;
            self.creator.aim(&self.ui, dt, [moved[0] / unit, moved[1] / unit], covered);
            self.follow(dt);
            let calm = self.creator.touched > 1.2 && self.creator.pace == 0;
            let freeze = light == Light::Path && calm;
            let c = &self.creator;
            let side = self.ui.ease(id("sideways"), c.sideways);
            let tall = c.c.get(crate::character::Dial::Height);
            let (vp, eye, fov) = camera(c.height * tall, c.dist, c.yaw, c.pitch, aspect, side);
            if !freeze {
                let speed = PACES[c.pace];
                // Standing, the eyes stay on the camera.
                let d = c.dist;
                let look = if speed > 0.0 { [0.0; 3] } else { [c.yaw.sin() * c.pitch.cos(), c.pitch.sin() + (c.height - 1.6) / d, c.yaw.cos() * c.pitch.cos()] };
                let p = self.hero.rig.walk(dt, speed, look);
                self.hero.feel = crate::person::face::Feel { speed, ..Default::default() };
                self.hero.watch = (speed == 0.0).then(|| eye - vec3(0.0, 1.62 * tall, 0.0));
                self.hero.step(p, [0.0; 3]);
                self.still = 0.0;
            } else {
                self.still += dt;
            }
            view = View { vp, eye, fov_scale: fov, light, place: Some(self.store.set.place), focus: vec3(0.0, 0.9, 0.0), time: self.time, flare: 0.0, still: freeze, cut: false, hair: 1.0 };
            self.photo |= asks.photo;
            self.panel |= asks.settings;
            if asks.play && self.hero.c == self.creator.c {
                self.play(w);
            }
        } else {
            let running = self.mode == Mode::Playing;
            let (buttons, go, look) = if running { self.controls(dt) } else { (0, [0.0; 2], [0.0; 2]) };
            let course = self.course.as_mut().unwrap();
            course.step(&mut self.hero, if running { dt } else { 0.0 }, aspect, buttons, go, look, &self.sound);
            course.show(&mut self.ui, running);
            self.still = if running { 0.0 } else { self.still + dt };
            // While the game rests there is time to trace the picture in full.
            let light = if running { if self.store.set.game_rays { Light::Traced } else { Light::Fast } } else if light == Light::Path { Light::Path } else if self.store.set.game_rays { Light::Traced } else { Light::Fast };
            view = course.view(light, self.time, !running && self.still > 0.05, self.store.set.flare as u32 as f32);
            if !running {
                self.pause(w);
            }
        }
        self.ui.end();
        self.r.atlas = self.ui.letters(&self.gpu);
        let things = match self.mode {
            Mode::Creator => &mut self.floors[self.store.set.place],
            _ if view.place.is_some() => &mut self.floors[self.store.set.place],
            _ => &mut self.course.as_mut().unwrap().things,
        };
        let mut note = None;
        if std::mem::take(&mut self.photo) {
            let px = self.r.picture(&view, Some(&mut self.hero), things, &[], unit, pw, ph, true);
            let path = self.store.picture();
            let s = match save(&path.to_string_lossy(), pw, ph, &px) {
                Ok(()) => format!("Saved {}", path.display()),
                Err(e) => e,
            };
            note = Some(s);
        }
        self.dirty |= !self.r.window(&view, Some(&mut self.hero), things, &self.ui.quads, unit);
        if let Some(s) = note {
            match &mut self.course {
                Some(c) if self.mode != Mode::Creator => c.say("Picture saved", 1.2),
                _ => self.creator.say(s),
            }
        }
        self.count += 1;
        self.seen = Some((view, unit));
    }
    fn pause(&mut self, w: &Window) {
        let ui = &mut self.ui;
        ui.shield = self.panel;
        let r = rect(28.0, (ui.h - 340.0) * 0.5, 280.0, 340.0);
        ui.glass(r, 24.0);
        ui.text(r.x + 28.0, r.y + 40.0, 22.0, Weight::Bold, ink(0.96), "Paused");
        let mut pick = None;
        for (k, s) in ["Resume", "Start over", "Character", "Settings", "Quit"].iter().enumerate() {
            if ui.key(s, rect(r.x + 24.0, r.y + 72.0 + k as f32 * 49.0, r.w - 48.0, 41.0), s, k == 0) {
                pick = Some(k);
            }
        }
        ui.fill(rect(0.0, ui.h - 44.0, ui.w, 44.0), 0.0, shade(0.0, 0.28));
        ui.centered(ui.w * 0.5, ui.h - 22.0, 12.5, Weight::Medium, ink(0.75), "W A S D move    Space jump or climb    Shift sprint    X walk or jog    Ctrl crouch or slide    R start over    L lens flare    F2 picture    Esc pause");
        if self.panel && settings(ui, &mut self.store, self.gpu.rays.is_some(), &self.gpu.name, self.fps, self.r.scale) {
            self.panel = false;
            self.store.write().ok();
        }
        match pick {
            Some(0) => self.enter(w, Mode::Playing),
            Some(1) => {
                self.course.as_mut().unwrap().restart(&mut self.hero);
                self.enter(w, Mode::Playing);
            }
            Some(2) => {
                self.hero.freshen();
                self.enter(w, Mode::Creator);
            }
            Some(3) => self.panel = true,
            Some(4) => self.quit = true,
            _ => {}
        }
    }
    /// Draws fewer points when the card cannot keep up, and more when it can.
    fn sharpness(&mut self, dt: f32) {
        self.calm += dt;
        let want = match self.store.set.scale {
            0 if self.r.gpu_ms > 0.0 && self.calm > 1.0 => {
                let steps = [0.5f32, 0.6, 0.7, 0.85, 1.0];
                let k = steps.iter().position(|s| (s - self.r.scale).abs() < 0.01).unwrap_or(4);
                let goal = 15.0;
                let path = self.r.samples > 0; // That adjusts itself in another way.
                if !path && self.r.gpu_ms > goal && k > 0 {
                    steps[k - 1]
                } else if !path && k < 4 && self.r.gpu_ms * (steps[k + 1] / steps[k]).powi(2) < goal * 0.75 {
                    steps[k + 1]
                } else {
                    return;
                }
            }
            0 => return,
            s => s as f32 / 10.0,
        };
        if want != self.r.scale {
            self.r.scale = want;
            self.calm = 0.0;
            self.r.gpu_ms = 0.0;
        }
    }
}
impl ApplicationHandler for App {
    fn resumed(&mut self, el: &ActiveEventLoop) {
        if self.window.is_some() {
            return;
        }
        let a = Window::default_attributes().with_title("DASP").with_inner_size(winit::dpi::LogicalSize::new(self.size.0, self.size.1)).with_min_inner_size(winit::dpi::LogicalSize::new(760.0, 480.0));
        let made = el.create_window(a).map_err(|e| e.to_string()).and_then(|w| {
            let w = Arc::new(w);
            let s = Stage::new(&w)?;
            Ok((w, s))
        });
        match made {
            Ok((w, s)) => (self.window, self.stage) = (Some(w), Some(s)),
            Err(e) => {
                self.failed = Some(e);
                el.exit();
            }
        }
    }
    fn about_to_wait(&mut self, _: &ActiveEventLoop) {
        if let Some(w) = &self.window {
            w.request_redraw();
        }
    }
    fn device_event(&mut self, _: &ActiveEventLoop, _: DeviceId, e: DeviceEvent) {
        if let (Some(s), DeviceEvent::MouseMotion { delta }) = (&mut self.stage, e) {
            if s.mode == Mode::Playing {
                s.turn[0] += delta.0 as f32;
                s.turn[1] -= delta.1 as f32;
            }
        }
    }
    fn window_event(&mut self, el: &ActiveEventLoop, _: WindowId, e: WindowEvent) {
        let (Some(w), Some(s)) = (self.window.clone(), &mut self.stage) else { return };
        match e {
            WindowEvent::CloseRequested => el.exit(),
            WindowEvent::Resized(n) => {
                s.size = [n.width, n.height];
                s.dirty = true;
            }
            WindowEvent::Focused(false) if s.mode == Mode::Playing => s.enter(&w, Mode::Paused),
            WindowEvent::CursorMoved { position: p, .. } => {
                let at = [p.x as f32, p.y as f32];
                for k in 0..2 {
                    s.moved[k] += at[k] - s.input.mouse[k];
                }
                s.input.mouse = at;
            }
            WindowEvent::MouseInput { state, button: MouseButton::Left, .. } => {
                let down = state == ElementState::Pressed;
                s.input.down = down;
                s.input.pressed |= down;
                s.input.released |= !down;
            }
            WindowEvent::MouseWheel { delta, .. } => {
                s.input.wheel += match delta {
                    MouseScrollDelta::LineDelta(_, y) => y,
                    MouseScrollDelta::PixelDelta(p) => p.y as f32 / 60.0,
                }
            }
            WindowEvent::KeyboardInput { event, .. } => {
                let PhysicalKey::Code(k) = event.physical_key else { return };
                if event.state == ElementState::Pressed {
                    if s.ui.typing != 0 {
                        match k {
                            KeyCode::Backspace => s.input.erase += 1,
                            KeyCode::Enter | KeyCode::NumpadEnter => s.input.enter = true,
                            KeyCode::Escape => s.input.escape = true,
                            _ => {
                                if let Some(t) = &event.text {
                                    s.input.text.push_str(t);
                                }
                            }
                        }
                        return;
                    }
                    s.input.escape |= k == KeyCode::Escape;
                    if !event.repeat {
                        s.keys.insert(k);
                        s.key(&w, k);
                    }
                } else {
                    s.keys.remove(&k);
                }
            }
            WindowEvent::RedrawRequested => {
                self.script.retain(|(at, line)| {
                    if *at == s.count {
                        act(s, &w, line);
                    }
                    *at > s.count
                });
                if let Some((name, n)) = &self.frames {
                    if s.count + 1 >= *n {
                        // The same frame as in the window, with the interface.
                        s.shoot(name);
                        el.exit();
                        return;
                    }
                }
                s.frame(&w);
                if s.quit {
                    el.exit();
                }
            }
            _ => {}
        }
    }
}
impl Stage {
    fn shoot(&mut self, name: &str) {
        let (w, h) = self.r.swap.as_ref().map(|s| (s.w, s.h)).unwrap();
        let Some((view, unit)) = self.seen else { return };
        let quads = self.ui.quads.clone();
        let things = if view.place.is_some() { &mut self.floors[self.store.set.place] } else { &mut self.course.as_mut().unwrap().things };
        let px = self.r.picture(&view, Some(&mut self.hero), things, &quads, unit, w, h, true);
        if let Err(e) = save(name, w, h, &px) {
            eprintln!("{e}");
        }
        println!("{} on {}: {:.1} ms a frame on the card, scale {:.2}, {} samples", name, self.gpu.name, self.r.gpu_ms, self.r.scale, self.r.samples);
    }
}
/// For checks: one thing a person could do. `click x y`, `move x y`, `down`, `up`, `wheel n`, `key name`, `type text`.
fn act(s: &mut Stage, w: &Window, line: &str) {
    let p: Vec<&str> = line.split(' ').collect();
    let n = |i: usize| p.get(i).and_then(|v| v.parse::<f32>().ok()).unwrap_or(0.0);
    let key = |k: &str| match k {
        "w" => KeyCode::KeyW,
        "space" => KeyCode::Space,
        "shift" => KeyCode::ShiftLeft,
        "esc" => KeyCode::Escape,
        "h" => KeyCode::KeyH,
        "r" => KeyCode::KeyR,
        "l" => KeyCode::KeyL,
        "c" => KeyCode::KeyC,
        "a" => KeyCode::KeyA,
        "s" => KeyCode::KeyS,
        "d" => KeyCode::KeyD,
        "x" => KeyCode::KeyX,
        _ => KeyCode::F2,
    };
    match p[0] {
        "move" | "click" | "down" => {
            let at = [n(1), n(2)];
            for k in 0..2 {
                s.moved[k] += at[k] - s.input.mouse[k];
            }
            s.input.mouse = at;
            if p[0] != "move" {
                (s.input.down, s.input.pressed) = (p[0] == "down", true);
                s.input.released = p[0] == "click";
            }
        }
        "up" => (s.input.down, s.input.released) = (false, true),
        "wheel" => s.input.wheel += n(1),
        "turn" => s.turn = [n(1), n(2)],
        "key" => {
            s.keys.insert(key(p[1]));
            s.key(w, key(p[1]));
        }
        "release" => drop(s.keys.remove(&key(p[1]))),
        "type" => s.input.text.push_str(&line[5..]),
        "json" => s.creator.c = Character::from_json(&serde_json::from_str(&line[5..]).unwrap()),
        _ => eprintln!("unknown: {line}"),
    }
}
/// Opens the window. `--size`, `--frames N out.png`, and `--do "30 click 100 200"` are for checks.
pub fn run(args: &[String]) -> Result<(), String> {
    let mut app = App { window: None, stage: None, frames: None, script: vec![], size: (1440.0, 860.0), failed: None };
    for (i, a) in args.iter().enumerate() {
        match (a.as_str(), args.get(i + 1)) {
            ("--frames", Some(n)) => app.frames = Some((args.get(i + 2).cloned().ok_or("--frames needs a number and a name")?, n.parse().map_err(|_| "--frames needs a number")?)),
            ("--size", Some(l)) => app.size = l.split_once('x').and_then(|(w, h)| Some((w.parse().ok()?, h.parse().ok()?))).ok_or("--size needs something like 1280x720")?,
            ("--do", Some(l)) => {
                let (at, what) = l.split_once(' ').ok_or("--do needs a frame and what to do")?;
                app.script.push((at.parse().map_err(|_| "--do needs a frame first")?, what.into()));
            }
            _ => {}
        }
    }
    let el = EventLoop::new().map_err(|e| e.to_string())?;
    el.set_control_flow(ControlFlow::Poll);
    el.run_app(&mut app).map_err(|e| e.to_string())?;
    if let Some(s) = &mut app.stage {
        s.gpu.idle();
    }
    app.failed.map_or(Ok(()), Err)
}
