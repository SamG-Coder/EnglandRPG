//! A fitted 8 mm contact field of solid tissue in the bind pose. An edge
//! leaves its cells cut, so a second blow in the same place goes deeper.
//! Nothing here is drawn.
mod solid;

use super::wound::{Depths, Hit};
use crate::people::{JOINTS, Region, Walk, weights};
use anyhow::{Context, Result, ensure};
use glam::Vec3;
use sha2::{Digest, Sha256};
use std::{fs::File, io::Read, path::Path};

const STEP: f32 = 0.008;
const SIZE: [usize; 3] = [128, 80, 256];
const COUNT: usize = SIZE[0] * SIZE[1] * SIZE[2];
const ORIGIN: Vec3 = Vec3::new(-64., -40., -6.);
pub(super) const SKIN: u8 = 1;
pub(super) const CLOTH: u8 = 2;
pub(super) const BONE: u8 = 4;
pub(super) const MUSCLE: u8 = 8;
pub(super) const ORGANS: u8 = 16;
pub(super) const VESSELS: u8 = 32;
/// Soft tissue between the skin and everything named above.
pub(super) const FLESH: u8 = 64;
/// An edge has already passed through this cell.
pub(super) const CUT: u8 = 128;
const ALL: u8 = SKIN | CLOTH | BONE | MUSCLE | ORGANS | VESSELS;

/// The box round every cell that one joint carries.
#[derive(Clone, Copy)]
pub(super) struct Bounds {
    pub joint: usize,
    lo: Vec3,
    hi: Vec3,
}

impl Bounds {
    pub fn overlap(&self, lo: Vec3, hi: Vec3) -> bool {
        self.lo.cmple(hi).all() && self.hi.cmpge(lo).all()
    }

    /// Clip a line in rest space, `pad` metres clear of the box. An axis
    /// parallel to a face is handled explicitly.
    pub fn interval(&self, start: Vec3, delta: Vec3, pad: f32) -> Option<[f32; 2]> {
        let (lo, hi) = (self.lo - pad, self.hi + pad);
        let (mut near, mut far) = (0f32, 1f32);
        for i in 0..3 {
            if delta[i].abs() < 1e-7 {
                if start[i] < lo[i] || start[i] > hi[i] {
                    return None;
                }
            } else {
                let a = (lo[i] - start[i]) / delta[i];
                let b = (hi[i] - start[i]) / delta[i];
                near = near.max(a.min(b));
                far = far.min(a.max(b));
                if near > far {
                    return None;
                }
            }
        }
        Some([near, far])
    }
}

pub(super) struct Anatomy {
    // Low byte = layer mask, high byte = dominant joint.
    voxels: Box<[u16]>,
    bounds: Vec<Bounds>,
    opened: Vec<u32>,
}

fn centre(i: usize) -> Vec3 {
    let x = i % SIZE[0];
    let row = i / SIZE[0];
    let y = row % SIZE[1];
    let z = row / SIZE[1];
    (Vec3::new(x as f32, y as f32, z as f32) + ORIGIN + 0.5) * STEP
}

fn index(p: Vec3) -> Option<usize> {
    let [x, y, z] = (p / STEP - ORIGIN)
        .floor()
        .as_ivec3()
        .to_array()
        .map(|v| v as usize);
    if x < SIZE[0] && y < SIZE[1] && z < SIZE[2] {
        Some((z * SIZE[1] + y) * SIZE[0] + x)
    } else {
        None
    }
}

impl Anatomy {
    pub fn load(manifest: &Path, walk: &Walk) -> Result<Self> {
        let path = manifest.with_file_name("anatomy.hga");
        let mut reader = File::open(&path).with_context(|| {
            format!(
                "missing {} (run tools/combat/anatomy.py for this outfit)",
                path.display()
            )
        })?;
        ensure!(
            reader.metadata()?.len() == COUNT as u64 + 44,
            "incorrect anatomy size"
        );
        let mut header = [0; 44];
        reader.read_exact(&mut header)?;
        let mut hash = Sha256::new();
        std::io::copy(&mut File::open(manifest)?.take(65537), &mut hash)?;
        ensure!(
            &header[..4] == b"HGA1"
                && header[4..36] == hash.finalize()[..]
                && header[36..40] == walk.stature.to_le_bytes()
                && header[40..] == walk.spread().to_le_bytes(),
            "anatomy does not match the fitted character and wardrobe"
        );
        let mut bytes = vec![0; COUNT];
        reader.read_exact(&mut bytes)?;
        Self::build(bytes, walk)
    }

