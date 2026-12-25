//! Eyelids of a fitted head. The opening of each eye is read from the skin
//! itself, so one blink closes any pair of eyes. Only weights are made here.
//! The skin, its lashes and the wet lining keep their fitted shape.
use super::{Rigid, Walk, Weights, mouth, ramp, skeleton::*, stride::side};
use glam::{Quat, Vec2, Vec3};
use std::{collections::HashMap, ops::Range};

/// Turn of a fully weighted upper and lower lid that brings them together,
/// in radians about the eye. The largest fitted opening needs a little less.
const SHUT: [f32; 2] = [0.60, 0.11];
/// The upper lid does most of the closing.
const UPPER: f32 = 0.86;
/// Let the lids press together slightly.
const PRESS: f32 = 0.012;
/// How far above and below the opening the skin gives, in radians. The
/// lowest hairs of a brow grow just above that and must not be dragged down.
const REACH: [f32; 2] = [0.44, 0.50];

/// Middle of an eyeball behind its front.
const BALL: f32 = 0.012;
/// The eyes of every fitted man lie at most 2.4 mm deeper than the usual place
/// and turn about it. Those of the women's heads lie 6 mm deeper. Turned about
/// the usual place their lids would seem twice as wide open and close halfway.
const DEEP: f32 = 0.004;

const COLUMNS: usize = 64;
const STEP: f32 = 0.0006;
const LEFT: f32 = -0.5 * STEP * (COLUMNS - 1) as f32;
type Row = [f32; COLUMNS];

/// Weights that replace the usual ones, by place in the section.
pub(crate) type Overrides = Vec<(u32, Weights)>;

/// One eye. Heights on the lids are angles about its centre, because that
/// is the axis they turn on.
struct Opening {
    i: usize,
    centre: Vec3,
    /// Edge of the upper and of the lower lid at each column.
    edge: [Row; 2],
    /// Share of the turn at the edge, and the same without detail for the
    /// skin further away.
    lift: [Row; 2],
    broad: [Row; 2],
}

pub(crate) struct Lids([Opening; 2]);

fn angle(p: Vec3) -> f32 {
    p.z.atan2(-p.y)
}

fn at(row: &Row, x: f32) -> f32 {
    let u = ((x - LEFT) / STEP).clamp(0., (COLUMNS - 1) as f32);
    let k = (u as usize).min(COLUMNS - 2);
    row[k] + (row[k + 1] - row[k]) * (u - k as f32)
}

fn blur(row: &Row, radius: usize) -> Row {
    std::array::from_fn(|i| {
        let (mut sum, mut total) = (0., 0.);
        for (k, v) in row
            .iter()
            .enumerate()
            .filter(|(k, _)| i.abs_diff(*k) <= radius)
        {
            let w = (1 + radius - i.abs_diff(k)) as f32;
            sum += w * v;
            total += w;
        }
        sum / total
    })
}

