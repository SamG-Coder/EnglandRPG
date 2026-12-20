//! One decode before opening the device. The mixer only reads PCM.
use anyhow::{Result, ensure};
use lewton::inside_ogg::OggStreamReader;
use std::io::Cursor;

pub const RATE: u32 = 48_000;
pub const SLOT: usize = RATE as usize / 2;
pub const VARIANTS: usize = 8;
pub const BEDS: usize = 11;
pub const OUTSIDE: usize = BEDS - 2;
pub const PACKS: usize = 13;

#[derive(Clone, Copy, Default, Debug, PartialEq, Eq)]
pub enum Pack {
    #[default]
    Sole,
    Earth,
    Grass,
    Grit,
    Mud,
    Wet,
    Stone,
    Boards,
    Straw,
    Wade,
    Turf,
    Brush,
    Floor,
}

pub struct Bank {
    pub steps: [Box<[i16]>; PACKS],
    pub beds: [Box<[i16]>; BEDS],
}

fn decode(bytes: &[u8], steps: bool) -> Result<Box<[i16]>> {
    let mut file = OggStreamReader::new(Cursor::new(bytes))?;
    ensure!(
        file.ident_hdr.audio_sample_rate == RATE && file.ident_hdr.audio_channels == 1,
        "expected 48 kHz mono audio"
    );
    let mut pcm = Vec::new();
    while let Some(packet) = file.read_dec_packet_itl()? {
        pcm.extend_from_slice(&packet);
    }
    if steps {
        // Each final slot has 70 ms of silence for the codec's end padding.
        ensure!(
            pcm.len().abs_diff(SLOT * VARIANTS) <= 2048,
            "bad footstep pack length"
        );
        pcm.resize(SLOT * VARIANTS, 0);
    } else {
        ensure!(pcm.len() > 10 * RATE as usize, "short rain loop");
        // Overlap a few ms to tolerate small differences in how readers
        // trim Vorbis packets at the offline crossfade.
        let n = 480;
        let end = pcm.len() - n;
        for i in 0..n {
            let a = i as f32 / (n - 1) as f32;
            pcm[end + i] =
                (pcm[end + i] as f32 * (1. - a).sqrt() + pcm[i] as f32 * a.sqrt()) as i16;
        }
        pcm.drain(..n);
    }
    Ok(pcm.into_boxed_slice())
}

impl Bank {
    pub fn load() -> Result<Self> {
        macro_rules! sounds {
            ($steps:literal, $($name:literal),+) => {
                [$(decode(include_bytes!(concat!("../../assets/audio/", $name, ".ogg")), $steps)?),+]
            };
        }
        Ok(Self {
            steps: sounds!(
                true, "sole", "earth", "grass", "grit", "mud", "wet", "stone", "boards", "straw",
                "wade", "turf", "brush", "floor"
            ),
            beds: sounds!(
                false, "drizzle", "rain", "squall", "distant", "leaves", "pond", "paving",
                "planks", "verge", "roof", "eaves"
            ),
        })
    }
}
