//! Only small, copyable updates cross from the presentation thread.
//! No locks, files, decoding or GPU handles in the mix callback.
use super::{Field, Gait, Levels, Travel, Update, mix::Mixer};
use anyhow::{Context, Result, bail};
use cpal::{
    Device, FromSample, SampleFormat, SizedSample, Stream, StreamConfig,
    traits::{DeviceTrait, HostTrait, StreamTrait},
};
use crossbeam_queue::ArrayQueue;
use std::sync::{
    Arc,
    atomic::{AtomicBool, Ordering},
};

struct Controls {
    queue: ArrayQueue<Update>,
    muted: AtomicBool,
    #[cfg(test)]
    callbacks: std::sync::atomic::AtomicUsize,
}

impl Controls {
    fn latest(&self) -> Option<Update> {
        // A stalled device should resume with the newest field without
        // firing all the steps from the stall in the same instant.
        let mut newest = None;
        let (mut foot, mut blow) = (None, None);
        for _ in 0..self.queue.capacity() {
            let Some(packet) = self.queue.pop() else {
                break;
            };
            (foot, blow) = (packet.step.or(foot), packet.blow.or(blow));
            newest = Some(packet);
        }

        let mut update = newest?;
        (update.step, update.blow) = (foot, blow);
        Some(update)
    }
}

pub struct Output {
    stream: Option<Stream>,
    controls: Arc<Controls>,
    gait: Gait,
    preview: bool,
    right: bool,
    pub motion: Travel,
    pub flame: super::Flame,
    pub swish: super::Swish,
    /// It is heard once, with the next update.
    pub blow: Option<super::Strike>,
}

impl Output {
    pub fn open() -> Result<Self> {
        let device = cpal::default_host()
            .default_output_device()
            .context("no audio output device")?;
        let supported = device.default_output_config()?;
        let config = supported.config();
        let mut output = Self::monitor();
        let controls = &output.controls;
        let stream = match supported.sample_format() {
            SampleFormat::F32 => build::<f32>(&device, &config, controls.clone())?,
            SampleFormat::I16 => build::<i16>(&device, &config, controls.clone())?,
            SampleFormat::U16 => build::<u16>(&device, &config, controls.clone())?,
            SampleFormat::I32 => build::<i32>(&device, &config, controls.clone())?,
            fmt => bail!("unsupported audio format {fmt:?}"),
        };
        stream.play()?;
        println!(
            "Audio  {} Hz, {} channels, {:?}",
            config.sample_rate,
            config.channels,
            supported.sample_format()
        );
        output.stream = Some(stream);
        Ok(output)
    }

    // The hidden menu test drives the same listener and control queue
    // without ever opening the player's device.
    pub fn monitor() -> Self {
        Self {
            stream: None,
            controls: Arc::new(Controls {
                queue: ArrayQueue::new(16),
                muted: AtomicBool::new(true),
                #[cfg(test)]
                callbacks: Default::default(),
            }),
            gait: Gait::default(),
            preview: false,
            right: false,
            motion: Travel::default(),
            flame: Default::default(),
            swish: Default::default(),
            blow: None,
        }
    }

    pub fn heard_preview(&self, levels: Levels) -> bool {
        self.stream.is_none()
            && !self.controls.muted.load(Ordering::Acquire)
            && self
                .controls
                .latest()
                .is_some_and(|u| u.levels == levels && u.step.is_some())
    }

    pub fn suspend(&mut self) {
        if !self.controls.muted.swap(true, Ordering::AcqRel) {
            while self.controls.queue.pop().is_some() {}
        }
        self.gait = Gait::default();
        self.preview = false;
    }

    pub fn test_step(&mut self) {
        self.preview = true;
    }

    pub fn update(&mut self, field: Field, levels: Levels) {
        let step = if std::mem::take(&mut self.preview) {
            let right = self.right;
            self.right = !right;
            let surface = field.feet[right as usize];
            (!matches!(surface.material, super::Layer::Other | super::Layer::Sky)).then_some(
                super::Footfall {
                    surface,
                    right,
                    speed: 1.85,
                    loaded: self.motion.loaded,
                },
            )
        } else {
            self.gait.advance(self.motion, field)
        };
        self.controls.queue.force_push(Update {
            field,
            step,
            levels,
            flame: self.flame,
            swish: self.swish,
            blow: self.blow.take(),
        });
        self.controls.muted.store(false, Ordering::Release);
    }
}

fn build<T: SizedSample + FromSample<f32>>(
    device: &Device,
    config: &StreamConfig,
    controls: Arc<Controls>,
) -> Result<Stream> {
    let mut mixer = Mixer::new(config.sample_rate)?;
    let channels = config.channels as usize;
    let stream = device.build_output_stream(
        config,
        move |samples: &mut [T], _| {
            #[cfg(test)]
            controls.callbacks.fetch_add(1, Ordering::Relaxed);
            if let Some(update) = controls.latest() {
                mixer.update(update);
            }
            if controls.muted.load(Ordering::Acquire) {
                mixer.quiet();
            }
            for frame in samples.chunks_exact_mut(channels) {
                let v = mixer.sample();
                if channels == 1 {
                    frame[0] = T::from_sample((v.x + v.y) * 0.5);
                } else {
                    frame[0] = T::from_sample(v.x);
                    frame[1] = T::from_sample(v.y);
                    frame[2..].fill(T::from_sample(0.));
                }
            }
        },
        |error| eprintln!("Audio stream interrupted: {error}"),
        None,
    )?;
    Ok(stream)
}

#[test]
#[ignore = "opens the default output device with silence"]
fn audio_device_stream_runs() {
    let output = Output::open().unwrap();
    std::thread::sleep(std::time::Duration::from_millis(400));
    assert!(output.controls.callbacks.load(Ordering::Relaxed) >= 2);
}
