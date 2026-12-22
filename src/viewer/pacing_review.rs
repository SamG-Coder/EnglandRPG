//! Opt-in live pacing test. An inactive hidden window uses the normal
//! event-loop deadlines, swapchain, controls and renderer. No desktop input.
use super::*;
use std::time::Duration;

const WARMUP: usize = 24;
const COUNTERS: [&str; 6] = [
    "acquire",
    "simulation_through_submit",
    "queue_present",
    "frame_interval",
    "gpu",
    "submit_return_to_retirement",
];

pub(super) struct Review {
    target: u32,
    validation: bool,
    original: Option<PhysicalSize<u32>>,
    start: Vec3,
    stamp: Option<Instant>,
    samples: Vec<[f64; COUNTERS.len()]>,
    bench: Option<bench::Bench>,
    pub(super) retries: u32,
    pub(super) poll_misses: u32,
}

impl Review {
    pub(super) fn new(o: &Options) -> Option<Self> {
        let target = o.review_live?;
        Some(Self {
            target,
            validation: o.validate,
            original: None,
            start: Vec3::ZERO,
            stamp: None,
            samples: Vec::with_capacity(target as usize),
            bench: bench::Bench::new(o),
            retries: 0,
            poll_misses: 0,
        })
    }
    pub(super) fn check_progress(&mut self) -> Result<()> {
        ensure!(
            self.stamp.get_or_insert_with(Instant::now).elapsed() < Duration::from_secs(30),
            "WSI review made no progress for 30 seconds"
        );
        Ok(())
    }
    pub(super) fn queued(
        &mut self,
        acquire: Instant,
        simulation: Instant,
        submitted: Instant,
        interval: Duration,
    ) {
        self.stamp = Some(submitted);
        self.samples.push([
            (simulation - acquire).as_secs_f64() * 1e3,
            (submitted - simulation).as_secs_f64() * 1e3,
            0.,
            interval.as_secs_f64() * 1e3,
            0.,
            0.,
        ]);
    }
    pub(super) fn completed(
        &mut self,
        gpu: f64,
        present: Instant,
        renderer: &mut Renderer,
        chain: &Chain,
    ) -> Result<()> {
        let row = self.samples.last_mut().unwrap();
        row[2] = present.elapsed().as_secs_f64() * 1e3;
        row[4] = gpu;
        if let Some(bench) = &mut self.bench {
            bench.completed(gpu, renderer, chain)?;
        }
        row[5] = (present - self.stamp.unwrap()).as_secs_f64() * 1e3;
        Ok(())
    }
    pub(super) fn report(self, live: &mut Live) -> Result<()> {
        ensure!(
            live.frames == self.target
                && self.samples.len() == self.target as usize
                && self.samples.iter().all(|row| row[4] > 0.)
                && !live.renderer.q.pending(),
            "missing WSI completion at frame {}",
            live.frames
        );
        // The final frame exited with its submit still in flight. Read the
        // display buffer only after the normal shutdown drain has run.
        let bytes = live.renderer.preview_bytes()?;
        let size = live.chain.extent;
        ensure!(
            bytes.len() == 4 * size.width as usize * size.height as usize
                && bytes.chunks_exact(4).all(|pixel| pixel[3] == 255)
                && bytes.chunks_exact(4).any(|pixel| pixel[..3] != bytes[..3]),
            "empty or incomplete final frame"
        );
        if let Some(bench) = self.bench {
            return bench.report(live, self.validation, &bytes);
        }
        let ms = COUNTERS
            .iter()
            .enumerate()
            .map(|(i, name)| {
                (
                    *name,
                    stats(
                        &self.samples[WARMUP..]
                            .iter()
                            .map(|s| s[i])
                            .collect::<Vec<_>>(),
                    ),
                )
            })
            .collect::<std::collections::BTreeMap<_, _>>();
        let report = json!({
            "hidden":true, "validation":self.validation, "frames":live.frames, "warmup":WARMUP,
            "width":size.width, "height":size.height, "render_size":live.renderer.render_size(),
            "reconstruction":live.renderer.mode().label(),
            "neural":live.renderer.mode().neural().is_some(),
            "present_mode":format!("{:?}", live.chain.mode), "images":live.chain.image_count(),
            "acquire_retries":self.retries, "incomplete_fence_polls":self.poll_misses,
            "ms":ms
        });
        println!("LIVE_WSI {report}");
        Ok(())
    }
}

