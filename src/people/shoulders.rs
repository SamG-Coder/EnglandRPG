//! His skin over shoulders that move and over muscles that work.
//!
//! Joints alone fold the skin of a raised arm where they meet. What it really does
//! there was worked out beforehand for ways that an arm can go, from the bones and the
//! muscles below it, and lies beside his body in shoulders.hgs. Between the known ways
//! it is mixed. The muscles get shorter and thicker as they work: a biceps while the
//! elbow bends, the deltoid while the arm goes up.
//!
//! A man without that file has the skin that his joints give him.
use super::{
    JOINTS, Rigid, Walk, Weights, ramp,
    skeleton::{ARM, CHEST, FOREARM, limb},
};
use anyhow::{Context, Result, ensure};
use bytemuck::{Pod, Zeroable};
use glam::Vec3;
use sha2::{Digest, Sha256};
use std::path::Path;

const FILE: &str = "shoulders.hgs";
const FORM: &[u8; 4] = b"HGS1";
/// Ways of an upper arm between which the shapes of a shoulder are mixed.
const WAYS: usize = 20;
const SHAPES: usize = 8;
/// On each side.
const MUSCLES: usize = 14;
/// Metres of a step in the file.
#[cfg(test)]
const STEP: f32 = 1e-5;
/// No place goes farther than this, in metres. See shoulders.glsl.
#[cfg(test)]
const MOST: f32 = 0.15;
/// How much there is of the shapes of both sides, and then how hard each muscle works.
const NUMBERS: usize = 2 * SHAPES + 2 * MUSCLES;
/// The same as rows of the joints on the card.
pub(crate) const NUMBER_ROWS: usize = NUMBERS.div_ceil(8);
/// Words on the card for each place, see shoulders.glsl.
const WORDS: usize = 3 + 3 * SHAPES / 2;

#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct Head {
    form: [u8; 4],
    /// Of the manifest that it was made for, like the contact fields.
    seal: [u8; 32],
    stature: f32,
    spread: f32,
    /// How many corners his skin has.
    corners: u32,
    places: u32,
    /// The way of his right upper arm in the fitted pose.
    hangs: Vec3,
}

/// How much of each shape a shoulder has when its arm goes some way.
#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct Side {
    ways: [Vec3; WAYS],
    mix: [[f32; SHAPES]; WAYS],
}

/// What a corner of his skin does.
#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct Place {
    /// Counted from the first corner of his skin.
    corner: u32,
    /// The last one tells whether these joints hold it. Otherwise it only has muscles.
    joint: [u8; 4],
    weight: [u16; 2],
    /// How far it goes straight between its joints, up to 65535.
    sinks: u16,
    /// Whose shapes it has, 0 for the right arm.
    side: u8,
    _pad: u8,
    muscles: [u8; 2],
    _pad2: u16,
    /// How far each of them lifts it.
    far: [u16; 2],
    /// Where to, in 32767ths.
    way: [i16; 3],
    _pad3: i16,
    shapes: [[i16; 3]; SHAPES],
}

/// How the shoulders of one man go with his arms.
#[derive(Clone)]
pub(crate) struct Rule {
    hangs: Vec3,
    sides: [Side; 2],
}

pub(crate) struct Shoulders {
    pub rule: Rule,
    places: Vec<Place>,
    corners: u32,
}

/// What holds one place, how far it goes straight, and the number of its row.
pub(super) struct Held {
    pub corner: u32,
    pub own: Option<(Weights, f32)>,
    pub row: u32,
}

impl Shoulders {
    /// The file beside this manifest, if there is one.
    pub fn read(manifest: &Path, walk: &Walk) -> Result<Option<Self>> {
        let path = manifest.with_file_name(FILE);
        if !path.exists() {
            return Ok(None);
        }
        let seal = Sha256::digest(std::fs::read(manifest)?);
        let all = Self::parse(&std::fs::read(&path)?, walk, &seal);
        all.with_context(|| format!("reading {}", path.display()))
            .map(Some)
    }

