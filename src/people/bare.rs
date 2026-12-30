//! How his skin goes with his arms where one sees it. `weights` asks only
//! where a place is, which does under a shirt: arm and flank lie within
//! millimetres of each other while he stands, so an arm that goes up takes a
//! piece of his side along and tears the pit open. Here the arm goes over into
//! the trunk along the skin itself, from edge to edge of its faces. His elbows
//! get a corner as well. A sleeve would not go round it.
//!
//! Where the skin stretches, the light on it no longer goes by the turn of the
//! joints alone. So every corner knows two others, by which the card finds how
//! the skin lies there now.
use super::{
    Region, Walk, Weights, binding, ramp, shoulders::Shoulders, skeleton::*, stride::side, weights,
};
use anyhow::{Result, ensure};
use glam::{IVec3, Vec3};
use std::collections::HashMap;

/// The heights between which this is asked, above the elbow and above the
/// shoulder as `weights` counts them. Below the second one `weights` knows it.
const WAIST: f32 = 0.93;
const LOW: f32 = 0.97;
const HIGH: f32 = 1.49;
/// His elbow, counted in the same way.
const ELBOW: f32 = 1.111;
/// The skin has left the trunk so far down his arm, and the arm so far down
/// his side, from the pit of the arm.
const PIT: [f32; 2] = [0.03, 0.06];
/// The same over his shoulder, from the middle of him.
pub(super) const ACROSS: [f32; 2] = [0.139, 0.235];
/// At the front his arm begins sooner, or a raised one would take his breast
/// along. From the one depth to the other it goes over into that.
const FRONT: [f32; 2] = [0.150, 0.205];
const REAR: [f32; 2] = [-0.02, 0.04];
/// From the first height above his shoulder joint down to the second the skin
/// goes over into going straight from the arm to the trunk. On an arc it would
/// hang out of the pit of a raised arm like a sail.
const SINKS: [f32; 2] = [0.01, -0.05];
/// So often each point looks at its neighbours, until all of them agree.
const STEPS: usize = 800;
/// Above these the shoulder is all arm no more, and nothing is.
const TOP: [f32; 2] = [1.40, 1.475];
/// The arm has less of what lies between than the trunk.
pub(super) const LESS: f32 = 1.8;
/// The forearm takes over this far above and below the elbow, at its point and
/// in its crook, where the skin needs more room to fold.
const BENDS: [f32; 2] = [0.040, 0.075];
/// The skin nearest to a hair is at most so far away, and one cell wide.
const CELL: f32 = 0.012;

pub(crate) struct Bare {
    cells: HashMap<IVec3, Vec<Place>>,
    /// Two others for each corner of his skin, all counted from its first one.
    beside: Vec<[u32; 2]>,
    /// How tall he is.
    stature: f32,
    /// What was worked out for this very skin, if anything was.
    pub shoulders: Option<Shoulders>,
}

/// A place of his skin with what moves it.
#[derive(Clone, Copy)]
pub(crate) struct Place {
    at: Vec3,
    pub own: Weights,
    /// How far it goes straight between its joints.
    pub sinks: f32,
    /// The row in which his shoulders tell more of it, or 0.
    pub row: u32,
}

/// The faces near his arms and between them, with each place only once.
struct Net {
    points: Vec<Vec3>,
    edges: Vec<[u32; 2]>,
    /// The neighbours of each point, one after the other, and where they begin.
    near: Vec<u32>,
    from: Vec<u32>,
}