    fn build(mut bytes: Vec<u8>, walk: &Walk) -> Result<Self> {
        ensure!(
            bytes.iter().fold(0, |all, mask| all | mask) == ALL,
            "incomplete anatomy layers"
        );
        solid::fill(&mut bytes);
        let mut bounds = std::array::from_fn::<_, JOINTS, _>(|joint| Bounds {
            joint,
            lo: Vec3::INFINITY,
            hi: Vec3::NEG_INFINITY,
        });
        let mut voxels = vec![0; COUNT].into_boxed_slice();
        for (i, &mask) in bytes.iter().enumerate() {
            if mask == 0 {
                continue;
            }
            let p = centre(i);
            let j = weights(p, walk, Region::Body, None).dominant();
            let b = &mut bounds[j];
            b.lo = b.lo.min(p - STEP * 0.501);
            b.hi = b.hi.max(p + STEP * 0.501);
            voxels[i] = mask as u16 | ((j as u16) << 8);
        }
        Ok(Self {
            voxels,
            bounds: bounds.into_iter().filter(|b| b.lo.is_finite()).collect(),
            opened: Vec::new(),
        })
    }

    /// The cell at a bind-space point, if this joint carries it.
    #[inline]
    pub fn cell(&self, p: Vec3, joint: usize) -> Option<(usize, u8)> {
        let i = index(p)?;
        let v = self.voxels[i];
        (v as u8 != 0 && usize::from(v >> 8) == joint).then_some((i, v as u8))
    }

    fn layer(&self, p: Vec3, joint: usize) -> u8 {
        self.cell(p, joint).map_or(0, |c| c.1)
    }

    /// Which way is out of the body here, from the solid cells around.
    pub fn outward(&self, p: Vec3) -> Vec3 {
        let mut sum = Vec3::ZERO;
        for i in 0..125 {
            let d = Vec3::new((i % 5) as f32, (i / 5 % 5) as f32, (i / 25) as f32) - 2.;
            let filled = index(p + d * STEP).is_some_and(|i| self.voxels[i] as u8 & !CLOTH != 0);
            if filled {
                sum -= d.normalize_or_zero();
            }
        }
        sum.normalize_or_zero()
    }

    pub fn bounds(&self) -> &[Bounds] {
        &self.bounds
    }

    /// An edge has gone through this cell and left nothing to resist it.
    pub fn part(&mut self, cell: usize) {
        if self.voxels[cell] & CUT as u16 == 0 {
            self.voxels[cell] |= CUT as u16;
            self.opened.push(cell as u32);
        }
    }

    pub fn heal(&mut self) {
        for i in self.opened.drain(..) {
            self.voxels[i as usize] &= !(CUT as u16);
        }
    }

    /// A sleeve may have been brushed before the skin was. Walk back only
    /// through this joint to anchor transfer on the outer layer.
    pub fn clothing(&self, hit: Hit, local_velocity: Vec3) -> Vec3 {
        let mut surface = hit.rest;
        let backwards = -local_velocity.normalize_or_zero() * (STEP * 0.5);
        for j in 1..=19 {
            let p = hit.rest + backwards * j as f32;
            if self.layer(p, hit.joint) & CLOTH != 0 {
                surface = p;
            }
        }
        surface
    }

    /// Square metres of each tissue across a limb at one height, whole and
    /// parted. Limbs hang nearly upright in the bind pose. A slanting cut
    /// counts by its shadow on the section.
    pub fn section(&self, z: f32, joints: &[usize]) -> [Depths; 2] {
        const SPREAD: isize = 6;
        let level =
            ((z / STEP - ORIGIN.z).floor() as isize).clamp(SPREAD, SIZE[2] as isize - 1 - SPREAD);
        let (mut whole, mut parted) = (Depths::default(), Depths::default());
        let slice = SIZE[0] * SIZE[1];
        let own = |v: u16| v as u8 != 0 && joints.contains(&usize::from(v >> 8));
        for i in 0..slice {
            let here = self.voxels[level as usize * slice + i];
            if !own(here) {
                continue;
            }
            let layers = here as u8 & !CLOTH;
            whole.add(layers, STEP * STEP);
            if (-SPREAD..=SPREAD).any(|d| {
                let v = self.voxels[(level + d) as usize * slice + i];
                own(v) && v as u8 & CUT != 0
            }) {
                parted.add(layers, STEP * STEP);
            }
        }
        [whole, parted]
    }