impl Opening {
    /// Every triangle that touches the region round the eye.
    fn read(walk: &Walk, i: usize, point: impl Fn(u32) -> Vec3, skin: &[u32]) -> Option<Self> {
        let centre = walk.eye(i);
        let near = |p: Vec3| {
            let d = p - centre;
            d.x.abs() < 0.024 && d.z.abs() < 0.022 && (-0.034..-0.003).contains(&d.y)
        };
        // Split normals share a position. Weld to a hundredth of a millimetre.
        let mut ids = HashMap::new();
        let mut welded = vec![];
        let mut edges: HashMap<[u32; 2], u32> = HashMap::new();
        for t in skin.chunks_exact(3) {
            let p = [0, 1, 2].map(|k| point(t[k]));
            if !p.iter().any(|&p| near(p)) {
                continue;
            }
            let t = p.map(|p| {
                let key = (p * 1e5).round().as_ivec3();
                *ids.entry(key).or_insert_with(|| {
                    welded.push(p - centre);
                    welded.len() as u32 - 1
                })
            });
            for k in 0..3 {
                let [a, b] = [t[k], t[(k + 1) % 3]];
                *edges.entry([a.min(b), a.max(b)]).or_default() += 1;
            }
        }
        // The skin ends in an open rim just inside the lids.
        let inside = |k: u32| near(welded[k as usize] + centre);
        let slice = |rim: bool, x: f32| {
            let mut found = Vec::new();
            for (&[a, b], &n) in &edges {
                if rim && (n != 1 || !inside(a) || !inside(b)) {
                    continue;
                }
                let [a, b] = [a, b].map(|k| welded[k as usize]);
                if (a.x < x) != (b.x < x) {
                    found.push(angle(a.lerp(b, (x - a.x) / (b.x - a.x))));
                }
            }
            found
        };
        let bounds = |v: &[f32]| {
            v.iter()
                .fold([f32::MAX, f32::MIN], |[lo, hi], &x| [lo.min(x), hi.max(x)])
        };
        let mut edge = [[f32::NAN; COLUMNS]; 2];
        let mut gap = [0.; COLUMNS];
        for k in 0..COLUMNS {
            let x = LEFT + STEP * k as f32;
            let [low, high] = bounds(&slice(true, x));
            if high <= low {
                continue;
            }
            let middle = 0.5 * (low + high);
            let skin = slice(false, x);
            let upper = skin.iter().copied().filter(|&a| a > middle);
            let lower = skin.iter().copied().filter(|&a| a <= middle);
            edge[0][k] = upper.fold(high, f32::min);
            edge[1][k] = lower.fold(low, f32::max);
            gap[k] = edge[0][k] - edge[1][k];
        }
        let open: Vec<usize> = (0..COLUMNS).filter(|&k| gap[k] > 0.).collect();
        let (first, last) = (*open.first()?, *open.last()?);
        // A whole opening, about as wide as an eye and in one piece.
        if last - first + 1 != open.len() || !(30..60).contains(&open.len()) {
            return None;
        }
        // The corners hold still.
        for (k, gap) in gap.iter_mut().enumerate() {
            let near = k.saturating_sub(first).min(last.saturating_sub(k)) as f32 * STEP;
            *gap = (*gap + PRESS) * ramp(-0.0006, 0.0012, near);
        }
        for row in &mut edge {
            for k in 0..COLUMNS {
                row[k] = row[k.clamp(first, last)];
            }
            *row = blur(row, 1);
        }
        let gap = blur(&gap, 1);
        let lift = [UPPER / SHUT[0], (1. - UPPER) / SHUT[1]]
            .map(|share| gap.map(|g| (share * g).clamp(0., 1.)));
        Some(Self {
            i,
            centre,
            edge,
            broad: lift.map(|row| blur(&row, 6)),
            lift,
        })
    }

    /// How much the upper and the lower lid carry this point along.
    fn share(&self, p: Vec3) -> Vec2 {
        let d = p - self.centre;
        if d.x.abs() > -LEFT || !(-0.034..-0.003).contains(&d.y) || d.z.abs() > 0.026 {
            return Vec2::ZERO;
        }
        let [upper, lower] = [0, 1].map(|k| at(&self.edge[k], d.x));
        let a = angle(d);
        let k = usize::from(a < 0.5 * (upper + lower));
        // The lid itself moves as one. The skin above it unfolds.
        let away = if k == 0 { a - upper } else { lower - a };
        let exact = at(&self.lift[k], d.x);
        let broad = at(&self.broad[k], d.x);
        let carried = exact + (broad - exact) * ramp(0.06, 0.30, away);
        let share = carried * (1. - ramp(0.07, REACH[k], away));
        if k == 0 {
            Vec2::new(share, 0.)
        } else {
            Vec2::new(0., share)
        }
    }

    fn weights(&self, p: Vec3) -> Option<Weights> {
        let s = self.share(p);
        (s != Vec2::ZERO).then(|| Weights::blend(HEAD, LID + self.i, LID + 2 + self.i, s.x, s.y))
    }
}

impl Walk {
    /// Between the eyes in the bind pose.
    pub(crate) fn bridge(&self) -> Vec3 {
        Vec3::new(0., -0.095, 1.600 + self.stature)
    }

