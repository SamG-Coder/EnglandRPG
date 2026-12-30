//! Fit the original native generator's face and fibres to a resident's body.
//! Local coordinates stay in metres. EnglandRPG supplies the walk, clothing,
//! skinning, gravity and placement, including the head's bone transform.
mod groom;
mod material;
mod neck;
mod seam;
mod strip;

use super::{Capacity, Kind, Part, Scene, Vertex, next_map};
use crate::nvidia::layers::Layer;
use anyhow::{Context, Result, ensure};
use glam::{Vec3, Vec4};
use std::{
    fs::File,
    io::{Read, Seek, SeekFrom},
    path::Path,
};

const VERTICES: usize = 12_000_000;
const INDICES: usize = 24_000_000 * 3;
type Point = [f32; 13];

pub(super) struct Model<'a, R> {
    path: &'a Path,
    file: R,
    meshes: Vec<Mesh>,
}

#[derive(Clone, Copy)]
struct Mesh {
    material: u32,
    vertices: usize,
    indices: usize,
}

impl Mesh {
    fn layer(&self) -> Layer {
        match self.material {
            1 | 8 => Layer::Skin,
            2 | 5 => Layer::Eyes,
            3 => Layer::Hair,
            _ => Layer::Other,
        }
    }

    fn vertex(&self, p: Point, ear: Vec3, chart: f32, lining: bool) -> Result<Vertex> {
        let [x, y, z, nx, ny, nz, u, v, r, g, b, roughness, specular] = p;
        // Both points and normals go from Y-up to Z-up with no reflection.
        let normal = Vec3::new(nx, -nz, ny);
        ensure!(
            p.iter().all(|v| v.is_finite())
                && x.abs().max(y.abs()).max(z.abs()) <= 1.
                && (0.98..1.02).contains(&normal.length_squared())
                && p[8..].iter().all(|v| (0.0..=1.0).contains(v)),
            "invalid Nobody vertex for material {}: {p:?}",
            self.material
        );
        let local = ear + Vec3::new(x, -z, y);
        let mut vertex = Vertex {
            position: local.extend(roughness),
            normal: normal.extend(specular),
            color: Vec4::new(r, g, b, 0.),
            uv: Vec4::new(u, v, -1., 0.),
        };
        match self.material {
            1 => {
                // Uncharted skin on the inner lid. Match the packing of
                // the resident's head in tools/people/skin.py.
                let q = |x: f32, shift: f32, scale: f32, limit: f32| {
                    ((x * 1000. + shift) * scale)
                        .round_ties_even()
                        .clamp(0., limit) as u32
                };
                let x = q(local.x, 1024., 32., 65535.);
                let y = q(local.z, 64., 32., 65535.);
                let z = q(-local.y, 512., 16., 16383.);
                vertex.uv.x = (x | ((y & 255) << 16)) as f32;
                vertex.uv.y = (z | (2 << 14) | ((y >> 8) << 16)) as f32;
            }
            // The two fibre pigment coefficients stay in UV.xy, even
            // when the renderer packs triangles into round threads.
            3 => {}
            2 => vertex.uv = Vec4::new(if lining { -2. } else { -1. }, 0., -1., 0.),
            5 => {
                vertex.position.w = 0.;
                vertex.normal.w = 0.;
                vertex.color = Vec4::ZERO;
                // Keep the eye light in head space, independent of stature.
                vertex.uv = Vec4::new(y, roughness * roughness, -2., 1.336);
            }
            8 => {
                vertex.uv.z = chart;
                vertex.color = Vec4::new(1., 1., 1., 0.);
                vertex.position.w = 1.;
            }
            _ => {}
        }
        Ok(vertex)
    }

    fn read(
        self,
        file: &mut impl Read,
        vertices: &mut Vec<Vertex>,
        indices: &mut Vec<u32>,
        ear: Vec3,
        chart: f32,
        lining: bool,
    ) -> Result<()> {
        let base = u32::try_from(vertices.len())?;
        let mut block = vec![[0.; 13]; 4096];
        let mut left = self.vertices;
        while left > 0 {
            let count = block.len().min(left);
            file.read_exact(bytemuck::cast_slice_mut(&mut block[..count]))?;
            for &p in &block[..count] {
                vertices.push(self.vertex(p, ear, chart, lining)?);
            }
            left -= count;
        }
        let at = indices.len();
        indices.resize(at + self.indices, 0);
        let ids = &mut indices[at..];
        file.read_exact(bytemuck::cast_slice_mut(ids))?;
        crate::bulk::each(ids, |_, piece| {
            for id in piece {
                ensure!((*id as usize) < self.vertices, "invalid Nobody index");
                *id += base;
            }
            Ok(())
        })?;
        Ok(())
    }
}

