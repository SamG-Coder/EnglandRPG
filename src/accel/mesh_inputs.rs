//! Keep shader triangle and vertex IDs in source order. Wind refits read
//! a permanent device-local suffix. Immutable BLASes only need their
//! positions until the initial build fence has retired. The shaders read
//! packed corners and faces (corners.rs). People have their corners elsewhere
//! (bodies.rs), and their faces count from the first one.
use super::{
    Buffer, Kind, Part, Scene, Staging, Tail, Usage, Vertex, World,
    corners::{Corner, Faces, Kinds},
    triangles,
};
use crate::scene::crowd::Guest;
use anyhow::{Context, Result, ensure};
use ash::vk;
use bytemuck::Zeroable;

pub(crate) const STREAM_BLOCK_VERTICES: u32 = 1024;

impl World {
    /// Wind mutates local vertices. Rigid movement and arbitrary instances
    /// change transforms, so their source vertices can stay fixed.
    pub fn stream_limit(scene: &Scene, threads: Option<&Tail>) -> usize {
        let first = scene
            .parts
            .iter()
            .filter(|p| p.kind == Kind::Foliage)
            .flat_map(|p| triangles(scene, p))
            .min();
        let end = scene.surfaces(threads).len();
        first.map_or(end, |&i| end.min(i as usize))
    }
}

/// First index (not first triangle) in the applicable BLAS build buffer.
/// Trees have one of their own that stays, and it counts from the split.
struct BuildIndices {
    first: Vec<u32>,
    rebased: Vec<u32>,
}

impl BuildIndices {
    fn new(scene: &Scene, prefix: u32) -> Result<Self> {
        let rebase = |p: &Part| p.kind == Kind::Foliage;
        ensure!(
            prefix.is_multiple_of(STREAM_BLOCK_VERTICES) && prefix as usize <= scene.vertices.len(),
            "invalid streaming prefix"
        );
        let mut first = Vec::with_capacity(scene.parts.len());
        let mut rebased = Vec::new();
        let count = scene
            .parts
            .iter()
            .filter(|p| rebase(p))
            .map(|p| 3 * p.count as usize)
            .sum();
        rebased.try_reserve_exact(count)?;
        for part in &scene.parts {
            if rebase(part) {
                first.push(rebased.len() as u32);
                for &id in triangles(scene, part) {
                    ensure!(
                        id >= prefix && (id as usize) < scene.vertices.len(),
                        "foliage outside the resident vertex range"
                    );
                    rebased.push(id - prefix);
                }
            } else {
                first.push(3 * part.first);
            }
        }
        Ok(Self { first, rebased })
    }
}

pub(super) struct MeshInputs {
    pub(super) vertices: Buffer,
    pub(super) faces: Faces,
    /// What structures of things that stand still are built from.
    still: Option<Buffer>,
    pub(super) wind_indices: Option<Buffer>,
    positions: Option<Buffer>,
    pub(super) first: Vec<u32>,
}

impl MeshInputs {
    pub(super) fn upload(
        stage: &mut Staging<'_>,
        scene: &Scene,
        prefix: u32,
        threads: Option<&Tail>,
    ) -> Result<Self> {
        let build = BuildIndices::new(scene, prefix)?;
        let usage =
            Usage::SHADER_DEVICE_ADDRESS | Usage::ACCELERATION_STRUCTURE_BUILD_INPUT_READ_ONLY_KHR;
        let all = scene.surfaces(threads);
        // The list is the same one that a cache of the first corners uses.
        let kinds = Kinds::of(all)?;
        let live = &all[prefix as usize..];
        // An entirely immutable scene still needs a valid bound descriptor.
        let empty = [Vertex::zeroed()];
        let live = if live.is_empty() { &empty } else { live };
        let vertices = stage.upload_each(live, |v| kinds.corner(v), usage | Usage::TRANSFER_SRC)?;
        let people = scene.people();
        let faces = threads.map_or(scene.indices.len(), |t| 3 * t.triangle as usize);
        let theirs = people.map_or(faces, |p| 3 * p.triangle as usize);
        let first = people.map_or(0, |p| p.vertex);
        let (rest, theirs) = scene.indices[..faces].split_at(theirs);
        let near = scene.crowd.iter().flat_map(|crowd| {
            let own = |guest: &Guest| (guest.first.face, crowd.book.form(guest.form).sizes.faces);
            crowd.guests.iter().map(own)
        });
        let near: Vec<_> = near.collect();
        let faces = Faces::upload(stage, &kinds, rest, theirs, first, &near)?;
        let still = if rest.is_empty() {
            None
        } else {
            Some(stage.upload(rest, usage)?)
        };
        let wind_indices = if build.rebased.is_empty() {
            None
        } else {
            Some(stage.upload(&build.rebased, usage)?)
        };
        let positions = if prefix == 0 {
            None
        } else {
            // A static part may use both sides of the split. Give the build
            // its original global indices and exact float positions, with no
            // temporary normal, colour or material storage.
            let own = |p: &&Part| people.is_some_and(|s| p.first >= s.triangle);
            let still = (scene.parts.iter()).filter(|p| {
                p.kind != Kind::Foliage && !own(p) && !threads.is_some_and(|t| t.has(p))
            });
            let end = still.flat_map(|p| triangles(scene, p)).max();
            let still = &scene.vertices[..end.map_or(1, |&i| i as usize + 1)];
            Some(stage.upload_each(still, |v| v.position.truncate().to_array(), usage)?)
        };
        Ok(Self {
            vertices,
            faces,
            still,
            wind_indices,
            positions,
            first: build.first,
        })
    }

