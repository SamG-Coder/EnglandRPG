//! Fitted render meshes retain their own topology. The WVE1 or WVE2 sidecar links
//! them to the much smaller simulation surface along grain and seam lines.
//! WVE3 describes a hanging garment by its cut. WVE4 is a further layer that
//! moves with the hanging garment before it.
use anyhow::{Context, Result, ensure};
use bytemuck::{Pod, Zeroable};
use glam::Vec3;
use serde::Deserialize;
use std::{fs::File, io::Read, ops::Range, path::Path};

#[derive(Debug, Clone, Copy, PartialEq, Deserialize)]
#[serde(rename_all = "lowercase")]
pub(crate) enum Fabric {
    Linen,
    Wool,
    Leather,
    /// Links of iron, each a part of the mesh and none of them stretched.
    Mail,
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

/// Two sides of an opening and how far they may part, in metres.
#[repr(C)]
#[derive(Debug, Clone, Copy, Pod, Zeroable)]
pub(super) struct Tie {
    pub ends: [u16; 2],
    pub most: f32,
}

/// How one node of a hanging garment is carried and woven.
#[repr(C)]
#[derive(Debug, Clone, Copy, Pod, Zeroable)]
pub(super) struct Thread {
    /// Place on the wearer whose movement the node follows.
    pub place: Vec3,
    /// 0 on the skin, 1 for a skirt and 2 on the clothing beneath.
    pub kind: f32,
    /// Length of the cloth to the next column and the next row.
    pub taut: [f32; 2],
    pub near: u32,
    pub sleeve: u32,
    /// Neighbours to the left, right, below and above, across the seams.
    pub next: [u16; 4],
}

/// A place on the dressed body that holds cloth off it.
#[repr(C)]
#[derive(Debug, Clone, Copy, Pod, Zeroable)]
pub(super) struct Place {
    pub point: Vec3,
    /// 0 on the skin and 1 on the clothing beneath.
    pub kind: u32,
    pub normal: Vec3,
    /// 0 for the trunk and legs, 1 for an arm and 2 for a shoulder.
    pub limb: u32,
    pub near: [u16; 8],
}

/// The cut of a hanging garment. Its pieces are complete grids, row by row.
pub(super) struct Hang {
    pub pieces: Vec<[u16; 2]>,
    /// Node and group, sorted by group.
    pub seams: Vec<[u16; 2]>,
    pub ties: Vec<Tie>,
    pub threads: Vec<Thread>,
    pub places: Vec<Place>,
    /// Kilograms per square metre.
    pub mass: f32,
    /// Newton metres.
    pub bend: f32,
    /// Whether his right and his left arm hang under it, as under a mantle.
    pub covers: [bool; 2],
}

impl Hang {
    fn read(f: &mut File, n: usize) -> Result<Self> {
        let [pieces, seams, ties, places] = read::<[u32; 4]>(f, 1)?[0].map(|v| v as usize);
        ensure!(
            (1..=16).contains(&pieces) && seams <= n && ties <= n && (1..=8192).contains(&places),
            "invalid garment cut"
        );
        let [mass, bend, _, covers] = read::<[f32; 4]>(f, 1)?[0];
        ensure!([0., 1., 2., 3.].contains(&covers), "invalid garment cut");
        let hang = Self {
            pieces: read(f, pieces)?,
            seams: read(f, seams)?,
            ties: read(f, ties)?,
            threads: read(f, n)?,
            places: read(f, places)?,
            mass,
            bend: bend * 1e-6,
            covers: [1, 2].map(|arm| covers as u32 & arm != 0),
        };
        let known = |k: &u16| usize::from(*k) < n;
        let near = |p: Vec3| p.length_squared() < 16.;
        ensure!(
            (0.05..15.).contains(&mass) && (0.0..0.01).contains(&hang.bend),
            "invalid cloth weight"
        );
        ensure!(
            hang.pieces
                .iter()
                .all(|&[h, w]| (3..=64).contains(&h) && (3..=64).contains(&w))
                && hang
                    .pieces
                    .iter()
                    .map(|&[h, w]| usize::from(h) * usize::from(w))
                    .sum::<usize>()
                    == n,
            "invalid garment pieces"
        );
        ensure!(
            hang.seams.iter().all(|s| known(&s[0]))
                && hang.seams.is_sorted_by_key(|s| s[1])
                && hang
                    .ties
                    .iter()
                    .all(|t| t.ends.iter().all(known) && (0.0..1.).contains(&t.most)),
            "invalid garment seam"
        );
        ensure!(
            hang.threads.iter().all(|t| near(t.place)
                && [0., 1., 2.].contains(&t.kind)
                && t.taut.iter().all(|l| (0.0..1.).contains(l))
                && (t.near as usize) < places
                && t.sleeve <= 1
                && t.next.iter().all(known)),
            "invalid garment thread"
        );
        ensure!(
            hang.places.iter().all(|p| near(p.point)
                && (p.normal.length_squared() - 1.).abs() < 0.005
                && p.kind <= 1
                && p.limb <= 2
                && p.near.iter().all(|&k| usize::from(k) < places)),
            "invalid place on the wearer"
        );
        let mut byte = [0];
        ensure!(f.read(&mut byte)? == 0, "unexpected garment data");
        Ok(hang)
    }
}

#[derive(Clone, Default)]
pub(crate) struct Budget {
    nodes: usize,
    cells: usize,
    vertices: usize,
    /// Nodes of the last hanging garment.
    hung: usize,
    /// Which of them belong to a sleeve, for a layer that moves with them.
    sleeves: Vec<u8>,
}

/// Where the nodes of each garment begin among all of his, in the order in
/// which he wears them.
#[derive(Default)]
pub(crate) struct Order {
    end: usize,
    /// The nodes of the last hanging garment.
    hung: Range<usize>,
}

impl Order {
    /// First node of the next garment. A further layer brings none, unless it
    /// is mail that slides on what hangs directly below it.
    pub(crate) fn first(&mut self, p: &Pattern) -> usize {
        if p.rides && (p.fabric != Fabric::Mail || self.hung.end != self.end) {
            return self.hung.start;
        }
        let first = self.end;
        self.end += p.nodes.len();
        if p.hang.is_some() {
            self.hung = first..self.end;
        }
        first
    }
}

pub(crate) struct Pattern {
    pub(super) fabric: Fabric,
    pub(super) nodes: Vec<Node>,
    pub(super) cells: Vec<[u16; 4]>,
    pub attachments: Vec<Attachment>,
    /// Fraction of each node supported by a sleeve. Empty for WVE1.
    pub(super) sleeves: Vec<u8>,
    pub(super) hang: Option<Box<Hang>>,
    /// Moves with the nodes of the hanging garment before it.
    pub(super) rides: bool,
    /// How much farther out his arms were when it was fitted, in radians. It
    /// was then brought to the rest pose of his body.
    pub(crate) opened: f32,
}

fn read<T: Pod>(file: &mut File, n: usize) -> Result<Vec<T>> {
    let mut data = vec![T::zeroed(); n];
    file.read_exact(bytemuck::cast_slice_mut(&mut data))?;
    Ok(data)
}

impl Pattern {
    /// Whether his arms lie in it.
    pub(crate) fn sleeved(&self) -> bool {
        self.sleeves.iter().any(|&share| share != 0)
    }

