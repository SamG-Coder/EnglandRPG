//! A fitted 8 mm contact field. Skin and garments are the only entry
//! surfaces. Interior layers can influence an existing crossing but can
//! never cause an injury by themselves or become visible in the renderer.
use super::{Blade, wound::Depths};
use crate::people::{Frame, JOINTS, Region, Walk, weights};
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
const ALL: u8 = SKIN | CLOTH | BONE | MUSCLE | ORGANS | VESSELS;

#[derive(Debug, Clone, Copy)]
pub(super) struct Hit {
    pub joint: usize,
    pub point: Vec3,
    /// Bind-space anchor for deformation-stable transfer to the surface.
    pub rest: Vec3,
    /// Bind-space point on the skin itself, under any clothing.
    pub entry: Vec3,
    pub along: f32,
    pub velocity: Vec3,
    pub fraction: f32,
    pub energy: f32,
    pub layers: u8,
    /// Bind-space blade axis and edge travel, both unit length.
    pub spine: Vec3,
    pub inward: Vec3,
    /// Metres below the skin, in total and by tissue.
    pub depth: f32,
    pub through: Depths,
}

impl Hit {
    pub fn cuts(self) -> bool {
        self.layers & SKIN != 0 && self.energy > 0.11
    }
    pub fn cloth(self) -> bool {
        self.layers & CLOTH != 0
    }
    pub fn hard_stop(self) -> bool {
        self.layers & BONE != 0
    }

    /// Metres of skin parted along the blade.
    pub fn opening(self) -> f32 {
        2. * (0.022 + 0.054 * self.energy)
    }

    /// Unitless tuning for the simulation, independent of page density.
    pub fn shock(self) -> f32 {
        let deep = self.layers & ORGANS != 0;
        let resistance = if self.hard_stop() { 0.18 } else { 0. };
        self.energy * (0.34 + resistance + if deep { 0.65 } else { 0. })
    }
    pub fn loss(self) -> f32 {
        if !self.cuts() {
            return 0.;
        }
        let mut factor = 0.19;
        if self.layers & MUSCLE != 0 {
            factor += 0.17;
        }
        if self.layers & VESSELS != 0 {
            factor += 0.43;
        }
        if self.layers & ORGANS != 0 {
            factor += 0.21;
        }
        factor * self.energy
    }
}

#[derive(Clone, Copy)]
struct Bounds {
    joint: usize,
    lo: Vec3,
    hi: Vec3,
}

impl Bounds {
    fn overlap(&self, lo: Vec3, hi: Vec3) -> bool {
        self.lo.cmple(hi).all() && self.hi.cmpge(lo).all()
    }

