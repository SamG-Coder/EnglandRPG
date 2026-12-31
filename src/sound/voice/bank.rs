//! The lines that have been spoken once, in a few voices of nobody in
//! particular. They lie in one file beside the game, made by
//! tools/audio/voices.py, and without it everybody speaks in silence as before.
//!
//! The file begins with its name and the length of a list in JSON, and then the
//! list. After it come the packets of Vorbis at 24 kHz, each behind its length.
//! What a decoder needs before the first packet is the same for all lines and
//! is there only once.
use super::turn::FROM;
use anyhow::{Context, Result, ensure};
use lewton::{
    audio::{PreviousWindowRight, read_audio_packet},
    header::{IdentHeader, SetupHeader, read_header_ident, read_header_setup},
};
use serde::Deserialize;
use std::{
    collections::HashMap,
    fs::File,
    io::{Read, Seek, SeekFrom},
    path::Path,
    sync::Mutex,
};

const NAME: &[u8; 8] = b"VOICES 1";

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct List {
    ident: [u64; 2],
    setup: [u64; 2],
    voices: Vec<Spoken>,
    takes: Vec<Take>,
    /// Lines with holes, by what stands between the holes.
    holes: Vec<Vec<String>>,
}

/// One of those who have spoken, and how high he speaks on the whole.
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Spoken {
    name: String,
    hz: f32,
}

#[derive(Clone, Copy, Debug, Deserialize)]
struct Lies {
    hz: f32,
    at: u64,
    bytes: u64,
    samples: usize,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Take {
    say: String,
    voice: usize,
    /// How high he was on that day.
    hz: f32,
    at: u64,
    bytes: u64,
    samples: usize,
}

pub struct Bank {
    file: Mutex<File>,
    begins: u64,
    ident: IdentHeader,
    setup: SetupHeader,
    voices: Vec<Spoken>,
    takes: HashMap<(usize, String), Lies>,
    holes: Vec<Vec<String>>,
}

/// Seconds of silence between a line and what stands in its hole.
const JOIN: f32 = 0.03;

/// How a line is looked for: neither its case nor its spaces matter.
fn plain(text: &str) -> String {
    text.trim().to_lowercase()
}

/// What stands in the holes of a line, if it is this one.
fn filled<'a>(text: &'a str, between: &[String]) -> Option<Vec<&'a str>> {
    let (first, rest) = between.split_first()?;
    let mut left = text.strip_prefix(first.as_str())?;
    let mut all = vec![];
    for (i, literal) in rest.iter().enumerate() {
        let at = if i + 1 == rest.len() {
            left.ends_with(literal.as_str())
                .then(|| left.len() - literal.len())?
        } else {
            left.find(literal.as_str())?
        };
        let (hole, after) = left.split_at(at);
        all.push(hole);
        left = &after[literal.len()..];
    }
    let whole = all.iter().all(|hole| !hole.trim().is_empty());
    (left.is_empty() && whole).then_some(all)
}

impl Bank {
    /// Nothing if there is no such file.
    pub fn open(path: &Path) -> Result<Option<Self>> {
        if !path.is_file() {
            return Ok(None);
        }
        let bank = Self::read(File::open(path)?);
        Ok(Some(
            bank.with_context(|| format!("reading {}", path.display()))?,
        ))
    }

    fn read(mut file: File) -> Result<Self> {
        let mut head = [0; 12];
        file.read_exact(&mut head)?;
        ensure!(head[..8] == NAME[..], "these are no voices of this game");
        let long = u32::from_le_bytes(head[8..].try_into()?) as usize;
        ensure!(long < 1 << 26, "a list of {long} bytes");
        let mut text = vec![0; long];
        file.read_exact(&mut text)?;
        let list: List = serde_json::from_slice(&text)?;
        let begins = (head.len() + long) as u64;
        let end = file.metadata()?.len() - begins;
        let mut part = |[at, bytes]: [u64; 2]| -> Result<Vec<u8>> {
            ensure!(at + bytes <= end, "the file has been cut off");
            file.seek(SeekFrom::Start(begins + at))?;
            let mut all = vec![0; bytes as usize];
            file.read_exact(&mut all)?;
            Ok(all)
        };
        let ident = read_header_ident(&part(list.ident)?)?;
        ensure!(
            ident.audio_sample_rate as usize == FROM && ident.audio_channels == 1,
            "expected one channel at 24 kHz"
        );
        let blocks = (ident.blocksize_0, ident.blocksize_1);
        let setup = read_header_setup(&part(list.setup)?, 1, blocks)?;
        let whole = (list.takes.iter())
            .all(|it| it.at + it.bytes <= end && it.voice < list.voices.len() && it.samples > 0);
        let mut high =
            (list.voices.iter().map(|it| it.hz)).chain(list.takes.iter().map(|it| it.hz));
        let heard = high.all(|hz| (50.0..500.).contains(&hz));
        ensure!(whole && heard, "a list that does not fit the file");
        let takes = list.takes.into_iter().map(|it| {
            let lies = Lies {
                hz: it.hz,
                at: it.at,
                bytes: it.bytes,
                samples: it.samples,
            };
            ((it.voice, plain(&it.say)), lies)
        });
        Ok(Self {
            takes: takes.collect(),
            file: Mutex::new(file),
            begins,
            ident,
            setup,
            voices: list.voices,
            holes: list.holes,
        })
    }