fn word(r: &mut impl Read) -> Result<u32> {
    let mut data = [0u8; 4];
    r.read_exact(&mut data)?;
    Ok(u32::from_le_bytes(data))
}

fn header(file: &mut impl Read) -> Result<Mesh> {
    Ok(Mesh {
        material: word(file)?,
        vertices: word(file)? as usize,
        indices: word(file)? as usize,
    })
}

pub(super) fn open<'a>(path: &'a Path, room: &mut Capacity) -> Result<Model<'a, File>> {
    let file = File::open(path).with_context(|| format!("opening {}", path.display()))?;
    let model =
        Model::inspect(path, file, room).with_context(|| format!("reading {}", path.display()))?;
    let bytes = std::fs::metadata(path.with_extension("skin"))
        .with_context(|| format!("no skin chart for {}", path.display()))?
        .len();
    ensure!(
        (24..=16 + 8 * 8192 * 8192).contains(&bytes),
        "Nobody skin size"
    );
    room.map_words = next_map(room.map_words) + 2 + (bytes as usize - 16) / 4;
    Ok(model)
}

impl<'a, R: Read + Seek> Model<'a, R> {
    // Inspect all spans before allocating the large shared landscape buffers.
    fn inspect(path: &'a Path, mut file: R, room: &mut Capacity) -> Result<Self> {
        let mut magic = [0; 8];
        file.read_exact(&mut magic)?;
        ensure!(&magic == b"NOBODY01", "wrong Nobody file version");
        let count = word(&mut file)?;
        ensure!((1..=4096).contains(&count), "invalid Nobody mesh count");
        let mut meshes = Vec::new();
        let (mut points, mut corners) = (0, 0);
        for k in 0..count {
            let mesh = header(&mut file)?;
            let Mesh {
                material,
                vertices,
                indices,
            } = mesh;
            ensure!(
                if k == 0 {
                    material == 8
                } else {
                    matches!(material, 1 | 2 | 3 | 5 | 6)
                },
                "--nobody expects a head export, got material {material} in mesh {k}"
            );
            points += vertices;
            corners += indices;
            ensure!(
                vertices >= 3
                    && indices > 0
                    && indices.is_multiple_of(3)
                    && points <= VERTICES
                    && corners <= INDICES,
                "invalid Nobody mesh or geometry budget exceeded"
            );
            meshes.push(mesh);
            file.seek(SeekFrom::Current(
                (size_of::<Point>() * vertices + 4 * indices) as i64,
            ))?;
        }
        ensure!(
            file.stream_position()? == file.seek(SeekFrom::End(0))?,
            "wrong Nobody file length"
        );
        file.seek(SeekFrom::Start(12))?;
        room.vertices += points;
        room.indices += corners;
        Ok(Self { path, file, meshes })
    }

    fn read_mesh(
        &mut self,
        k: usize,
        vertices: &mut Vec<Vertex>,
        indices: &mut Vec<u32>,
        ear: Vec3,
        chart: f32,
    ) -> Result<()> {
        let mesh = self.meshes[k];
        self.file.seek(SeekFrom::Current(12))?;
        // An eyeball precedes its cornea. The other wet surfaces are the
        // two menisci at the lid margins and are optically distinct.
        let lining = mesh.material == 2 && self.meshes.get(k + 1).is_none_or(|m| m.material != 5);
        mesh.read(&mut self.file, vertices, indices, ear, chart, lining)
            .with_context(|| format!("Nobody mesh {k}"))
    }

