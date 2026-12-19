//! One live submission. While it runs, the window thread can still apply
//! inputs to CPU state. The next draw takes the freshest state after the
//! fence and a successful acquire, including taps made between frames.
use super::*;
use std::time::Duration;
use winit::event_loop::ControlFlow;

use super::pacing_review::Review;

const RETRY: Duration = Duration::from_micros(450);

fn first_check(previous_ms: Option<f64>) -> Duration {
    // Wake slightly ahead of the last completed GPU duration. Cap the
    // prediction so that a single expensive view cannot stall later frames.
    Duration::from_secs_f64((0.85 * previous_ms.unwrap_or(2.)).clamp(0.45, 7.) * 0.001)
}

#[derive(Default)]
pub(super) struct Pacing {
    wake: Option<Instant>,
    frozen: bool,
    pub(super) gpu_ms: Option<f64>,
    pub(super) review: Option<Review>,
}

impl Pacing {
    pub(super) fn new(o: &Options) -> Self {
        Self {
            review: Review::new(o),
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
        self.wake = Some(submitted + first_check(self.gpu_ms));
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
    pub(super) fn can_draw(&self) -> bool {
        !self.renderer.q.pending()
            && self.pacing.due(Instant::now())
            && self.drawable_size().is_some()
    }
    fn retire(&mut self, block: bool) -> Result<()> {
        if !self.renderer.q.pending() {
            return Ok(());
        }
        if let Some(ms) = self.renderer.q.retire_present(block)? {
            self.pacing.gpu_ms = Some(ms);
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
            self.dirty |= !self.chain.present()?;
            if let Some(review) = &mut self.pacing.review {
                review.completed(ms, present);
            }
            if self.frames == 1 {
                crate::load_mark("first present");
            }
        } else {
            self.pacing.wake = Some(Instant::now() + RETRY);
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
                if self.drawable_size().is_none() {
                    self.pacing.freeze();
                    self.dirty = true;
                    ensure!(
                        !self.pacing.reviewing(),
                        "review window has no drawable area"
                    );
                } else if self.pacing.reviewing() {
                    // A hidden window can go its entire lifetime without a
                    // paint event. Drive the same draw on each due wake.
                    if self.draw(o)? {
                        el.exit();
                        return Ok(());
                    }
                } else {
                    self.window.request_redraw();
                }
            }
        }
        el.set_control_flow(self.pacing.wait());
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
            let _ = self.renderer.q.retire_present(true);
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
        for previous in [None, Some(0.01), Some(9.), Some(120.)] {
            pace.gpu_ms = previous;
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
