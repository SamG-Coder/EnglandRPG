//! Which palette rows move a point once a man has lost a limb or broken a
//! bone. Every rule depends on the bind position alone, so skin, hair and
//! tissue at one place always move together.
use crate::{
    accel::{AROUND, EXTRA},
    people::{JOINTS, Region, Walk, Weights, cloth::Bend, joint, joint::limb, weights},
};
use glam::Vec3;
use std::sync::Arc;

/// Part of the body that one bone chain carries.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum Chain {
    Head,
    Arm(usize),
    Leg(usize),
}

impl Chain {
    /// The chain that a joint belongs to. None for the trunk.
    pub fn of(j: usize) -> Option<Self> {
        if j == joint::NECK || j == joint::HEAD {
            return Some(Self::Head);
        }
        for i in 0..2 {
            let k = limb(i);
            if (k + joint::ARM..=k + joint::HAND).contains(&j)
                || (joint::finger(i, 0)..joint::finger(i + 1, 0)).contains(&j)
            {
                return Some(Self::Arm(i));
            }
            if (k + joint::THIGH..=k + joint::TOE).contains(&j) {
                return Some(Self::Leg(i));
            }
        }
        None
    }

    /// -1 for the limbs at negative x, 1 for the others.
    pub fn side(self) -> f32 {
        match self {
            Self::Head => 0.,
            Self::Arm(i) | Self::Leg(i) => 2. * i as f32 - 1.,
        }
    }

    /// The way its bones run in the bind pose, from the trunk outwards.
    pub fn outward(self) -> Vec3 {
        if self == Self::Head {
            Vec3::Z
        } else {
            Vec3::NEG_Z
        }
    }

    /// Whether a point of the skin, further down than the armpit or the
    /// crotch, is on this limb. The arm hangs beside the ribs and the hand
    /// beside the hip.
    pub fn holds(self, p: Vec3, stature: f32) -> bool {
        let x = p.x * self.side();
        match self {
            Self::Head => true,
            Self::Arm(_) => x > 0.1883 - 0.09 * stature,
            Self::Leg(_) => x > 0. && x < 0.22,
        }
    }

    /// Corners of the place where it joins the trunk, measured on both fitted
    /// men. Any higher, its skin does not close around it.
    pub fn root(self, stature: f32) -> Vec<Vec3> {
        let (x, y, z) = match self {
            Self::Head => return vec![],
            Self::Arm(_) => ([0.187; 2], [-0.05, 0.09], [1.170 + 0.66 * stature; 2]),
            Self::Leg(_) => {
                let z = 0.709 + 0.56 * stature;
                ([0., 0.185], [-0.11, 0.12], [z, z + 0.045])
            }
        };
        let corner = |i: usize| Vec3::new(x[i & 1] * self.side(), y[i >> 1], z[i & 1]);
        (0..4).map(corner).collect()
    }

    /// Middle of the ankle of a leg.
    pub fn ankle(self) -> Vec3 {
        Vec3::new(0.087 * self.side(), 0.006, 0.069)
    }
}

/// The bone that a blow to `j` has to go through. A finger counts as the hand.
pub(super) fn bone(j: usize) -> usize {
    let hand = |i: usize| (joint::finger(i, 0)..joint::finger(i + 1, 0)).contains(&j);
    match (0..2).find(|&i| hand(i)) {
        Some(i) => limb(i) + joint::HAND,
        None => j,
    }
}

/// The part of the body that a wound belongs to: trunk, head, or one half of a
/// limb. One blow leaves at most one wound in each.
pub(super) fn part(j: usize) -> (Option<Chain>, bool) {
    let j = bone(j);
    let upper = |i: usize| j == limb(i) + joint::ARM || j == limb(i) + joint::THIGH;
    (Chain::of(j), (0..2).any(upper))
}

