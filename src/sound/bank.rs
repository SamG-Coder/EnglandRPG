//! One decode before opening the first device. The mixers only read PCM.
use anyhow::{Result, ensure};
use lewton::inside_ogg::OggStreamReader;
use std::{io::Cursor, sync::OnceLock, thread};

pub const RATE: u32 = 48_000;
pub const SLOT: usize = RATE as usize / 2;
pub const VARIANTS: usize = 8;
pub const BEDS: usize = 16;
pub const OUTSIDE: usize = BEDS - 2;
pub const PACKS: usize = 13;
pub const BLOWS: usize = 22;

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

/// Everything that comes down. It is as loud as he hears it right before him.
#[derive(Clone, Copy, Debug)]
pub enum Sort {
    Cords,
    Axe,
    Hatchet,
    Tap,
    Pound,
    Anvil,
    Quench,
    Coal,
    Staff,
    Hoof,
    Clop,
    Door,
    Fist,
    Draw,
    Blades,
    Cut,
    Mail,
    Plate,
    Splash,
    Stroke,
    Legs,
    Drip,
}

/// Milliseconds of one take, in the order of `Sort`.
const LONG: [usize; BLOWS] = [
    350, 700, 350, 500, 700, 1300, 4500, 1400, 350, 400, 400, 900, 400, 1000, 800, 450, 600, 500,
    1800, 1500, 1400, 300,
];

pub struct Bank {
    pub steps: [Box<[i16]>; PACKS],
    pub beds: [Box<[i16]>; BEDS],
    pub blows: [Takes; BLOWS],
    /// A torch that is held still, one that goes through the air, and drops on
    /// it.
    pub flames: [Box<[i16]>; 3],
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

/// Several takes of one thing, each as long as the others.
pub struct Takes {
    pcm: Box<[i16]>,
    long: usize,
}

impl Takes {
    pub fn new(mut pcm: Vec<i16>, long: usize) -> Result<Self> {
        let count = (pcm.len() + long / 2) / long;
        ensure!(
            count > 0 && pcm.len().abs_diff(count * long) <= 2048,
            "bad length of the takes"
        );
        pcm.resize(count * long, 0);
        let pcm = pcm.into_boxed_slice();
        Ok(Self { pcm, long })
    }

    pub fn count(&self) -> usize {
        self.pcm.len() / self.long
    }

    pub fn take(&self, i: usize) -> &[i16] {
        &self.pcm[i * self.long..][..self.long]
    }
}

/// Each of them on a thread of its own, as he waits for it at the start.
fn decode<T: Send, const N: usize>(
    files: [&'static [u8]; N],
    cut: impl Fn(usize, Vec<i16>) -> Result<T> + Sync,
) -> Result<[T; N]> {
    let cut = &cut;
    thread::scope(|scope| {
        let mut at = 0..;
        let all = files.map(|bytes| {
            let i = at.next().unwrap();
            scope.spawn(move || cut(i, read(bytes)?))
        });
        let all: Result<Vec<T>> = all.into_iter().map(|one| one.join().unwrap()).collect();
        Ok(all?.try_into().unwrap_or_else(|_| unreachable!()))
    })
}

impl Bank {
    /// The same one for every mixer, as a new one comes with every device.
    pub fn shared() -> Result<&'static Self> {
        static BANK: OnceLock<Bank> = OnceLock::new();
        if let Some(bank) = BANK.get() {
            return Ok(bank);
        }
        let bank = Self::load()?;
        Ok(BANK.get_or_init(|| bank))
    }

    fn load() -> Result<Self> {
        macro_rules! files {
            ($($name:literal),+ $(,)?) => {
                [$(include_bytes!(concat!("../../assets/audio/", $name, ".ogg")) as &[u8]),+]
            };
        }
        let steps = files![
            "sole", "earth", "grass", "grit", "mud", "wet", "stone", "boards", "straw", "wade",
            "turf", "brush", "floor"
        ];
        let beds = files![
            "drizzle", "rain", "squall", "distant", "leaves", "pond", "paving", "planks", "verge",
            "tiles", "thatch", "runoff", "drips", "gutter", "roof", "eaves"
        ];
        let blows = files![
            "cords", "axe", "hatchet", "tap", "pound", "anvil", "quench", "coal", "staff", "hoof",
            "clop", "door", "fist", "draw", "blades", "cut", "mail", "plate", "splash", "stroke",
            "legs", "drip"
        ];
        let flames = files!["torch", "torch-moving", "torch-rain"];
        Ok(Self {
            steps: decode(steps, |_, pcm| pack(pcm))?,
            beds: decode(beds, |_, pcm| ring(pcm))?,
            blows: decode(blows, |i, pcm| {
                Takes::new(pcm, LONG[i] * RATE as usize / 1000)
            })?,
            flames: decode(flames, |_, pcm| ring(pcm))?,
        })
    }
}
