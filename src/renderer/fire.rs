//! The volume and its cumulative distribution are independent of the camera,
//! sample sequence and positive intensity. Hearths keep their world positions
//! for the lifetime of the renderer, and flames that are carried stand behind
//! them. Transport applies the current intensity.
use super::{Access, Programs, Queue, Scene, Stage, Vec4, vk};
use bytemuck::{Pod, Zeroable};
use glam::{Quat, Vec3};

/// Fires of one picture, and how many of them can be carried. See frame.glsl.
pub(super) const FIRES: usize = 8;
pub const CARRIED: usize = 4;
/// Points on the line through a carried flame, from its root to its tip.
pub const FLAME_POINTS: usize = 8;

/// The box round a hearth in fire_grid.glsl and the smaller one round a flame
/// that is carried, in metres, and how far each begins below its place and
/// below the root of the flame.
const HEARTH: Vec3 = Vec3::new(0.5, 0.5, 0.8);
const CELLAR: f32 = 0.04;
const ROOM: Vec3 = Vec3::new(0.3, 0.3, 0.6);
const BELOW: f32 = 0.1;
/// The same round the horn of a lantern, and over the coals of a forge.
const PANES: (Vec3, f32) = (Vec3::new(0.16, 0.16, 0.256), 0.03);
const GRATE: (Vec3, f32) = (Vec3::new(0.46, 0.46, 0.40), 0.03);

/// A flame that somebody carries, as it stands in the air for one picture.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Flame {
    /// The line through its middle, and how many seconds ago the gas at each
    /// point left the root.
    pub line: [Vec4; FLAME_POINTS],
    /// Where the same gas was in the last picture.
    pub was: [Vec3; FLAME_POINTS],
    /// Seconds on a clock of its own, which drive its eddies.
    pub clock: f32,
    /// One for the full strength of its volume. A torch that has just gone
    /// out has none, but it still smokes and glows.
    pub power: f32,
    /// How large it is, how thick the smoke above it and how hot what it
    /// stands on, each up to one.
    pub size: f32,
    pub smoke: f32,
    pub glow: f32,
    /// How much of the daylight falls on its smoke, up to one.
    pub day: f32,
    /// It is a candle in a lantern that hangs like this: Z is up on it, and X
    /// goes along the grip.
    pub lantern: Option<Quat>,
    /// It stands on the coals of a forge.
    pub coals: Option<Coals>,
}

impl Flame {
    /// The same flame in a place whose measures lie so far from these.
    pub fn shift(&mut self, by: Vec3) {
        self.line.iter_mut().for_each(|p| *p += by.extend(0.));
        self.was.iter_mut().for_each(|p| *p += by);
    }
}

/// Coals of a forge: how wide they are, in metres, and how hot, in kelvin.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Coals {
    pub wide: f32,
    pub kelvin: f32,
}

/// Iron from the fire: which part of the scene it is, the middle of what is
/// hot on it, and how hot that is, in kelvin.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Iron {
    pub part: usize,
    pub middle: Vec3,
    pub kelvin: f32,
}

/// The same for the shaders. See torch.glsl.
#[repr(C)]
#[derive(Clone, Copy, Debug, Default, PartialEq, Pod, Zeroable)]
pub(super) struct Torch {
    turn: Vec4,
    size: Vec4,
    before: Vec4,
    line: [Vec4; FLAME_POINTS],
    was: [Vec4; FLAME_POINTS],
}

impl Flame {
    /// Near the middle of its light.
    fn middle(&self) -> Vec3 {
        self.line[3].truncate()
    }

    /// Whether this is what the other one was a picture ago.
    pub(super) fn was(&self, old: &Self) -> bool {
        old.line[0].truncate().distance(self.was[0]) < 0.01
    }

    /// Its place among the fires, and the box that lies along it. `before` is
    /// the same flame in the last picture, if it burned.
    pub(super) fn boxed(&self, before: Option<&Self>, scale: f32) -> (Vec4, Torch) {
        let root = self.line[0].truncate();
        let along = (self.line[FLAME_POINTS - 1].truncate() - root).normalize_or(Vec3::Z);
        let (room, below) = match (self.lantern, self.coals) {
            (Some(_), _) => PANES,
            (_, Some(_)) => GRATE,
            _ => (ROOM, BELOW),
        };
        let size = room / HEARTH;
        let place = root - along * (below - CELLAR * size.z);
        let turn = (self.lantern).unwrap_or_else(|| Quat::from_rotation_arc(Vec3::Z, along));
        let (was, power) = before.map_or((self.middle(), 0.), |old| (old.middle(), old.power));
        let mut torch = Torch {
            turn: turn.into(),
            size: size.extend(self.clock),
            before: was.extend(power * scale),
            line: self.line.map(|p| (p.truncate() - place).extend(p.w)),
            was: self.was.map(|p| (p - place).extend(0.)),
        };
        let kind = f32::from(u8::from(self.lantern.is_some()));
        let [wide, kelvin] = self.coals.map_or([0.; 2], |it| [it.wide, it.kelvin]);
        let glow = self.glow * scale;
        let more = [self.smoke, glow, self.size, kind, self.day, wide, kelvin];
        for (point, value) in torch.was.iter_mut().zip(more) {
            point.w = value;
        }
        (place.extend(self.power * scale), torch)
    }
}

