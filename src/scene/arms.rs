//! The swords of those who can fight. Each is one part of steel and one for
//! the grip for every one of them. All use the same vertices and charts, each
//! with its own transform.
use super::{
    Capacity, FIGHTERS, Kind, Part, Scene, Vertex, map_address,
    objects::{self, Surface},
    resident,
};
use crate::{
    combat::{DROPS, Make},
    nvidia::layers::Layer,
};
use anyhow::{Result, ensure};
use glam::{Vec3, Vec4};

/// The swords that a scene will need, read and counted before it is loaded.
pub(super) struct Rack(Vec<(&'static Make, Vec<Surface>)>);

impl Rack {
    /// Every fight has the first. Where they can be changed it has them all.
    /// So many `men` can have one in their hands.
    pub fn open(all: bool, men: usize, capacity: &mut Capacity) -> Result<Self> {
        let makes = Make::all();
        let makes = if all { makes } else { &makes[..1] };
        let mut rack = Vec::with_capacity(makes.len());
        for make in makes {
            let surfaces = objects::open(&make.file())?;
            let layers: Vec<_> = surfaces.iter().map(|it| it.layer).collect();
            ensure!(
                matches!(layers[..], [Layer::Metal, Layer::Leather | Layer::Wood]),
                "the sword {} is not of steel with a grip",
                make.id
            );
            for it in &surfaces {
                capacity.vertices += it.vertices.len();
                capacity.indices += it.indices.len() * men;
                capacity.map_words = capacity.map_words.next_multiple_of(16) + it.chart.len();
            }
            rack.push((make, surfaces));
        }
        capacity.vertices += DROPS * (ROWS + 1) * AROUND;
        capacity.indices += DROPS * 6 * (ROWS - 1) * AROUND;
        Ok(Self(rack))
    }

    pub fn append(self, scene: &mut Scene) -> Result<()> {
        ensure!(
            scene.actors.len() >= FIGHTERS,
            "combat requires two animated fittings"
        );
        let men = scene.actors.iter().enumerate().filter(|a| a.1.flesh);
        let men: Vec<usize> = men.map(|a| a.0).collect();
        for (make, surfaces) in self.0 {
            for mut it in surfaces {
                let address = resident::place(&mut scene.maps, &it.chart)?;
                let start = scene.vertices.len() as u32;
                for v in &mut it.vertices {
                    v.uv.z = map_address(address)?;
                }
                it.indices.iter_mut().for_each(|i| *i += start);
                scene.vertices.append(&mut it.vertices);
                for &actor in &men {
                    let name = format!("Sword | {actor} | {} | {}", make.id, it.layer.name());
                    let first = scene.indices.len() / 3;
                    let mut part = Part::new(&name, first, it.indices.len() / 3, Kind::Equipment);
                    part.actor = actor;
                    part.layer = Some(it.layer);
                    scene.parts.push(part);
                    scene.indices.extend_from_slice(&it.indices);
                }
            }
        }
        // Independent, ray-visible droplets have tiny static BLASes. Only
        // their transforms change. No vertex refits or emitter light sources.
        for slot in 0..DROPS {
            droplet(scene, slot);
        }
        if !scene.wind.is_empty() {
            scene.wind.resize(scene.vertices.len(), 0);
        }
        Ok(())
    }
}

/// Rows and corners of a droplet.
const ROWS: usize = 7;
const AROUND: usize = 12;

/// A ball of one millimetre radius. The fight gives every drop its size.
fn droplet(scene: &mut Scene, slot: usize) {
    use std::f32::consts::{PI, TAU};
    const M: u32 = AROUND as u32;
    let base = scene.vertices.len() as u32;
    let first = scene.indices.len() / 3;
    for i in 0..=ROWS {
        let (sin, cos) = (PI * i as f32 / ROWS as f32).sin_cos();
        for j in 0..M {
            let (y, x) = (TAU * j as f32 / M as f32).sin_cos();
            let n = Vec3::new(x * sin, y * sin, cos);
            scene.vertices.push(Vertex {
                position: (0.001 * n).extend(0.13),
                normal: n.extend(0.03),
                // A few millimetres of blood let almost only red through.
                color: Vec4::new(0.066, 0.0026, 0.003, 0.),
                uv: Vec4::new(0., 0., -1., 0.),
            });
            if i > 0 {
                let a = base + (i as u32 - 1) * M + j;
                let b = base + (i as u32 - 1) * M + (j + 1) % M;
                if i != 1 {
                    scene.indices.extend([a, a + M, b]);
                }
                if i != ROWS {
                    scene.indices.extend([b, a + M, b + M]);
                }
            }
        }
    }
    let mut part = Part::new(
        "Airborne drop",
        first,
        scene.indices.len() / 3 - first,
        Kind::Droplet,
    );
    part.actor = slot;
    part.layer = Some(Layer::Other);
    scene.parts.push(part);
}
