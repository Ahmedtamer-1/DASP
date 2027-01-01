//! What a character is: choices, colors, and dials, and the tables the creator shows them from.
use serde_json::{json, Map, Value};

pub type Options = &'static [(&'static str, &'static str)];
macro_rules! keys { ($name:ident: $($k:ident = $v:expr),* $(,)?) => {
    #[derive(Clone, Copy, PartialEq, Eq, Debug)] #[repr(usize)] pub enum $name { $($k),* }
    impl $name { pub const ALL: &'static [$name] = &[$($name::$k),*]; pub fn key(self) -> &'static str { match self { $($name::$k => $v),* } } }
} }
keys!(Pick: Body = "body", Hair = "hair", Top = "top", Print = "print", Tuck = "tuck", Bottom = "bottom", Rips = "rips", Legs = "legs", Shoes = "shoes", Moles = "moles", Scar = "scar", Lips = "lips", TopStuff = "topStuff", BottomStuff = "bottomStuff", Mood = "mood");
keys!(Dye: Skin = "skinTone", Hair = "hairColor", Eye = "eyeColor", Top = "topColor", Accent = "accent", Bottom = "bottomColor", Shoes = "shoesColor", Base = "baseColor", Shade = "shadeColor", Lip = "lipColor");
keys!(Dial: Height = "height", Weight = "weight", Muscle = "muscle", Shoulders = "shoulders", Chest = "chest", Waist = "waist", Hips = "hips", Arms = "arms", Legs = "legLine", Neck = "neck", Head = "headSize",
    Long = "faceLength", Jaw = "jaw", Chin = "chin", Cheeks = "cheeks", EyeSize = "eyeSize", EyeGap = "eyeGap", EyeTilt = "eyeTilt", BrowHeight = "browHeight", NoseWide = "noseWidth", NoseLong = "noseLength", NoseTip = "noseTip", LipFull = "lipFullness", Mouth = "mouthWidth", Ears = "ears",
    Pores = "pores", Oil = "oil", Age = "age", Flush = "flush", Veins = "veins", Freckles = "freckles", Blush = "blush", Down = "down", BodyHair = "bodyHair", Stubble = "stubble", Brows = "brows",
    Shadow = "eyeshadow", Liner = "eyeliner", Gloss = "lipGloss", HairLength = "hairLength", HairBody = "hairVolume", Curl = "hairFrizz", Grey = "greyHair");