    /// Whether uncut tissue still joins these two sets of joints, moving
    /// only through cells carried by the limb between them.
    pub fn joined(&self, from: &[usize], limb: &[usize], to: &[usize]) -> bool {
        let solid = |v: u16| v as u8 & CUT == 0 && v as u8 & !CLOTH != 0;
        let (mut seen, mut stack) = (std::collections::HashSet::new(), Vec::new());
        for (i, &v) in self.voxels.iter().enumerate() {
            if solid(v) && from.contains(&usize::from(v >> 8)) {
                seen.insert(i);
                stack.push(i);
            }
        }
        while let Some(i) = stack.pop() {
            let (x, y, z) = (i % SIZE[0], i / SIZE[0] % SIZE[1], i / (SIZE[0] * SIZE[1]));
            for (inside, n) in [
                (x > 0, i.wrapping_sub(1)),
                (x + 1 < SIZE[0], i + 1),
                (y > 0, i.wrapping_sub(SIZE[0])),
                (y + 1 < SIZE[1], i + SIZE[0]),
                (z > 0, i.wrapping_sub(SIZE[0] * SIZE[1])),
                (z + 1 < SIZE[2], i + SIZE[0] * SIZE[1]),
            ] {
                if !inside || !solid(self.voxels[n]) {
                    continue;
                }
                let joint = usize::from(self.voxels[n] >> 8);
                if to.contains(&joint) {
                    return true;
                }
                if (limb.contains(&joint) || from.contains(&joint)) && seen.insert(n) {
                    stack.push(n);
                }
            }
        }
        false
    }
}

#[cfg(test)]
pub(super) mod tests {
    use super::*;

    /// Shells for a level walker, from the same rounded limbs as the fall:
    /// one garment, skin, muscle, a vessel beside each bone, and organs.
    pub(crate) fn mannequin(walk: &Walk) -> Anatomy {
        let h = walk.stature;
        let spine = [
            (0.876 + 0.696 * h, 0.146),
            (1.015 + 0.74 * h, 0.144),
            (1.274 + 0.86 * h, 0.147),
            (1.447 + 0.956 * h, 0.06),
            (1.605 + h, 0.095),
        ]
        .map(|(z, r)| (Vec3::Z * z, r));
        let mut rods: Vec<_> = spine.windows(2).map(|w| (w[0], w[1])).collect();
        for side in [-1., 1.] {
            let at = |x: f32, y: f32, z: f32, r: f32| (Vec3::new(x * side, y, z), r);
            for limb in [
                [
                    at(0.204, 0.019, 1.409 + 0.956 * h, 0.061),
                    at(0.220, 0.016, 1.111 + 0.674 * h, 0.046),
                    at(0.246, -0.041, 0.854 + 0.478 * h, 0.031),
                    at(0.235, -0.040, 0.758 + 0.478 * h, 0.033),
                ],
                [
                    at(0.087, 0.004, 0.876 + 0.696 * h, 0.09),
                    at(0.086, -0.015, 0.482 + 0.414 * h, 0.055),
                    at(0.087, 0.006, 0.069, 0.043),
                    at(0.087, -0.140, 0.044, 0.036),
                ],
            ] {
                rods.extend(limb.windows(2).map(|w| (w[0], w[1])));
            }
        }
        let mut bytes = vec![0; COUNT];
        for (i, byte) in bytes.iter_mut().enumerate() {
            let p = centre(i);
            // Distance to the axis and depth below the skin of the nearest rod.
            let (axis, depth, trunk) = rods
                .iter()
                .enumerate()
                .map(|(k, &((a, ra), (b, rb)))| {
                    let t = ((p - a).dot(b - a) / a.distance_squared(b)).clamp(0., 1.);
                    let d = p.distance(a.lerp(b, t));
                    (d, ra + (rb - ra) * t - d, k < 2)
                })
                .max_by(|a, b| a.1.total_cmp(&b.1))
                .unwrap();
            for (inside, layer) in [
                ((-0.013..-0.004).contains(&depth), CLOTH),
                ((-0.004..0.006).contains(&depth), SKIN),
                (depth >= 0.006 && axis > 0.016, MUSCLE),
                (depth > 0. && (0.016..0.024).contains(&axis), VESSELS),
                (depth > 0. && axis <= 0.016, BONE),
                (trunk && depth > 0.045, ORGANS),
            ] {
                if inside {
                    *byte |= layer;
                }
            }
        }
        Anatomy::build(bytes, walk).unwrap()
    }
}