/// Joints that only move because `j` does.
pub(super) fn beyond(j: usize) -> Vec<usize> {
    if j == joint::NECK {
        return joint::FACE.to_vec();
    }
    if j == joint::HEAD {
        return joint::FACE[1..].to_vec();
    }
    for i in 0..2 {
        let k = limb(i);
        let fingers = joint::finger(i, 0)..joint::finger(i + 1, 0);
        if (k + joint::ARM..=k + joint::HAND).contains(&j) {
            return (j + 1..=k + joint::HAND).chain(fingers).collect();
        }
        if (k + joint::THIGH..=k + joint::TOE).contains(&j) {
            return (j + 1..=k + joint::TOE).collect();
        }
    }
    vec![]
}

/// How a point goes past a broken bone in its limb.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub(super) enum Hold {
    /// Soft parts share the bend.
    #[default]
    Soft,
    /// The near end of the bone goes on straight, whatever its length.
    Near,
    /// The far end turns as a whole.
    Far,
}

type Rows = [u8; JOINTS];

/// A broken bone, the row of what lies past the break, and the piece it is in.
#[derive(Clone)]
struct Break {
    bend: Bend,
    row: u8,
    piece: u8,
}

#[derive(Clone)]
pub(super) struct Rig {
    pub walk: Arc<Walk>,
    /// Row of each joint, for the man himself and then for each loose piece.
    pieces: Vec<Rows>,
    breaks: Vec<Break>,
    used: usize,
}

/// What goes with a loose piece.
pub(super) struct Detached {
    pub piece: u8,
    /// Rows it shares with nobody, and the joint of each.
    pub rows: Vec<(u8, usize)>,
    /// Rows of the breaks in it.
    pub breaks: Vec<u8>,
}

impl Rig {
    pub fn new(walk: Arc<Walk>) -> Self {
        Self {
            walk,
            pieces: vec![std::array::from_fn(|j| j as u8)],
            breaks: vec![],
            used: 0,
        }
    }

    fn row(&mut self) -> Option<u8> {
        let row = JOINTS + self.used;
        self.used += 1;
        (self.used <= EXTRA).then_some(row as u8)
    }

    /// Rows side by side for a loose sleeve, while limbs and breaks to come
    /// still find enough of them.
    pub fn sleeve(&mut self) -> Option<u8> {
        let first = JOINTS + self.used;
        (self.used + AROUND + 12 <= EXTRA).then(|| {
            self.used += AROUND;
            first as u8
        })
    }

    /// The row that moves a point in the bone of `j` as long as it is on him.
    pub fn bone(&self, j: usize, p: Vec3) -> u8 {
        let past = |b: &&Break| b.piece == 0 && b.bend.joint == j && b.bend.share(p) > 0.5;
        let past = self.breaks.iter().find(past);
        past.map_or(self.pieces[0][j], |b| b.row)
    }

    /// Give everything past `j` to a new piece, with the breaks that `past`
    /// finds beyond the cut.
    pub fn detach(&mut self, j: usize, past: impl Fn(Vec3) -> bool) -> Option<Detached> {
        let far = beyond(j);
        let mut rows = [u8::MAX; JOINTS];
        let mut own = vec![];
        for near in near(j) {
            let row = self.row()?;
            rows[near] = row;
            own.push((row, near));
        }
        for &k in &far {
            // An earlier cut may have left a stump here. It goes along.
            let held = usize::from(self.pieces[0][k]);
            if held == k {
                rows[k] = k as u8;
                own.push((k as u8, k));
            } else {
                rows[k] = rows[held];
            }
        }
        // What is left of the limb no longer answers to the lost joints.
        let stump = self.pieces[0][j];
        for k in far {
            self.pieces[0][k] = stump;
        }
        let piece = self.pieces.len() as u8;
        self.pieces.push(rows);
        let mut breaks = vec![];
        for b in self.breaks.iter_mut().filter(|b| b.piece == 0) {
            if Chain::of(b.bend.joint) == Chain::of(j) && past(b.bend.point) {
                b.piece = piece;
                breaks.push(b.row);
            }
        }
        Some(Detached {
            piece,
            rows: own,
            breaks,
        })
    }

