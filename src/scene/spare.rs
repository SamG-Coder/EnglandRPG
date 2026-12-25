//! Room at the end of the shared buffers for opened bodies, where men can
//! fight. Every face is empty until somebody is cut, no structure is built
//! for it, and its instances stay inactive. Each room is large enough for
//! anybody, and who has it can change.
use super::{Capacity, Kind, Part, Scene};
use crate::nvidia::layers::Layer;
use crate::people::Spare;
use glam::Vec4;
use std::path::Path;

const VERTICES: usize = 520_000;
/// Exposed tissue, then new faces of whatever was cut above it.
pub(crate) const LAYERS: [(Layer, usize); 5] = [
    (Layer::Flesh, 460_000),
    (Layer::Skin, 220_000),
    (Layer::Linen, 200_000),
    (Layer::Wool, 220_000),
    (Layer::Leather, 160_000),
];
const FACES: usize = {
    let (mut i, mut sum) = (0, 0);
    while i < LAYERS.len() {
        sum += LAYERS[i].1;
        i += 1;
    }
    sum
};

/// The file that somebody needs before a blow can meet him.
pub(crate) fn has_body(manifest: &Path) -> bool {
    manifest.with_file_name("anatomy.hga").is_file()
}

/// The two that he needs before a blade can open him.
pub(crate) fn has_flesh(manifest: &Path) -> bool {
    has_body(manifest) && manifest.with_file_name("flesh.hgf").is_file()
}

pub(super) fn reserve(capacity: &mut Capacity, rooms: usize) {
    capacity.vertices += rooms * VERTICES;
    capacity.indices += rooms * 3 * FACES;
}

/// The first room begins with the first man, and so on.
pub(super) fn append(scene: &mut Scene, rooms: usize) {
    for actor in 0..rooms {
        let first = scene.vertices.len() as u32;
        // A point on the wearer keeps the bounds of this part inside him.
        let mut blank = scene.vertices[scene.actors[actor].pieces[0].range.start as usize];
        blank.uv = Vec4::new(0., 0., -1., 0.);
        // With a map a tint may be brighter than any colour is without one.
        blank.color = blank.color.min(Vec4::ONE);
        scene.vertices.resize(first as usize + VERTICES, blank);
        let placement = scene
            .parts
            .iter()
            .find(|p| p.kind == Kind::Skinned && p.actor == actor)
            .map_or(glam::Mat4::IDENTITY, |p| p.placement);
        let start = scene.parts.len();
        for (layer, count) in LAYERS {
            let name = format!("Opened | {actor} | {}", layer.name());
            let mut part = Part::new(&name, scene.indices.len() / 3, count, Kind::Skinned);
            part.actor = actor;
            part.layer = Some(layer);
            part.placement = placement;
            part.spare = true;
            scene.parts.push(part);
            let end = scene.indices.len() + 3 * count;
            scene.indices.resize(end, first);
        }
        scene.rooms.push(Spare {
            vertices: first..scene.vertices.len() as u32,
            parts: start..scene.parts.len(),
        });
    }
    if !scene.wind.is_empty() {
        scene.wind.resize(scene.vertices.len(), 0);
    }
}
