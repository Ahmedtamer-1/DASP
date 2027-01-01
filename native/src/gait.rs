//! Measures how the real recordings move both bodies, in the course and with ordinary buttons.
use crate::{
    character::{Character, Pick},
    game::{SPRINT, WALK},
    person::{bare_rig, Library},
    sim::{Game, Pose},
};
use glam::{vec3, Mat3, Mat4, Vec3};

const DT: f32 = 1.0 / 60.0;
const TURN: f32 = 57.29578;
struct Frame {
    at: [Vec3; 22], // Joints in the world.
    yaw: [f32; 22], // Degrees to the left, and up on the right, from where the body faces.
    roll: [f32; 22],
    pitch: [f32; 22],
    elbow: f32,
    feet: Vec3, // The camera, and the middle of the body's footprint.
    eye: Vec3,
    screen: [f32; 2],
    held: [u32; 2],
    soles: [Vec3; 4], // Heel and ball, left then right.
}
struct Walk {
    game: Game,
    joints: Vec<Vec3>,
    soles: Vec<Vec3>,
    size: usize,
}
impl Walk {
    fn new(sex: &str) -> Walk {
        let mut c = Character::default();
        c.choose(Pick::Body, sex);
        let (rig, joints, soles) = bare_rig(&Library::default(), &c).unwrap();
        let game = Game::new();
        assert!(game.embody(&rig, 1.0, 0.0));
        let threes = |v: &[f32]| v.chunks_exact(3).map(Vec3::from_slice).collect::<Vec<_>>();
        Walk { game, joints: threes(&joints), soles: threes(&soles), size: 200_000 }
    }
    fn step(&mut self, b: u32, go: [f32; 2], look: [f32; 2]) -> Frame {
        self.game.frame(self.size, DT, 16.0 / 9.0, b, go, look);
        let f: Vec<f32> = self.game.1[..32].to_vec();
        let p: Pose = self.game.pose().unwrap();
        let model = Mat4::from_cols_slice(&p.model);
        let m: Vec<Mat4> = p.bones.chunks_exact(12).map(|b| Mat4::from_cols_slice(&[b[0], b[4], b[8], 0.0, b[1], b[5], b[9], 0.0, b[2], b[6], b[10], 0.0, b[3], b[7], b[11], 1.0])).collect();
        let at = std::array::from_fn(|i| (model * m[i]).transform_point3(self.joints[i]));
        let own = |i: usize| Mat3::from_mat4(m[i]);
        let front = |i: usize| own(i) * Vec3::NEG_Z;
        let side = |i: usize| own(i) * Vec3::X;
        let (a, b) = (at[8] - at[7], at[9] - at[8]);
        let feet = vec3(f[19], f[20], f[21]);
        let s = Mat4::from_cols_slice(&f[..16]).project_point3(feet + Vec3::Y * 1.2);
        Frame {
            at,
            yaw: std::array::from_fn(|i| (-front(i).x).atan2(-front(i).z) * TURN),
            roll: std::array::from_fn(|i| side(i).y.asin() * TURN),
            pitch: std::array::from_fn(|i| front(i).y.asin() * TURN),
            elbow: a.angle_between(b) * TURN,
            feet,
            eye: vec3(f[16], f[17], f[18]),
            screen: [s.x, s.y],
            held: p.held,
            soles: std::array::from_fn(|i| (model * m[[16, 20][i / 2]]).transform_point3(self.soles[i / 2 * 3 + i % 2])),
        }
    }
    fn run(&mut self, n: usize, b: u32, go: [f32; 2]) -> Vec<Frame> {
        (0..n).map(|_| self.step(b, go, [0.0; 2])).collect()
    }
}
/// Farthest a planted sole moves in a step, in millimetres.
fn slide(f: &[Frame]) -> f32 {
    let mut worst = 0.0f32;
    for w in f.windows(3) {
        for s in 0..2 {
            if w[0].held[s] != 0 && w.iter().all(|f| f.held[s] == w[0].held[s]) {
                let k = s * 2 + w[0].held[s] as usize - 1;
                // What is drawn trails the steps by one.
                worst = worst.max((w[2].soles[k] - w[1].soles[k]).length() * 1000.0);
            }
        }
    }
    worst
}
fn swing(v: impl Iterator<Item = f32> + Clone) -> f32 {
    (v.clone().fold(f32::MIN, f32::max) - v.fold(f32::MAX, f32::min)) * 0.5
}
/// How many steps `b` trails `a`, as the shift at which they match best, whichever way around they go.
fn trails(a: &[f32], b: &[f32]) -> f32 {
    let even = |v: &[f32]| {
        let m = v.iter().sum::<f32>() / v.len() as f32;
        v.iter().map(|x| x - m).collect::<Vec<_>>()
    };
    let (a, b) = (even(a), even(b));
    let fit = |k: i32| (20..a.len() - 20).map(|i| a[i] * b[(i as i32 + k) as usize]).sum::<f32>().abs();
    let k = (-12..=12).max_by(|x, y| fit(*x).total_cmp(&fit(*y))).unwrap();
    let (l, m, r) = (fit(k - 1), fit(k), fit(k + 1));
    k as f32 + 0.5 * (l - r) / (l - 2.0 * m + r)
}