impl Net {
    fn new(ids: &[u32], point: impl Fn(u32) -> Vec3, within: impl Fn(Vec3) -> bool) -> Self {
        let mut all: HashMap<[u32; 3], u32> = HashMap::new();
        let (mut points, mut edges) = (vec![], vec![]);
        for face in ids.as_chunks::<3>().0 {
            let own = face.map(&point);
            if !own.iter().any(|p| within(*p)) {
                continue;
            }
            let [a, b, c] = own.map(|p| {
                *all.entry(p.to_array().map(f32::to_bits))
                    .or_insert_with(|| {
                        points.push(p);
                        points.len() as u32 - 1
                    })
            });
            edges.extend([[a, b], [b, c], [c, a]].map(|[a, b]| [a.min(b), a.max(b)]));
        }
        edges.sort_unstable();
        edges.dedup();
        edges.retain(|[a, b]| a != b);
        let mut from = vec![0u32; points.len() + 1];
        for id in edges.iter().flatten() {
            from[*id as usize + 1] += 1;
        }
        for i in 1..from.len() {
            from[i] += from[i - 1];
        }
        let mut next = from.clone();
        let mut near = vec![0; 2 * edges.len()];
        for [a, b] in &edges {
            for (a, b) in [(*a, *b), (*b, *a)] {
                near[next[a as usize] as usize] = b;
                next[a as usize] += 1;
            }
        }
        Self {
            points,
            edges,
            near,
            from,
        }
    }

    fn near(&self, i: usize) -> &[u32] {
        &self.near[self.from[i] as usize..self.from[i + 1] as usize]
    }

    /// The height at which this arm meets the trunk, and what belongs to it
    /// below that. `elbow` is the height of its elbow.
    fn arm(&self, side: f32, elbow: f32) -> Option<(f32, Vec<bool>)> {
        let level = |p: &Vec3| (p.z - elbow).abs() < 0.03 && p.x * side >= 0.;
        let out = |i: &usize| self.points[*i].x * side;
        let all = || (0..self.points.len()).filter(|i| level(&self.points[*i]));
        let arm = all().max_by(|a, b| out(a).total_cmp(&out(b)))?;
        let trunk = all().min_by(|a, b| out(a).total_cmp(&out(b)))?;

        // From below upwards everything goes together with its neighbours,
        // until those two do.
        let mut group: Vec<u32> = (0..self.points.len() as u32).collect();
        fn root(group: &mut [u32], mut i: u32) -> u32 {
            while group[i as usize] != i {
                group[i as usize] = group[group[i as usize] as usize];
                i = group[i as usize];
            }
            i
        }
        let top = |[a, b]: &[u32; 2]| {
            let [a, b] = [a, b].map(|i| self.points[*i as usize].z);
            a.max(b)
        };
        let mut edges = self.edges.clone();
        edges.sort_unstable_by(|a, b| top(a).total_cmp(&top(b)));
        for edge in &edges {
            let [a, b] = edge.map(|i| root(&mut group, i));
            let ends = [arm, trunk].map(|i| root(&mut group, i as u32));
            if [a, b] == ends || [b, a] == ends {
                let own = (0..self.points.len() as u32).map(|i| root(&mut group, i) == ends[0]);
                return Some((top(edge), own.collect()));
            }
            group[a as usize] = b;
        }
        None
    }

    /// Between the points whose share is known all others get what lies in the
    /// middle of their neighbours.
    fn spread(&self, known: &[Option<f32>]) -> Vec<f32> {
        let mut share: Vec<f32> = known.iter().map(|it| it.unwrap_or(0.5)).collect();
        let open: Vec<_> = (0..known.len())
            .filter(|i| known[*i].is_none() && !self.near(*i).is_empty())
            .collect();
        for _ in 0..STEPS {
            for &i in &open {
                let near = self.near(i);
                let sum: f32 = near.iter().map(|k| share[*k as usize]).sum();
                share[i] += 1.85 * (sum / near.len() as f32 - share[i]);
            }
        }
        share
    }
}

