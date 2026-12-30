//! The mouth of a fitted head. The line where the lips meet is read from the
//! skin itself, so one jaw opens the mouth of any man. Only weights are made
//! here. Skin, beard and the lining of the mouth keep their fitted shape.
use super::{
    Region, Rigid, Walk, Weights, binding::throat, lids::Overrides, ramp, skeleton::*, weights,
};
use glam::{IVec3, Quat, Vec2, Vec3, Vec3Swizzles};
use std::{collections::HashMap, ops::Range};

/// Where the jaw turns, close before the ears. The lowest places of the bone
/// are at the chin and below the ears. Forwards and up, without his stature.
/// All fitted heads have the same proportions there.
const HINGE: Vec2 = Vec2::new(-0.037, 1.589);
const CHIN: Vec2 = Vec2::new(-0.100, 1.487);
const ANGLE: Vec2 = Vec2::new(-0.030, 1.520);
/// Between neck and head. The chin hangs lower than that.
const THROAT: f32 = 1.481;
/// How far a place lies below the edge of the jaw, from the chin to the ears.
pub(super) fn below_jaw(p: Vec3) -> f32 {
    let edge = (ANGLE - CHIN).normalize();
    (p.yz() - CHIN).dot(Vec2::new(edge.y, -edge.x))
}

/// The lips meet about here.
const LIPS: Vec2 = Vec2::new(-0.119, 1.530);
/// The corners of the mouth follow this share of the jaw, and so do lips
/// that stay closed.
const CORNER: f32 = 0.35;
/// Metres that an open jaw also glides forwards and down, for each radian.
const GLIDE: Vec2 = Vec2::new(-0.019, -0.010);
/// The upper lip gives way by this much of the turn of the jaw.
const RAISED: f32 = 0.10;

/// Hair that reaches lower than this is no beard.
const LONG: f32 = 1.40;

const COLUMNS: usize = 65;

/// Where the lips of somebody meet.
#[derive(Clone, Debug)]
pub(crate) struct Mouth {
    /// From one corner to the other in equal steps, y and z without his
    /// stature.
    line: [Vec2; COLUMNS],
    middle: f32,
    half: f32,
}

/// What his mouth does.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub(crate) struct Bite {
    /// Radians that the jaw is open, and metres that it goes to his left.
    pub jaw: f32,
    pub aside: f32,
    /// How far the lips let go of each other, up to one. Until then they
    /// stay closed, whatever the jaw does.
    pub lips: f32,
}

/// Which skin a point near the line belongs to. Both lips and the lining
/// share their places there.
#[derive(Clone, Copy, PartialEq)]
enum Side {
    Face,
    Upper,
    Lower,
    Lining,
}

/// How much of a point goes with the jaw, with the lip next to it, and with
/// the head where the usual weights leave it to the neck.
struct Share {
    jaw: f32,
    lip: f32,
    lower: bool,
    head: f32,
}

/// The line where the lips meet, the places on it, and the triangles around it
/// by where they begin among all of the skin.
struct Meets {
    mouth: Mouth,
    met: Vec<IVec3>,
    faces: Vec<usize>,
}

/// So far apart are places that are one, in metres.
const ROUND: f32 = 2e-5;

fn key(p: Vec3) -> IVec3 {
    (p * 1e5).round().as_ivec3()
}