    pub(super) fn fit(mut self, scene: &mut Scene, actor: usize) -> Result<()> {
        let man = scene
            .actors
            .get(actor)
            .context("Nobody needs a fitted, animated resident")?;
        let stature = man.walk.stature;
        let ear = neck::ear(stature);
        let cut = neck::cut(stature);
        let chart = material::append(&self.path.with_extension("skin"), &mut scene.maps)?;
        let (mut skin, mut faces) = (
            Vec::with_capacity(self.meshes[0].vertices),
            Vec::with_capacity(self.meshes[0].indices),
        );
        self.read_mesh(0, &mut skin, &mut faces, ear, chart)?;
        let throat = neck::clip(&mut skin, &mut faces, cut)?;
        strip::strip(scene, actor)?;
        // Only the exposed part of the resident's skin can reach the jaw.
        // Do not disturb the body surfaces under the fitted layers.
        let body = scene
            .parts
            .iter()
            .position(|p| {
                p.actor == actor && p.kind == Kind::Skinned && p.layer == Some(Layer::Skin)
            })
            .context("resident has no skin")?;
        let part = &mut scene.parts[body];
        let at = part.first as usize * 3;
        let end = at + part.count as usize * 3;
        let used = seam::trim(
            &mut scene.vertices,
            &mut scene.indices[at..end],
            &throat,
            &scene.maps,
        )?;
        ensure!(
            used > 0 && used.is_multiple_of(3) && at + used <= end,
            "invalid resident neck"
        );
        let removed = part.count - (used / 3) as u32;
        part.count -= removed;
        scene.indices.drain(at + used..end);
        for part in &mut scene.parts[body + 1..] {
            part.first -= removed;
        }

        let first = scene.parts.len();
        let start = scene.vertices.len();
        let offset = scene.indices.len();
        scene.vertices.extend(skin);
        scene
            .indices
            .extend(faces.iter().map(|&i| i + start as u32));
        for k in 0..self.meshes.len() {
            let (base, at) = if k == 0 {
                (start, offset)
            } else {
                let base = scene.vertices.len();
                let at = scene.indices.len();
                self.read_mesh(k, &mut scene.vertices, &mut scene.indices, ear, chart)?;
                (base, at)
            };
            let mesh = self.meshes[k];
            let layer = mesh.layer();
            if layer == Layer::Hair {
                // Below the end of the resident's throat blend the follicles
                // use the same neck weights as their underlying skin.
                let split = groom::crop(scene, base, at, cut, 1.545 + stature)?;
                let runs = [
                    (at..split, Kind::Head, "head"),
                    (split..scene.indices.len(), Kind::Skinned, "neck"),
                ];
                for (run, kind, region) in runs {
                    if !run.is_empty() {
                        let name = format!("Nobody | {} | {k} {region}", layer.name());
                        let mut part = Part::new(&name, run.start / 3, run.len() / 3, kind);
                        part.layer = Some(layer);
                        scene.parts.push(part);
                    }
                }
                continue;
            }
            let count = (scene.indices.len() - at) / 3;
            if count == 0 {
                continue;
            }
            // Cornea rays must resolve the pigment in the same optical object.
            if mesh.material == 5 {
                ensure!(self.meshes[k - 1].material == 2, "cornea without eye");
                scene.parts.last_mut().unwrap().count += count as u32;
            } else {
                let name = format!("Nobody | {} | {k}", layer.name());
                let mut part = Part::new(&name, at / 3, count, Kind::Head);
                part.layer = Some(layer);
                scene.parts.push(part);
            }
        }
        strip::bind(scene, actor, first)?;
        if !scene.wind.is_empty() {
            scene.wind.resize(scene.vertices.len(), 0);
        }
        eprintln!(
            "Nobody: {} source meshes, {} fitted vertices, {} triangles, ear {:?}, seam {} points, map {}",
            self.meshes.len(),
            scene.vertices.len() - start,
            (scene.indices.len() - offset) / 3,
            ear,
            throat.len(),
            chart
        );
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Cursor;

    fn data(materials: &[u32]) -> Vec<u8> {
        let mut out = b"NOBODY01".to_vec();
        out.extend((materials.len() as u32).to_le_bytes());
        for &m in materials {
            out.extend(bytemuck::bytes_of(&[m, 3, 3]));
            for [x, y] in [[0., -0.1], [0.1, -0.1], [0., 0.05]] {
                let p: Point = [
                    x, y, 0.025, 0., 0., 1., 0.5, 0.2, 0.3, 0.1, 0.05, 0.4, 0.028,
                ];
                out.extend(bytemuck::bytes_of(&p));
            }
            out.extend(bytemuck::bytes_of(&[0u32, 1, 2]));
        }
        out
    }

    fn parse(bytes: Vec<u8>) -> Result<(Vec<Vertex>, Vec<u32>)> {
        let mut room = Capacity::default();
        let mut model = Model::inspect(Path::new("head.nobody"), Cursor::new(bytes), &mut room)?;
        let (mut vertices, mut indices) = (vec![], vec![]);
        for k in 0..model.meshes.len() {
            model.read_mesh(k, &mut vertices, &mut indices, Vec3::Z, 128.)?;
        }
        assert_eq!(room.vertices, vertices.len());
        assert_eq!(room.indices, indices.len());
        Ok((vertices, indices))
    }

    #[test]
    fn preserves_local_shape_topology_materials_and_optical_interfaces() {
        let (v, ids) = parse(data(&[8, 2, 5, 2, 3])).unwrap();
        assert_eq!(ids, (0..15).collect::<Vec<u32>>());
        assert_eq!(v[0].position, Vec4::new(0., -0.025, 0.9, 1.));
        assert_eq!(v[0].normal, Vec4::new(0., -1., 0., 0.028));
        assert_eq!(v[0].uv, Vec4::new(0.5, 0.2, 128., 0.));
        assert_eq!(v[3].uv, Vec4::new(-1., 0., -1., 0.));
        assert_eq!(v[6].uv, Vec4::new(-0.1, 0.4 * 0.4, -2., 1.336));
        assert_eq!(v[9].uv, Vec4::new(-2., 0., -1., 0.));
        assert_eq!(v[12].uv, Vec4::new(0.5, 0.2, -1., 0.));
    }

    #[test]
    fn rejects_damaged_files_and_separate_garments() {
        let bytes = data(&[8]);
        for (at, value) in [
            (0, 0),
            (8, 0),
            (12, 9),
            (16, u32::MAX),
            (20, 4),
            (24, f32::NAN.to_bits()),
            (bytes.len() - 4, 3),
        ] {
            let mut bad = bytes.clone();
            bad[at..at + 4].copy_from_slice(&value.to_le_bytes());
            assert!(parse(bad).is_err());
        }
        for len in [0, 11, bytes.len() - 1] {
            assert!(parse(bytes[..len].to_vec()).is_err());
        }
        let mut bad = bytes;
        bad.push(0);
        assert!(parse(bad).is_err());
        assert!(parse(data(&[8, 4])).is_err());
    }

    #[test]
    #[ignore = "requires ENGLANDRPG_NOBODY and ENGLANDRPG_RESIDENT"]
    fn native_head_on_prepared_resident() -> Result<()> {
        use crate::scene::{hair, resident};
        let path = std::env::var_os("ENGLANDRPG_NOBODY").context("ENGLANDRPG_NOBODY")?;
        let male = std::env::var_os("ENGLANDRPG_RESIDENT").context("ENGLANDRPG_RESIDENT")?;
        let mut room = Capacity::default();
        let resident = resident::Outfit::open(Path::new(&male), false, &mut room, None)?;
        let model = open(Path::new(&path), &mut room)?;
        let mut scene = Scene::load(Path::new("fixtures/room/room.json"))?;
        resident.append(&mut scene, 0, [false; 2])?;
        let clothes = scene.worn_by(0);
        let cloth = |s: &Scene| {
            s.actors[0]
                .pieces
                .iter()
                .filter(|p| p.cloth.is_some())
                .count()
        };
        let patterns = cloth(&scene);
        ensure!(patterns > 0, "outfit needs a cloth pattern");
        model.fit(&mut scene, 0)?;
        seam::verify(&scene, 0)?;
        hair::gather(&mut scene);
        scene.validate()?;
        ensure!(
            scene.worn_by(0) == clothes && cloth(&scene) == patterns,
            "garment changed"
        );
        let first = scene.people().context("missing person")?.vertex;
        ensure!(
            scene.actors[0]
                .pieces
                .iter()
                .all(|p| p.range.start >= first),
            "invalid first body vertex"
        );
        ensure!(
            scene
                .parts
                .iter()
                .any(|p| p.name.starts_with("Nobody | ") && p.kind == Kind::Skinned),
            "no skinned head"
        );
        ensure!(
            scene.parts.iter().any(|p| p.name.starts_with("Nobody | ")
                && p.kind == Kind::Head
                && p.layer == Some(Layer::Hair)),
            "no moving hair"
        );
        let tail = scene.hair.as_ref().context("no eligible round fibres")?;
        let mut moving = [false; 2];
        for (i, _) in &tail.locks {
            let p = &scene.parts[*i];
            if p.name.starts_with("Nobody | ") {
                moving[usize::from(p.kind == Kind::Skinned)] = true;
            }
        }
        ensure!(moving == [true, true], "missing head or neck fibres");
        let ear = neck::ear(scene.actors[0].walk.stature);
        let head = scene
            .parts
            .iter()
            .position(|p| p.name.starts_with("Nobody | ") && p.kind == Kind::Head)
            .context("no head bone")?;
        let mut positions = vec![];
        for wind in [0.315, 2.67] {
            let pose = scene.pose(crate::motion::Time {
                wind,
                ..Default::default()
            })?;
            let at = pose.transforms[head].transform_point3(ear);
            ensure!(at.is_finite(), "invalid head pose");
            for (i, p) in scene.parts.iter().enumerate() {
                if p.kind == Kind::Head && p.name.starts_with("Nobody | ") {
                    ensure!(
                        pose.transforms[i] == pose.transforms[head],
                        "detached head part"
                    );
                }
            }
            eprintln!("Ear midpoint at {wind}s: {at:?}");
            positions.push(at);
        }
        ensure!(
            positions[0].distance(positions[1]) > 0.1,
            "head did not follow walk"
        );
        eprintln!("{} cloth patterns and {:?} retained", patterns, clothes);
        Ok(())
    }
}
