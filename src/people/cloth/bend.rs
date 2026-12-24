//! Garments over a broken bone. The far side of the break is one more joint,
//! which takes part of the weight that its bone carried.
use super::{Close, Frame, Garment, Quat, Rigid, Simulation, Vec3, Weights};
use crate::people::{JOINTS, ramp};

/// Seconds in which a limb gives way once its bone has snapped. All at once,
/// the sleeve around it would crumple.
const YIELD: f32 = 0.08;

#[derive(Clone, Debug)]
pub(crate) struct Bend {
    pub joint: usize,
    /// Joints that hang on it further out.
    pub beyond: Vec<usize>,
    pub point: Vec3,
    /// Along the bone, away from the heart.
    pub axis: Vec3,
    pub turn: Quat,
    /// How far the ends have slid past each other.
    pub slip: Vec3,
    /// Half the length over which soft parts share the bend.
    pub soft: f32,
    /// Time of the pose in which the bone snapped.
    pub since: f32,
}

impl Bend {
    /// 0 before the break, 1 past it.
    pub(crate) fn share(&self, p: Vec3) -> f32 {
        let t = (p - self.point).dot(self.axis);
        ramp(-self.soft, self.soft, t)
    }

    /// Turn and slip of the far side in a pose of that time.
    fn given(&self, time: f32) -> (Quat, Vec3) {
        let t = ramp(0., YIELD, time - self.since);
        if t == 1. {
            return (self.turn, self.slip);
        }
        (Quat::IDENTITY.slerp(self.turn, t), self.slip * t)
    }

    /// Where the soft parts at `p` go, as seen from the near side.
    pub(crate) fn carry(&self, p: Vec3) -> Vec3 {
        let t = self.share(p);
        let turn = Quat::IDENTITY.slerp(self.turn, t);
        self.point + turn * (p - self.point) + self.slip * t
    }
}

/// Bend a pose of that time at each break, joints further out included.
/// Returns the far side of every broken bone, in the order of the breaks.
pub(crate) fn bent<'a>(
    bends: impl Iterator<Item = &'a Bend>,
    joints: &mut [Rigid; JOINTS],
    time: f32,
) -> Vec<Rigid> {
    let mut order: Vec<(usize, &Bend)> = bends.enumerate().collect();
    let mut far = vec![Rigid::ID; order.len()];
    // From the trunk outwards, so that one break carries the next.
    order.sort_by_key(|(_, bend)| std::cmp::Reverse(bend.beyond.len()));
    for (i, bend) in order {
        let bone = joints[bend.joint];
        let (turn, slip) = bend.given(time);
        far[i] = bone.child(bend.point, turn);
        far[i].offset += bone.rotation * slip;
        let back = bone.rotation.conjugate();
        let undo = Rigid {
            rotation: back,
            offset: back * -bone.offset,
        };
        let moved = far[i].then(undo);
        for &k in &bend.beyond {
            joints[k] = moved.then(joints[k]);
        }
    }
    far
}

/// The joints of a pose, and behind them the far side of every broken bone.
pub(super) fn palette(bends: &[Bend], frame: &Frame) -> Option<Vec<[[f32; 4]; 2]>> {
    if bends.is_empty() {
        return None;
    }
    let mut joints = frame.joints;
    let far = bent(bends.iter(), &mut joints, frame.time);
    Some(joints.into_iter().chain(far).map(Rigid::dual).collect())
}

impl Close {
    fn bend(&mut self, bend: &Bend) {
        let under = self.under.as_ref().map(|u| &u.skin);
        self.sound
            .get_or_insert_with(|| (self.skin.clone(), under.cloned()));
        let row = (JOINTS + self.bends.len()) as u8;
        for (i, node) in self.nodes.iter().enumerate() {
            self.skin.split(i, bend, row, node.point);
            if let Some(under) = &mut self.under {
                under.skin.split(i, bend, row, under.rest.get(i));
            }
        }
        self.bends.push(bend.clone());
    }

    fn mend(&mut self) {
        if let Some((skin, under)) = self.sound.take() {
            self.skin = skin;
            if let (Some(below), Some(skin)) = (&mut self.under, under) {
                below.skin = skin;
            }
            self.bends.clear();
        }
    }
}

impl Simulation {
    pub(crate) fn bend(&mut self, bend: &Bend) {
        for garment in &mut self.garments {
            match garment {
                Garment::Close(g) => g.bend(bend),
                Garment::Hung(g) => g.bend(bend),
            }
        }
    }

    /// Whether the skin under it goes as on a bare man, see `Hung::bare`.
    pub(crate) fn bare(&mut self, so: bool) {
        for garment in &mut self.garments {
            if let Garment::Hung(g) = garment {
                g.bare(so);
            }
        }
    }

    /// Whole bones again, for a new encounter.
    pub(crate) fn mend(&mut self) {
        for garment in &mut self.garments {
            match garment {
                Garment::Close(g) => g.mend(),
                Garment::Hung(g) => g.mend(),
            }
        }
    }
}

impl Weights {
    /// Give part of one joint's share to another row of the palette.
    pub(crate) fn split(self, joint: u8, row: u8, t: f32) -> Self {
        let [a, b] = self.weight.map(f32::from);
        let mut parts = Vec::with_capacity(4);
        for (k, w) in self.joint.into_iter().zip([a, b, 65535. - a - b]) {
            if k == joint && t > 0. {
                parts.push((k, w * (1. - t)));
                parts.push((row, w * t));
            } else {
                parts.push((k, w));
            }
        }
        if t > 0. { Self::gather(&parts) } else { self }
    }

