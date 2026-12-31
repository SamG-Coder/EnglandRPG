//! Bind a pre-placement stream to its scene descriptor and original materials.
use super::{Limits, Reader, Scene, Vertex, checksum, compile_bound};
use crate::scene::Capacity;
use anyhow::{Context, Result, ensure};
use serde::{Deserialize, Serialize};
use std::{fs, path::Path, time::SystemTime};

#[derive(Clone, Copy, Default)]
pub(crate) enum Input<'a> {
    #[default]
    Original,
    Pack(&'a Path),
    Stream(&'a Path),
}

impl Input<'_> {
    pub(crate) fn header_id(self, header: &[u8]) -> u64 {
        if matches!(self, Self::Original) {
            0
        } else {
            checksum(&[header])
        }
    }
}

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Binding {
    name: String,
    header: u64,
    maps: u64,
    modified: SystemTime,
}

fn name(path: &Path) -> Result<String> {
    Ok(path
        .file_name()
        .context("missing mesh payload name")?
        .to_string_lossy()
        .into_owned())
}

pub(crate) fn pack_source(scene: &Scene, dir: &Path, path: &Path, header: u64) -> Result<()> {
    let name = name(path)?;
    let previous = dir.join(super::DIRECTORY);
    if previous.try_exists()? || dir.join(super::STREAM).try_exists()? {
        let reader = Reader::open(dir).context("cannot replace unrecognized mesh directory")?;
        ensure!(
            reader
                .manifest()
                .binding
                .as_ref()
                .is_some_and(|b| b.name == name),
            "mesh directory belongs to another scene"
        );
    }
    let binding = Binding {
        name,
        header,
        maps: checksum(&[bytemuck::cast_slice(&scene.maps)]),
        modified: fs::metadata(path)?.modified()?,
    };
    compile_bound(scene, dir, Limits::default(), Some(binding))?;
    Ok(())
}

pub(crate) fn load_source(
    scene: &mut Scene,
    dir: &Path,
    path: &Path,
    header: u64,
    [vertices, indices]: [usize; 2],
    capacity: Capacity,
) -> Result<()> {
    let mut reader = Reader::open(dir).context("open MeshMerge stream")?;
    reader.validate_layout(&scene.parts, scene.site.as_ref(), vertices, indices)?;
    let binding = reader
        .manifest()
        .binding
        .as_ref()
        .context("missing mesh source identity")?;
    ensure!(
        binding.name == name(path)?
            && binding.header == header
            && binding.maps == checksum(&[bytemuck::cast_slice(&scene.maps)]),
        "stale mesh stream or mismatched scene header/materials"
    );
    // Shipping the compiled stream does not require the original geometry.
    // If both are present, detect a fresh export without reading two slabs.
    if path.try_exists()? {
        let meta = fs::metadata(path)?;
        ensure!(
            meta.len() == (vertices * size_of::<Vertex>() + indices * size_of::<u32>()) as u64
                && meta.modified()? == binding.modified,
            "stale mesh stream, source geometry changed"
        );
    }
    scene.vertices.try_reserve_exact(capacity.vertices)?;
    scene.indices.try_reserve_exact(capacity.indices)?;
    scene
        .vertices
        .resize(vertices, bytemuck::Zeroable::zeroed());
    scene.indices.resize(indices, 0);
    reader.restore_all(&mut scene.vertices, &mut scene.indices)
}