    /// Clip the blade in rest space. A parallel axis outside a slab is
    /// handled explicitly, including a sample on the face of a voxel.
    fn interval(&self, start: Vec3, delta: Vec3) -> Option<[f32; 2]> {
        let (mut near, mut far) = (0f32, 1f32);
        for i in 0..3 {
            if delta[i].abs() < 1e-7 {
                if start[i] < self.lo[i] || start[i] > self.hi[i] {
                    return None;
                }
            } else {
                let a = (self.lo[i] - start[i]) / delta[i];
                let b = (self.hi[i] - start[i]) / delta[i];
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
    // Low byte = layer mask, high byte = dominant joint. Only cells
    // covered by an actual mesh are assigned an owner.
    voxels: Box<[u16]>,
    bounds: Vec<Bounds>,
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
        Self::build(&bytes, walk)
    }

    fn build(bytes: &[u8], walk: &Walk) -> Result<Self> {
        let mut bounds = std::array::from_fn::<_, JOINTS, _>(|joint| Bounds {
            joint,
            lo: Vec3::INFINITY,
            hi: Vec3::NEG_INFINITY,
        });
        let mut voxels = vec![0; COUNT].into_boxed_slice();
        let mut seen = 0u8;
        for (i, &mask) in bytes.iter().enumerate() {
            if mask == 0 {
                continue;
            }
            seen |= mask;
            let p = centre(i);
            let j = weights(p, walk, Region::Body, None).dominant();
            let b = &mut bounds[j];
            b.lo = b.lo.min(p - STEP * 0.501);
            b.hi = b.hi.max(p + STEP * 0.501);
            voxels[i] = mask as u16 | ((j as u16) << 8);
        }
        ensure!(seen == ALL, "incomplete anatomy layers");
        Ok(Self {
            voxels,
            bounds: bounds.into_iter().filter(|b| b.lo.is_finite()).collect(),
        })
    }

    fn layer(&self, p: Vec3, joint: usize) -> u8 {
        let Some(i) = index(p) else { return 0 };
        let v = self.voxels[i];
        if usize::from(v >> 8) == joint {
            v as u8
        } else {
            0
        }
    }

    /// Relative sweep between two successive simulation poses. Neither
    /// the target nor the hilt is assumed to be stationary. Only the
    /// portion of the blade inside a moving joint box needs fine samples.
    pub fn sweep(
        &self,
        previous: (&Frame, Blade),
        current: (&Frame, Blade),
        dt: f32,
        effort: f32,
    ) -> Option<Hit> {
        if dt <= 0. {
            return None;
        }
        let (a, from) = previous;
        let (b, to) = current;
        let old_root = a.placement(false);
        let root = b.placement(false);
        let mut first: Option<Hit> = None;
        let mut brushed: Option<Hit> = None;
        for bound in &self.bounds {
            let joint = bound.joint;
            let old = old_root * a.joints[joint].matrix();
            let new = root * b.joints[joint].matrix();
            let s = from.local(old.inverse());
            let e = to.local(new.inverse());
            let pad = (s.edge.abs().max(e.edge.abs())) * 0.022;
            let lo = s.base.min(s.tip).min(e.base).min(e.tip) - pad;
            let hi = s.base.max(s.tip).max(e.base).max(e.tip) + pad;
            if !bound.overlap(lo, hi) {
                continue;
            }
            let distance = s.base.distance(e.base).max(s.tip.distance(e.tip))
                + 0.022 * s.edge.distance(e.edge);
            let steps = (distance / (STEP * 0.6)).ceil().clamp(1., 256.) as u32;
            'sweep: for t in 0..=steps {
                let fraction = t as f32 / steps as f32;
                if first.is_some_and(|hit| fraction >= hit.fraction) {
                    break;
                }
                let start = s.base.lerp(e.base, fraction);
                let delta = s.tip.lerp(e.tip, fraction) - start;
                let edge = s.edge.lerp(e.edge, fraction).normalize_or_zero();
                // Two tapered cutting edges and the central flat. The
                // shoulders of the blade sit inside the rounded guard.
                for side in [-1., 1., 0.] {
                    for ((a, wa), (b, wb)) in [
                        ((0.014, 0.0218), (0.885, 0.00745)),
                        ((0.885, 0.00745), (1., 0.00017)),
                    ] {
                        let line = start + delta * a + edge * (side * wa);
                        let span = delta * (b - a) + edge * (side * (wb - wa));
                        let Some([u, v]) = bound.interval(line, span) else {
                            continue;
                        };
                        let n = ((v - u) * span.length() / (STEP * 0.6)).ceil().max(1.) as u32;
                        for k in 0..=n {
                            let f = u + (v - u) * (k as f32 / n as f32);
                            let along = a + (b - a) * f;
                            let offset = side * (wa + (wb - wa) * f);
                            let p = line + span * f;
                            let layers = self.layer(p, joint);
                            if layers & (SKIN | CLOTH) == 0 {
                                continue;
                            }
                            let speed = (e.base.lerp(e.tip, along) - s.base.lerp(s.tip, along)
                                + (e.edge - s.edge) * offset)
                                / dt;
                            let edge_speed = speed.dot(edge).abs();
                            let power = (0.8 * edge_speed + 0.2 * speed.length()) / 11.;
                            if power < 0.09 {
                                continue;
                            }
                            let mut hit = Hit {
                                joint,
                                fraction,
                                rest: p,
                                entry: p,
                                along,
                                layers,
                                point: old
                                    .transform_point3(p)
                                    .lerp(new.transform_point3(p), fraction),
                                velocity: new.transform_vector3(speed),
                                energy: power.clamp(0., 1.18) * effort,
                                spine: delta.normalize_or(Vec3::Z),
                                inward: speed.normalize_or_zero(),
                                depth: 0.,
                                through: Depths::default(),
                            };
                            if layers & SKIN == 0 {
                                if brushed.is_none_or(|h| fraction < h.fraction) {
                                    brushed = Some(hit);
                                }
                                continue;
                            }
                            self.sample_path(&mut hit, p, speed);
                            first = Some(hit);
                            break 'sweep;
                        }
                    }
                }
            }
        }
        if let Some(mut hit) = first {
            if let Some(cloth) = brushed
                && cloth.fraction <= hit.fraction
                && cloth.point.distance(hit.point) < 0.095
            {
                hit.layers |= CLOTH;
                if cloth.joint == hit.joint {
                    hit.point = cloth.point;
                    hit.rest = cloth.rest;
                }
            }
            if hit.cloth() {
                hit.energy *= 0.92;
            }
            Some(hit)
        } else {
            // A loose sleeve can move clear of the arm. It can rustle,
            // but there is no tissue response without a skin crossing.
            brushed.map(|h| Hit { energy: 0., ..h })
        }
    }

    /// A sleeve may have been brushed during the preceding tick. Walk
    /// back only through this joint to anchor transfer on the outer layer.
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

    fn sample_path(&self, hit: &mut Hit, p: Vec3, speed: Vec3) {
        let depth = (hit.energy * hit.energy * 21.).ceil() as usize;
        let step = speed.normalize_or_zero() * (STEP * 0.5);
        for i in 1..=depth {
            if hit.hard_stop() {
                break;
            }
            let layers = self.layer(p + step * i as f32, hit.joint);
            hit.layers |= layers;
            hit.depth += STEP * 0.5;
            hit.through.add(layers, STEP * 0.5);
        }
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
        Anatomy::build(&bytes, walk).unwrap()
    }
}