impl Bare {
    /// Of the faces of his skin. Nothing if his arms do not hang free.
    pub fn read(walk: &Walk, ids: &[u32], point: impl Fn(u32) -> Vec3) -> Option<Self> {
        let h = walk.stature;
        let elbow = |p: Vec3| p.z - 0.674 * h;
        let shoulder = |p: Vec3| p.z - 0.956 * h;
        let net = Net::new(ids, &point, |p| elbow(p) > WAIST && shoulder(p) < HIGH);
        let mut own: Vec<_> = (net.points.iter())
            .map(|p| weights(*p, walk, Region::Body, None))
            .collect();
        for i in [0, 1] {
            let s = side(i);
            let (pit, arm) = net.arm(s, ELBOW + 0.674 * h)?;
            let known =
                |(p, arm): (&Vec3, &bool)| known(p.with_x(p.x * s), pit, *arm, shoulder(*p));
            let known: Vec<_> = net.points.iter().zip(&arm).map(known).collect();
            for (k, share) in net.spread(&known).into_iter().enumerate() {
                let p = net.points[k];
                if p.x * s > 0. && (arm[k] || p.x * s >= ACROSS[0]) {
                    own[k] = moves(p, walk, share.clamp(0., 1.).powf(LESS));
                }
            }
        }
        let mut cells: HashMap<IVec3, Vec<Place>> = HashMap::new();
        let joint = walk.right_arm()[0].z;
        for (at, own) in net.points.iter().copied().zip(own) {
            let sinks = sinks(at.z - joint, elbow(at));
            let place = Place {
                at,
                own,
                sinks,
                row: 0,
            };
            cells.entry(cell(at)).or_default().push(place);
        }
        let first = *ids.iter().min()?;
        Some(Self {
            cells,
            beside: beside(ids, first, point),
            stature: h,
            shoulders: None,
        })
    }

    /// The same with what was worked out for this very skin. `point` tells where a
    /// corner is, counted from its first one.
    pub fn with(
        mut self,
        shoulders: Shoulders,
        walk: &Walk,
        point: impl Fn(u32) -> Vec3,
    ) -> Result<Self> {
        ensure!(
            shoulders.fits(self.beside.len()),
            "his shoulders were worked out for another skin"
        );
        for it in shoulders.held() {
            let at = point(it.corner);
            let here = self.cells.entry(cell(at)).or_default();
            let k = here.iter().position(|has| has.at == at);
            // His neck and his flanks go with the joints as ever, but they have
            // muscles too.
            let k = k.unwrap_or_else(|| {
                here.push(Place {
                    at,
                    own: weights(at, walk, Region::Body, None),
                    sinks: 0.,
                    row: 0,
                });
                here.len() - 1
            });
            here[k].row = it.row;
            if let Some((own, sinks)) = it.own {
                (here[k].own, here[k].sinks) = (own, sinks);
            }
        }
        self.shoulders = Some(shoulders);
        Ok(self)
    }

    /// What the card has to know of this corner of his skin, which is at `p`:
    /// what moves it, two others and how far they count, and the row in which his
    /// shoulders tell more. See shaders/articulate.comp.
    pub fn corner(&self, i: usize, p: Vec3) -> Option<[u32; 5]> {
        let own = self.at(p).filter(|it| it.at == p)?;
        let [a, b] = *self.beside.get(i)?;
        let [elbow, shoulder] = [0.674, 0.956].map(|k| p.z - k * self.stature);
        let rises = ramp(WAIST, WAIST + 0.03, elbow);
        let ends = 1. - ramp(HIGH - 0.07, HIGH - 0.01, shoulder);
        let share = (255. * rises * ends).round() as u32;
        let [joint, weight] = bytemuck::cast(own.own);
        let sinks = (255. * own.sinks).round() as u32;
        Some([joint, weight, a | share << 24, b | sinks << 24, own.row])
    }

    /// What moves the skin nearest to this place, if there is any here.
    pub fn at(&self, p: Vec3) -> Option<Place> {
        let mut best = (CELL * CELL, None);
        // The cell of this place comes first, for the skin itself is there.
        for k in (13..27).chain(0..13) {
            let at = cell(p) + IVec3::new(k % 3, k / 3 % 3, k / 9) - 1;
            for it in self.cells.get(&at).into_iter().flatten() {
                let far = p.distance_squared(it.at);
                if far < best.0 {
                    best = (far, Some(*it));
                }
            }
            if best.0 == 0. {
                break;
            }
        }
        best.1
    }
}

