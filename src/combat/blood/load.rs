//! Read the skin and garments of a fitted resident once, away from the
//! drawing thread. Skin is read whole, including the parts under clothing
//! that the renderer leaves out, because blood runs there too.
use super::sheet::{Mesh, Sheet};
use crate::{combat::Make, people::JOINTS, scene::objects};
use anyhow::{Context, Result, ensure};
use glam::{Vec2, Vec3};
use std::{
    fs::File,
    io::{Read, Seek, SeekFrom},
    path::Path,
};

/// Voxel edge in metres for skin and steel.
const FINE: f32 = 0.00125;
const VERTEX: usize = 64;

/// Hand over `count` records of `N` bytes, read a few thousand at a time.
fn records<const N: usize>(
    file: &mut File,
    count: usize,
    mut each: impl FnMut(&[u8; N]),
) -> Result<()> {
    let mut buffer = vec![0u8; N * count.min(8192)];
    let mut left = count;
    while left > 0 {
        let part = &mut buffer[..N * left.min(8192)];
        file.read_exact(part)?;
        for record in part.as_chunks::<N>().0 {
            each(record);
        }
        left -= part.len() / N;
    }
    Ok(())
}

fn word(record: &[u8], i: usize) -> [u8; 4] {
    record[4 * i..][..4].try_into().unwrap()
}

fn read(path: &Path, vertices: usize, count: usize, woven: bool) -> Result<Mesh> {
    let mut file = File::open(path).with_context(|| format!("opening {}", path.display()))?;
    file.seek(SeekFrom::Start((vertices * VERTEX) as u64))?;
    let mut faces: Vec<[u32; 3]> = Vec::with_capacity(count);
    let mut last = 0;
    records::<12>(&mut file, count, |r| {
        let face = std::array::from_fn(|i| u32::from_le_bytes(word(r, i)));
        last = face.iter().fold(last, |a: u32, &b| a.max(b));
        faces.push(face);
    })?;
    let used = if count == 0 { 0 } else { last as usize + 1 };
    ensure!(used <= vertices, "index outside {}", path.display());
    let mut mesh = Mesh {
        points: Vec::with_capacity(used),
        threads: Vec::with_capacity(if woven { used } else { 0 }),
        faces,
    };
    file.seek(SeekFrom::Start(0))?;
    records::<VERTEX>(&mut file, used, |r| {
        let f = |i: usize| f32::from_le_bytes(word(r, i));
        mesh.points.push(Vec3::new(f(0), f(1), f(2)));
        if woven {
            mesh.threads.push(Vec2::new(f(12), f(13)));
        }
    })?;
    Ok(mesh)
}

/// Skin, linen, wool and leather of one man, in that order.
pub(super) fn resident(manifest: &Path) -> Result<[Sheet; 4]> {
    let text = std::fs::read(manifest).context("reading the resident for blood")?;
    let m: serde_json::Value = serde_json::from_slice(&text)?;
    let mut meshes: [Vec<Mesh>; 4] = Default::default();
    let number = |v: &serde_json::Value| v.as_u64().context("resident counts").map(|n| n as usize);
    for item in m["items"].as_array().context("resident items")? {
        // Nobody sees a drop on somebody who is that far away.
        if item["far"] == true {
            continue;
        }
        let name = item["asset"].as_str().context("resident asset")?;
        let path = manifest.with_file_name(format!("{name}.bin"));
        let vertices = number(&item["vertices"])?;
        if item["slot"] == "body" {
            let skin = &item["sections"][0];
            ensure!(skin["layer"] == "skin", "expected skin first");
            meshes[0].push(read(&path, vertices, number(&skin["triangles"])?, false)?);
            continue;
        }
        let kind = match item["fabric"].as_str() {
            Some("linen") => 1,
            Some("wool") => 2,
            Some("leather") => 3,
            _ => continue,
        };
        meshes[kind].push(read(
            &path,
            vertices,
            number(&item["triangles"])?,
            kind < 3,
        )?);
    }
    ensure!(!meshes[0].is_empty(), "resident has no skin");
    let steps = [FINE, 0.003, 0.0035, 0.002];
    Ok(std::array::from_fn(|i| Sheet::build(steps[i], &meshes[i])))
}

/// A ball in the bind space around the skin that each joint carries, with
/// room for the clothes on it. A flying drop looks no closer outside it.
pub(super) fn reach(skin: &Sheet, joint: impl Fn(Vec3) -> usize) -> Vec<(Vec3, f32)> {
    let mut boxes = vec![[Vec3::INFINITY, Vec3::NEG_INFINITY]; JOINTS];
    for brick in 0..skin.bricks() as u32 {
        let p = skin.centre(brick);
        let [lo, hi] = &mut boxes[joint(p)];
        *lo = lo.min(p);
        *hi = hi.max(p);
    }
    let ball = |[lo, hi]: [Vec3; 2]| match lo.x <= hi.x {
        true => (0.5 * (lo + hi), 0.5 * (hi - lo).length() + 0.06),
        false => (Vec3::ZERO, -1.),
    };
    boxes.into_iter().map(ball).collect()
}

/// Blade and grip of a sword, in the space of the grip.
pub(super) fn sword(make: &Make) -> Result<Sheet> {
    let mesh = |it: objects::Surface| Mesh {
        points: (it.vertices.iter())
            .map(|v| v.position.truncate())
            .collect(),
        threads: Vec::new(),
        faces: it.indices.as_chunks::<3>().0.to_vec(),
    };
    let meshes: Vec<_> = objects::open(&make.file())?.into_iter().map(mesh).collect();
    Ok(Sheet::build(FINE, &meshes))
}
