//! Two V01 surfaces made by tools/blender/arming_sword.py. Both owners
//! reference the same immutable vertex charts, each with its own transform.
use super::{Capacity, Kind, Part, Scene, Vertex, map_address, map_entries};
use crate::nvidia::layers::Layer;
use anyhow::{Context, Result, ensure};
use bytemuck::Zeroable;
use glam::{Vec3, Vec4};
use std::io::Read;

pub(super) fn reserve(capacity: &mut Capacity) {
    capacity.vertices += 24_000;
    capacity.indices += 3 * 84_000;
    capacity.map_words += 256 * 1024;
}

fn words(reader: &mut &[u8]) -> Result<[usize; 2]> {
    let mut raw = [0; 8];
    reader.read_exact(&mut raw)?;
    Ok([
        u32::from_le_bytes(raw[..4].try_into()?) as usize,
        u32::from_le_bytes(raw[4..].try_into()?) as usize,
    ])
}

pub(super) fn append(scene: &mut Scene) -> Result<()> {
    ensure!(
        scene.actors.len() >= super::FIGHTERS,
        "combat requires two animated fittings"
    );
    let asset = std::fs::read("fixtures/arms/IX13.bin")
        .context("load the English sword from the project folder")?;
    let mut reader = asset.strip_prefix(b"SW01").context("wrong sword version")?;
    for (layer, expected) in [(Layer::Metal, [128, 512]), (Layer::Leather, [128, 128])] {
        let [w, h] = words(&mut reader)?;
        ensure!([w, h] == expected, "unexpected sword chart");
        let offset = scene.maps.len().next_multiple_of(16);
        scene.maps.resize(offset + 2 + w * h * 3, 0);
        let chart = &mut scene.maps[offset..];
        chart[..2].copy_from_slice(&[w as u32, h as u32]);
        reader.read_exact(bytemuck::cast_slice_mut(&mut chart[2..]))?;
        map_entries(chart)?;
        let [count, faces] = words(&mut reader)?;
        ensure!(
            (3..=9600).contains(&count) && (1..=18000).contains(&faces),
            "invalid sword dimensions"
        );
        let start = scene.vertices.len();
        scene.vertices.resize(start + count, Vertex::zeroed());
        reader.read_exact(bytemuck::cast_slice_mut(&mut scene.vertices[start..]))?;
        let address = map_address(offset)?;
        for v in &mut scene.vertices[start..] {
            ensure!(
                v.position.truncate().length() < 0.75 && v.uv.z == -1.,
                "invalid blade"
            );
            v.uv.z = address;
        }
        let mut indices = vec![0u32; faces * 3];
        reader.read_exact(bytemuck::cast_slice_mut(&mut indices))?;
        for id in &mut indices {
            ensure!((*id as usize) < count, "bad sword index");
            *id += start as u32;
        }
        for actor in 0..super::FIGHTERS {
            let name = format!("Sword | {actor} | {}", layer.name());
            let mut part = Part::new(&name, scene.indices.len() / 3, faces, Kind::Equipment);
            part.actor = actor;
            part.layer = Some(layer);
            scene.parts.push(part);
            scene.indices.extend_from_slice(&indices);
        }
    }
    ensure!(reader.is_empty(), "trailing sword payload");
    // Independent, ray-visible droplets have tiny static BLASes. Only
    // their transforms change. No vertex refits or emitter light sources.
    for slot in 0..crate::combat::DROPS {
        droplet(scene, slot);
    }
    if !scene.wind.is_empty() {
        scene.wind.resize(scene.vertices.len(), 0);
    }
    Ok(())
}

/// A ball of one millimetre radius. The fight gives every drop its size.
fn droplet(scene: &mut Scene, slot: usize) {
    use std::f32::consts::{PI, TAU};
    const ROWS: u32 = 7;
    const M: u32 = 12;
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
                let a = base + (i - 1) * M + j;
                let b = base + (i - 1) * M + (j + 1) % M;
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
