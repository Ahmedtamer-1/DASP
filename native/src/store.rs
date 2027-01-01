//! Saved characters, pictures, and settings, in the folder where programs of a user keep such things.
use crate::character::Character;
use serde_json::{json, Value};
use std::path::PathBuf;

pub fn folder() -> PathBuf {
    let var = |k: &str| std::env::var_os(k).map(PathBuf::from).filter(|p| !p.as_os_str().is_empty());
    let base = var("DASP_HOME").or_else(|| {
        if cfg!(windows) {
            var("APPDATA").map(|p| p.join("DASP"))
        } else {
            var("XDG_DATA_HOME").or_else(|| var("HOME").map(|h| h.join(".local/share"))).map(|p| p.join("dasp"))
        }
    });
    base.unwrap_or_else(|| PathBuf::from("dasp-data"))
}
#[derive(Clone)]
pub struct Settings {
    pub light: usize, // 0 fast, 1 ray traced, 2 path traced.
    pub place: usize,
    pub sync: bool,
    pub flare: bool,
    pub sound: bool,
    pub full: bool,
    pub game_rays: bool,
    pub scale: usize, // 0 adjusts itself; otherwise tenths.
}
impl Default for Settings {
    fn default() -> Self {
        Settings { light: 1, place: 0, sync: true, flare: true, sound: true, full: false, game_rays: false, scale: 0 }
    }
}
pub struct Store {
    pub saved: Vec<Character>,
    pub last: Option<Character>,
    pub set: Settings,
    at: PathBuf,
}
impl Store {
    pub fn open() -> Store {
        Self::open_at(folder())
    }
    fn open_at(at: PathBuf) -> Store {
        let v: Value = std::fs::read(at.join("dasp.json")).ok().and_then(|b| serde_json::from_slice(&b).ok()).unwrap_or(Value::Null);
        let s = &v["settings"];
        let d = Settings::default();
        let flag = |k: &str, d: bool| s[k].as_bool().unwrap_or(d);
        let num = |k: &str, d: usize, most: usize| (s[k].as_u64().unwrap_or(d as u64) as usize).min(most);
        Store {
            saved: v["characters"].as_array().map(|a| a.iter().map(Character::from_json).collect()).unwrap_or_default(),
            last: v["playing"].is_object().then(|| Character::from_json(&v["playing"])),
            set: Settings { light: num("light", d.light, 2), place: num("place", d.place, 4), sync: flag("sync", d.sync), flare: flag("flare", d.flare), sound: flag("sound", d.sound), full: flag("full", d.full), game_rays: flag("gameRays", d.game_rays), scale: num("scale", d.scale, 10) },
            at,
        }
    }
    /// Written beside the old file first, so that nothing is lost if the computer stops in between.
    pub fn write(&self) -> Result<(), String> {
        let s = &self.set;
        let v = json!({
            "characters": self.saved.iter().map(Character::to_json).collect::<Vec<_>>(),
            "playing": self.last.as_ref().map(Character::to_json),
            "settings": {"light": s.light, "place": s.place, "sync": s.sync, "flare": s.flare, "sound": s.sound, "full": s.full, "gameRays": s.game_rays, "scale": s.scale},
        });
        let (new, old) = (self.at.join("dasp.json.new"), self.at.join("dasp.json"));
        std::fs::create_dir_all(&self.at).and_then(|_| std::fs::write(&new, serde_json::to_vec_pretty(&v).unwrap())).and_then(|_| std::fs::rename(&new, &old)).map_err(|e| format!("{}: {e}", old.display()))
    }
    /// Keeps a character. One of the same name is replaced.
    pub fn keep(&mut self, c: &Character) -> Result<(), String> {
        match self.saved.iter_mut().find(|s| s.name == c.name) {
            Some(s) => *s = c.clone(),
            None => self.saved.push(c.clone()),
        }
        self.write()
    }
    pub fn picture(&self) -> PathBuf {
        let dir = self.at.join("pictures");
        std::fs::create_dir_all(&dir).ok();
        (1..).map(|i| dir.join(format!("DASP {i:03}.png"))).find(|p| !p.exists()).unwrap()
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn characters_are_kept_and_replaced_by_name() {
        let dir = std::env::temp_dir().join(format!("dasp-test-{}", std::process::id()));
        let mut s = Store::open_at(dir.clone());
        assert!(s.saved.is_empty());
        let mut c = crate::character::presets().remove(2);
        s.keep(&c).unwrap();
        c.undress();
        s.set.place = 3;
        s.keep(&c).unwrap();
        let t = Store::open_at(dir.clone());
        assert_eq!(t.saved, [c]);
        assert_eq!(t.set.place, 3);
        std::fs::remove_dir_all(dir).unwrap();
    }
}
