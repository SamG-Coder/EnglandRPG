//! Room at the end of the shared buffers for opened bodies, where men can
//! fight. Every face is empty until somebody is cut, no structure is built
//! for it, and its instances stay inactive. Everybody whom a blade can open
//! has parts of his own for that. Their corners and faces come from one common
//! store, and each part takes only as much of it as his wounds need
//! (accel/opened.rs).
use super::{Capacity, Kind, Part, Scene};
use crate::nvidia::layers::Layer;
use crate::people::Spare;
use glam::Vec4;
use std::path::Path;

/// The most corners that the wounds of one man may have.
pub(crate) const VERTICES: usize = 520_000;
/// Exposed tissue, then new faces of whatever was cut above it, and the most
/// that one man may have of each.
pub(crate) const LAYERS: [(Layer, usize); 5] = [
    (Layer::Flesh, 460_000),
    (Layer::Skin, 220_000),
    (Layer::Linen, 200_000),
    (Layer::Wool, 220_000),
    (Layer::Leather, 160_000),
];
/// The common store has so many corners and faces for a start, and so many
/// more for each man. Three or four deep cuts take 120 000 corners and 200 000
/// faces, a lost leg twice that.
const STORE: [usize; 2] = [320_000, 600_000];
const EACH: [usize; 2] = [160_000, 300_000];
/// A wound numbers its new corners before it is known where they will lie.
/// Such numbers begin here, behind those of any scene.
pub(crate) const LATER: u32 = 1 << 30;
/// The store gives out its corners in pages of so many.
pub(crate) const PAGE: u32 = 4096;

/// Corners and faces for the wounds of so many men.
pub(crate) fn store(men: usize) -> [usize; 2] {
    std::array::from_fn(|i| {
        let all = if men == 0 {
            0
        } else {
            STORE[i] + men * EACH[i]
        };
        all.next_multiple_of(PAGE as usize)
    })
}

/// The file that somebody needs before a blow can meet him.
pub(crate) fn has_body(manifest: &Path) -> bool {
    manifest.with_file_name("anatomy.hga").is_file()
}

/// The two that he needs before a blade can open him.
pub(crate) fn has_flesh(manifest: &Path) -> bool {
    has_body(manifest) && manifest.with_file_name("flesh.hgf").is_file()
}

pub(super) fn reserve(capacity: &mut Capacity, men: usize) {
    let [corners, faces] = store(men);
    capacity.vertices += corners;
    capacity.indices += 3 * faces;
}

/// The store, and parts in it for each of these men. They share it evenly
/// until a wound asks for more.
pub(super) fn append(scene: &mut Scene, men: &[usize]) {
    let Some(first) = men.first().map(|&man| &scene.actors[man]) else {
        return;
    };
    // A point on somebody keeps the bounds of these parts inside him.
    let mut blank = scene.vertices[first.pieces[0].range.start as usize];
    blank.uv = Vec4::new(0., 0., -1., 0.);
    // With a map a tint may be brighter than any colour is without one.
    blank.color = blank.color.min(Vec4::ONE);
    let [corners, faces] = store(men.len());
    let start = scene.vertices.len();
    scene.vertices.resize(start + corners, blank);
    scene.store = start as u32..(start + corners) as u32;
    let count = men.len() * LAYERS.len();
    let each = |k: usize| faces * k / count;
    let from = scene.indices.len() / 3;
    for (which, &actor) in men.iter().enumerate() {
        let placement = scene
            .parts
            .iter()
            .find(|p| p.kind == Kind::Skinned && p.actor == actor)
            .map_or(glam::Mat4::IDENTITY, |p| p.placement);
        let parts = scene.parts.len();
        for (i, (layer, _)) in LAYERS.into_iter().enumerate() {
            let name = format!("Opened | {actor} | {}", layer.name());
            let k = which * LAYERS.len() + i;
            let mut part = Part::new(&name, from + each(k), each(k + 1) - each(k), Kind::Skinned);
            part.actor = actor;
            part.layer = Some(layer);
            part.placement = placement;
            part.spare = true;
            scene.parts.push(part);
        }
        let vertices = LATER + (which * VERTICES) as u32;
        scene.rooms.push(Spare {
            vertices: vertices..vertices + VERTICES as u32,
            parts: parts..scene.parts.len(),
        });
    }
    scene.indices.resize(3 * (from + faces), start as u32);
    if !scene.wind.is_empty() {
        scene.wind.resize(scene.vertices.len(), 0);
    }
}