    /// What it takes to read this garment again by itself.
    pub(crate) fn alone(&self) -> Budget {
        let mut budget = Budget::default();
        if self.rides {
            budget.hung = self.nodes.len();
            budget.sleeves.clone_from(&self.sleeves);
        }
        budget
    }

    /// The render vertex stores its offset from the sewn cell at rest.
    /// The solver transports that fine offset with the moving cell frame.
    pub(crate) fn anchor(&self, i: usize) -> Option<Vec3> {
        self.seat(self.attachments[i])
    }

    /// The same for a point that was sewn on later.
    pub(crate) fn seat(&self, a: Attachment) -> Option<Vec3> {
        if self.sleeves.is_empty() {
            return None;
        }
        let [u, v] = a.uv.map(|t| f32::from(t) / 65535.);
        let [tl, tr, bl, br] = a.corner.map(|k| self.nodes[k as usize].point);
        Some(tl.lerp(tr, u).lerp(bl.lerp(br, u), v))
    }

    /// How much of this point belongs to a sleeve, for cut and sewn pieces.
    pub(crate) fn sleeve(&self, a: Attachment) -> Option<f32> {
        let total: f32 = a
            .corner
            .iter()
            .filter_map(|&k| self.sleeves.get(k as usize))
            .map(|&s| f32::from(s))
            .sum();
        (!self.sleeves.is_empty()).then_some(total / 1020.)
    }

    pub fn load(path: &Path, fabric: Fabric, vertices: usize, budget: &mut Budget) -> Result<Self> {
        let mut f =
            File::open(path).with_context(|| format!("opening garment {}", path.display()))?;
        let mut bytes = [0u8; 16];
        f.read_exact(&mut bytes)?;
        let [magic, n, q, v] = bytemuck::pod_read_unaligned::<[u32; 4]>(&bytes);
        let [close, tailored, hung, rides] =
            [b"WVE1", b"WVE2", b"WVE3", b"WVE4"].map(|m| magic == u32::from_le_bytes(*m));
        ensure!(
            (close || tailored || hung || rides) && v as usize == vertices,
            "invalid cloth header"
        );
        let (n, q) = (n as usize, q as usize);
        ensure!(
            (4..=65536 - budget.nodes).contains(&n)
                && (1..=49152 - budget.cells).contains(&q)
                && vertices <= 4_000_000 - budget.vertices,
            "excessive simulation surface"
        );
        if rides {
            ensure!(
                budget.hung == n,
                "a second layer needs the garment under it"
            );
        } else {
            budget.cells += q;
        }
        if !rides || fabric == Fabric::Mail {
            budget.nodes += n;
        }
        if hung {
            budget.hung = n;
        }
        budget.vertices += vertices;
        ensure!(
            hung || f.metadata()?.len()
                == (16 + n * (32 + usize::from(tailored)) + q * 8 + vertices * 12) as u64,
            "incomplete garment mapping"
        );
        let nodes = read::<Node>(&mut f, n)?;
        let cells = read::<[u16; 4]>(&mut f, q)?;
        let attachments = read::<Attachment>(&mut f, vertices)?;
        let hang = hung
            .then(|| Hang::read(&mut f, n))
            .transpose()?
            .map(Box::new);
        let sleeves = if tailored {
            read::<u8>(&mut f, n)?
        } else if let Some(hang) = &hang {
            hang.threads.iter().map(|t| 255 * t.sleeve as u8).collect()
        } else if rides {
            budget.sleeves.clone()
        } else {
            vec![]
        };
        if hung {
            budget.sleeves.clone_from(&sleeves);
        }
        ensure!(
            nodes.iter().all(|v| v.point.length_squared() < 16.
                && (v.outward.length_squared() - 1.).abs() < 0.005
                && (0.0..=0.22).contains(&v.travel)
                && (0.0..=if hung || rides { 0.03 } else { v.travel }).contains(&v.clearance)),
            "invalid cloth support"
        );
        ensure!(
            hung || rides || nodes.iter().any(|v| v.travel == 0.),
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
            sleeves,
            hang,
            rides,
            fabric,
            opened: 0.,
        })
    }
}