/// Two others for every corner, which lie near it and square to each other.
fn beside(ids: &[u32], first: u32, point: impl Fn(u32) -> Vec3) -> Vec<[u32; 2]> {
    let count = ids.iter().max().map_or(0, |last| last - first + 1);
    let mut best = vec![(0f32, [0; 2]); count as usize];
    for face in ids.as_chunks::<3>().0 {
        let own = face.map(&point);
        for a in 0..3 {
            let [b, c] = [(a + 1) % 3, (a + 2) % 3];
            let [u, v] = [b, c].map(|k| own[k] - own[a]);
            let [long, wide] = [u.length(), v.length()];
            let square = u.cross(v).length() / (long * wide * (long + wide)).max(1e-12);
            let it = &mut best[(face[a] - first) as usize];
            if square > it.0 {
                *it = (square, [b, c].map(|k| face[k] - first));
            }
        }
    }
    best.into_iter().map(|(_, two)| two).collect()
}

fn cell(p: Vec3) -> IVec3 {
    (p / CELL).floor().as_ivec3()
}

/// Whether a place belongs to his arm alone or to his trunk alone, with one or
/// nothing for the arm. Between the two there is no answer. `pit` is the height
/// of the pit of that arm, and `arm` tells to which of them it belongs below.
pub(super) fn known(p: Vec3, pit: f32, arm: bool, shoulder: f32) -> Option<f32> {
    let below = pit - p.z;
    // At his shoulder blade the skin needs all that room to fold.
    let rear = ramp(REAR[0], REAR[1], p.y);
    let [inner, outer] = [0, 1].map(|k| FRONT[k] + (ACROSS[k] - FRONT[k]) * rear);
    let is_arm = if below > PIT[0] {
        arm
    } else {
        p.x > outer && shoulder < TOP[0]
    };
    let is_trunk = !arm && (p.x < inner || below > PIT[1]) || shoulder > TOP[1];
    (is_arm || is_trunk).then_some(f32::from(is_arm))
}

/// How far a place goes straight from his arm to his trunk. It asks for the
/// heights above his shoulder joint and above his elbow.
pub(super) fn sinks(joint: f32, elbow: f32) -> f32 {
    ramp(SINKS[0], SINKS[1], joint) * ramp(ELBOW + 0.05, ELBOW + 0.10, elbow)
}