    pub fn count(&self) -> usize {
        self.takes.len()
    }

    /// A line in the first of these voices in which there is all of it, how high
    /// that voice was then, and how high it is on the whole.
    pub fn line(&self, text: &str, voices: &[&str]) -> Result<Option<(Vec<f32>, [f32; 2])>> {
        for name in voices {
            let Some(voice) = self.voices.iter().position(|it| it.name == *name) else {
                continue;
            };
            if let Some(parts) = self.parts(text, voice) {
                let hz = parts.iter().map(|it| it.hz).sum::<f32>() / parts.len() as f32;
                let mut all = vec![];
                for lies in parts {
                    if !all.is_empty() {
                        all.resize(all.len() + (JOIN * FROM as f32) as usize, 0.);
                    }
                    all.extend(self.decode(lies)?);
                }
                return Ok(Some((all, [hz, self.voices[voice].hz])));
            }
        }
        Ok(None)
    }

    fn parts(&self, text: &str, voice: usize) -> Option<Vec<Lies>> {
        let take = |text: &str| self.takes.get(&(voice, plain(text))).copied();
        if let Some(whole) = take(text) {
            return Some(vec![whole]);
        }
        self.holes.iter().find_map(|between| {
            let holes = filled(text, between)?;
            let mut all = vec![];
            for (i, literal) in between.iter().enumerate() {
                if literal.chars().any(char::is_alphanumeric) {
                    all.push(take(literal)?);
                }
                if let Some(hole) = holes.get(i) {
                    all.push(take(hole)?);
                }
            }
            Some(all)
        })
    }

    fn decode(&self, lies: Lies) -> Result<Vec<f32>> {
        let mut packed = vec![0; lies.bytes as usize];
        {
            let mut file = self.file.lock().unwrap();
            file.seek(SeekFrom::Start(self.begins + lies.at))?;
            file.read_exact(&mut packed)?;
        }
        let mut window = PreviousWindowRight::new();
        let mut pcm: Vec<f32> = Vec::with_capacity(lies.samples + 2048);
        let mut rest = &packed[..];
        while let Some((long, after)) = rest.split_first_chunk::<2>() {
            let long = usize::from(u16::from_le_bytes(*long));
            ensure!(long <= after.len(), "a packet that has been cut off");
            let (packet, after) = after.split_at(long);
            let made = read_audio_packet(&self.ident, &self.setup, packet, &mut window)?;
            pcm.extend(made[0].iter().map(|v| f32::from(*v) / 32768.));
            rest = after;
        }
        ensure!(pcm.len() + 64 >= lies.samples, "a line that is too short");
        pcm.resize(lies.samples, 0.);
        Ok(pcm)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_line_with_holes_is_known_by_what_stands_between_them() {
        let line = |parts: &[&str]| parts.iter().map(|it| it.to_string()).collect::<Vec<_>>();
        let goes = line(&["I'm going ", ", so you'll have to talk."]);
        let said = "I'm going to the forge, so you'll have to talk.";
        assert_eq!(filled(said, &goes), Some(vec!["to the forge"]));
        assert_eq!(filled("I'm going home.", &goes), None);
        let is = line(&["", " is ", ", and stays ", "."]);
        let said = "Alan is at the stack, and stays until noon.";
        let holes = vec!["Alan", "at the stack", "until noon"];
        assert_eq!(filled(said, &is), Some(holes));
        // A hole with nothing in it is none.
        assert_eq!(filled(" is at home, and stays until noon.", &is), None);
    }

    #[test]
    fn without_a_file_there_are_no_voices() {
        assert!(Bank::open(Path::new("no-such.bank")).unwrap().is_none());
        assert!(Bank::open(Path::new("Cargo.toml")).is_err());
    }
}