    /// Let a bone bend. None when it is broken already.
    pub fn snap(&mut self, bend: Bend) -> Option<u8> {
        if self.breaks.iter().any(|b| b.bend.joint == bend.joint) {
            return None;
        }
        let row = self.row()?;
        self.breaks.push(Break {
            bend,
            row,
            piece: 0,
        });
        Some(row)
    }

    /// The way out along a bone of this limb that has broken where a plane
    /// goes across it.
    pub fn snapped(&self, chain: Chain, point: Vec3, normal: Vec3) -> Option<Vec3> {
        let here = |b: &&Break| {
            b.piece == 0
                && Chain::of(b.bend.joint) == Some(chain)
                && b.bend.axis.dot(normal).abs() > 0.5
                && (b.bend.point - point).dot(normal).abs() < 0.02
        };
        self.breaks.iter().find(here).map(|b| b.bend.axis)
    }

    /// Weights in palette rows for a point of one piece.
    pub fn bind(&self, p: Vec3, region: Region, piece: u8, hold: Hold) -> Weights {
        let mut w = weights(p, &self.walk, region, None);
        let rows = &self.pieces[usize::from(piece)];
        let mut plain = true;
        if hold != Hold::Near {
            for Break { bend, row, .. } in self.breaks.iter().filter(|b| b.piece == piece) {
                let t = match bend.share(p) {
                    t if hold == Hold::Far && t > 0. => 1.,
                    t => t,
                };
                let on = |c: Chain| c.holds(p, self.walk.stature);
                if t > 0.
                    && w.joint[..3].contains(&(bend.joint as u8))
                    && Chain::of(bend.joint).is_some_and(on)
                {
                    w = w.split(bend.joint as u8, *row, t);
                    plain = false;
                }
            }
        }
        // Rows past the joints are already final.
        let row = |j: u8| rows.get(usize::from(j)).copied().unwrap_or(j);
        plain &= w.joint[..3].iter().all(|&j| row(j) == j);
        if plain {
            return w;
        }
        let [a, b] = w.weight.map(f32::from);
        let share = [a, b, 65535. - a - b];
        let mut parts: Vec<(u8, f32)> = Vec::with_capacity(3);
        for (j, w) in w.joint.into_iter().zip(share) {
            if row(j) != u8::MAX {
                parts.push((row(j), w));
            }
        }
        if parts.iter().all(|p| p.1 <= 0.) {
            // Nothing here ever followed a joint of this piece.
            let any = rows.iter().rev().find(|r| **r != u8::MAX);
            parts = vec![(*any.unwrap_or(&0), 1.)];
        }
        Weights::gather(&parts)
    }

    /// Whether other rows move a point than those that did in a piece of `was`.
    /// Most of a severed head goes on with the joint that it always had.
    pub fn moves(
        &self,
        was: &Self,
        p: Vec3,
        region: Region,
        [from, to]: [u8; 2],
        hold: Hold,
    ) -> bool {
        shares(was.bind(p, region, from, hold)) != shares(self.bind(p, region, to, hold))
    }
}

/// The rows that really move a point, in a fixed order.
pub(super) fn shares(w: Weights) -> [(u8, u16); 3] {
    let [a, b] = w.weight;
    let mut shares = [(0, a), (1, b), (2, 65535 - a - b)].map(|(i, share)| match share {
        0 => (0, 0),
        _ => (w.joint[i], share),
    });
    shares.sort_unstable();
    shares
}