pub fn options(p: Pick) -> Options {
    const STUFF: Options = &[("auto", "As made"), ("denim", "Denim"), ("jersey", "Jersey"), ("fleece", "Fleece"), ("twill", "Twill"), ("wool", "Wool"), ("poplin", "Poplin"), ("nylon", "Nylon"), ("leather", "Leather"), ("crepe", "Crepe")];
    match p {
        Pick::Body => &[("f", "Woman"), ("m", "Man")],
        Pick::Hair => &[("bob", "Bob"), ("curly", "Curly"), ("long", "Long"), ("ponytail", "Ponytail"), ("bun", "Bun"), ("shaved", "Shaved"), ("bald", "Bald")],
        Pick::Top => &[("none", "None"), ("tank", "Tank"), ("tee", "T-shirt"), ("crop", "Cropped tee"), ("oversized", "Oversized"), ("longsleeve", "Long sleeve"), ("hoodie", "Hoodie"), ("shirt", "Shirt"), ("striped", "Striped shirt"), ("jacket", "Field jacket"), ("suit", "Suit and tie")],
        Pick::Print => &[("plain", "Plain"), ("stripes", "Stripes"), ("band", "Band"), ("sun", "Sun"), ("check", "Check"), ("dots", "Dots")],
        Pick::Tuck => &[("out", "Out"), ("in", "Tucked in")],
        Pick::Bottom => &[("none", "None"), ("baggy", "Baggy jeans"), ("jeans", "Straight jeans"), ("slim", "Slim jeans"), ("cargo", "Cargos"), ("wide", "Wide leg"), ("trousers", "Suit trousers"), ("joggers", "Joggers"), ("track", "Track pants"), ("shorts", "Shorts"), ("skirt", "Skirt"), ("midi", "Midi skirt")],
        Pick::Rips => &[("none", "Whole"), ("knees", "Ripped knees")],
        Pick::Legs => &[("bare", "None"), ("sheer", "Sheer tights"), ("opaque", "Opaque tights")],
        Pick::Shoes => &[("bare", "None"), ("sneakers", "Sneakers"), ("boots", "Boots"), ("leather", "Leather shoes")],
        Pick::Moles => &[("none", "None"), ("one", "Beauty mark"), ("some", "Several")],
        Pick::Scar => &[("none", "None"), ("brow", "Brow"), ("cheek", "Cheek"), ("lip", "Lip")],
        Pick::Lips => &[("bare", "Bare"), ("rose", "Rose"), ("nude", "Nude"), ("red", "Red"), ("plum", "Plum"), ("own", "Own color")],
        Pick::Mood => &[("calm", "Calm"), ("happy", "Happy"), ("focused", "Focused"), ("sad", "Sad"), ("angry", "Angry"), ("surprised", "Surprised"), ("tired", "Tired")],
        Pick::TopStuff | Pick::BottomStuff => STUFF,
    }
}
pub fn colors(d: Dye) -> &'static [&'static str] {
    match d {
        Dye::Skin => &["#f3c6ae", "#efb79c", "#e1aa90", "#c79176", "#a6765f", "#825d4c", "#62473b", "#4a342b"],
        Dye::Hair => &["#17120f", "#2b1c15", "#4a2f20", "#8a5a33", "#c9a25f", "#e6d3a8", "#9c3b22", "#b9bcc2", "#5a6fd0", "#d06a9c"],
        Dye::Eye => &["#2e1c12", "#5a3620", "#8a6a35", "#5d7a4a", "#4f7fa6", "#83909c"],
        Dye::Top => &["#f0ede6", "#1b1c20", "#8d9299", "#b3372f", "#2f5d50", "#2c4a85", "#e0a53a", "#c9a7c7"],
        Dye::Accent => &["#f0ede6", "#1b1c20", "#d8432f", "#f0ab2e", "#3fa796", "#4a74d6"],
        Dye::Bottom => &["#33507d", "#7f9fc4", "#1d1f26", "#c7b795", "#5d6545", "#8b8d92", "#6b2c39", "#e7e2d6"],
        Dye::Shoes => &["#f2f0ea", "#1c1c1f", "#b3372f", "#7a4d2c", "#3b5fa8", "#d8b04a"],
        Dye::Base => &["#1b1c20", "#f0ede6", "#8d9299", "#c79a80", "#2c4a85", "#6b2c39"],
        Dye::Shade => &["#3b2a26", "#6b3f33", "#1d1f2a", "#8a4a5f", "#3b5fa8", "#b98a4a"],
        Dye::Lip => &["#a33d42", "#c96f6a", "#7a2338", "#d98a86", "#4a1f2c", "#e0526a"],
    }
}
/// Title, lowest, highest, usual.
pub fn dial(d: Dial) -> (&'static str, f32, f32, f32) {
    use Dial::*;
    match d {
        Height => ("Height", 0.92, 1.08, 1.0),
        Weight => ("Weight", -1.0, 1.0, 0.0),
        Muscle => ("Muscle", -1.0, 1.0, 0.0),
        Shoulders => ("Shoulders", -1.0, 1.0, 0.0),
        Chest => ("Ribcage", -1.0, 1.0, 0.0),
        Waist => ("Waist", -1.0, 1.0, 0.0),
        Hips => ("Hips", -1.0, 1.0, 0.0),
        Arms => ("Arms", -1.0, 1.0, 0.0),
        Legs => ("Legs", -1.0, 1.0, 0.0),
        Neck => ("Neck", -1.0, 1.0, 0.0),
        Head => ("Head size", -1.0, 1.0, 0.0),
        Long => ("Face length", -1.0, 1.0, 0.0),
        Jaw => ("Jaw width", -1.0, 1.0, 0.0),
        Chin => ("Chin", -1.0, 1.0, 0.0),
        Cheeks => ("Cheekbones", -1.0, 1.0, 0.0),
        EyeSize => ("Eye size", -1.0, 1.0, 0.0),
        EyeGap => ("Eye distance", -1.0, 1.0, 0.0),
        EyeTilt => ("Eye tilt", -1.0, 1.0, 0.0),
        BrowHeight => ("Brow height", -1.0, 1.0, 0.0),
        NoseWide => ("Nose width", -1.0, 1.0, 0.0),
        NoseLong => ("Nose depth", -1.0, 1.0, 0.0),
        NoseTip => ("Nose tip", -1.0, 1.0, 0.0),
        LipFull => ("Lip fullness", -1.0, 1.0, 0.0),
        Mouth => ("Mouth width", -1.0, 1.0, 0.0),
        Ears => ("Ears", -1.0, 1.0, 0.0),
        Pores => ("Pores", 0.0, 2.0, 1.0),
        Oil => ("Shine", 0.0, 1.0, 0.2),
        Age => ("Age lines", 0.0, 1.0, 0.0),
        Flush => ("Redness", -1.0, 1.0, 0.0),
        Veins => ("Veins", 0.0, 1.0, 0.15),
        Freckles => ("Freckles", 0.0, 1.0, 0.0),
        Blush => ("Blush", 0.0, 1.0, 0.0),
        Down => ("Peach fuzz", 0.0, 1.0, 0.5),
        BodyHair => ("Body hair", 0.0, 1.0, 0.15),
        Stubble => ("Stubble", 0.0, 1.0, 0.0),
        Brows => ("Brows", 0.3, 2.0, 1.0),
        Shadow => ("Eyeshadow", 0.0, 1.0, 0.0),
        Liner => ("Eyeliner", 0.0, 1.0, 0.0),
        Gloss => ("Lip gloss", 0.0, 1.0, 0.15),
        HairLength => ("Length", 0.35, 1.0, 1.0),
        HairBody => ("Volume", 0.5, 2.0, 1.0),
        Curl => ("Frizz", 0.0, 3.0, 1.0),
        Grey => ("Grey hairs", 0.0, 1.0, 0.0),
    }
}