impl Live {
    fn review_key(&mut self, k: K, o: &Options) -> Result<()> {
        ensure!(
            self.input.key(k, ElementState::Pressed, false, false),
            "ignored {k:?}"
        );
        if let Some(enable) = self.input.capture_key(k) {
            self.mouse_look(enable);
        } else {
            self.press(k, o);
        }
        self.input.key(k, ElementState::Released, false, false);
        Ok(())
    }
    pub(super) fn review_queued(&mut self, o: &Options) -> Result<bool> {
        let Some(review) = self.pacing.review.as_mut() else {
            return Ok(false);
        };
        ensure!(
            self.window.is_visible() == Some(false)
                && !self.window.has_focus()
                && self.renderer.q.pending()
                && self.renderer.mode() == o.settings.dlss,
            "review must remain hidden, single-flight and in the requested display mode"
        );
        let target = review.target;
        if let Some(bench) = &review.bench {
            let exact = bench.exact();
            self.drive_bench(exact)?;
            return Ok(self.frames == target);
        }
        let size = PhysicalSize::new(self.chain.extent.width, self.chain.extent.height);
        let original = *review.original.get_or_insert(size);
        let keys = [K::ShiftLeft, K::KeyW, K::KeyD, K::ArrowRight];
        match self.frames {
            1 => {
                let before = self.renderer.camera;
                review.start = before.eye;
                self.input.window_focus(&self.window, true);
                ensure!(
                    self.input
                        .wants_capture(MouseButton::Left, ElementState::Pressed)
                );
                self.mouse_look(true);
                let (x, y) = self.input.raw_motion((32., -7.)).context("no mouse look")?;
                self.point(glam::Vec2::new(x, y) * 500., glam::Vec2::new(x, y));
                // In an encounter the next step turns him.
                ensure!(
                    self.bout.is_some() || self.renderer.camera.forward != before.forward,
                    "mouse turn lost"
                );
                for k in keys {
                    ensure!(self.input.key(k, ElementState::Pressed, false, false));
                }
            }
            5 => {
                ensure!(
                    self.renderer.camera.eye != review.start,
                    "held run did not move"
                );
                for k in keys {
                    self.input.key(k, ElementState::Released, false, false);
                }
                self.review_key(K::Escape, o)?;
                ensure!(!self.input.captured && self.input.raw_motion((1., 1.)).is_none());
            }
            6 => {
                self.review_key(K::Tab, o)?;
                ensure!(self.input.captured);
                self.input.key(K::KeyW, ElementState::Pressed, false, false);
                self.input.window_focus(&self.window, false);
                ensure!(self.input.released());
                self.input.window_focus(&self.window, true);
                self.dirty = true;
            }
            8 => {
                let other = PhysicalSize::new(
                    if original.width > 320 {
                        original.width - 16
                    } else {
                        original.width + 16
                    },
                    if original.height > 240 {
                        original.height - 8
                    } else {
                        original.height + 8
                    },
                );
                let _ = self.window.request_inner_size(other);
                self.dirty = true;
            }
            13 => {
                ensure!(size != original, "hidden resize was not applied");
                let _ = self.window.request_inner_size(original);
                self.dirty = true;
            }
            17 => {
                ensure!(size == original, "original surface extent was not restored");
                if let Some(camera) = self.visits.at(K::Digit3) {
                    self.review_key(K::Digit3, o)?;
                    let expected = if self.player.is_some() {
                        chase::control(camera.eye, camera.forward)
                    } else {
                        camera
                    };
                    ensure!(self.renderer.camera == expected, "village shortcut ignored");
                }
            }
            20 => {
                self.review_key(K::KeyR, o)?;
                ensure!(self.renderer.camera == self.home);
                ensure!(self.input.released());
            }
            _ => {}
        }
        // Exercise sustained animation and walking collision after the same
        // resize/restore sequence as the first-person presentation test.
        if self.player.is_some() && self.frames >= WARMUP as u32 {
            super::player_review::steer(&mut self.input, self.frames - WARMUP as u32);
        }
        Ok(self.frames == target)
    }
}
