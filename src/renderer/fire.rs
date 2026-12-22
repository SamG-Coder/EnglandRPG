//! The volume and its cumulative distribution are independent of the camera,
//! sample sequence and positive intensity. Sources keep their world positions
//! for the lifetime of the renderer. Transport applies the current intensity.
use super::{Access, Programs, Queue, Stage, Vec4, vk};

#[derive(Clone, Copy, Default, PartialEq)]
pub(super) struct State {
    time: f32,
    active: u8,
    count: u32,
}

#[derive(Debug, PartialEq)]
enum Work {
    Idle,
    Resample,
    Rebuild,
}

impl State {
    pub(super) fn new(time: f32, fires: &[Vec4]) -> Self {
        // Match burn.comp's power test after all per-frame scales.
        let mut active = 0;
        for (i, fire) in fires.iter().enumerate() {
            if fire.w > 0. {
                active |= 1 << i;
            }
        }
        Self {
            time: if active == 0 { 0. } else { time },
            active,
            count: fires.len() as u32,
        }
    }

    fn work(self, previous: Self) -> Work {
        if self.count == 0 {
            Work::Idle
        } else if self != previous {
            // Also initialize a cold, dark field and zero every word when
            // switching off, including the sample records used by readback.
            Work::Rebuild
        } else if self.active != 0 {
            Work::Resample
        } else {
            Work::Idle
        }
    }

    pub(super) fn record(self, previous: Self, q: &Queue, programs: &Programs) {
        let draw = |pass: usize, x, y, z| {
            let d = &programs.g.dev;
            unsafe {
                d.cmd_bind_pipeline(q.cmd, vk::PipelineBindPoint::COMPUTE, programs.pipes[pass]);
                d.cmd_dispatch(q.cmd, x, y, z);
            }
            q.barrier(
                Stage::COMPUTE_SHADER,
                Stage::COMPUTE_SHADER,
                Access::SHADER_WRITE,
                Access::SHADER_READ | Access::SHADER_WRITE,
            );
        };
        match self.work(previous) {
            Work::Idle => return,
            Work::Resample => {}
            Work::Rebuild => {
                draw(11, 8, 8, 128 * self.count);
                draw(12, self.count, 1, 1);
            }
        }
        // Stratification uses the frame index even when the flame is paused.
        draw(13, 128, 1, self.count);
    }
}

/// Note once how far the light of every fire gets through the fixed scene.
/// This needs finished ray structures and the values of a frame.
pub(super) fn survey(q: &Queue, programs: &Programs, count: u32) {
    let d = &programs.g.dev;
    unsafe {
        d.cmd_bind_pipeline(q.cmd, vk::PipelineBindPoint::COMPUTE, programs.pipes[22]);
        d.cmd_dispatch(q.cmd, 8, 8, count);
    }
    q.barrier(
        Stage::COMPUTE_SHADER,
        Stage::COMPUTE_SHADER,
        Access::SHADER_WRITE,
        Access::SHADER_READ,
    );
}

#[cfg(test)]
mod tests {
    use super::*;

    fn field(time: f32, power: f32) -> State {
        State::new(time, &[Vec4::new(1., 2., 3., power)])
    }

    #[test]
    fn paused_fire_refreshes_proposals_after_positive_power_changes() {
        let lit = field(2., 1.);
        assert_eq!(lit.work(State::default()), Work::Rebuild);
        assert_eq!(lit.work(lit), Work::Resample);
        assert_eq!(field(2., 0.125).work(lit), Work::Resample);
        assert_eq!(field(2., 16.).work(lit), Work::Resample);
        assert_eq!(field(2.001, 1.).work(lit), Work::Rebuild);
        assert_eq!(field(0., 1.).work(lit), Work::Rebuild);
    }

    #[test]
    fn dark_field_is_zeroed_once_then_rebuilt_on_relight() {
        let empty = State::default();
        let dark = field(7., 0.);
        let lit = field(7., 1.);
        assert_eq!(State::new(7., &[]).work(empty), Work::Idle);
        assert_eq!(dark.work(empty), Work::Rebuild);
        assert_eq!(dark.work(lit), Work::Rebuild);
        assert_eq!(field(8., 0.).work(dark), Work::Idle);
        assert_eq!(lit.work(dark), Work::Rebuild);
    }

    #[test]
    fn changing_which_hearth_is_lit_invalidates_the_distribution() {
        let mut sources = [Vec4::ZERO; 8];
        sources[0].w = 1.;
        let first = State::new(0., &sources);
        sources[0].w = 0.;
        sources[7].w = 1.;
        let last = State::new(0., &sources);
        assert_eq!(last.work(first), Work::Rebuild);
        assert_eq!(last.work(last), Work::Resample);
    }
}
