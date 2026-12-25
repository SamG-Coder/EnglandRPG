//! The other hand on a long handle. The right arm carries the sword, and the
//! left one goes along with the handle wherever the two of them have it. It is
//! solved as a right arm in the mirror.
use super::*;
use crate::people::carry::flipped;
use glam::Vec2;

/// The left arm at rest on a handle in front of him.
const EASY: [f32; 7] = [0.62, 0.26, 0.30, 1.15, 0., STRAIGHT, 0.];
/// How fast the hand comes to the handle and leaves it again, per second.
const COMES: f32 = 2.8;
/// How far the shoulder goes forward, and up, with an arm that reaches out.
const FORWARD: f32 = 0.32;
const LIFTS: f32 = 0.24;
/// How far the lifted arm goes across his chest, in radians.
const ACROSS: f32 = 0.62;
/// A palm so many metres from the handle still holds it, and one so far off
/// has let go of it.
const MISSES: [f32; 2] = [0.02, 0.06];
/// Seen from above, the hand comes to the handle from in front of his left
/// hip, to his left and ahead of the middle of his trunk. It sets off if the
/// straight way there passes the middle at so many metres, and turns back at
/// fewer. There is no way to a handle at his right side but through him.
const COMES_BY: Vec2 = Vec2::new(0.26, 0.15);
const PASSES: [f32; 2] = [0.16, 0.13];

/// What the left hand does for the sword in this step.
#[derive(Clone, Copy)]
pub(crate) struct Second {
    chain: Chain,
    angle: [f32; 7],
    /// Where on the handle he has it, in metres from the middle of the right
    /// hand towards the point.
    pub place: f32,
    /// How far it has come there from where it was, up to one.
    pub share: f32,
    /// How well his palm meets the handle, down to nothing.
    pub meets: f32,
}

/// The left hand of a man who holds a sword.
#[derive(Default, Clone, Copy)]
pub(crate) struct Other {
    /// Where on the handle it belongs, if it does at all.
    pub place: Option<f32>,
    share: f32,
    last: f32,
    angle: Option<[f32; 7]>,
    /// It cannot reach the handle.
    off: bool,
}

impl Second {
    /// The arm that has its palm there. It leaves the one that he meant to
    /// have as little as it can.
    fn find(&self, target: Guard) -> [f32; 7] {
        (0..3).fold(self.angle, |angle, _| {
            self.chain.sweep(angle, angle, target, &[], 1)
        })
    }
}

impl Other {
    /// It has the handle.
    pub fn there(&self) -> bool {
        self.share >= 0.95
    }

    /// Come to the handle, on a way that `passes` his middle so far off, or
    /// leave it.
    fn go(&mut self, wants: f32, passes: f32, dt: f32) -> f32 {
        let least = PASSES[usize::from(self.share > 0.)];
        let open = self.there() || passes > least;
        let goal = if self.place.is_some() && open {
            wants
        } else {
            0.
        };
        // Out of reach it waits close by.
        let goal = if self.off { goal.min(0.7) } else { goal };
        self.share += (goal - self.share).clamp(-COMES * dt, COMES * dt);
        let t = self.share;
        t * t * (3. - 2. * t)
    }
}

/// How near the hand comes to the middle of his trunk on its way there.
fn passes(to: Vec2) -> f32 {
    let way = to - COMES_BY;
    let t = -COMES_BY.dot(way) / way.length_squared().max(1e-6);
    (COMES_BY + way * t.clamp(0., 1.)).length()
}

/// What the left palm is to hold, seen in the mirror. It may lie round the
/// handle as the wrist likes it.
fn held(hilt: Mat4, place: f32) -> Guard {
    let [z, at] = [hilt.z_axis, hilt.w_axis].map(|v| v.truncate());
    Guard {
        grip: flipped(at + z * place),
        blade: flipped(z),
        edge: Vec3::ZERO,
        ..Guard::READY
    }
}

impl Walk {
    /// Find the left arm for a sword that lies like this in his own space.
    pub(super) fn second(
        &self,
        j: &[Rigid; JOINTS],
        state: &mut Other,
        hilt: Mat4,
        wants: f32,
        dt: f32,
    ) -> Option<Second> {
        state.last = state.place.unwrap_or(state.last);
        let target = held(hilt, state.last);
        let chest = mirrored(j[CHEST]);
        let pivot = Vec3::Z * (1.362 + 0.92 * self.stature);
        let easy = chest.child(pivot, Quat::from_rotation_z(0.04));
        // The shoulder goes along with an arm that reaches far.
        let to = target.grip - easy.point(self.shoulder(0));
        let there = chest.undo().point(target.grip);
        let share = state.go(wants, passes(Vec2::new(-there.x, -there.y)), dt);
        if share <= 0. {
            state.angle = None;
            return None;
        }
        let far = ((to.length() - 0.40) / 0.24).clamp(0., 1.);
        let far = far * far * (3. - 2. * far);
        let up = (chest.rotation.conjugate() * to).z;
        let lifts = LIFTS * ((up + 0.10) / 0.45).clamp(0., 1.);
        let collar = Quat::from_rotation_z(0.04 + FORWARD * far) * Quat::from_rotation_y(lifts);
        let chain = Chain {
            across: ACROSS,
            ..self.chain(chest.child(pivot, collar), [0.; 2])
        };
        let (from, sweeps) = state.angle.map_or((EASY, 14), |angle| (angle, 3));
        let angle = chain.sweep(from, EASY, target, &[], sweeps);
        state.angle = Some(angle);
        let palm = chain.pose(angle).hilt.w_axis.truncate();
        let miss = palm.distance(target.grip);
        let [holds, lost] = MISSES;
        state.off = miss > if state.off { holds } else { lost };
        Some(Second {
            chain,
            angle,
            place: state.last,
            share,
            meets: ((lost - miss) / (lost - holds)).clamp(0., 1.),
        })
    }

    /// Lay the left arm to the handle here and the fingers round it.
    pub(super) fn lay_second(
        &self,
        j: &mut [Rigid; JOINTS],
        second: &Second,
        hilt: Mat4,
        brace: f32,
    ) {
        let target = held(hilt, second.place);
        let reach = second.chain.pose(second.find(target));
        let mut own = [Rigid::ID; JOINTS];
        let k = limb(0);
        own[k + HAND] = reach.hand;
        let lay = reach.lay.angle / Lay::MOST;
        digits::grip(&mut own, self.stature, brace, [1.; 5], lay, reach.hilt);
        let undo = self.arm_bind(0);
        let before = *j;
        let mut after = before;
        let k = limb(1);
        after[k + CLAVICLE] = mirrored(second.chain.parent);
        for (i, bone) in (k + ARM..).zip([reach.upper, reach.fore, reach.hand]) {
            after[i] = mirrored(bone.then(undo));
        }
        for i in 0..15 {
            after[finger(1, 0) + i] = mirrored(own[finger(0, 0) + i].then(undo));
        }
        for i in (k + CLAVICLE..=k + HAND).chain(finger(1, 0)..finger(1, 0) + 15) {
            let by = carrier(i).expect("they hang from the chest");
            let [start, end] = [&before, &after].map(|p| p[by].undo().then(p[i]));
            j[i] = j[by].then(start.between(end, second.share));
        }
    }
}