/// Places for fires in the scene. Flames are carried where small things are.
pub(super) fn places(scene: &Scene) -> usize {
    let hearths = scene.hearths().len();
    let carried = if scene.objects.is_empty() { 0 } else { CARRIED };
    (hearths + carried).min(FIRES)
}

#[derive(Clone, Copy, Default, PartialEq)]
pub(super) struct State {
    time: f32,
    active: u8,
    count: u32,
    carried: [Torch; CARRIED],
}

#[derive(Debug, PartialEq)]
enum Work {
    Idle,
    Resample,
    Rebuild,
}

impl State {
    pub(super) fn new(time: f32, fires: &[Vec4], carried: [Torch; CARRIED]) -> Self {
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
            carried,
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
        State::new(time, &[Vec4::new(1., 2., 3., power)], Default::default())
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
        assert_eq!(
            State::new(7., &[], Default::default()).work(empty),
            Work::Idle
        );
        assert_eq!(dark.work(empty), Work::Rebuild);
        assert_eq!(dark.work(lit), Work::Rebuild);
        assert_eq!(field(8., 0.).work(dark), Work::Idle);
        assert_eq!(lit.work(dark), Work::Rebuild);
    }

    #[test]
    fn changing_which_hearth_is_lit_invalidates_the_distribution() {
        let mut sources = [Vec4::ZERO; 8];
        sources[0].w = 1.;
        let first = State::new(0., &sources, Default::default());
        sources[0].w = 0.;
        sources[7].w = 1.;
        let last = State::new(0., &sources, Default::default());
        assert_eq!(last.work(first), Work::Rebuild);
        assert_eq!(last.work(last), Work::Resample);
    }

    fn upright(root: Vec3, lean: Vec3) -> Flame {
        let point = |i: usize| (root + (Vec3::Z + lean) * 0.06 * i as f32).extend(0.04 * i as f32);
        let line: [Vec4; FLAME_POINTS] = std::array::from_fn(point);
        Flame {
            line,
            was: line.map(Vec4::truncate),
            clock: 3.,
            power: 1.,
            size: 1.,
            smoke: 0.,
            glow: 1.,
            day: 1.,
            lantern: None,
            coals: None,
        }
    }

    #[test]
    fn a_carried_flame_lies_along_its_box() {
        let root = Vec3::new(4., -2., 1.8);
        for lean in [Vec3::ZERO, Vec3::new(0., 1.2, 0.), Vec3::new(-9., 0., 0.)] {
            let flame = upright(root, lean);
            let (place, torch) = flame.boxed(None, 1.);
            let turn = Quat::from_vec4(torch.turn);
            for (own, point) in torch.line.iter().zip(&flame.line) {
                let at = place.truncate() + own.truncate();
                assert!(at.distance(point.truncate()) < 1e-6 && own.w == point.w);
                // On the middle line of the box, between its two ends.
                let inside = turn.conjugate() * own.truncate() / torch.size.truncate();
                assert!(inside.truncate().length() < 1e-5, "{inside}");
            }
            let low = turn.conjugate() * torch.line[0].truncate() / torch.size.z;
            assert!((low.z + CELLAR - BELOW / torch.size.z).abs() < 1e-5);
        }
    }

    #[test]
    fn a_flame_is_known_again_by_the_place_where_it_was() {
        let here = upright(Vec3::ZERO, Vec3::ZERO);
        let mut next = upright(Vec3::X * 0.1, Vec3::ZERO);
        next.was = here.line.map(Vec4::truncate);
        let other = upright(Vec3::X * 0.12, Vec3::ZERO);
        assert!(next.was(&here) && !next.was(&other) && !here.was(&next));
    }

    #[test]
    fn a_flame_that_moves_is_built_again_while_the_clock_stands() {
        let state = |flame: Flame| {
            let (place, torch) = flame.boxed(Some(&flame), 1.);
            let mut carried = [Torch::default(); CARRIED];
            carried[0] = torch;
            State::new(5., &[place], carried)
        };
        let here = state(upright(Vec3::ZERO, Vec3::ZERO));
        let there = state(upright(Vec3::X, Vec3::ZERO));
        let bent = state(upright(Vec3::X, Vec3::Y));
        assert_eq!(here.work(here), Work::Resample);
        assert_eq!(there.work(here), Work::Rebuild);
        assert_eq!(bent.work(there), Work::Rebuild);
    }
}