#[derive(Clone, PartialEq, Debug)]
pub struct Character {
    pub name: String,
    picks: [u8; Pick::ALL.len()],
    dyes: [[u8; 3]; Dye::ALL.len()],
    dials: [f32; Dial::ALL.len()],
}
pub fn hex(s: &str) -> Option<[u8; 3]> {
    let s = s.strip_prefix('#').filter(|s| s.len() == 6 && s.is_ascii())?;
    Some([u8::from_str_radix(&s[..2], 16).ok()?, u8::from_str_radix(&s[2..4], 16).ok()?, u8::from_str_radix(&s[4..], 16).ok()?])
}
impl Default for Character {
    fn default() -> Self {
        let mut c = Character { name: "New character".into(), picks: [0; Pick::ALL.len()], dyes: [[0; 3]; Dye::ALL.len()], dials: [0.0; Dial::ALL.len()] };
        for d in Dye::ALL {
            c.dyes[*d as usize] = hex(colors(*d)[if *d == Dye::Skin { 2 } else { 0 }]).unwrap();
        }
        for d in Dial::ALL {
            c.dials[*d as usize] = dial(*d).3;
        }
        c
    }
}
impl Character {
    pub fn pick(&self, p: Pick) -> &'static str {
        options(p)[self.picks[p as usize] as usize].0
    }
    pub fn choose(&mut self, p: Pick, value: &str) {
        if let Some(i) = options(p).iter().position(|o| o.0 == value) {
            self.picks[p as usize] = i as u8;
        }
    }
    pub fn dye(&self, d: Dye) -> [u8; 3] {
        self.dyes[d as usize]
    }
    pub fn set_dye(&mut self, d: Dye, c: [u8; 3]) {
        self.dyes[d as usize] = c;
    }
    pub fn get(&self, d: Dial) -> f32 {
        self.dials[d as usize]
    }
    pub fn set(&mut self, d: Dial, v: f32) {
        let (_, lo, hi, usual) = dial(d);
        self.dials[d as usize] = if v.is_finite() { v.clamp(lo, hi) } else { usual };
    }
    pub fn female(&self) -> bool {
        self.pick(Pick::Body) == "f"
    }
    pub fn is_skirt(&self) -> bool {
        matches!(self.pick(Pick::Bottom), "skirt" | "midi")
    }
    pub fn can_rip(&self) -> bool {
        !self.is_skirt() && !matches!(self.pick(Pick::Bottom), "shorts" | "none")
    }
    pub fn can_print(&self) -> bool {
        !matches!(self.pick(Pick::Top), "none" | "striped")
    }
    pub fn can_tuck(&self) -> bool {
        matches!(self.pick(Pick::Top), "tee" | "oversized" | "longsleeve") && self.pick(Pick::Bottom) != "none"
    }
    pub fn can_tights(&self) -> bool {
        self.is_skirt() || matches!(self.pick(Pick::Bottom), "shorts" | "none")
    }
    pub fn tucked(&self) -> bool {
        self.can_tuck() && self.pick(Pick::Tuck) == "in"
    }
    /// Names of everything worn over the underwear.
    pub fn worn(&self) -> Vec<&'static str> {
        let mut out = vec![];
        for p in [Pick::Bottom, Pick::Top] {
            if self.pick(p) != "none" {
                out.push(self.pick(p));
            } else if p == Pick::Top && self.female() {
                out.push("tank"); // Her base layer, in the color of the base layer.
            }
        }
        if self.pick(Pick::Legs) != "bare" && self.can_tights() {
            out.push("tights");
        }
        if self.pick(Pick::Shoes) != "bare" {
            out.push(self.pick(Pick::Shoes));
        }
        out
    }
    /// Takes everything off except the base layer, which always stays.
    pub fn undress(&mut self) {
        for (p, v) in [(Pick::Top, "none"), (Pick::Bottom, "none"), (Pick::Legs, "bare"), (Pick::Shoes, "bare")] {
            self.choose(p, v);
        }
    }
    pub fn to_json(&self) -> Value {
        let mut m = Map::new();
        m.insert("name".into(), json!(self.name));
        for p in Pick::ALL {
            m.insert(p.key().into(), json!(self.pick(*p)));
        }
        for d in Dye::ALL {
            let [r, g, b] = self.dye(*d);
            m.insert(d.key().into(), json!(format!("#{r:02x}{g:02x}{b:02x}")));
        }
        for d in Dial::ALL {
            m.insert(d.key().into(), json!((self.get(*d) as f64 * 1000.0).round() / 1000.0));
        }
        Value::Object(m)
    }
    /// Fills in what is missing or unknown, so that saved characters always load, those of the web creator included.
    pub fn from_json(v: &Value) -> Character {
        let mut c = Character::default();
        if let Some(n) = v["name"].as_str() {
            c.name = n.chars().take(24).collect();
        }
        for p in Pick::ALL {
            if let Some(s) = v[p.key()].as_str() {
                c.choose(*p, s);
            }
        }
        for d in Dye::ALL {
            if let Some(h) = v[d.key()].as_str().and_then(hex) {
                c.set_dye(*d, h);
            }
        }
        for d in Dial::ALL {
            match &v[d.key()] {
                Value::Number(n) => c.set(*d, n.as_f64().unwrap_or(0.0) as f32),
                // The web creator had steps here.
                Value::String(s) => c.set(
                    *d,
                    match (*d, s.as_str()) {
                        (Dial::Freckles, "light") => 0.38,
                        (Dial::Freckles, "many") => 0.85,
                        (Dial::Blush, "soft") => 0.45,
                        (Dial::Blush, "strong") => 0.9,
                        (Dial::Stubble, "light") => 0.45,
                        (Dial::Stubble, "heavy") => 0.95,
                        (Dial::Brows, "thin") => 0.55,
                        (Dial::Brows, "full") => 1.7,
                        _ => dial(*d).3,
                    },
                ),
                _ => {}
            }
        }
        c
    }
}
pub fn presets() -> Vec<Character> {
    let all: Value = serde_json::from_str(include_str!("../../app/data/presets.json")).unwrap();
    all.as_array().unwrap().iter().map(Character::from_json).collect()
}
/// A picture of the sky is brighter than its paint: colors as light, a little darker than they are written.
pub fn light(c: [u8; 3]) -> [f32; 3] {
    c.map(|x| (x as f32 / 255.0).powf(2.2))
}
pub fn dyed(c: [u8; 3]) -> [f32; 3] {
    light(c).map(|x| x * 0.86)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn saving_and_loading_keeps_everything() {
        for p in presets() {
            assert_eq!(Character::from_json(&p.to_json()), p);
        }
    }
    #[test]
    fn nonsense_still_makes_a_character() {
        let c = Character::from_json(&json!({"top": 7, "height": 1e99, "skinTone": "#zzzzzz", "hair": "antlers", "name": "x".repeat(99)}));
        assert_eq!(c.pick(Pick::Top), "none");
        assert!(c.get(Dial::Height) <= 1.08);
        assert_eq!(c.name.len(), 24);
        assert_eq!(c.dye(Dye::Skin), [0xe1, 0xaa, 0x90]);
    }
    #[test]
    fn undressing_leaves_only_the_base_layer() {
        for mut p in presets() {
            p.undress();
            assert_eq!(p.worn(), if p.female() { vec!["tank"] } else { vec![] });
        }
    }
}
