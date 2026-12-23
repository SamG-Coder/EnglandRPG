//! Render exactly 800 stereo frames per 60 Hz route pose, independent of
//! GPU pacing. The same event and mixing code runs on the live device.
use super::{Field, Footfall, Gait, Levels, Travel, Update, bank::RATE, mix::Mixer};
use anyhow::Result;
use glam::Vec3;
use hound::{SampleFormat, WavSpec, WavWriter};
use std::{fs::File, io::BufWriter};

pub struct Recorder {
    file: WavWriter<BufWriter<File>>,
    mixer: Mixer,
    gait: Gait,
}

impl Recorder {
    pub fn new(writer: BufWriter<File>) -> Result<Self> {
        let spec = WavSpec {
            channels: 2,
            sample_rate: RATE,
            bits_per_sample: 16,
            sample_format: SampleFormat::Int,
        };
        Ok(Self {
            file: WavWriter::new(writer, spec)?,
            mixer: Mixer::new(RATE)?,
            gait: Gait::default(),
        })
    }

    pub fn frame(&mut self, field: Field, eye: Vec3, cut: bool) -> Result<Option<Footfall>> {
        if cut {
            self.gait = Gait::default();
        }
        self.moving_frame(
            field,
            Travel {
                eye,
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
            step,
            levels: Levels::FULL,
            flame: Default::default(),
            swish: Default::default(),
            blow: None,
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