impl Meets {
    fn find(stature: f32, skin: &[u32], point: impl Fn(u32) -> Vec3) -> Option<Self> {
        let up = Vec3::Z * stature;
        let near = |p: Vec3| {
            let d = p - up - Vec3::new(0., LIPS.x, LIPS.y);
            d.x.abs() < 0.045 && (-0.02..0.05).contains(&d.y) && d.z.abs() < 0.022
        };
        let faces: Vec<usize> = (skin.chunks_exact(3).enumerate())
            .filter(|(_, t)| t.iter().any(|&k| near(point(k))))
            .map(|(i, _)| 3 * i)
            .collect();
        // Face and lining of both lips meet at the edges of the line, and
        // four triangles meet nowhere else.
        let mut edges: HashMap<[IVec3; 2], u32> = HashMap::new();
        for t in &faces {
            let t = [0, 1, 2].map(|k| key(point(skin[t + k])));
            for k in 0..3 {
                let [a, b] = [t[k], t[(k + 1) % 3]];
                let edge = if a.to_array() < b.to_array() {
                    [a, b]
                } else {
                    [b, a]
                };
                *edges.entry(edge).or_default() += 1;
            }
        }
        let mut met: Vec<IVec3> = (edges.into_iter())
            .filter(|(_, n)| *n == 4)
            .flat_map(|(edge, _)| edge)
            .collect();
        met.sort_by_key(|p| p.to_array());
        met.dedup();
        let place = |p: &IVec3| p.as_vec3() * 1e-5 - up;
        let (first, last) = (place(met.first()?).x, place(met.last()?).x);
        let whole = met.windows(2).all(|w| w[1].x - w[0].x < 300);
        // In one piece, and as wide as a mouth.
        if !whole || !(-0.042..-0.018).contains(&first) || !(0.018..0.042).contains(&last) {
            return None;
        }
        let (middle, half) = (0.5 * (first + last), 0.5 * (last - first));
        let line = std::array::from_fn(|k| {
            let x = first + 2. * half * k as f32 / (COLUMNS - 1) as f32;
            let i = met
                .partition_point(|p| place(p).x < x)
                .clamp(1, met.len() - 1);
            let [a, b] = [i - 1, i].map(|i| place(&met[i]));
            let t = ((x - a.x) / (b.x - a.x).max(1e-6)).clamp(0., 1.);
            a.lerp(b, t).yz()
        });
        let mouth = Mouth { line, middle, half };
        Some(Self { mouth, met, faces })
    }

    /// Whether this place lies on the line, or as near to it as rounding brings
    /// a point that is only one lip's.
    fn has(&self, p: Vec3) -> bool {
        let at = key(p);
        if (self
            .met
            .binary_search_by_key(&at.to_array(), |m| m.to_array()))
        .is_ok()
        {
            return true;
        }
        let next = self.met.partition_point(|m| m.x < at.x);
        let Some([a, b]) = (next.checked_sub(1))
            .and_then(|k| self.met.get(k..=next))
            .map(|m| [m[0], m[1]].map(|m| m.as_vec3() * 1e-5))
        else {
            return false;
        };
        let share = (p.x - a.x) / (b.x - a.x).max(1e-6);
        a.lerp(b, share).distance(p) < ROUND
    }

    /// The size of a triangle, less than nothing below the line.
    fn over(&self, p: [Vec3; 3]) -> f32 {
        let c = (p[0] + p[1] + p[2]) / 3.;
        let size = (p[1] - p[0]).cross(p[2] - p[0]).length();
        size * (c.z - self.mouth.at(c.x).y).signum()
    }
}

/// A skin with fewer faces has points that belong to both lips. This gives the
/// lower lip points of its own, behind all those of the skin, and returns
/// whose copies they are.
pub(crate) fn part(stature: f32, skin: &mut [u32], point: impl Fn(u32) -> Vec3) -> Vec<u32> {
    let Some(meets) = Meets::find(stature, skin, &point) else {
        return vec![];
    };
    let up = Vec3::Z * stature;
    let mut sides: HashMap<u32, [bool; 2]> = HashMap::new();
    let mut lower = vec![];
    for &t in &meets.faces {
        let corners = [0, 1, 2].map(|k| skin[t + k]);
        let below = meets.over(corners.map(|k| point(k) - up)) < 0.;
        for k in corners.into_iter().filter(|k| meets.has(point(*k))) {
            sides.entry(k).or_default()[usize::from(below)] = true;
        }
        if below {
            lower.push(t);
        }
    }
    let mut both = Vec::from_iter(
        sides
            .iter()
            .filter(|(_, s)| **s == [true; 2])
            .map(|(k, _)| *k),
    );
    both.sort_unstable();
    let next = skin.iter().max().map_or(0, |k| k + 1);
    for t in lower {
        for k in &mut skin[t..t + 3] {
            if let Ok(i) = both.binary_search(k) {
                *k = next + i as u32;
            }
        }
    }
    both
}

