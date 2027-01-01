//! Render exactly 800 stereo frames per 60 Hz route pose, independent of
//! GPU pacing. The same event and mixing code runs on the live device.
use super::{Field, Footfall, Gait, Levels, Place, Travel, Update, bank::RATE, mix::Mixer};
use crate::scene::Camera;
use anyhow::{Result, ensure};
use hound::{SampleFormat, WavSpec, WavWriter};
use std::{fs::File, io::BufWriter, path::Path, sync::Arc};

/// What a device would have played with the pictures of a list, whatever time
/// they take to make.
pub struct Tape {
    pub(super) mixer: Mixer,
    pub(super) sound: Vec<i16>,
    /// Samples of each picture.
    pub(super) each: u32,
}

impl Tape {
    pub fn new(hz: u32) -> Result<Self> {
        ensure!(
            RATE.is_multiple_of(hz),
            "no even sound at {hz} pictures a second"
        );
        Ok(Self {
            mixer: Mixer::new(RATE, None)?,
            sound: vec![],
            each: RATE / hz,
        })
    }

    pub fn save(self, to: &Path) -> Result<()> {
        let mut file = WavWriter::new(BufWriter::new(File::create(to)?), SPEC)?;
        for sample in self.sound {
            file.write_sample(sample)?;
        }
        Ok(file.finalize()?)
    }
}

const SPEC: WavSpec = WavSpec {
    channels: 2,
    sample_rate: RATE,
    bits_per_sample: 16,
    sample_format: SampleFormat::Int,
};

pub struct Recorder {
    file: WavWriter<BufWriter<File>>,
    mixer: Mixer,
    gait: Gait,
}

impl Recorder {
    pub fn new(writer: BufWriter<File>, place: Option<Arc<Place>>) -> Result<Self> {
        Ok(Self {
            file: WavWriter::new(writer, SPEC)?,
            mixer: Mixer::new(RATE, place)?,
            gait: Gait::default(),
        })
    }

    pub fn frame(&mut self, field: Field, of: Camera, cut: bool) -> Result<Option<Footfall>> {
        if cut {
            self.gait = Gait::default();
        }
        self.moving_frame(
            field,
            Travel {
                eye: of.eye,
                ahead: of.forward,
                seconds: 1. / 60.,
                grounded: true,
                loaded: false,
                timing: super::Timing::Distance,
            },
        )
    }

    pub fn moving_frame(&mut self, field: Field, motion: Travel) -> Result<Option<Footfall>> {
        let step = self.gait.advance(motion, field);
        self.mixer.update(Update {
            field,
            ear: motion.ear(),
            step,
            levels: Levels::FULL,
            flame: Default::default(),
            swish: Default::default(),
            blow: None,
            hour: 12.,
            mouth: None,
            page: false,
        });
        for _ in 0..RATE / 60 {
            for x in self.mixer.sample().to_array() {
                self.file.write_sample((x * 32767.).round() as i16)?;
            }
        }
        Ok(step)
    }

    pub fn finish(self) -> Result<()> {
        self.file.finalize()?;
        Ok(())
    }
}