/// The joints that skin just past a cut through `j` may also follow.
fn near(j: usize) -> Vec<usize> {
    match Chain::of(j) {
        Some(Chain::Head) if j == joint::HEAD => vec![joint::NECK, joint::HEAD],
        Some(Chain::Head) => vec![joint::NECK],
        _ => {
            for i in 0..2 {
                let k = limb(i);
                if (k + joint::ARM..=k + joint::HAND).contains(&j) && j > k + joint::ARM {
                    return vec![j - 1, j];
                }
                if (k + joint::THIGH..=k + joint::TOE).contains(&j) && j > k + joint::THIGH {
                    return vec![j - 1, j];
                }
            }
            vec![j]
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use glam::Quat;

    fn man() -> Rig {
        let walk = serde_json::json!({"stature": 0., "steps": []});
        Rig::new(Arc::new(serde_json::from_value(walk).unwrap()))
    }

    fn rows(w: Weights) -> Vec<u8> {
        let used = shares(w).into_iter().filter(|p| p.1 > 0);
        used.map(|p| p.0).collect()
    }

    #[test]
    fn parts_of_a_limb_cut_twice_share_no_joint() {
        let mut rig = man();
        let hand = limb(1) + joint::HAND;
        let first = rig.detach(hand, |_| false).unwrap().piece;
        let second = rig.detach(hand - 1, |_| false).unwrap().piece;
        let mut seen: [Vec<u8>; 3] = Default::default();
        for i in 0..60 {
            let p = Vec3::new(0.27, 0.01, 0.75 + 0.01 * i as f32);
            for (piece, seen) in [0, first, second].into_iter().zip(&mut seen) {
                seen.extend(rows(rig.bind(p, Region::Body, piece, Hold::Soft)));
            }
        }
        for (i, j) in [(0, 1), (0, 2), (1, 2)] {
            let shared = seen[i].iter().find(|r| seen[j].contains(r));
            assert_eq!(shared, None, "parts {i} and {j}");
        }
    }

    #[test]
    fn a_bone_gives_way_to_the_blow_that_broke_it() {
        for (joint, angle) in [
            (limb(1) + joint::ARM, 25f32),
            (limb(0) + joint::THIGH, 25.),
            (joint::NECK, 12.5),
        ] {
            let out = Chain::of(joint).unwrap().outward();
            let inward = Vec3::new(-0.6, 0.8, 0.);
            let far = super::super::Flesh::yielding(joint, inward, 25.) * out;
            assert!((far.dot(inward) - angle.to_radians().sin()).abs() < 1e-5);
            assert!((far.dot(out) - angle.to_radians().cos()).abs() < 1e-5);
        }
    }

    #[test]
    fn only_what_lies_past_a_break_follows_its_far_side() {
        let mut rig = man();
        let forearm = limb(1) + joint::HAND - 1;
        let place = |z: f32| Vec3::new(0.264, 0.004, z);
        let bend = Bend {
            joint: forearm,
            beyond: beyond(forearm),
            point: place(0.940),
            axis: Vec3::NEG_Z,
            turn: Quat::from_rotation_x(0.4),
            slip: Vec3::ZERO,
            soft: 0.02,
            since: f32::NEG_INFINITY,
        };
        let row = rig.snap(bend.clone()).unwrap();
        let at = |z: f32, hold: Hold| rows(rig.bind(place(z), Region::Body, 0, hold));
        assert_eq!(at(0.98, Hold::Soft), [forearm as u8]);
        assert_eq!(at(0.90, Hold::Soft), [row]);
        assert_eq!(at(0.94, Hold::Soft).len(), 2);
        // The near end of the bone stays with the elbow, however long it is.
        assert_eq!(at(0.90, Hold::Near), [forearm as u8]);
        assert_eq!(at(0.95, Hold::Far), [row]);
        assert_eq!(at(0.98, Hold::Far), [forearm as u8]);
        // A blade that went across the bone here has left it in two halves.
        let across = Vec3::new(0.5, 0., 0.86).normalize();
        let snapped = |z: f32, n: Vec3| rig.snapped(Chain::Arm(1), place(z), n);
        assert_eq!(snapped(0.945, across), Some(Vec3::NEG_Z));
        assert_eq!(snapped(0.99, across), None);
        assert_eq!(snapped(0.94, Vec3::X), None);
        assert!(rig.snap(bend).is_none(), "broken twice at one place");
    }
}