impl Mouth {
    /// `None` when the skin has no lips that could part. `lining` says which
    /// points line the mouth. The weights are those that a place alone does
    /// not tell.
    pub fn read(
        walk: &Walk,
        skin: &[u32],
        point: impl Fn(u32) -> Vec3,
        lining: impl Fn(u32) -> bool,
    ) -> Option<(Self, Overrides)> {
        let up = Vec3::Z * walk.stature;
        let meets = Meets::find(walk.stature, skin, &point)?;
        let start = *skin.iter().min()?;
        let mut sides: HashMap<u32, f32> = HashMap::new();
        for t in &meets.faces {
            let t = [0, 1, 2].map(|k| skin[t + k]);
            let over = meets.over(t.map(|k| point(k) - up));
            for k in t {
                if meets.has(point(k)) {
                    *sides.entry(k).or_default() += over;
                } else if lining(k) {
                    sides.insert(k, 0.);
                }
            }
        }
        let mouth = meets.mouth;
        let mut own: Overrides = (sides.into_iter())
            .map(|(k, over)| {
                let side = match over {
                    0. => Side::Lining,
                    over if over > 0. => Side::Upper,
                    _ => Side::Lower,
                };
                (k - start, mouth.bound(point(k) - up, side, 0.))
            })
            .collect();
        own.sort_by_key(|(k, _)| *k);
        Some((mouth, own))
    }

    /// The line at this distance to his left.
    fn at(&self, x: f32) -> Vec2 {
        let share = 0.5 + 0.5 * (x - self.middle) / self.half;
        let u = share.clamp(0., 1.) * (COLUMNS - 1) as f32;
        let k = (u as usize).min(COLUMNS - 2);
        self.line[k].lerp(self.line[k + 1], u - k as f32)
    }

    fn share(&self, p: Vec3, side: Side) -> Share {
        let line = self.at(p.x);
        let x = (p.x - self.middle).abs();
        let (u, out) = (x / self.half, x - self.half);
        // Over the cheek it goes on from the corner towards the hinge.
        let corner = 0.5 * (self.line[0] + self.line[COLUMNS - 1]);
        let rise = (HINGE.y - corner.y) / (HINGE.x - corner.x);
        let cheek = if side == Side::Lining {
            0.
        } else {
            ramp(0., 0.012, out)
        };
        let below = line.y + rise * (p.y - corner.x) * cheek - p.z;
        let below = below * (1. - 0.25 * ramp(0., 0.02, out));
        let lower = match side {
            Side::Upper => false,
            Side::Lower => true,
            _ => below > 0.,
        };
        // Where the lips lie on each other both follow the same joints, or
        // they would not stay closed.
        let inner = 1. - ramp(0.30, 0.60, u);
        let wide = ramp(0., 0.05, out);
        let (near, far, reach) = if lower {
            (CORNER + (1. - CORNER) * inner, 1., 0.018 + 0.016 * wide)
        } else {
            (CORNER * (1. - inner), 0., 0.020 + 0.014 * wide)
        };
        let jaw = near + (far - near) * ramp(0., reach, below.abs());
        // It ends where the bone does, below at the throat and behind at the
        // ears.
        let jaw =
            jaw * (1. - ramp(-0.004, 0.024, below_jaw(p))) * (1. - 0.9 * ramp(-0.050, -0.015, p.y));
        let away = Vec3::new(out.max(0.), p.y - line.x, p.z - line.y).length();
        let lip = 1. - ramp(0.25, 1., away / if lower { 0.020 } else { 0.016 });
        Share {
            jaw,
            lip: lip * (1. - ramp(0.60, 1., u)),
            lower,
            // What lies inside never goes with the neck.
            head: if side == Side::Lining {
                1.
            } else {
                1. - ramp(0.024, 0.045, away)
            },
        }
    }

