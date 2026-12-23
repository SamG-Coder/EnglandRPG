//! His trunk as a cord finds it: at every height and on every side how far the
//! skin is from a line up through the middle of him, in the bind pose.
use super::super::anatomy::{Anatomy, CLOTH, CUT};
use crate::people::{Frame, Rigid, joint, work::part};
use glam::{Vec2, Vec3};
use std::f32::consts::TAU;

const LOW: f32 = 0.92;
const STEP: f32 = 0.01;
const ROWS: usize = 58;
const SIDES: usize = 72;
/// The line is so far behind the middle of the bind pose, in metres.
const BEHIND: f32 = 0.015;
/// The bend of the back goes from the waist to the chest between these
/// heights.
const BENDS: [f32; 2] = [1.10, 1.24];
/// Nothing that is so far from the middle of his chest can touch him.
const AWAY: f32 = 0.6;

pub(crate) struct Trunk(Vec<f32>);

/// The same in one pose.
pub(crate) struct Posed<'a> {
    trunk: &'a Trunk,
    middle: Vec3,
    /// Waist and chest, into the world and back.
    pose: [Rigid; 2],
    rest: [Rigid; 2],
}

impl Trunk {
    pub(super) fn of(anatomy: &Anatomy) -> Self {
        let own = [joint::PELVIS, joint::WAIST, joint::CHEST, joint::NECK];
        let mut far = vec![0f32; ROWS * SIDES];
        anatomy.each(|p, layers, joint| {
            let row = ((p.z - LOW) / STEP).floor();
            if layers & !(CLOTH | CUT) == 0 || !own.contains(&joint) || row < 0. {
                return;
            }
            let (row, p) = (row as usize, p.truncate() - Vec2::Y * BEHIND);
            if row < ROWS {
                let side = (p.to_angle().rem_euclid(TAU) / TAU * SIDES as f32) as usize % SIDES;
                let place = &mut far[row * SIDES + side];
                *place = place.max(p.length() + 0.003);
            }
        });
        // One cell is wider than one side near the middle, and a cord does not
        // feel the cells.
        for _ in 0..3 {
            let was = far.clone();
            for row in 0..ROWS {
                for side in 0..SIDES {
                    let (mut sum, mut count) = (0., 0.);
                    for r in row.saturating_sub(1)..=(row + 1).min(ROWS - 1) {
                        for s in [side + SIDES - 1, side, side + 1] {
                            let it = was[r * SIDES + s % SIDES];
                            if it > 0. {
                                (sum, count) = (sum + it, count + 1.);
                            }
                        }
                    }
                    far[row * SIDES + side] = if count > 0. { sum / count } else { 0. };
                }
            }
        }
        Self(far)
    }

    /// How far the skin is from the line here, if there is any.
    fn far(&self, z: f32, way: Vec2) -> Option<f32> {
        let row = (z - LOW) / STEP - 0.5;
        if !(0. ..(ROWS - 1) as f32).contains(&row) {
            return None;
        }
        let side = (way.to_angle() / TAU).rem_euclid(1.) * SIDES as f32 - 0.5;
        let (r, s) = (row as usize, side.floor());
        let (u, v) = (row.fract(), side - s);
        let s = (s as isize).rem_euclid(SIDES as isize) as usize;
        let at = |r: usize, s: usize| self.0[r * SIDES + s % SIDES];
        let across = |r: usize| at(r, s) * (1. - v) + at(r, s + 1) * v;
        Some(across(r) * (1. - u) + across(r + 1) * u).filter(|far| *far > 0.)
    }

    /// The skin of his back at this height, and so far to his left.
    pub fn back(&self, x: f32, z: f32) -> Option<Vec3> {
        let mut way = Vec2::Y;
        for _ in 0..5 {
            let far = self.far(z, way)?;
            way = Vec2::new(x, (far * far - x * x).max(0.).sqrt()).normalize();
        }
        Some((Vec2::Y * BEHIND + way * self.far(z, way)?).extend(z))
    }

    pub fn posed(&self, frame: &Frame) -> Posed<'_> {
        let pose = [joint::WAIST, joint::CHEST].map(|j| frame.joint(j));
        Posed {
            trunk: self,
            middle: pose[1].point(Vec3::Z * 1.25),
            pose,
            rest: pose.map(Rigid::undo),
        }
    }
}

impl Posed<'_> {
    /// Where something half as thick as this comes to lie that is at `p`, and
    /// the place on his skin under it in the bind pose. Nothing if it does not
    /// touch him.
    pub fn out(&self, p: Vec3, half: f32) -> Option<(Vec3, Vec3)> {
        if p.distance_squared(self.middle) > AWAY * AWAY {
            return None;
        }
        let [low, high] = self.rest.map(|rest| rest.point(p));
        let t = part(BENDS[0], BENDS[1], high.z);
        let at = low.lerp(high, t);
        let from = at.truncate() - Vec2::Y * BEHIND;
        let way = from.normalize_or(Vec2::Y);
        let far = self.trunk.far(at.z, way)?;
        if from.length() >= far + half {
            return None;
        }
        let place = |far: f32| (Vec2::Y * BEHIND + way * far).extend(at.z);
        let out = place(far + half);
        let [a, b] = self.pose.map(|pose| pose.point(out));
        Some((a.lerp(b, t), place(far)))
    }
}

#[cfg(test)]
mod tests {
    use super::super::super::tests::mannequins;
    use super::*;

    #[test]
    fn whatever_touches_him_comes_to_lie_on_his_skin() {
        let (duel, _) = mannequins();
        let man = &duel.fighters[0];
        let trunk = Trunk::of(&man.anatomy);
        let mut frame = man.walk.sample(0.4);
        frame.root = Vec3::new(3., -2., 0.);
        let posed = trunk.posed(&frame);
        let mut met = 0;
        for k in 0..36 {
            let way = Vec2::from_angle(TAU * k as f32 / 36.);
            for z in [1.05, 1.2, 1.35] {
                let rest = (0.02 * way).extend(z);
                let p = frame.joint(joint::CHEST).point(rest);
                let (out, skin) = posed.out(p, 0.003).unwrap();
                met += 1;
                // It is on that side of him, and touches nothing any more.
                assert!(skin.truncate().length() > 0.05, "{skin}");
                let again = posed.out(out, 0.003);
                assert!(again.is_none_or(|(p, _)| p.distance(out) < 0.004), "{out}");
            }
        }
        assert_eq!(met, 108);
        for (x, z) in [(0., 1.2), (0.08, 1.3), (-0.1, 1.15)] {
            let p = trunk.back(x, z).unwrap();
            assert!(
                (p.x - x).abs() < 0.004 && (0.05..0.25).contains(&p.y),
                "{p}"
            );
        }
        assert!(
            posed
                .out(frame.root + Vec3::new(0., 1., 1.2), 0.003)
                .is_none()
        );
    }
}
