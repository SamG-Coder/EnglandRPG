//! Fitted render meshes retain their own topology. The WVE1 sidecar links
//! them to the much smaller simulation surface along grain and seam lines.
use anyhow::{Context, Result, ensure};
use bytemuck::{Pod, Zeroable};
use glam::Vec3;
use serde::Deserialize;
use std::{fs::File, io::Read, path::Path};

#[derive(Debug, Clone, Copy, Deserialize)]
#[serde(rename_all = "lowercase")]
pub(crate) enum Fabric {
    Linen,
    Wool,
    Leather,
}

#[repr(C)]
#[derive(Debug, Clone, Copy, Pod, Zeroable)]
pub(super) struct Node {
    pub point: Vec3,
    pub travel: f32,
    pub outward: Vec3,
    pub clearance: f32,
}

#[repr(C)]
#[derive(Debug, Clone, Copy, Pod, Zeroable)]
pub(crate) struct Attachment {
    pub corner: [u16; 4],
    pub uv: [u16; 2],
}

#[derive(Default)]
pub(crate) struct Budget {
    nodes: usize,
    cells: usize,
    vertices: usize,
}

pub(crate) struct Pattern {
    pub(super) fabric: Fabric,
    pub(super) nodes: Vec<Node>,
    pub(super) cells: Vec<[u16; 4]>,
    pub attachments: Vec<Attachment>,
}

fn read<T: Pod>(file: &mut File, n: usize) -> Result<Vec<T>> {
    let mut data = vec![T::zeroed(); n];
    file.read_exact(bytemuck::cast_slice_mut(&mut data))?;
    Ok(data)
}

impl Pattern {
    pub fn load(path: &Path, fabric: Fabric, vertices: usize, budget: &mut Budget) -> Result<Self> {
        let mut f =
            File::open(path).with_context(|| format!("opening garment {}", path.display()))?;
        let mut bytes = [0u8; 16];
        f.read_exact(&mut bytes)?;
        let [magic, n, q, v] = bytemuck::pod_read_unaligned::<[u32; 4]>(&bytes);
        ensure!(
            magic == u32::from_le_bytes(*b"WVE1") && v as usize == vertices,
            "invalid cloth header"
        );
        let (n, q) = (n as usize, q as usize);
        ensure!(
            (4..=32768 - budget.nodes).contains(&n)
                && (1..=49152 - budget.cells).contains(&q)
                && vertices <= 2_000_000 - budget.vertices,
            "excessive simulation surface"
        );
        budget.nodes += n;
        budget.cells += q;
        budget.vertices += vertices;
        ensure!(
            f.metadata()?.len() == (16 + n * 32 + q * 8 + vertices * 12) as u64,
            "incomplete garment mapping"
        );
        let nodes = read::<Node>(&mut f, n)?;
        let cells = read::<[u16; 4]>(&mut f, q)?;
        let attachments = read::<Attachment>(&mut f, vertices)?;
        ensure!(
            nodes.iter().all(|v| v.point.length_squared() < 16.
                && (v.outward.length_squared() - 1.).abs() < 0.005
                && (0.0..=0.22).contains(&v.travel)
                && (0.0..=v.travel).contains(&v.clearance)),
            "invalid cloth support"
        );
        ensure!(
            nodes.iter().any(|v| v.travel == 0.),
            "missing garment anchors"
        );
        let mut used = vec![false; n];
        let mut edges = std::collections::BTreeSet::new();
        for cell in &cells {
            for (i, &k) in cell.iter().enumerate() {
                ensure!(
                    (k as usize) < n && !cell[..i].contains(&k),
                    "invalid cloth cell"
                );
                used[k as usize] = true;
                ensure!(
                    edges.insert((k, cell[(i + 1) % 4])),
                    "non-manifold or reversed panel seam"
                );
            }
        }
        ensure!(
            used.iter().all(|b| *b)
                && attachments
                    .iter()
                    .all(|a| a.corner.iter().all(|&k| (k as usize) < n)),
            "unbound cloth node"
        );
        Ok(Self {
            nodes,
            cells,
            attachments,
            fabric,
        })
    }
}
