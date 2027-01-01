//! Pictures without a window, for checking and for the documentation:
//! dasp --shot out.png [--preset N] [--json {..}] [--view face] [--light path] [--samples 64] [--size 1600x900] [--yaw .3]
use crate::{
    character::{options, presets, Character, Dye, Pick},
    creator::Thumbs,
    game::{Course, CROUCH, JUMP, SPRINT, WALK},
    person::{Hero, Library, Wardrobe},
    render::{still_mesh, Light, MeshData, Piece, Renderer, View, PLACES},
    vk::{Filter, Gpu, G},
};
use glam::{vec3, Mat4, Vec3};
use std::sync::Arc;

const ACROSS: usize = 8;
const SMALL: u32 = 160;
/// The small pictures of clothes and hair in the creator. See `thumbs`.
pub fn load_thumbs(g: &G) -> Option<Thumbs> {
    let data = include_bytes!("../../app/data/thumbs.png");
    let mut r = png::Decoder::new(std::io::Cursor::new(&data[..])).read_info().ok()?;
    let names = r.info().uncompressed_latin1_text.iter().find(|t| t.keyword == "names")?.text.split(' ').map(String::from).collect();
    let mut px = vec![0; r.output_buffer_size()?];
    let i = r.next_frame(&mut px).ok()?;
    let rgba: Vec<u8> = px[..i.buffer_size()].chunks_exact(2).flat_map(|p| [p[0], p[0], p[0], p[1]]).collect();
    let im = g.texture(i.width, i.height, ash::vk::Format::R8G8B8A8_UNORM, &rgba, Filter::Clamp, true);
    Some(Thumbs { tex: im.tex, names, across: ACROSS, _image: im })
}
/// Draws every garment and every haircut on its own, in grey. Each is drawn in front of two walls, which tells how
/// much of the wall is seen through it.
fn thumbs(out: &str) -> Result<(), String> {
    let gpu = Gpu::new::<NoWindow>(None, true)?;
    let mut r = Renderer::new(gpu.clone(), ash::vk::Format::R8G8B8A8_UNORM);
    let (lib, wardrobe) = (Library::default(), Wardrobe::default());
    let big = SMALL * 2;
    let mut list = vec![];
    for pick in [Pick::Hair, Pick::Top, Pick::Bottom, Pick::Shoes] {
        for (v, _) in options(pick).iter().filter(|o| !matches!(o.0, "none" | "bare")) {
            list.extend(["f", "m"].map(|sex| (pick, *v, sex)));
        }
    }
    let rows = list.len().div_ceil(ACROSS) as u32;
    let (w, h) = (ACROSS as u32 * SMALL, rows * SMALL);
    let mut all = vec![0u8; (w * h * 2) as usize];
    for (n, (pick, v, sex)) in list.iter().enumerate() {
        let mut c = presets().remove(0);
        c.undress();
        c.choose(Pick::Body, sex);
        c.choose(Pick::Print, "plain");
        c.choose(Pick::Lips, "bare");
        c.choose(*pick, v);
        for d in [Dye::Top, Dye::Bottom, Dye::Shoes, Dye::Accent] {
            c.set_dye(d, [138; 3]);
        }
        c.set_dye(Dye::Hair, [74, 70, 66]);
        let mut hero = Hero::new(&gpu, &lib, &wardrobe, &c, None)?;
        for _ in 0..25 {
            let p = hero.rig.walk(1.0 / 60.0, 0.0, [0.0; 3]);
            hero.step(p, [0.0; 3]);
        }
        if *pick != Pick::Hair {
            hero.pieces[0].hidden = true;
            hero.hair = None;
            hero.bare = true;
        }
        // (height, distance, side, up)
        let (at, far, yaw, pitch) = match pick {
            Pick::Hair => (1.60, 1.02, 0.45, 0.05),
            Pick::Top => (1.20, 2.0, 0.28, 0.04),
            Pick::Shoes => (0.07, 1.25, 0.75, 0.28),
            _ => (if matches!(*v, "shorts" | "skirt" | "mini") { 0.78 } else { 0.56 }, if matches!(*v, "shorts" | "skirt" | "mini") { 1.9 } else { 2.55 }, 0.28, 0.04),
        };
        let (vp, eye, fov) = camera(at, far, yaw, pitch, 1.0, 0.0);
        let mut shots = vec![];
        for wall in [0.02, 0.6] {
            r.backdrop = Some([wall; 3]);
            for k in 0..6 {
                let v = View { vp, eye, fov_scale: fov, light: Light::Fast, place: Some(1), focus: vec3(0.0, 0.9, 0.0), time: k as f32 / 60.0, flare: 0.0, still: true, cut: k == 0, hair: 1.0 };
                let px = r.picture(&v, Some(&mut hero), &mut [], &[], 1.0, big, big, k == 5);
                if k == 5 {
                    shots.push(px);
                }
            }
        }
        let grey = |p: &[u8]| (p[0] as f32 * 0.3 + p[1] as f32 * 0.59 + p[2] as f32 * 0.11) / 255.0;
        // A corner shows only the wall.
        let (dark, bright) = (grey(&shots[0][..4]), grey(&shots[1][..4]));
        for y in 0..SMALL {
            for x in 0..SMALL {
                let (mut l, mut a) = (0.0, 0.0);
                for (dx, dy) in [(0, 0), (1, 0), (0, 1), (1, 1)] {
                    let i = (((y * 2 + dy) * big + x * 2 + dx) * 4) as usize;
                    let (p, q) = (grey(&shots[0][i..]), grey(&shots[1][i..]));
                    let k = (1.0 - (q - p) / (bright - dark)).clamp(0.0, 1.0);
                    l += (p - dark * (1.0 - k)).max(0.0) / 4.0;
                    a += k / 4.0;
                }
                let o = ((((n / ACROSS) as u32 * SMALL + y) * w + (n % ACROSS) as u32 * SMALL + x) * 2) as usize;
                let a = if a < 0.04 { 0.0 } else { a };
                (all[o], all[o + 1]) = ((l.min(a) * 255.0) as u8, (a * 255.0) as u8);
            }
        }
    }
    let names = list.iter().map(|(_, v, s)| format!("{v}_{s}")).collect::<Vec<_>>().join(" ");
    let f = std::fs::File::create(out).map_err(|e| e.to_string())?;
    let mut e = png::Encoder::new(std::io::BufWriter::new(f), w, h);
    e.set_color(png::ColorType::GrayscaleAlpha);
    e.set_compression(png::Compression::High);
    e.add_text_chunk("names".into(), names).map_err(|e| e.to_string())?;
    e.write_header().and_then(|mut w| w.write_image_data(&all)).map_err(|e| e.to_string())
}
pub type NoWindow = winit::window::Window;
pub fn save(path: &str, w: u32, h: u32, data: &[u8]) -> Result<(), String> {
    let f = std::fs::File::create(path).map_err(|e| format!("{path}: {e}"))?;
    let mut e = png::Encoder::new(std::io::BufWriter::new(f), w, h);
    e.set_color(png::ColorType::Rgba);
    e.set_depth(png::BitDepth::Eight);
    e.write_header().and_then(|mut w| w.write_image_data(data)).map_err(|e| e.to_string())
}
/// The floor of the studio.
pub fn floor(g: &G, place: usize) -> Piece {
    let s = 4.0;
    let p = [[-s, -s], [s, -s], [-s, s], [s, s]].iter().flat_map(|p| [p[0], 0.0, p[1], 0.0, 1.0, 0.0, 0.0, 0.0]).collect::<Vec<f32>>();
    Piece::scenery(g, &p, &[0, 2, 1, 1, 2, 3], false, MeshData { mode: 5, tint: PLACES[place].floor(), rough: 0.5, ..still_mesh() })
}
/// The camera of the creator: what height it looks at, from how far, and from where.
pub fn camera(height: f32, dist: f32, yaw: f32, pitch: f32, aspect: f32, side: f32) -> (Mat4, Vec3, f32) {
    let half = (0.22f32).tan();
    let far = dist * (0.62 / (aspect * (1.0 - side))).max(1.0);
    let to = vec3(0.0, height, 0.0);
    let dir = vec3(yaw.sin() * pitch.cos(), pitch.sin(), -yaw.cos() * pitch.cos());
    let mut eye = to + dir * far;
    eye.y = eye.y.max(0.05);
    let flat = Mat4::perspective_rh(0.44, aspect, 0.05, 40.0);
    // The figure stands beside the panels.
    let shift = Mat4::from_translation(vec3(side, 0.0, 0.0));
    (shift * flat * Mat4::look_at_rh(eye, to, Vec3::Y), eye, half)
}
pub fn framing(view: &str) -> (f32, f32) {
    match view {
        "face" => (1.625, 1.05),
        "eye" => (1.62, 0.34),
        "upper" => (1.22, 2.9),
        "hips" => (0.95, 2.0),
        "legs" => (0.50, 2.4),
        "feet" => (0.14, 1.3),
        _ => (0.86, 5.4),
    }
}
/// Plays the course with written-down keys at a steady 60 steps a second, and writes every second frame as plain RGBA:
/// dasp --film out.raw --keys "0:w 90:wa 150:x" --frames 300 [--from 1.57 --dist 3]
/// Keys are w a s d, x to walk, r to sprint, c to crouch, _ to jump, and < > to turn the view.
#[allow(clippy::too_many_arguments)]
fn play(g: &G, r: &mut Renderer, hero: &mut Hero, light: Light, out: &str, w: u32, h: u32, frames: u32, skip: u32, keys: &[(u32, String)], from: Option<f32>, dist: f32, height: f32) -> Result<(), String> {
    use std::io::Write;
    let mut f = std::io::BufWriter::new(std::fs::File::create(out).map_err(|e| format!("{out}: {e}"))?);
    let (aspect, sound) = (w as f32 / h as f32, crate::sound::Sound::new(false));
    let mut course = Course::new(g);
    course.embody(hero);
    for i in 0..frames {
        let on = keys.iter().rev().find(|k| k.0 <= i).map_or("", |k| k.1.as_str());
        let n = |c: char| on.contains(c) as u32;
        let axis = |a: char, b: char| n(a) as f32 - n(b) as f32;
        course.step(hero, 1.0 / 60.0, aspect, n('_') * JUMP | n('r') * SPRINT | n('c') * CROUCH | n('x') * WALK, [axis('d', 'a'), axis('w', 's')], [axis('>', '<') * 9.0, 0.0], &sound);
        if i < skip || i % 2 == 1 {
            continue;
        }
        let mut v = course.view(light, i as f32 / 60.0, false, 0.0);
        if let Some(yaw) = from {
            let (vp, eye, fov) = camera(height, dist, yaw, 0.03, aspect, 0.0);
            let at = v.focus - vec3(0.0, 0.9, 0.0);
            (v.vp, v.eye, v.fov_scale) = (vp * Mat4::from_translation(-at), eye + at, fov);
        }
        v.cut |= i == skip;
        f.write_all(&r.picture(&v, Some(hero), &mut course.things, &[], 1.0, w, h, true)).map_err(|e| e.to_string())?;
    }
    f.flush().map_err(|e| e.to_string())
}
pub fn run(args: &[String]) -> Result<(), String> {
    let get = |k: &str| args.iter().position(|a| a == k).and_then(|i| args.get(i + 1)).map(String::as_str);
    let num = |k: &str, d: f32| get(k).and_then(|v| v.parse().ok()).unwrap_or(d);
    if let Some(out) = get("--thumbs") {
        return thumbs(out);
    }
    let film = get("--film");
    let out = film.or(get("--shot")).ok_or("--shot needs the name of a picture")?;
    let size = get("--size").unwrap_or("1280x900");
    let (w, h) = size.split_once('x').and_then(|(a, b)| Some((a.parse().ok()?, b.parse().ok()?))).ok_or("--size 1280x900")?;
    let gpu = Gpu::new::<NoWindow>(None, get("--rays") == Some("off"))?;
    let mut r = Renderer::new(gpu.clone(), ash::vk::Format::R8G8B8A8_UNORM);
    let lib = Arc::new(Library::default());
    let wardrobe = Wardrobe::default();
    let mut c: Character = presets()[num("--preset", 0.0) as usize % presets().len()].clone();
    if let Some(j) = get("--json") {
        let mut all = c.to_json();
        let extra: serde_json::Value = serde_json::from_str(j).map_err(|e| e.to_string())?;
        for (k, v) in extra.as_object().ok_or("--json needs an object")? {
            all[k] = v.clone();
        }
        c = Character::from_json(&all);
    }
    let t = std::time::Instant::now();
    c.worn().iter().for_each(|n| { lib.garment(n, c.pick(crate::character::Pick::Body)).ok(); });
    let read = t.elapsed();
    let t = std::time::Instant::now();
    let mut hero = Hero::new(&gpu, &lib, &wardrobe, &c, None)?;
    eprintln!("read {:.0} ms, dressed {:.0} ms on {}", read.as_secs_f32() * 1e3, t.elapsed().as_secs_f32() * 1e3, gpu.name);
    let light = match get("--light") {
        Some("rays") => Light::Traced,
        Some("path") => Light::Path,
        _ => Light::Fast,
    };
    if film.is_some() {
        let keys = get("--keys").unwrap_or("0:w");
        let mut keys = keys.split(' ').filter_map(|k| k.split_once(':')).filter_map(|(a, b)| Some((a.parse::<u32>().ok()?, b.to_string()))).collect::<Vec<_>>();
        keys.sort_by_key(|k| k.0);
        let from = get("--from").and_then(|v| v.parse().ok());
        return play(&gpu, &mut r, &mut hero, light, out, w, h, num("--frames", 120.0) as u32, num("--skip", 0.0) as u32, &keys, from, num("--dist", 3.4), num("--height", 0.95));
    }
    let place = num("--place", 0.0) as usize % PLACES.len();
    let (height, dist) = framing(get("--view").unwrap_or("full"));
    let aspect = w as f32 / h as f32;
    let (vp, eye, fov) = camera(num("--height", height * c.get(crate::character::Dial::Height)), num("--dist", dist), num("--yaw", 0.35), num("--pitch", 0.04), aspect, 0.0);
    let speed = num("--speed", 0.0);
    let look = if speed > 0.0 { [0.0; 3] } else { [0.0; 3] };
    hero.watch = (speed == 0.0).then(|| eye - vec3(0.0, 1.62 * c.get(crate::character::Dial::Height), 0.0));
    hero.feel.speed = speed;
    if let Some(list) = get("--face") {
        // For checking: how strong each expression is, as in `1=.5,9=1`.
        let mut w = [0.0; crate::person::face::WAYS];
        list.split(',').filter_map(|p| p.split_once('=')).for_each(|(k, v)| w[k.parse::<usize>().unwrap_or(0) % w.len()] = v.parse().unwrap_or(0.0));
        hero.mind.held = Some(w);
    }
    for _ in 0..num("--steps", 90.0) as usize {
        let p = hero.rig.walk(1.0 / 60.0, speed, look);
        hero.step(p, [0.0; 3]);
    }
    let mut things = vec![floor(&gpu, place)];
    let n = num("--samples", 24.0) as u32;
    let mut px = vec![];
    let t = std::time::Instant::now();
    for i in 0..n {
        let v = View { vp, eye, fov_scale: fov, light, place: Some(place), focus: vec3(0.0, 0.9, 0.0), time: i as f32 / 60.0, flare: 0.0, still: speed == 0.0, cut: i == 0, hair: 1.0 };
        px = r.picture(&v, Some(&mut hero), &mut things, &[], 1.0, w, h, i + 1 == n);
    }
    eprintln!("{n} frames in {:.1} s", t.elapsed().as_secs_f32());
    save(out, w, h, &px)
}
