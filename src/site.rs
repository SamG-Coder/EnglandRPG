//! A walkable outdoor export. Coordinates are local metres, east/north/up.
//! Only site-scale metadata is stored here. Mesh and material payloads keep
//! the same layout used for the Blender and TreeGen inspections.
use crate::{
    scene::{Scene, map_address},
    tree,
};
use anyhow::{Context, Result, ensure};
use glam::{Mat4, Quat, Vec2, Vec3};
use serde::Deserialize;
use std::path::Path;

// Limit each buffer independently. The vertex buffer must stay within
// a signed 2 GiB storage range, even with all planted meshes loaded.
pub const VERTEX_BUDGET: usize = 24_000_000;
pub const TRIANGLE_BUDGET: usize = 40_000_000;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Site {
    pub lower: [f32; 2],
    pub pitch: f32,
    pub shape: [usize; 2],
    pub height_mm: Vec<i32>,
    pub barriers: Vec<[f32; 4]>,
    #[serde(default)]
    pub plants: Vec<Plant>,
    #[serde(default)]
    pub fires: Vec<[f32; 4]>,
    #[serde(default)]
    pub interiors: Vec<Interior>,
}

/// The exposure control follows the eye across a doorway. Opening rectangles
/// offer path proposals only. They never emit light or bypass occlusion.
#[derive(Clone, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Interior {
    pub center: [f32; 3],
    pub half: [f32; 3],
    pub angle: f32,
    pub stops: f32,
    /// Further eye adaptation towards the darker left and right bays.
    #[serde(default)]
    pub ends: [f32; 2],
    /// Midpoint xyz, horizontal half edge xy, vertical half extent.
    #[serde(default)]
    pub openings: Vec<[f32; 6]>,
}

impl Interior {
    pub fn margin(&self, eye: Vec3) -> f32 {
        let q = Quat::from_rotation_z(-self.angle) * (eye - Vec3::from(self.center));
        (Vec3::from(self.half) - q.abs()).min_element()
    }

    pub fn adjustment(&self, eye: Vec3) -> f32 {
        let t = (0.5 + self.margin(eye) / 1.64).clamp(0., 1.);
        let x = (eye - Vec3::from(self.center)).dot(Quat::from_rotation_z(self.angle) * Vec3::X)
            / self.half[0];
        let falloff = (x.abs() * 1.37).min(1.);
        let extra = self.ends[(x > 0.) as usize] * falloff * falloff * (3. - 2. * falloff);
        (self.stops + extra) * t * t * (3. - 2. * t)
    }

