//! One live submission. While it runs, the window thread can still apply
//! inputs to CPU state. The next draw takes the freshest state after the
//! fence and a successful acquire, including taps made between frames.
use super::*;
use std::time::Duration;
use winit::event_loop::ControlFlow;

use super::pacing_review::Review;

/// The longest time the window thread stays away from its events.
const RETRY: Duration = Duration::from_micros(450);

fn first_check(flight: Option<Duration>) -> Duration {
    // Wake slightly ahead of the time the last frame was under way after its
    // submission. Whatever set out before that is done sooner and does not
    // count. Cap the prediction so that a single expensive view cannot stall
    // later frames.
    let flight = flight.unwrap_or(Duration::from_millis(2));
    flight.mul_f64(0.85).clamp(RETRY, Duration::from_millis(7))
}

#[derive(Default)]
pub(super) struct Pacing {
    wake: Option<Instant>,
    frozen: bool,
    pub(super) gpu_ms: Option<f64>,
    submitted: Option<Instant>,
    /// From the submission of the last frame until its fence was seen.
    flight: Option<Duration>,
    pub(super) review: Option<Review>,
    generation: Option<GenerationCheck>,
}

struct GenerationCheck {
    deadline: Instant,
    focused: u32,
    start: Option<(Instant, u64, u64)>,
}

impl GenerationCheck {
    // The 24th present closes warmup. Use wall time between subsequent
    // presents, and the driver's counts instead of multiplying base FPS.
    fn presented(&mut self, frame: u32, focused: bool, chain: &Chain) {
        let now = Instant::now();
        let (tagged, delivered) = chain.generation_counts();
        if frame == 24 {
            self.start = Some((now, tagged, delivered));
        } else if self.start.is_some() && focused {
            self.focused += 1;
        }
    }

    fn report(&self, live: &Live) -> Result<()> {
        let (start, base, presents) = self
            .start
            .context("generation check did not complete warmup")?;
        let seconds = start.elapsed().as_secs_f64();
        let (tagged, delivered) = live.chain.generation_counts();
        let frames = live.frames - 24;
        let report = json!({
            "seconds": seconds, "rendered": frames, "focused": self.focused,
            "tagged": tagged - base, "sdk_presents": delivered - presents,
            "rendered_fps": f64::from(frames) / seconds,
            "sdk_presents_per_second": (delivered - presents) as f64 / seconds,
            "presentation": live.pause.active.nvidia.presentation,
            "reconstruction": live.renderer.mode().label(),
            "neural": live.renderer.mode().neural().is_some(),
            "output": live.chain.output(), "surface": [live.chain.extent.width, live.chain.extent.height]
        });
        println!("GENERATION_CHECK {report}");
        ensure!(
            self.focused == frames,
            "Frame Generation check needs a focused window ({}/{} measured frames in focus)",
            self.focused,
            frames
        );
        ensure!(
            delivered - presents > u64::from(frames),
            "no additional frames reported by Streamline"
        );
        Ok(())
    }
}

impl Pacing {
    pub(super) fn new(o: &Options) -> Self {
        Self {
            review: Review::new(o),
            generation: o.check_generation.map(|_| GenerationCheck {
                deadline: Instant::now() + Duration::from_secs(45),
                focused: 0,
                start: None,
            }),
            frozen: true,
            ..Self::default()
        }
    }
    pub(super) fn reviewing(&self) -> bool {
        self.review.is_some()
    }
    pub(super) fn freeze(&mut self) {
        self.frozen = true;
    }
    pub(super) fn elapsed(&mut self, interval: Duration) -> f32 {
        if std::mem::take(&mut self.frozen) {
            0.
        } else {
            live_step(interval.as_secs_f32())
        }
    }
    pub(super) fn retry_image(&mut self) {
        self.wake = Some(Instant::now() + RETRY);
        if let Some(r) = &mut self.review {
            r.retries += 1;
        }
    }
    pub(super) fn queued(
        &mut self,
        acquire: Instant,
        simulation: Instant,
        submitted: Instant,
        interval: Duration,
    ) {
        self.submitted = Some(submitted);
        self.wake = Some(submitted + first_check(self.flight));
        if let Some(r) = &mut self.review {
            r.queued(acquire, simulation, submitted, interval);
        }
    }
    fn due(&self, now: Instant) -> bool {
        self.wake.is_none_or(|deadline| deadline <= now)
    }
    fn wait(&self) -> ControlFlow {
        self.wake.map_or(ControlFlow::Wait, ControlFlow::WaitUntil)
    }
}

