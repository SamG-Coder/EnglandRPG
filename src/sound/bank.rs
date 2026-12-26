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

pub(super) fn read(bytes: &[u8]) -> Result<Vec<i16>> {
    let mut file = OggStreamReader::new(Cursor::new(bytes))?;
    ensure!(
        file.ident_hdr.audio_sample_rate == RATE && file.ident_hdr.audio_channels == 1,
        "expected 48 kHz mono audio"
    );
    let mut pcm = Vec::new();
    while let Some(packet) = file.read_dec_packet_itl()? {
        pcm.extend_from_slice(&packet);
    }
    Ok(pcm)
}

/// Eight contacts of a foot, one in each slot.
pub(super) fn pack(mut pcm: Vec<i16>) -> Result<Box<[i16]>> {
    // Each final slot has 70 ms of silence for the codec's end padding.
    ensure!(
        pcm.len().abs_diff(SLOT * VARIANTS) <= 2048,
        "bad footstep pack length"
    );
    pcm.resize(SLOT * VARIANTS, 0);
    Ok(pcm.into_boxed_slice())
}

/// Something steady whose end leads into its beginning.
pub(super) fn ring(mut pcm: Vec<i16>) -> Result<Box<[i16]>> {
    ensure!(pcm.len() > 10 * RATE as usize, "short loop");
    // Overlap a few ms to tolerate small differences in how readers
    // trim Vorbis packets at the offline crossfade.
    let n = 480;
    let end = pcm.len() - n;
    for i in 0..n {
        let a = i as f32 / (n - 1) as f32;
        pcm[end + i] = (pcm[end + i] as f32 * (1. - a).sqrt() + pcm[i] as f32 * a.sqrt()) as i16;
    }
    pcm.drain(..n);
    Ok(pcm.into_boxed_slice())
}

impl Bank {
    pub fn load() -> Result<Self> {
        macro_rules! sounds {
            ($cut:ident, $($name:literal),+) => {
                [$($cut(read(include_bytes!(concat!("../../assets/audio/", $name, ".ogg")))?)?),+]
            };
        }
        Ok(Self {
            steps: sounds!(
                pack, "sole", "earth", "grass", "grit", "mud", "wet", "stone", "boards", "straw",
                "wade", "turf", "brush", "floor"
            ),
            beds: sounds!(
                ring, "drizzle", "rain", "squall", "distant", "leaves", "pond", "paving", "planks",
                "verge", "roof", "eaves"
            ),
        })
    }
}