/// What moves a place of which the arm has this share.
fn moves(p: Vec3, walk: &Walk, arm: f32) -> Weights {
    let h = walk.stature;
    let k = limb(usize::from(p.x > 0.));
    let [elbow, shoulder] = [p.z - 0.674 * h, p.z - 0.956 * h];
    if elbow < LOW {
        return weights(p, walk, Region::Body, None);
    }
    if shoulder > 1.279 {
        let collar = ramp(1.279, 1.410, shoulder);
        return Weights::blend(CHEST, k + CLAVICLE, k + ARM, (1. - arm) * collar, arm);
    }
    if arm == 0. {
        return binding::trunk(p, walk);
    }
    let crook = ramp(0.036, -0.014, p.y);
    let half = BENDS[0] + (BENDS[1] - BENDS[0]) * crook;
    let below = 1. - ramp(ELBOW - half, ELBOW + half, elbow);
    Weights::blend(CHEST, k + ARM, k + FOREARM, arm * (1. - below), arm * below)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::people::tests::level;
    use std::f32::consts::TAU;

    /// A strip of skin up his side, through the pit and down the inner side of
    /// his arm, and round the arm to its outer side.
    fn strip(walk: &Walk, side: f32) -> (Vec<Vec3>, Vec<u32>, usize) {
        let h = walk.stature;
        let pit = 1.205 + 0.956 * h;
        let mut line = vec![];
        for k in 0..40 {
            line.push(Vec3::new(
                0.10 + 0.0018 * k as f32,
                0.,
                pit - 0.22 + 0.0055 * k as f32,
            ));
        }
        for k in 0..40 {
            line.push(Vec3::new(0.180, 0., pit - 0.0055 * k as f32));
        }
        for k in 1..=12 {
            let (sin, cos) = (0.5 * TAU * k as f32 / 12.).sin_cos();
            line.push(Vec3::new(0.225 - 0.045 * cos, 0.045 * sin, pit - 0.2145));
        }
        let rows = 12;
        let wide = line.len();
        let at = |r: usize| line.iter().map(move |p| *p + Vec3::Y * (0.005 * r as f32));
        let points = (0..rows).flat_map(at).map(|p| p * Vec3::new(side, 1., 1.));
        let mut ids = vec![];
        for r in 0..rows - 1 {
            for k in 0..wide - 1 {
                let [a, b] = [r * wide + k, (r + 1) * wide + k].map(|i| i as u32);
                ids.extend([a, a + 1, b, b, a + 1, b + 1]);
            }
        }
        (points.collect(), ids, wide)
    }

    fn arm(own: Weights) -> f32 {
        let [a, b] = own.weight.map(|w| f32::from(w) / 65535.);
        let all = own.joint.into_iter().zip([a, b, 1. - a - b]);
        let goes = |j: u8| {
            [ARM, FOREARM, HAND]
                .map(|n| [limb(0) + n, limb(1) + n])
                .iter()
                .flatten()
                .any(|k| *k == usize::from(j))
        };
        all.filter(|(j, _)| goes(*j)).map(|(_, w)| w).sum()
    }

    #[test]
    fn his_arm_goes_over_into_his_side_along_the_skin() {
        for h in [-0.06, 0.015] {
            let walk = level(h);
            let [a, b] = [1., -1.].map(|side| strip(&walk, side));
            let mut points = a.0.clone();
            points.extend(&b.0);
            let first = a.0.len() as u32;
            let mut ids = a.1.clone();
            ids.extend(b.1.iter().map(|i| i + first));
            let bare = Bare::read(&walk, &ids, |i| points[i as usize]).unwrap();
            for (s, strip) in [(0, &a.0), (a.0.len(), &b.0)] {
                let shares: Vec<_> = strip
                    .iter()
                    .map(|p| arm(bare.at(*p).unwrap().own))
                    .collect();
                let row = &shares[5 * a.2..6 * a.2];
                // His side stays, and his arm goes.
                assert!(row[..30].iter().all(|w| *w == 0.), "{h} {s}: {row:?}");
                assert!(row[60..].iter().all(|w| *w > 0.999), "{h} {s}: {row:?}");
                // It rises from the one to the other without a jump.
                for pair in row.windows(2) {
                    let step = pair[1] - pair[0];
                    assert!((-1e-3..0.13).contains(&step), "{h} {s}: {row:?}");
                }
                // By its place alone it would tear there.
                let old: Vec<_> = strip[..a.2]
                    .iter()
                    .map(|p| arm(weights(*p, &walk, Region::Body, None)))
                    .collect();
                let jump = old.windows(2).map(|w| w[1] - w[0]).fold(0., f32::max);
                assert!(jump > 0.13, "{jump}");
            }
            // A hair goes with the skin that it stands on.
            let root = points[5 * a.2 + 45];
            let own = bare.at(root + Vec3::new(0.002, 0.001, 0.)).unwrap();
            assert!((arm(own.own) - arm(bare.at(root).unwrap().own)).abs() < 0.08);
            assert!(bare.at(Vec3::new(0., 0.5, 1.2)).is_none());
        }
    }

    #[test]
    fn his_elbow_has_a_point_and_a_crook() {
        let walk = level(0.);
        let [_, elbow, _] = walk.right_arm();
        let forearm = |y: f32, up: f32| {
            let own = moves(elbow + Vec3::new(0., y, up), &walk, 1.);
            assert!((arm(own) - 1.).abs() < 1e-3);
            let i = own
                .joint
                .iter()
                .take(3)
                .position(|j| usize::from(*j) == limb(0) + FOREARM);
            let [a, b] = own.weight.map(|w| f32::from(w) / 65535.);
            [a, b, 1. - a - b][i.unwrap()]
        };
        // Behind it the change is short, and in front it takes its time.
        assert!(forearm(0.04, 0.042) < 0.01 && forearm(0.04, -0.042) > 0.99);
        assert!(forearm(-0.04, 0.042) > 0.05 && forearm(-0.04, -0.042) < 0.95);
        assert!((forearm(0.04, 0.) - 0.5).abs() < 0.02);
    }
}
