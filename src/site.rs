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
    }
}