    fn parse(raw: &[u8], walk: &Walk, seal: &[u8]) -> Result<Self> {
        const HEAD: usize = size_of::<Head>();
        const FROM: usize = HEAD + 2 * size_of::<Side>();
        ensure!(raw.len() >= FROM, "it ends too soon");
        let head: Head = bytemuck::pod_read_unaligned(&raw[..HEAD]);
        ensure!(
            head.form == *FORM
                && head.seal[..] == *seal
                && head.stature == walk.stature
                && head.spread == walk.spread(),
            "it was made for somebody else"
        );
        let count = head.places as usize;
        ensure!(
            raw.len() - FROM == count * size_of::<Place>(),
            "it has another length"
        );
        let sides: [Side; 2] = bytemuck::pod_read_unaligned(&raw[HEAD..FROM]);
        let places: Vec<Place> = (raw[FROM..].chunks_exact(size_of::<Place>()))
            .map(bytemuck::pod_read_unaligned)
            .collect();
        let known = |it: &Place| {
            it.corner < head.corners
                && it.joint.iter().all(|&j| usize::from(j) < JOINTS)
                && it.muscles.iter().all(|&m| usize::from(m) < 2 * MUSCLES)
                && it.side < 2
        };
        let numbers = |side: &Side| {
            let ways = side.ways.iter().all(|way| way.is_normalized());
            ways && side.mix.iter().flatten().all(|v| v.is_finite())
        };
        ensure!(
            head.hangs.is_normalized()
                && sides.iter().all(numbers)
                && places.iter().all(known)
                && places.is_sorted_by(|a, b| a.corner < b.corner),
            "it has numbers that cannot be"
        );
        Ok(Self {
            rule: Rule {
                hangs: head.hangs,
                sides,
            },
            places,
            corners: head.corners,
        })
    }

    /// Whether it was made for a skin of so many corners.
    pub fn fits(&self, corners: usize) -> bool {
        self.corners as usize == corners
    }

    pub(super) fn held(&self) -> impl Iterator<Item = Held> {
        self.places.iter().zip(1..).map(|(it, row)| Held {
            corner: it.corner,
            own: (it.joint[3] != 0).then(|| {
                let [a, b, c, _] = it.joint;
                let own = Weights {
                    joint: [a, b, c, 0],
                    weight: it.weight,
                };
                (own, f32::from(it.sinks) / 65535.)
            }),
            row,
        })
    }

    /// What the card has to know, one row after the other.
    pub fn words(&self) -> impl Iterator<Item = u32> {
        self.places.iter().flat_map(Place::words)
    }

    /// Where the place of this row goes from where its joints alone would take it, as
    /// they are turned in the fitted pose.
    #[cfg(test)]
    pub fn beyond(&self, row: u32, numbers: &[f32; NUMBERS]) -> Vec3 {
        let Some(it) = (row as usize).checked_sub(1).map(|i| &self.places[i]) else {
            return Vec3::ZERO;
        };
        let muscles = it.muscles.iter().zip(it.far);
        let thick: f32 = muscles
            .map(|(&m, far)| numbers[2 * SHAPES + usize::from(m)] * f32::from(far))
            .sum();
        let mut all = Vec3::from_array(it.way.map(|v| f32::from(v) / 32767.)) * thick;
        for (shape, share) in it
            .shapes
            .iter()
            .zip(&numbers[SHAPES * usize::from(it.side)..])
        {
            all += share * Vec3::from_array(shape.map(f32::from));
        }
        (STEP * all).clamp_length_max(MOST)
    }
}