    pub(super) fn triangles(
        &self,
        index: usize,
        part: &Part,
    ) -> Result<vk::AccelerationStructureGeometryTrianglesDataKHR<'static>> {
        let tree = part.kind == Kind::Foliage;
        let indices = if tree {
            &self.wind_indices
        } else {
            &self.still
        };
        let indices = indices.as_ref().context("a part without faces")?;
        let (vertices, stride) = match &self.positions {
            Some(positions) if !tree => (positions, size_of::<[f32; 3]>()),
            _ => (&self.vertices, size_of::<Corner>()),
        };
        Ok(vk::AccelerationStructureGeometryTrianglesDataKHR::default()
            .vertex_format(vk::Format::R32G32B32_SFLOAT)
            .vertex_data(vk::DeviceOrHostAddressConstKHR {
                device_address: vertices.address(),
            })
            .vertex_stride(stride as u64)
            .max_vertex((vertices.size / stride as u64 - 1) as u32)
            .index_type(vk::IndexType::UINT32)
            .index_data(vk::DeviceOrHostAddressConstKHR {
                device_address: indices.address() + u64::from(self.first[index]) * 4,
            }))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::path::Path;

    #[test]
    fn split_keeps_global_ids_and_rebases_only_wind_indices() -> Result<()> {
        let mut scene = Scene::load(Path::new("fixtures/room/room.json"))?;
        scene.vertices.resize(4096, Vertex::zeroed());
        scene.parts = vec![
            Part::new("static", 0, 1, Kind::Static),
            Part::new("second", 1, 2, Kind::Foliage),
            Part::new("rigid", 3, 1, Kind::Rigid),
            Part::new("first", 4, 1, Kind::Foliage),
        ];
        // A fixed triangle straddles the split. The first moving part is
        // deliberately later in vertex order than the second.
        let source = vec![
            3, 2047, 2053, 3000, 3001, 3002, 3002, 3003, 3000, 1, 10, 4000, 2052, 2051, 2050,
        ];
        scene.indices.clone_from(&source);
        assert_eq!(World::stream_limit(&scene, None), 2050);
        let full = BuildIndices::new(&scene, 0)?;
        assert_eq!(full.first, [0, 0, 9, 6]);
        assert_eq!(full.rebased[..6], source[3..9]);
        assert_eq!(full.rebased[6..], source[12..]);
        let split = BuildIndices::new(&scene, 2048)?;
        assert_eq!(split.first, [0, 0, 9, 6]);
        assert_eq!(split.rebased, [952, 953, 954, 954, 955, 952, 4, 3, 2]);
        assert_eq!(scene.indices, source);
        assert!(BuildIndices::new(&scene, 2050).is_err());
        assert!(BuildIndices::new(&scene, 3072).is_err());
        Ok(())
    }

    #[test]
    fn fully_immutable_source_has_no_wind_buffer() -> Result<()> {
        let mut scene = Scene::load(Path::new("fixtures/room/room.json"))?;
        scene.vertices.resize(2048, Vertex::zeroed());
        assert_eq!(World::stream_limit(&scene, None), 2048);
        let split = BuildIndices::new(&scene, 2048)?;
        assert!(split.rebased.is_empty());
        assert!(BuildIndices::new(&scene, 3072).is_err());
        Ok(())
    }
}