    /// Centre of an eye in the bind pose.
    pub(super) fn eye(&self, i: usize) -> Vec3 {
        self.bridge() + Vec3::new((0.0317 + self.wide) * side(i), self.deep, 0.)
    }

    /// Eyes that lie deep turn about their own middle, and so do those that lie
    /// closer together or further apart. All points of the eyeballs in the bind
    /// pose are needed.
    pub(crate) fn find_eyes(&mut self, balls: impl Iterator<Item = Vec3>) {
        let (mut front, mut left) = (f32::MAX, [f32::MAX, f32::MIN]);
        for p in balls {
            front = front.min(p.y);
            if p.x > 0. {
                left = [left[0].min(p.x), left[1].max(p.x)];
            }
        }
        let deep = front + BALL - self.bridge().y;
        [self.deep, self.wide] = if (DEEP..0.015).contains(&deep) {
            [
                deep,
                (0.5 * (left[0] + left[1]) - 0.0317).clamp(-0.004, 0.004),
            ]
        } else {
            [0.; 2]
        };
    }

    /// Open his eyes, in the middle of a blink as well.
    pub(crate) fn open_eyes(&self, frame: &mut Frame) {
        settle(&mut frame.joints, [0, 1].map(|i| self.eye(i)), 0.);
    }
}

/// Put the lids where the head and both eyes already are, 0 open to 1 shut,
/// and the closed mouth. Whatever moves the head has to do this last, or they
/// stay behind.
pub(super) fn settle(j: &mut [Rigid; JOINTS], eyes: [Vec3; 2], shut: f32) {
    let shut = shut.clamp(0., 1.);
    let head = j[HEAD];
    for (i, eye) in eyes.into_iter().enumerate() {
        // The upper lid rides on the eye. The lower one mostly stays.
        let ray = head.rotation.conjugate() * j[EYE + i].rotation * Vec3::NEG_Y;
        let upper = -0.80 * ray.z * (1. - shut) + SHUT[0] * shut;
        let lower = -0.35 * ray.z * (1. - shut) - SHUT[1] * shut;
        j[LID + i] = head.child(eye, Quat::from_rotation_x(upper));
        j[LID + 2 + i] = head.child(eye, Quat::from_rotation_x(lower));
    }
    mouth::close(j);
}

impl Lids {
    /// `None` when the skin has no opening to close. The eyes then stay open.
    pub fn read(walk: &Walk, point: impl Fn(u32) -> Vec3, skin: &[u32]) -> Option<Self> {
        let [a, b] = [0, 1].map(|i| Opening::read(walk, i, &point, skin));
        Some(Self([a?, b?]))
    }

    fn weights(&self, p: Vec3) -> Option<Weights> {
        self.0[usize::from(p.x > 0.)].weights(p)
    }

    /// The skin and the lining behind it, point by point.
    pub fn surface(&self, range: Range<u32>, point: impl Fn(u32) -> Vec3) -> Overrides {
        let first = range.start;
        range
            .filter_map(|k| Some((k - first, self.weights(point(k))?)))
            .collect()
    }

    /// Hairs, each a run of neighbouring points that starts at its root. A
    /// lash follows its root as a whole.
    pub fn strands(
        &self,
        range: Range<u32>,
        triangles: &[u32],
        point: impl Fn(u32) -> Vec3,
    ) -> Overrides {
        let mut joined = vec![false; range.len()];
        for t in triangles.chunks_exact(3) {
            let [lo, hi] = [t[0].min(t[1]).min(t[2]), t[0].max(t[1]).max(t[2])]
                .map(|k| (k - range.start) as usize);
            joined[lo..hi].fill(true);
        }
        let mut found = vec![];
        let mut root = None;
        for (k, joined) in (0..).zip(joined) {
            let own = *root.get_or_insert_with(|| self.weights(point(range.start + k)));
            if let Some(w) = own {
                found.push((k, w));
            }
            if !joined {
                root = None;
            }
        }
        found
    }
}

#[cfg(test)]
mod tests;