    pub fn apertures(&self, out: &mut [glam::Vec4; 20]) -> usize {
        for (&[x, y, z, dx, dy, h], pair) in self.openings.iter().zip(out.chunks_exact_mut(2)) {
            let width = dx.hypot(dy);
            pair[0] = glam::Vec4::new(x, y, z, h);
            pair[1] = glam::Vec4::new(dx, dy, width.recip(), 4. * width * h);
        }
        self.openings.len()
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Plant {
    pub species: String,
    pub root: [f32; 3],
    pub angle: f32,
    pub scale: f32,
}

impl Site {
    pub fn upper(&self) -> Vec2 {
        Vec2::from(self.lower)
            + self.pitch * Vec2::new((self.shape[0] - 1) as f32, (self.shape[1] - 1) as f32)
    }

    fn validate(&self) -> Result<()> {
        let [w, h] = self.shape;
        ensure!(
            self.fires.len() <= 8
                && self.fires.iter().all(|f| {
                    f.iter().all(|v| v.is_finite() && v.abs() < 10000.)
                        && (0.0..=50.).contains(&f[3])
                }),
            "invalid hearth source"
        );
        ensure!(
            self.interiors.len() <= 128
                && self.interiors.iter().all(|r| {
                    Vec3::from(r.center).is_finite()
                        && r.angle.is_finite()
                        && (0.0..=10.).contains(&r.stops)
                        && r.ends.iter().all(|v| (0.0..=10. - r.stops).contains(v))
                        && r.half.iter().all(|v| (0.01..=100.).contains(v))
                        && r.openings.len() <= 10
                        && r.openings.iter().all(|v| {
                            v.iter().all(|s| s.is_finite() && s.abs() <= 10000.)
                                && (0.01..=50.).contains(&v[3].hypot(v[4]))
                                && (0.01..=50.).contains(&v[5])
                        })
                }),
            "invalid interior exposure volume"
        );
        ensure!(
            (2..=4096).contains(&w)
                && (2..=4096).contains(&h)
                && self.height_mm.len() == w * h
                && self.height_mm.iter().all(|n| n.unsigned_abs() < 500_000)
                && (0.025..=2.0).contains(&self.pitch)
                && Vec2::from(self.lower).is_finite()
                && self.upper().is_finite()
                && self.plants.len() <= 96,
            "invalid outdoor height field"
        );
        ensure!(
            self.barriers.len() <= 16384
                && self
                    .barriers
                    .iter()
                    .all(|b| b.iter().all(|v| v.is_finite()) && b[0] <= b[2] && b[1] <= b[3]),
            "invalid outdoor collision geometry"
        );
        for p in &self.plants {
            ensure!(
                !p.species.is_empty()
                    && p.species.len() <= 64
                    && p.species
                        .bytes()
                        .all(|b| b.is_ascii_alphanumeric() || b == b'-')
                    && Vec3::from(p.root).is_finite()
                    && p.angle.is_finite()
                    && (0.25..=3.).contains(&p.scale),
                "invalid TreeGen planting record"
            );
        }
        Ok(())
    }

    pub fn place(&self, scene: &mut Scene, mesh: &Path) -> Result<()> {
        self.validate()?;
        let directory = mesh.parent().context("missing site folder")?.join("trees");
        let mut offsets = std::collections::BTreeMap::new();
        for p in &self.plants {
            let name = directory.join(format!("{}.treegen", p.species));
            let mut source = tree::load(&name)
                .with_context(|| format!("opening planted tree {}", name.display()))?;
            ensure!(
                scene.vertices.len() + source.vertices.len() <= VERTEX_BUDGET
                    && (scene.indices.len() + source.indices.len()) / 3 <= TRIANGLE_BUDGET,
                "site exceeds native geometry budget"
            );
            // Keep foliage in the local rest frame for the wind solver.
            // Apply size to the mesh so every instance transform stays rigid.
            let placement =
                Mat4::from_rotation_translation(Quat::from_rotation_z(p.angle), p.root.into());
            let addresses = *offsets.entry(&p.species).or_insert_with(|| {
                if scene.maps == [0] {
                    scene.maps.clear();
                }
                // TGE1 has a bark and a leaf record. Pad both, even on a
                // very large site where only every eighth word is exact.
                let split = 2 + 3 * source.maps[0] as usize * source.maps[1] as usize;
                [&source.maps[..split], &source.maps[split..]].map(|plane| {
                    let first = scene.maps.len().next_multiple_of(16);
                    scene.maps.resize(first, 0);
                    scene.maps.extend_from_slice(plane);
                    first
                })
            });
            ensure!(
                scene.maps.len() <= 128 * 1024 * 1024,
                "excessive site textures"
            );
            for v in &mut source.vertices {
                v.position = (v.position.truncate() * p.scale).extend(v.position.w);
                v.uv.z = map_address(addresses[usize::from(v.uv.z > 0.)])?;
            }
            let base = scene.vertices.len() as u32;
            for part in &mut source.parts {
                part.placement = placement;
                part.first += (scene.indices.len() / 3) as u32;
            }
            scene.wind.resize(scene.vertices.len(), 0);
            scene.wind.append(&mut source.wind);
            scene.vertices.append(&mut source.vertices);
            scene
                .indices
                .extend(source.indices.into_iter().map(|id| id + base));
            scene.parts.append(&mut source.parts);
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reject_invalid_plant_and_ragged_ground() {
        let mut s = Site {
            lower: [-7.0, -3.0],
            pitch: 0.25,
            shape: [3, 2],
            height_mm: vec![0; 6],
            barriers: vec![[-5.0, 7.5, -3.0, 8.0]],
            plants: vec![],
            fires: vec![],
            interiors: vec![],
        };
        assert!(s.validate().is_ok());
        assert_eq!(s.upper(), Vec2::new(-6.5, -2.75));
        s.height_mm.pop();
        assert!(s.validate().is_err());
        s.height_mm.push(1);
        s.plants.push(Plant {
            species: "../unexpected".into(),
            root: [0.; 3],
            angle: 1.2,
            scale: 1.,
        });
        assert!(s.validate().is_err());
        s.plants[0].species = "elder-1".into();
        assert!(s.validate().is_ok());
        s.fires = vec![[0., 1., 2., 1.]; 9];
        assert!(s.validate().is_err());
        s.fires.clear();
        s.interiors.push(Interior {
            center: [0.; 3],
            half: [2.; 3],
            angle: 0.,
            stops: 2.,
            ends: [0.; 2],
            openings: vec![[0., -1., 2., 0.3, 0.4, 0.7]],
        });
        assert!(s.validate().is_ok());
        let mut out = [glam::Vec4::ZERO; 20];
        assert_eq!(s.interiors[0].apertures(&mut out), 1);
        assert_eq!(out[0].w, 0.7);
        assert_eq!(out[1].z, 2.);
        assert_eq!(out[1].w, 1.4);
        s.interiors[0]
            .openings
            .resize(11, [0., -1., 2., 0.3, 0.4, 0.7]);
        assert!(s.validate().is_err());
        s.interiors[0].openings = vec![[0., 0., 1., 0., 0., 1.]];
        assert!(s.validate().is_err());
    }

    #[test]
    fn exposure_tracks_an_oblique_door_and_fades_outside() {
        let zone = Interior {
            center: [1., 0., 1.],
            half: [4., 2., 1.8],
            angle: std::f32::consts::FRAC_PI_2,
            stops: 3.,
            ends: [2., 1.],
            openings: vec![],
        };
        let at = |x| zone.adjustment(Vec3::new(x, 0., 1.));
        assert_eq!(at(1.), 3.);
        assert!((at(3.) - 1.5).abs() < 1e-5);
        assert!(at(3.25) < at(3.));
        assert_eq!(at(4.), 0.);
        assert_eq!(zone.adjustment(Vec3::new(1., -3., 1.)), 5.);
        assert_eq!(zone.adjustment(Vec3::new(1., 3., 1.)), 4.);
    }
}
