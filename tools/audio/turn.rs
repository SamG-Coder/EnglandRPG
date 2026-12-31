//! The conversion of the game over files, for tests by ear and by numbers:
//!
//!     rustc -O --edition 2024 tools/audio/turn.rs -o out/voices/turn.exe
//!
//! Each line on standard input is IN OUT BASE and then name=value, such as
//! `in.f32 out.s16 112 pitch=-2 tract=1.06`. IN is 24 kHz, OUT is 48 kHz, both one
//! channel without a head. It answers with seconds, pitch and how long it took.
#[allow(dead_code)]
#[path = "../../src/sound/voice/turn.rs"]
mod turn;

use std::{fs, io, time::Instant};
use turn::Manner;

fn manner<'a>(words: impl Iterator<Item = &'a str>) -> Manner {
    let mut how = Manner::SAME;
    for word in words {
        let (name, value) = word.split_once('=').expect("name=value");
        let value: f32 = value.parse().expect("a number");
        match name {
            "pitch" => how.pitch = value,
            "range" => how.range = value,
            "tract" => how.tract = value,
            "pace" => how.pace = value,
            "pauses" => how.pauses = value,
            "lilt" => how.lilt = value,
            "drag" => how.drag = value,
            "chest" => how.chest = value,
            "breath" => how.breath = value,
            "rough" => how.rough = value,
            "tremor" => how.tremor = value,
            "bright" => how.bright = value,
            "nose" => how.nose = value,
            "ring" => how.rings[0] = value,
            "rings" => how.rings[1] = value,
            "seed" => how.seed = value as u32,
            _ => panic!("no such thing as {name}"),
        }
    }
    how
}

fn main() {
    for line in io::stdin().lines() {
        let line = line.unwrap();
        let mut words = line.split_whitespace();
        let mut next = || words.next().expect("IN OUT BASE");
        let (from, to, base) = (next(), next(), next().parse::<f32>().expect("Hz"));
        let bytes = fs::read(from).expect(from);
        let x: Vec<f32> = bytes
            .chunks_exact(4)
            .map(|b| f32::from_le_bytes([b[0], b[1], b[2], b[3]]))
            .collect();
        let own = turn::usual(&turn::follow(&x, if base > 0. { base } else { 150. }));
        let base = if base > 0. { base } else { own };
        let how = manner(words);
        let began = Instant::now();
        let it = turn::turn(&x, [base; 2], &how);
        let ms = began.elapsed().as_secs_f32() * 1000.;
        let bytes: Vec<u8> = it.pcm.iter().flat_map(|v| v.to_le_bytes()).collect();
        fs::write(to, bytes).expect(to);
        let near = base * 2f32.powf(how.pitch / 12.);
        let heard = turn::heard_pitch(&it, near);
        println!(
            "{to} {:.2} s from {:.2} s, {own:.0} Hz to {heard:.0} Hz, {ms:.0} ms, {} beats",
            it.seconds(),
            x.len() as f32 / turn::FROM as f32,
            it.beats.len()
        );
    }
}