impl Place {
    fn words(&self) -> [u32; WORDS] {
        let two = |[a, b]: [i16; 2]| u32::from(a as u16) | u32::from(b as u16) << 16;
        let [m, n] = self.muscles.map(u32::from);
        let mut all = [0; WORDS];
        all[0] = m | n << 8 | u32::from(self.side) << 16;
        all[1] = u32::from(self.far[0]) | u32::from(self.far[1]) << 16;
        all[2] = octahedral(Vec3::from_array(self.way.map(f32::from)));
        let (pairs, _) = self.shapes.as_chunks::<2>();
        for (to, [a, b]) in all[3..].chunks_mut(3).zip(pairs) {
            for (k, to) in to.iter_mut().enumerate() {
                *to = two([a[k], b[k]]);
            }
        }
        all
    }
}

/// The same as packNormal in packed.glsl.
fn octahedral(n: Vec3) -> u32 {
    let n = n / n.abs().element_sum().max(1e-9);
    let mut q = n.truncate();
    if n.z < 0. {
        q = (1. - glam::Vec2::new(q.y, q.x).abs()) * glam::Vec2::ONE.copysign(q);
    }
    let [a, b] = (q * 32767.).round().to_array().map(|v| v as i16 as u16);
    u32::from(a) | u32::from(b) << 16
}

impl Rule {
    /// How much there is of everything in this pose.
    pub fn numbers(&self, joints: &[Rigid]) -> [f32; NUMBERS] {
        let mut all = [0.; NUMBERS];
        let (shapes, muscles) = all.split_at_mut(2 * SHAPES);
        for (i, side) in self.sides.iter().enumerate() {
            let mirror = Vec3::ONE.with_x(if i == 1 { -1. } else { 1. });
            let [arm, forearm] = [ARM, FOREARM].map(|j| joints[limb(i) + j].rotation);
            let chest = joints[CHEST].rotation;
            let way = chest.conjugate() * (arm * (self.hangs * mirror)) * mirror;
            for (known, mix) in side.ways.iter().zip(&side.mix) {
                // Straight, not as an angle: that has a peak opposite to each way too, and
                // an arm swinging back is opposite to one held up.
                let far = way.distance(*known);
                for (to, share) in shapes[SHAPES * i..].iter_mut().zip(mix) {
                    *to += far * share;
                }
            }
            let bend = 2. * arm.dot(forearm).abs().min(1.).acos().to_degrees();
            for (m, does) in works(way, bend).into_iter().enumerate() {
                muscles[2 * m + i] = does.clamp(0., 1.);
            }
        }
        all
    }

    /// The same as rows behind the joints.
    pub fn rows(&self, joints: &[Rigid]) -> [[[f32; 4]; 2]; NUMBER_ROWS] {
        let mut rows = [[[0.; 4]; 2]; NUMBER_ROWS];
        let all = rows.as_flattened_mut().as_flattened_mut();
        all[..NUMBERS].copy_from_slice(&self.numbers(joints));
        rows
    }
}

/// How hard the muscles of a side work. `way`: where the upper arm points, as his chest
/// sees it. `bend`: of the elbow, in degrees.
fn works(way: Vec3, bend: f32) -> [f32; MUSCLES] {
    let up = ramp(20., 120., (-way.z).clamp(-1., 1.).acos().to_degrees());
    let ahead = -way.y / way.truncate().length().max(1e-6);
    let [ahead, back] = [ahead.max(0.), (-ahead).max(0.)];
    let folds = ((bend - 10.) / 115.).clamp(0., 1.);
    [
        0.55 * folds,             // biceps
        0.5 * folds,              // brachialis
        0.1 * (1. - folds),       // triceps
        up * (0.3 + 0.5 * ahead), // front of the shoulder
        0.55 * up,                // its side
        up * (0.35 + 0.6 * back), // its back
        0.35 * up * ahead,        // chest
        0.7 * up,                 // from the neck to the shoulder
        0.4 * up,                 // between the shoulder blades
        0.,                       // broad back
        0.5 * up,                 // on the shoulder blade
        0.8 * up,                 // ribs
        0.3 * folds,              // forearm, on the side of the thumb
        0.,                       // forearm, on the side of the palm
    ]
}

#[cfg(test)]
mod tests;