    fn bound(&self, p: Vec3, side: Side, chest: f32) -> Weights {
        let it = self.share(p, side);
        let lip = LIP + usize::from(it.lower);
        if it.lip > 0. {
            return Weights::blend(HEAD, JAW, lip, (1. - it.lip) * it.jaw, it.lip);
        }
        // The neck hands over to the head above the throat, and to the chest
        // below it.
        let (other, share) = if p.z < THROAT {
            (CHEST, chest)
        } else {
            (HEAD, ramp(THROAT, 1.545, p.z))
        };
        let neck = (1. - share) * (1. - it.head);
        Weights::blend(other, NECK, JAW, neck * (1. - it.jaw), it.jaw)
    }

    /// The weights of a point of the face or under the chin, without his
    /// stature. `chest` is the share that the chest has there without a
    /// mouth. `None` where nothing follows the mouth.
    pub fn weights(&self, p: Vec3, chest: f32) -> Option<Weights> {
        if !(1.45..1.65).contains(&p.z) || p.y > 0.01 {
            return None;
        }
        let it = self.share(p, Side::Face);
        (it.jaw > 0. || it.head > 0.).then(|| self.bound(p, Side::Face, chest))
    }
}

/// Hairs, each a run of neighbouring points that starts at its root. One that
/// comes near the mouth follows its root as a whole, or a moustache would
/// stretch over the open mouth.
pub(crate) fn strands(
    walk: &Walk,
    range: Range<u32>,
    triangles: &[u32],
    point: impl Fn(u32) -> Vec3,
) -> Overrides {
    let Some(mouth) = &walk.mouth else {
        return vec![];
    };
    let up = Vec3::Z * walk.stature;
    let mut joined = vec![false; range.len()];
    for t in triangles.chunks_exact(3) {
        let [lo, hi] = [t[0].min(t[1]).min(t[2]), t[0].max(t[1]).max(t[2])]
            .map(|k| (k - range.start) as usize);
        joined[lo..hi].fill(true);
    }
    let mut found = vec![];
    let mut root = 0;
    for (k, joined) in (0..).zip(joined) {
        if joined {
            continue;
        }
        let hair = root..=k;
        root = k + 1;
        let at = |k: u32| point(range.start + k);
        let near = |k: &u32| mouth.weights(at(*k) - up, 0.).is_some();
        // A plait passes the jaw on its way to her breast.
        if hair.clone().any(|k| at(k).z - walk.stature < LONG) {
            found.extend(hair.filter(near).map(|k| (k, throat(at(k), walk))));
        } else if hair.clone().any(|k| near(&k)) {
            let own = weights(at(*hair.start()), walk, Region::Body, None);
            found.extend(hair.map(|k| (k, own)));
        }
    }
    found
}

/// Close it. Whatever moves the head brings the jaw along with this.
pub(super) fn close(j: &mut [Rigid; JOINTS]) {
    let head = j[HEAD];
    j[JAW..LIP + 2].fill(head);
}

impl Walk {
    /// The middle of the lips in the bind pose.
    pub(super) fn lips(&self) -> Vec3 {
        self.mouth
            .as_ref()
            .map_or(LIPS, |m| m.at(0.))
            .extend(0.)
            .zxy()
            + Vec3::Z * self.stature
    }

    /// Open his mouth and close it, wherever his head is.
    pub(super) fn bite(&self, j: &mut [Rigid; JOINTS], bite: Bite) {
        let hinge = Vec3::new(0., HINGE.x, HINGE.y + self.stature);
        let turned = |share: f32| {
            let turn = share * bite.jaw;
            let mut own = Rigid::about(hinge, Quat::from_rotation_x(turn));
            own.offset += Vec3::new(share * bite.aside, GLIDE.x * turn, GLIDE.y * turn);
            j[HEAD].then(own)
        };
        let [jaw, closed, raised] = [1., CORNER, -RAISED].map(turned);
        let lips = bite.lips.clamp(0., 1.);
        j[JAW] = jaw;
        j[LIP] = closed.between(raised, lips);
        j[LIP + 1] = closed.between(jaw, lips);
    }
}

#[cfg(test)]
mod tests;