impl Live {
    /// Keep the card busy while the CPU shows one frame and prepares the
    /// next. The trees need only its clock. Queue them behind the frame just
    /// submitted and take its step for the next one too. An uneven frame or
    /// a pause has them posed once more, so a wrong guess never shows.
    pub(super) fn head_start(&mut self, step: f32) -> Result<()> {
        let still = !self.playback.running || !self.playback.breeze || self.pause.open();
        if step == 0. || self.pacing.frozen || still {
            return Ok(());
        }
        let wind = self.playback.wind_after(step) as f32;
        self.renderer.head_start(wind)
    }
    /// The trees of a frame that had nothing to follow, right before it.
    fn late_start(&mut self, o: &Options) -> Result<()> {
        if self.frames == 0 {
            return Ok(());
        }
        self.head_start(if o.bench.is_some() {
            1. / 60.
        } else {
            live_step(self.clock.elapsed().as_secs_f32())
        })
    }
    pub(super) fn can_draw(&self) -> bool {
        !self.renderer.q.pending()
            && self.pacing.due(Instant::now())
            && self.drawable_size().is_some()
    }
    fn retire(&mut self, block: bool) -> Result<()> {
        if !self.renderer.q.pending() {
            return Ok(());
        }
        let patience = (!block).then_some(RETRY);
        if let Some(ms) = self.renderer.q.retire_present(patience)? {
            self.pacing.gpu_ms = Some(ms);
            self.pacing.flight = self.pacing.submitted.map(|t| t.elapsed());
            // Never present to a closing window. A successful hidden review
            // deliberately drains and checks its final frame on shutdown.
            if block && !self.pacing.reviewing() {
                return Ok(());
            }
            if !self.pacing.reviewing() && self.drawable_size().is_none() {
                // A minimize can arrive during tracing. This acquired image
                // and its signalled ready semaphore are now retired only by
                // replacing the chain. Never reuse either on restoration.
                self.dirty = true;
                self.pacing.freeze();
                return Ok(());
            }
            // On Windows even a semaphore-backed queue_present can block
            // until the whole trace completes. Enter it only after the
            // submission fence, preserving a resize received in the meantime.
            let present = Instant::now();
            self.present_frame()?;
            if let Some(check) = &mut self.pacing.generation {
                check.presented(self.frames, self.window.has_focus(), &self.chain);
            }
            if let Some(review) = &mut self.pacing.review {
                review.completed(ms, present, &mut self.renderer, &self.chain)?;
            }
            if self.frames == 1 {
                crate::load_mark("first present");
            }
        } else {
            // The check itself waited. Look at new input, then wait again.
            self.pacing.wake = Some(Instant::now());
            if let Some(review) = &mut self.pacing.review {
                review.poll_misses += 1;
            }
        }
        Ok(())
    }
    pub(super) fn schedule(&mut self, el: &ActiveEventLoop, o: &Options) -> Result<()> {
        // An input event can wake winit early. Keep the original absolute
        // deadline instead of extending it or polling once per raw mouse event.
        if let Some(review) = &mut self.pacing.review {
            review.check_progress()?;
        }
        if self.pacing.due(Instant::now()) {
            self.pacing.wake = None;
            self.retire(false)?;
            if !self.renderer.q.pending() {
                if let Some(check) = &self.pacing.generation {
                    if Some(self.frames) == o.check_generation {
                        el.exit();
                        return check.report(self);
                    }
                    ensure!(
                        Instant::now() < check.deadline,
                        "generation check timed out"
                    );
                }
                if self.drawable_size().is_none() {
                    self.chain.suspend();
                    self.pacing.freeze();
                    self.dirty = true;
                    ensure!(
                        !self.pacing.reviewing(),
                        "review window has no drawable area"
                    );
                } else if self.pacing.reviewing() {
                    // A hidden window can go its entire lifetime without a
                    // paint event. Drive the same draw on each due wake.
                    self.late_start(o)?;
                    if self.draw(o)? {
                        el.exit();
                        return Ok(());
                    }
                } else {
                    // Sleep before requesting input's next redraw. The same
                    // token is reused across any pending acquire retries.
                    self.chain.sleep();
                    self.late_start(o)?;
                    self.window.request_redraw();
                }
            }
        }
        let flow = match (&self.pacing.generation, self.pacing.wait()) {
            (Some(check), ControlFlow::Wait) => ControlFlow::WaitUntil(check.deadline),
            (_, flow) => flow,
        };
        el.set_control_flow(flow);
        Ok(())
    }
    pub(super) fn finish_live(&mut self) -> Result<()> {
        // A close or a failed present can arrive between submit and retire.
        // No resource owned by the renderer is released before this fence.
        self.retire(true)?;
        if let Some(review) = self.pacing.review.take() {
            review.report(self)?;
        }
        Ok(())
    }
}

impl Drop for Live {
    fn drop(&mut self) {
        // Also cover errors and unwinding where exiting was not delivered.
        if self.renderer.q.pending() {
            let _ = self.renderer.q.retire_present(None);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn early_input_wakes_do_not_move_the_fence_deadline() {
        let mut pace = Pacing::default();
        let now = Instant::now();
        for micros in [None, Some(10), Some(9_000), Some(120_000)] {
            let previous = micros.map(Duration::from_micros);
            pace.flight = previous;
            pace.queued(now, now, now, Duration::ZERO);
            let delay = first_check(previous);
            assert!((RETRY..=Duration::from_millis(7)).contains(&delay));
            for i in 0..100 {
                assert!(!pace.due(now + delay * i / 100));
                assert_eq!(pace.wait(), ControlFlow::WaitUntil(now + delay));
            }
            assert!(pace.due(now + delay));
        }
    }
    #[test]
    fn failed_acquire_keeps_resize_pause_and_taps_for_a_real_frame() {
        let mut pace = Pacing::default();
        let mut input = Input::default();
        input.focus(true);
        pace.freeze();
        input.key(K::KeyD, ElementState::Pressed, false, false);
        input.key(K::KeyD, ElementState::Released, false, false);
        for _ in 0..3 {
            pace.retry_image();
            assert!(matches!(pace.wait(), ControlFlow::WaitUntil(_)));
        }
        let dt = pace.elapsed(Duration::from_secs(7));
        assert_eq!(dt, 0.);
        assert!(!input.camera_keys(dt).takes_over());
        let dt = pace.elapsed(Duration::from_millis(10));
        assert_eq!(input.camera_keys(dt).axes, Vec3::X);
        assert!(!input.camera_keys(dt).takes_over());
        assert_eq!(pace.elapsed(Duration::from_secs(7)), 0.125);
    }
}
