//! A few sounds made on the spot, without files.
use cpal::traits::{DeviceTrait, HostTrait, StreamTrait};
use std::{
    f32::consts::TAU,
    sync::mpsc::{channel, Receiver, Sender},
};

#[derive(Clone, Copy)]
enum Kind {
    Tone { from: f32, to: f32, triangle: bool },
    /// Noise around one pitch.
    Hush { pitch: f32 },
}
#[derive(Clone, Copy)]
pub struct Voice {
    kind: Kind,
    long: f32,
    loud: f32,
    t: f32,
    phase: f32,
    low: f32,
    band: f32,
    luck: u32,
}
impl Voice {
    fn next(&mut self, dt: f32) -> Option<f32> {
        if self.t >= self.long {
            return None;
        }
        let u = self.t / self.long;
        self.t += dt;
        Some(match self.kind {
            Kind::Tone { from, to, triangle } => {
                self.phase = (self.phase + from * (to / from).powf(u) * dt).fract();
                let wave = if triangle { 1.0 - 4.0 * (self.phase - 0.5).abs() } else { (self.phase * TAU).sin() };
                // A short start, so that it does not click.
                wave * self.loud * (0.0001f32 / self.loud).powf(u) * (self.t / 0.003).min(1.0)
            }
            Kind::Hush { pitch } => {
                self.luck ^= self.luck << 13;
                self.luck ^= self.luck >> 17;
                self.luck ^= self.luck << 5;
                let x = (self.luck as f32 / u32::MAX as f32 * 2.0 - 1.0) * (1.0 - u) * (1.0 - u);
                let f = (2.0 * (TAU * 0.5 * pitch * dt).sin()).min(0.9);
                self.low += f * self.band;
                self.band += f * (x - self.low - self.band);
                self.band * self.loud
            }
        })
    }
}
/// Without a device for sound it stays quiet.
pub struct Sound {
    send: Option<Sender<Voice>>,
    _stream: Option<cpal::Stream>,
    pub on: bool,
}
fn fill(out: &mut [f32], channels: usize, dt: f32, voices: &mut Vec<Voice>, new: &Receiver<Voice>) {
    voices.extend(new.try_iter());
    for f in out.chunks_mut(channels) {
        let mut sum = 0.0;
        voices.retain_mut(|v| v.next(dt).map(|x| sum += x).is_some());
        f.fill(sum.clamp(-1.0, 1.0));
    }
}
impl Sound {
    pub fn new(on: bool) -> Sound {
        let (send, new) = channel();
        let open = || {
            let dev = cpal::default_host().default_output_device()?;
            let c = dev.default_output_config().ok()?;
            let (n, dt, mut voices) = (c.channels() as usize, 1.0 / c.sample_rate().0 as f32, vec![]);
            let format = c.sample_format();
            let c: cpal::StreamConfig = c.into();
            let bad = |_| ();
            let stream = match format {
                cpal::SampleFormat::F32 => dev.build_output_stream(&c, move |o: &mut [f32], _| fill(o, n, dt, &mut voices, &new), bad, None),
                _ => {
                    let mut part = vec![];
                    dev.build_output_stream(
                        &c,
                        move |o: &mut [i16], _| {
                            part.resize(o.len(), 0.0);
                            fill(&mut part, n, dt, &mut voices, &new);
                            o.iter_mut().zip(&part).for_each(|(o, x)| *o = (x * 32767.0) as i16);
                        },
                        bad,
                        None,
                    )
                }
            };
            let stream = stream.ok()?;
            stream.play().ok()?;
            Some(stream)
        };
        let stream = open();
        Sound { send: stream.is_some().then_some(send), _stream: stream, on }
    }
    fn play(&self, kind: Kind, long: f32, loud: f32) {
        if let Some(s) = self.send.as_ref().filter(|_| self.on && loud > 0.0005) {
            s.send(Voice { kind, long, loud, t: 0.0, phase: 0.0, low: 0.0, band: 0.0, luck: 0x9E3779B9 }).ok();
        }
    }
    pub fn tone(&self, from: f32, to: f32, long: f32, loud: f32, triangle: bool) {
        self.play(Kind::Tone { from, to, triangle }, long, loud);
    }
    pub fn hush(&self, pitch: f32, long: f32, loud: f32) {
        self.play(Kind::Hush { pitch }, long, loud);
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn sounds_end_and_stay_within_range() {
        let (send, new) = channel();
        for kind in [Kind::Tone { from: 660.0, to: 1320.0, triangle: false }, Kind::Tone { from: 140.0, to: 200.0, triangle: true }, Kind::Hush { pitch: 2600.0 }] {
            send.send(Voice { kind, long: 0.2, loud: 0.3, t: 0.0, phase: 0.0, low: 0.0, band: 0.0, luck: 7 }).unwrap();
        }
        let (mut voices, mut out) = (vec![], vec![0.0; 48000 * 2]);
        fill(&mut out, 2, 1.0 / 48000.0, &mut voices, &new);
        assert!(voices.is_empty());
        assert!(out.iter().all(|x| x.is_finite() && x.abs() < 1.0));
        assert!(out[..9000].iter().any(|x| x.abs() > 0.05));
        assert!(out[24000..].iter().all(|x| *x == 0.0));
    }
}
