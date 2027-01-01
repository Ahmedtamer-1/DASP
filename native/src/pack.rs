//! Reads the packed characters, `play/web/pack`, which tools/characters/scripts/pack.py writes.
use flate2::read::GzDecoder;
use serde_json::Value;
use std::{
    io::Read,
    path::{Path, PathBuf},
};

/// Where the files are: beside the program, or in the project while developing.
pub fn assets() -> PathBuf {
    let beside = std::env::current_exe().ok().and_then(|p| p.parent().map(|p| p.join("assets")));
    let dev = Path::new(env!("CARGO_MANIFEST_DIR")).join("../play/web");
    std::env::var("DASP_ASSETS").ok().map(PathBuf::from).or(beside.filter(|p| p.join("pack").exists())).unwrap_or(dev)
}

pub struct Pack {
    pub head: Value,
    bytes: Vec<u8>,
}
impl Pack {
    pub fn open(name: &str) -> Result<Pack, String> {
        let path = assets().join("pack").join(format!("{name}.bin.gz"));
        let raw = std::fs::read(&path).map_err(|e| format!("{}: {e}", path.display()))?;
        let mut all = vec![];
        GzDecoder::new(&raw[..]).read_to_end(&mut all).map_err(|e| format!("{name}: {e}"))?;
        let n = u32::from_le_bytes(all[..4].try_into().unwrap()) as usize;
        let head = serde_json::from_slice(&all[4..4 + n]).map_err(|e| format!("{name}: {e}"))?;
        Ok(Pack { head, bytes: all.split_off(4 + n) })
    }
    /// Columns of differences, low bytes first.
    pub fn ints(&self, v: &Value) -> Vec<i32> {
        let (at, n, kind, cols) = (v[0].as_u64().unwrap() as usize, v[1].as_u64().unwrap() as usize, v[2].as_str().unwrap(), v[3].as_u64().unwrap() as usize);
        let (size, all) = (kind[1..].parse::<usize>().unwrap(), n * cols);
        let mut out = vec![0i32; all];
        for c in 0..cols {
            let mut run = 0i32;
            for i in 0..n {
                let p = at + c * n + i;
                let mut z = 0u32;
                for k in 0..size {
                    z |= (self.bytes[p + k * all] as u32) << (8 * k);
                }
                run = run.wrapping_add(((z >> 1) as i32) ^ -((z & 1) as i32));
                out[i * cols + c] = match kind {
                    "u1" => run & 255,
                    "i1" => run as i8 as i32,
                    "u2" => run & 65535,
                    "i2" => run as i16 as i32,
                    _ => run,
                };
            }
        }
        out
    }
    pub fn whole(&self, v: &Value) -> Vec<u32> {
        self.ints(v).into_iter().map(|x| x as u32).collect()
    }
    pub fn floats(&self, v: &Value) -> Vec<f32> {
        let (lo, span) = (numbers(&v["lo"]), numbers(&v["span"]));
        let k = lo.len();
        self.ints(&v["q"]).iter().enumerate().map(|(i, x)| *x as f32 / 65535.0 * span[i % k] + lo[i % k]).collect()
    }
}
pub fn numbers(v: &Value) -> Vec<f32> {
    v.as_array().map(|a| a.iter().map(|x| x.as_f64().unwrap() as f32).collect()).unwrap_or_default()
}
/// A picture as red, green, blue, and alpha.
pub fn picture(name: &str) -> Result<(u32, u32, Vec<u8>), String> {
    let path = assets().join("tex").join(format!("{name}.webp"));
    let raw = std::fs::read(&path).map_err(|e| format!("{}: {e}", path.display()))?;
    let mut d = image_webp::WebPDecoder::new(std::io::Cursor::new(raw)).map_err(|e| e.to_string())?;
    let (w, h) = d.dimensions();
    let mut buf = vec![0; d.output_buffer_size().unwrap()];
    d.read_image(&mut buf).map_err(|e| e.to_string())?;
    if !d.has_alpha() {
        buf = buf.chunks_exact(3).flat_map(|p| [p[0], p[1], p[2], 255]).collect();
    }
    Ok((w, h, buf))
}