#[test]
fn walking_and_jogging_look_the_way_they_should() {
    for sex in ["f", "m"] {
        for (name, b) in [("walk", WALK), ("jog", 0)] {
            let mut w = Walk::new(sex);
            w.run(120, b, [0.0, 1.0]);
            let f = w.run(180, b, [0.0, 1.0]);
            let speed = (f[179].feet - f[0].feet).length() / (179.0 * DT);
            let hips: Vec<f32> = f.iter().map(|f| f.yaw[0]).collect();
            let chest: Vec<f32> = f.iter().map(|f| f.yaw[2] - f.yaw[0]).collect();
            let arm: Vec<f32> = f.iter().map(|f| f.at[9].z - f.feet.z).collect();
            // Where each foot first bears weight, and the body then.
            let (mut lands, mut passes) = (vec![], vec![]);
            for i in 1..f.len() {
                for s in 0..2 {
                    if f[i - 1].held[s] == 0 && f[i].held[s] != 0 {
                        lands.push((s, i));
                    }
                }
                let gap = |f: &Frame| f.at[16].z - f.at[20].z;
                if gap(&f[i - 1]) * gap(&f[i]) < 0.0 {
                    passes.push(i);
                }
            }
            let wide = lands.iter().map(|(s, i)| (f[(*i + 4).min(179)].at[16 + s * 4].x - f[*i].feet.x).abs()).sum::<f32>() / lands.len() as f32 * 2.0;
            let lead = lands.iter().map(|(s, i)| f[*i].yaw[0] * if *s == 0 { -1.0 } else { 1.0 }).sum::<f32>() / lands.len() as f32;
            let high = |i: usize| f[i].at[0].y - f[i].feet.y;
            let mean = |v: Vec<f32>| v.iter().sum::<f32>() / v.len() as f32;
            let (at_land, at_pass) = (mean(lands.iter().map(|l| high(l.1)).collect()), mean(passes.iter().map(|i| high(*i)).collect()));
            let sink = mean(passes.iter().map(|i| f[*i].roll[0].abs()).collect());
            println!(
                "{sex} {name}: {speed:.2} m/s, {} landings, slide {:.2} mm, track {:.1} cm, hips yaw ±{:.1}° (leading {lead:.1}°) roll ±{:.1}° (passing {sink:.1}°), spine against it {:.2}, chest yaw ±{:.1}° roll ±{:.1}° pitch {:.1}°, head yaw ±{:.1}° pitch {:.1}° ±{:.1}° bob ±{:.1} cm, hips bob ±{:.1} cm (land {at_land:.3}, pass {at_pass:.3}), chest lag {:.1}, arm lag {:.1}, hand ±{:.1} cm out {:.1} cm, elbow {:.0}..{:.0}, screen ±{:.4} ±{:.4} at {:.2}",
                lands.len(),
                slide(&f),
                wide * 100.0,
                swing(hips.iter().copied()),
                swing(f.iter().map(|f| f.roll[0])),
                swing(chest.iter().copied()) / swing(hips.iter().copied()),
                swing(f.iter().map(|f| f.yaw[3])),
                swing(f.iter().map(|f| f.roll[3])),
                mean(f.iter().map(|f| f.pitch[3]).collect()),
                swing(f.iter().map(|f| f.yaw[5])),
                mean(f.iter().map(|f| f.pitch[5]).collect()),
                swing(f.iter().map(|f| f.pitch[5])),
                swing(f.iter().map(|f| f.at[5].y)) * 100.0,
                swing((0..180).map(high)) * 100.0,
                trails(&hips, &chest),
                trails(&hips, &arm),
                swing(arm.iter().copied()) * 100.0,
                mean(f.iter().map(|f| (f.at[9].x - f.feet.x).abs()).collect()) * 100.0,
                f.iter().map(|f| f.elbow).fold(f32::MAX, f32::min),
                f.iter().map(|f| f.elbow).fold(f32::MIN, f32::max),
                swing(f.iter().map(|f| f.screen[0])),
                swing(f.iter().map(|f| f.screen[1])),
                f[0].screen[0],
            );
            let beside = |x: f32, lo: f32, hi: f32, what: &str| assert!(x >= lo && x <= hi, "{sex} {name}: {what} is {x}, not {lo} to {hi}");
            beside(slide(&f), 0.0, 0.5, "how far a planted foot slides, in mm,");
            beside(wide, 0.04, 0.12, "the track of the feet");
            beside(lead, 6.0, 10.0, "the turn of the hips towards the leading leg");
            beside(sink, 2.5, 6.0, "the drop of the free hip");
            beside(at_pass - at_land, 0.005, 0.07, "the rise from contact to passing");
            beside(swing(chest.iter().copied()) / swing(hips.iter().copied()), 0.5, 0.7, "how much the spine turns against the hips");
            beside(swing(f.iter().map(|f| f.yaw[3])), 0.0, 4.0, "the swing of the chest");
            beside(mean(f.iter().map(|f| f.pitch[3]).collect()), -10.0, 0.0, "the lean of the chest");
            beside(swing(f.iter().map(|f| f.yaw[5])), 0.0, 1.5, "the swing of the head");
            beside(mean(f.iter().map(|f| f.pitch[5]).collect()).abs() + swing(f.iter().map(|f| f.pitch[5])), 0.0, 2.0, "how far the gaze leaves the horizon");
            beside(trails(&hips, &chest), 1.5, 3.5, "how many steps the chest trails the hips");
            beside(trails(&hips, &arm), 3.5, 7.0, "how many steps the arms trail the hips");
            beside(f.iter().map(|f| f.elbow).fold(f32::MAX, f32::min), 20.0, 110.0, "the bend of the elbow");
            beside(swing(f.iter().map(|f| f.screen[0])).max(swing(f.iter().map(|f| f.screen[1]))), 0.0, 0.002, "how far the character drifts on the screen");
            beside(f[0].screen[0], 0.08, 0.25, "where the character stands on the screen");
            beside(f[9].eye.z - f[9].feet.z, 2.0, 3.6, "how far the camera is behind");
        }
    }
}
#[test]
fn legs_go_any_way_while_the_chest_faces_ahead() {
    for sex in ["f", "m"] {
        let mut w = Walk::new(sex);
        w.run(60, 0, [0.0; 2]);
        for (name, b, go) in [("ahead", 0, [0.0, 1.0]), ("left", 0, [-1.0, 0.0]), ("right", 0, [1.0, 0.0]), ("back", 0, [0.0, -1.0]), ("back left", WALK, [-1.0, -1.0]), ("ahead right", WALK, [1.0, 1.0]), ("sprint", SPRINT, [0.0, 1.0]), ("stop", 0, [0.0, 0.0])] {
            let f = w.run(70, b, go);
            let calm = &f[40..];
            let speed = (f[69].feet - f[40].feet).length() / (29.0 * DT);
            let most = |v: &dyn Fn(&Frame) -> f32, f: &[Frame]| f.iter().map(v).fold(0.0f32, |a, x| a.max(x.abs()));
            println!("{sex} {name}: {speed:.2} m/s, slide {:.2} mm, chest yaw {:.1}°, head yaw {:.1}° all {:.1}°, hips {:.1}°, knees apart {:.1} cm", slide(&f), most(&|f| f.yaw[3], calm), most(&|f| f.yaw[5], calm), most(&|f| f.yaw[5], &f), calm.iter().map(|f| f.yaw[0]).sum::<f32>() / 30.0, calm.iter().map(|f| (f.at[15] - f.at[19]).length()).fold(f32::MAX, f32::min) * 100.0);
            assert!(slide(&f) < 0.5, "{sex} {name}: a planted foot slides");
            assert!(most(&|f| f.yaw[3], calm) < 9.0 && most(&|f| f.yaw[5], calm) < 7.0, "{sex} {name}: the upper body does not face ahead");
            let hips = calm.iter().map(|f| f.yaw[0]).sum::<f32>() / 30.0;
            match name {
                "left" => assert!(hips > 25.0),
                "right" => assert!(hips < -25.0),
                "stop" => assert!(speed < 0.05),
                _ => assert!(speed > 1.0),
            }
        }
    }
}