    /// Up to three rows of any number, the strongest ones.
    pub(crate) fn gather(parts: &[(u8, f32)]) -> Self {
        let mut sum: Vec<(u8, f32)> = Vec::with_capacity(parts.len());
        for &(row, w) in parts.iter().filter(|p| p.1 > 0.) {
            match sum.iter_mut().find(|s| s.0 == row) {
                Some(s) => s.1 += w,
                None => sum.push((row, w)),
            }
        }
        sum.sort_by(|a, b| b.1.total_cmp(&a.1));
        // What a fourth row would lose at once, all of them give up together.
        // Two points side by side would drift apart where rows change rank.
        let spare = sum.get(3).map_or(0., |s| s.1.min(0.99 * sum[0].1));
        sum.truncate(3);
        sum.iter_mut().for_each(|s| s.1 -= spare);
        let total: f32 = sum.iter().map(|s| s.1).sum();
        let part = |k: usize| sum.get(k).map_or(0., |s| s.1 / total);
        let row = |k: usize| sum.get(k).or(sum.first()).map_or(0, |s| s.0);
        let second = (65535. * part(1)).round() as u16;
        let third = ((65535. * part(2)).round() as u16).min(65535 - second);
        Self {
            joint: [row(0), row(1), row(2), 0],
            weight: [65535 - second - third, second],
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn close(a: Vec3, b: Vec3) -> bool {
        a.distance(b) < 1e-5
    }

    #[test]
    fn a_break_carries_the_next_one_and_the_hand() {
        let snap = |joint: usize, beyond: &[usize], z: f32, turn| Bend {
            joint,
            beyond: beyond.to_vec(),
            point: Vec3::new(-0.25, 0., z),
            axis: Vec3::NEG_Z,
            turn,
            slip: Vec3::ZERO,
            soft: 0.02,
            since: f32::NEG_INFINITY,
        };
        let upper = snap(6, &[7, 8], 1.25, Quat::from_rotation_x(0.4));
        let lower = snap(7, &[8], 1.0, Quat::from_rotation_y(-0.3));
        let mut pose = [Rigid::ID; JOINTS];
        let lift = Rigid::about(Vec3::new(-0.2, 0., 1.4), Quat::from_rotation_y(0.6));
        pose[6..9].fill(lift);
        let (mut a, mut b) = (pose, pose);
        let one = bent([&lower, &upper].into_iter(), &mut a, 0.);
        let two = bent([&upper, &lower].into_iter(), &mut b, 0.);
        let hand = Vec3::new(-0.28, 0.01, 0.85);
        assert!(close(one[0].point(hand), two[1].point(hand)));
        // Both ends of each bone still meet, and the hand is on the last one.
        assert!(close(one[1].point(upper.point), lift.point(upper.point)));
        assert!(close(one[0].point(lower.point), a[7].point(lower.point)));
        assert!(close(a[8].point(hand), one[0].point(hand)));
        assert!(!close(a[7].point(hand), a[8].point(hand)));
        assert!(close(a[5].point(hand), hand));
    }

    #[test]
    fn a_limb_gives_way_in_a_few_steps() {
        let bend = Bend {
            joint: 7,
            beyond: vec![8],
            point: Vec3::ZERO,
            axis: Vec3::NEG_Z,
            turn: Quat::from_rotation_x(0.5),
            slip: Vec3::X * 0.01,
            soft: 0.02,
            since: 2.,
        };
        let at = |step: i32| {
            let mut pose = [Rigid::ID; JOINTS];
            let far = bent([&bend].into_iter(), &mut pose, 2. + step as f32 / 120.);
            assert_eq!(far[0].rotation, pose[8].rotation);
            far[0].rotation.to_axis_angle().1
        };
        assert_eq!((at(-3), at(0)), (0., 0.));
        let way: Vec<f32> = (0..12).map(at).collect();
        let most = way.windows(2).map(|w| w[1] - w[0]).fold(0., f32::max);
        assert!(way.is_sorted() && most < 0.1, "{way:?}");
        assert!((at(10) - 0.5).abs() < 1e-5);
    }

    #[test]
    fn a_split_weight_keeps_its_sum() {
        let w = Weights {
            joint: [7, 8, 7, 0],
            weight: [40000, 20000],
        };
        let s = w.split(7, 60, 0.25);
        let third = 65535 - s.weight[0] - s.weight[1];
        assert_eq!(s.joint[..3], [7, 8, 60]);
        assert!(s.weight[0].abs_diff(34151) < 2 && third.abs_diff(11384) < 2);
        assert_eq!(w.split(7, 60, 0.).weight, w.weight);
    }

    #[test]
    fn a_row_that_loses_its_place_was_already_silent() {
        let share = |w: Weights, row: u8| {
            let [a, b] = w.weight;
            let all = w.joint.into_iter().zip([a, b, 65535 - a - b]);
            let all = all.filter(|p| p.0 == row).map(|p| f32::from(p.1));
            all.fold(0., f32::max) / 65535.
        };
        // Rows 10 and 0 change rank half way.
        let mut last = None;
        for k in 0..=400 {
            let t = k as f32 / 400.;
            let parts = [
                (53, 0.5),
                (9, 0.3),
                (10, 0.05 + 0.1 * t),
                (0, 0.15 - 0.1 * t),
            ];
            let w = Weights::gather(&parts);
            let now = [53, 9, 10, 0].map(|row| share(w, row));
            if let Some(last) = last.replace(now) {
                let step = now
                    .iter()
                    .zip(last)
                    .map(|(a, b): (&f32, f32)| (a - b).abs());
                assert!(step.fold(0., f32::max) < 0.002);
            }
        }
    }
}
