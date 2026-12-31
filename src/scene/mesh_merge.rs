//! Lossless static geometry pages for the native vertex and index buffers.
//! The JSON directory describes spatial residency. Each binary payload is
//! [vertex runs, index runs, vertices, indices], all little-endian. Runs
//! point into the original slabs, so primitive and corner IDs never change.
//! Boundary vertices can appear on several independent pages. No vertices
//! are welded, and a shared I/O page never combines draw or BLAS identities.

use super::{Kind, Scene, Vertex};
use crate::{
    motion::Part,
    site::{Site, TRIANGLE_BUDGET, VERTEX_BUDGET},
};
use anyhow::{Context, Result, ensure};
use bytemuck::{Pod, Zeroable, cast_slice, cast_slice_mut};
use glam::{Mat4, Vec3};
use serde::{Deserialize, Serialize};
use std::{
    fs::{self, File},
    io::{BufReader, BufWriter, Read, Seek, SeekFrom, Write},
    path::Path,
};

mod source;
use source::Binding;
pub(crate) use source::Input;
pub(super) use source::{load_source, pack_source};

#[cfg(test)]
mod tests;

const VERSION: u32 = 2;
const MAGIC: &[u8; 8] = b"MMERGE02";
const HEADER: u64 = 16;
const DIRECTORY: &str = "mesh_merge.json";
const STREAM: &str = "mesh_merge.bin";
const MAX_DIRECTORY: u64 = 64 << 20;
const MAX_PAGES: usize = 1 << 18;
const MAX_PAGE_ITEMS: u32 = 1 << 20;
const _: () = assert!(size_of::<Vertex>() == 64);

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Limits {
    pub max_triangles: u32,
    pub max_vertices: u32,
    /// Metres. A triangle belongs to its centroid cell and is never clipped.
    pub cell_size: f32,
}

impl Default for Limits {
    fn default() -> Self {
        Self {
            max_triangles: 16_384,
            max_vertices: 32_768,
            cell_size: 32.,
        }
    }
}

impl Limits {
    fn check(self) -> Result<()> {
        ensure!(
            (1..=MAX_PAGE_ITEMS).contains(&self.max_triangles)
                && (3..=MAX_PAGE_ITEMS).contains(&self.max_vertices)
                && self.cell_size.is_finite()
                && self.cell_size > 0.,
            "invalid mesh page limits"
        );
        Ok(())
    }
}

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Prototype {
    /// Original, zero-based scene part ID. The first offset counts triangles.
    pub part: u32,
    pub name: String,
    pub first: u32,
    pub triangles: u32,
    /// A placement supplies the world transform. Keep this local mesh separate.
    pub local: bool,
}

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Page {
    /// Lowest part ID and the complete sorted list of contributing parts.
    pub part: u32,
    pub parts: Vec<u32>,
    /// Origin and width in base cells. Local cell axes are centred at zero.
    /// The exact payload bounds, including faces crossing cell boundaries, follow.
    pub cell: [i32; 3],
    pub cell_span: u32,
    pub lo: [f32; 3],
    pub hi: [f32; 3],
    pub triangles: u32,
    pub vertices: u32,
    pub vertex_spans: u32,
    pub index_spans: u32,
    pub offset: u64,
    pub bytes: u64,
    checksum: u64,
}

impl Page {
    fn payload_bytes(&self) -> u64 {
        (u64::from(self.vertex_spans) + u64::from(self.index_spans)) * size_of::<Span>() as u64
            + u64::from(self.vertices) * size_of::<Vertex>() as u64
            + u64::from(self.triangles) * 12
    }
}

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Manifest {
    pub version: u32,
    pub limits: Limits,
    /// Global slab sizes include the parts that remain on the dynamic path.
    pub vertex_count: u32,
    pub index_count: u32,
    pub part_count: u32,
    pub static_triangles: u32,
    pub stored_vertices: u64,
    /// Unpacked vertices then nonstatic index ranges, in original slot order.
    pub remainder_offset: u64,
    pub remainder_vertices: u32,
    pub remainder_indices: u32,
    pub bytes: u64,
    pub parts: Vec<Prototype>,
    pub pages: Vec<Page>,
    binding: Option<Binding>,
    source_checksum: u64,
}

/// First destination element and number of elements, never byte offsets.
/// Index spans count individual u32 indices and always contain whole triangles.
#[repr(C)]
#[derive(Clone, Copy, Debug, PartialEq, Eq, Pod, Zeroable)]
pub struct Span {
    pub first: u32,
    pub count: u32,
}

impl Span {
    fn range(self) -> std::ops::Range<usize> {
        let first = self.first as usize;
        first..first + self.count as usize
    }
}

#[derive(Default)]
pub struct PageData {
    pub vertex_spans: Vec<Span>,
    pub index_spans: Vec<Span>,
    pub vertices: Vec<Vertex>,
    pub indices: Vec<u32>,
}

impl PageData {
    fn clear(&mut self) {
        self.vertex_spans.clear();
        self.index_spans.clear();
        self.vertices.clear();
        self.indices.clear();
    }

    fn payload(&self) -> [&[u8]; 4] {
        [
            cast_slice(&self.vertex_spans),
            cast_slice(&self.index_spans),
            cast_slice(&self.vertices),
            cast_slice(&self.indices),
        ]
    }
}

// A deterministic word checksum for accidental corruption and stale caches.
fn checksum(blocks: &[&[u8]]) -> u64 {
    fn mix(value: u64, word: u64) -> u64 {
        (value ^ word).wrapping_mul(0x100_0000_01b3).rotate_left(13)
    }
    let mut value = 0xcbf2_9ce4_8422_2325u64;
    for bytes in blocks {
        let (words, tail) = bytes.as_chunks::<8>();
        let (groups, rest) = words.as_chunks::<4>();
        // Four independent accumulators allow parallel work on long slabs.
        let mut lanes = [0u64, 1, 2, 3];
        for group in groups {
            for i in 0..4 {
                lanes[i] = mix(lanes[i], u64::from_le_bytes(group[i]));
            }
        }
        value ^= bytes.len() as u64;
        for lane in lanes {
            value = mix(value, lane);
        }
        for &word in rest {
            value = mix(value, u64::from_le_bytes(word));
        }
        for &byte in tail {
            value = mix(value, u64::from(byte));
        }
    }
    value
}

fn prototypes(
    layout: &[Part],
    site: Option<&Site>,
    vertex_count: usize,
    index_count: usize,
) -> Result<Vec<Prototype>> {
    ensure!(
        cfg!(target_endian = "little")
            && (1..=VERTEX_BUDGET).contains(&vertex_count)
            && (3..=3 * TRIANGLE_BUDGET).contains(&index_count)
            && index_count.is_multiple_of(3)
            && (1..=1024).contains(&layout.len()),
        "invalid mesh source dimensions"
    );
    let mut local = vec![false; layout.len()];
    if let Some(site) = site {
        for instance in &site.instances {
            *local
                .get_mut(instance.prototype)
                .context("invalid mesh prototype")? = true;
        }
    }
    let mut parts = Vec::new();
    let mut first = 0usize;
    for (id, p) in layout.iter().enumerate() {
        ensure!(
            !p.name.is_empty()
                && p.first as usize == first
                && p.count > 0
                && p.count as usize <= index_count / 3 - first,
            "invalid mesh part {id}"
        );
        first += p.count as usize;
        if p.kind == Kind::Static {
            ensure!(
                p.motion.is_none() && p.placement.is_finite(),
                "invalid static mesh {id}"
            );
            parts.push(Prototype {
                part: id as u32,
                name: p.name.clone(),
                first: p.first,
                triangles: p.count,
                local: local[id]
                    || site.is_some_and(|s| s.patches.contains_key(&p.name))
                    || p.placement != Mat4::IDENTITY,
            });
        }
    }
    ensure!(first == index_count / 3, "incomplete mesh source");
    Ok(parts)
}

fn source_checksum(vertices: &[Vertex], indices: &[u32]) -> u64 {
    checksum(&[cast_slice(vertices), cast_slice(indices)])
}

// Omit the holes occupied by static pages. The reader derives the same
// ranges from page membership, including any wholly unreferenced vertices.
fn remaining_vertices(
    count: usize,
    used: impl Fn(usize) -> bool,
    mut visit: impl FnMut(std::ops::Range<usize>) -> Result<()>,
) -> Result<u32> {
    let mut n = 0;
    let mut at = 0;
    while at < count {
        if used(at) {
            at += 1;
            continue;
        }
        let first = at;
        while at < count && !used(at) {
            at += 1;
        }
        visit(first..at)?;
        n += (at - first) as u32;
    }
    Ok(n)
}

fn remaining_indices(
    parts: &[Prototype],
    count: usize,
    mut visit: impl FnMut(std::ops::Range<usize>) -> Result<()>,
) -> Result<()> {
    let mut end = 0;
    for p in parts {
        let start = p.first as usize * 3;
        if start > end {
            visit(end..start)?;
        }
        end = start + p.triangles as usize * 3;
    }
    if end < count {
        visit(end..count)?;
    }
    Ok(())
}

// Keep short stretches of source topology together before the spatial sort.
// This also prevents turning adjoining triangles into isolated DMA writes.
#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
struct Run {
    cell: [i32; 3],
    cell_span: u32,
    group: u32,
    morton: u32,
    first: u32,
    part: u16,
    count: u16,
}

fn spread(mut x: u32) -> u32 {
    x = (x | (x << 16)) & 0x0300_00ff;
    x = (x | (x << 8)) & 0x0300_f00f;
    x = (x | (x << 4)) & 0x030c_30c3;
    (x | (x << 2)) & 0x0924_9249
}

fn collect_runs(
    s: &Scene,
    p: &Prototype,
    triangles: std::ops::Range<u32>,
    scale: f64,
    runs: &mut Vec<Run>,
) -> Result<()> {
    let mut last: Option<Run> = None;
    let mut low = glam::DVec3::INFINITY;
    let mut high = glam::DVec3::NEG_INFINITY;
    let begin = runs.len();
    let unit = 1. / (scale * 3. * 16.);
    let threshold = unit * unit * unit * unit;
    for t in triangles {
        let start = t as usize * 3;
        let point = |i: usize| {
            s.vertices
                .get(s.indices[start + i] as usize)
                .map(|v| v.position.truncate().as_dvec3())
                .context("mesh vertex outside slab")
        };
        let (a, b, c) = (point(0)?, point(1)?, point(2)?);
        let base = (a + b + c) * scale;
        ensure!(
            base.is_finite() && base.abs().max_element() < i32::MAX as f64,
            "invalid mesh centroid in part {}",
            p.part
        );
        low = low.min(base);
        high = high.max(base);
        // Large faces in the distant skirt can be tens of metres wide.
        // Scale by triangle area so a long thin beam stays at full detail.
        let area_squared = (b - a).cross(c - a).length_squared();
        let mut limit = threshold;
        let mut cell_span = 1u32;
        while area_squared > limit && cell_span < 1024 {
            limit *= 16.;
            cell_span *= 2;
        }
        let grid = base / f64::from(cell_span) + if p.local { 0.5 } else { 0. };
        let cell = grid.floor();
        let key = (cell * f64::from(cell_span)).as_ivec3().to_array();
        if let Some(run) = last.as_mut() {
            if run.cell == key && run.cell_span == cell_span && run.count < 32 {
                run.count += 1;
                continue;
            }
            runs.push(*run);
        }
        let [x, y, z] = ((grid - cell) * 1024.).as_uvec3().to_array();
        last = Some(Run {
            cell: key,
            cell_span,
            group: if p.local { p.part + 1 } else { 0 },
            morton: spread(x) | (spread(y) << 1) | (spread(z) << 2),
            first: t,
            part: p.part as u16,
            count: 1,
        });
    }
    runs.extend(last);
    // Preserve original mesh locality for buildings and small props. A
    // broad terrain mesh benefits from sub-cell Morton order instead.
    if (high - low).max_element() <= 4. {
        for run in &mut runs[begin..] {
            run.morton = 0;
        }
    }
    Ok(())
}

fn extend_run(spans: &mut Vec<Span>, first: u32, count: u32, merge: bool) {
    if merge
        && let Some(last) = spans.last_mut()
        && last.first + last.count == first
    {
        last.count += count;
    } else {
        spans.push(Span { first, count });
    }
}

struct Compiler<'a> {
    scene: &'a Scene,
    stream: BufWriter<File>,
    pages: Vec<Page>,
    offset: u64,
    stored_vertices: u64,
    seen: Vec<u8>,
    ids: Vec<u32>,
    triangles: Vec<(u32, u16)>,
    data: PageData,
}

impl Compiler<'_> {
    fn pack(&mut self, runs: &mut Vec<Run>, limits: Limits) -> Result<()> {
        runs.sort_unstable();
        let Some(mut active) = runs.first().copied() else {
            return Ok(());
        };
        for run in runs.drain(..) {
            for t in run.first..run.first + u32::from(run.count) {
                let first = t as usize * 3;
                let corners = &self.scene.indices[first..first + 3];
                let full = self.triangles.len() >= limits.max_triangles as usize
                    || (self.ids.len() + 3 > limits.max_vertices as usize
                        && self.ids.len()
                            + corners
                                .iter()
                                .enumerate()
                                .filter(|&(j, &id)| {
                                    self.seen[id as usize] != 1 && !corners[..j].contains(&id)
                                })
                                .count()
                            > limits.max_vertices as usize);
                if full
                    || active.cell != run.cell
                    || active.cell_span != run.cell_span
                    || active.group != run.group
                {
                    self.flush(active.cell, active.cell_span)?;
                    active = run;
                }
                for &id in corners {
                    if self.seen[id as usize] != 1 {
                        self.seen[id as usize] = 1;
                        self.ids.push(id);
                    }
                }
                self.triangles.push((t, run.part));
            }
        }
        self.flush(active.cell, active.cell_span)
    }

    fn flush(&mut self, cell: [i32; 3], cell_span: u32) -> Result<()> {
        ensure!(self.pages.len() < MAX_PAGES, "too many mesh pages");
        self.ids.sort_unstable();
        self.triangles.sort_unstable();
        let data = &mut self.data;
        data.clear();
        let mut lo = Vec3::INFINITY;
        let mut hi = Vec3::NEG_INFINITY;
        for id in self.ids.drain(..) {
            self.seen[id as usize] = 2;
            let v = self.scene.vertices[id as usize];
            ensure!(finite(&v), "invalid mesh material or position");
            let p = v.position.truncate();
            lo = lo.min(p);
            hi = hi.max(p);
            extend_run(&mut data.vertex_spans, id, 1, true);
            data.vertices.push(v);
        }
        let mut parts = Vec::new();
        for (t, part) in self.triangles.drain(..) {
            let id = u32::from(part);
            let same = parts.last() == Some(&id);
            if !same {
                parts.push(id);
            }
            extend_run(&mut data.index_spans, 3 * t, 3, same);
        }
        for span in &data.index_spans {
            data.indices
                .extend_from_slice(&self.scene.indices[span.range()]);
        }
        let blocks = data.payload();
        let mut page = Page {
            part: parts[0],
            parts,
            cell,
            cell_span,
            lo: lo.to_array(),
            hi: hi.to_array(),
            triangles: (data.indices.len() / 3) as u32,
            vertices: data.vertices.len() as u32,
            vertex_spans: data.vertex_spans.len() as u32,
            index_spans: data.index_spans.len() as u32,
            offset: self.offset,
            bytes: 0,
            checksum: checksum(&blocks),
        };
        page.bytes = page.payload_bytes();
        for block in blocks {
            self.stream.write_all(block)?;
        }
        self.offset += page.bytes;
        self.stored_vertices += u64::from(page.vertices);
        self.pages.push(page);
        Ok(())
    }
}

fn finite(v: &Vertex) -> bool {
    v.position.is_finite() && v.normal.is_finite() && v.color.is_finite() && v.uv.is_finite()
}

/// Compile the immutable source prototypes once. Repeated placements share
/// their page set and all moving parts retain their original upload path.
#[cfg(test)]
pub fn compile(scene: &Scene, dir: &Path, limits: Limits) -> Result<Manifest> {
    compile_bound(scene, dir, limits, None)
}

fn compile_bound(
    scene: &Scene,
    dir: &Path,
    limits: Limits,
    binding: Option<Binding>,
) -> Result<Manifest> {
    limits.check()?;
    let parts = prototypes(
        &scene.parts,
        scene.site.as_ref(),
        scene.vertices.len(),
        scene.indices.len(),
    )?;
    fs::create_dir_all(dir)?;
    let pending = dir.join(format!("{STREAM}.{}.tmp", std::process::id()));
    let staging = dir.join(format!("{DIRECTORY}.{}.tmp", std::process::id()));
    let stream = File::create_new(&pending)?;
    let result = (|| {
        let mut writer = Compiler {
            scene,
            stream: BufWriter::with_capacity(1 << 20, stream),
            pages: Vec::new(),
            offset: HEADER,
            stored_vertices: 0,
            seen: vec![0; scene.vertices.len()],
            ids: Vec::new(),
            triangles: Vec::new(),
            data: PageData::default(),
        };
        writer.stream.write_all(MAGIC)?;
        writer.stream.write_all(&[0; 8])?;
        let mut runs = Vec::new();
        let scale = 1. / (3. * f64::from(limits.cell_size));
        // Bound scratch memory even with alternating cells on every face.
        const BATCH: usize = 1 << 20;
        for p in &parts {
            let mut first = p.first;
            let end = p.first + p.triangles;
            while first < end {
                let last = end.min(first + BATCH as u32);
                collect_runs(scene, p, first..last, scale, &mut runs)?;
                if runs.len() >= BATCH {
                    writer.pack(&mut runs, limits)?;
                }
                first = last;
            }
        }
        writer.pack(&mut runs, limits)?;
        drop(runs);
        let static_triangles: u32 = parts.iter().map(|p| p.triangles).sum();
        let remainder_indices = scene.indices.len() as u32 - 3 * static_triangles;
        let remainder_vertices = remaining_vertices(
            scene.vertices.len(),
            |i| writer.seen[i] != 0,
            |r| {
                let vertices = &scene.vertices[r];
                ensure!(vertices.iter().all(finite), "invalid mesh remainder vertex");
                writer.stream.write_all(cast_slice(vertices))?;
                Ok(())
            },
        )?;
        remaining_indices(&parts, scene.indices.len(), |r| {
            let indices = &scene.indices[r];
            ensure!(
                indices
                    .iter()
                    .all(|&id| (id as usize) < scene.vertices.len()),
                "invalid mesh remainder indices"
            );
            writer.stream.write_all(cast_slice(indices))?;
            Ok(())
        })?;
        let manifest = Manifest {
            version: VERSION,
            limits,
            vertex_count: scene.vertices.len() as u32,
            index_count: scene.indices.len() as u32,
            part_count: scene.parts.len() as u32,
            static_triangles,
            remainder_offset: writer.offset,
            remainder_vertices,
            remainder_indices,
            stored_vertices: writer.stored_vertices,
            bytes: writer.offset
                + u64::from(remainder_vertices) * 64
                + u64::from(remainder_indices) * 4,
            parts,
            pages: writer.pages,
            binding,
            source_checksum: source_checksum(&scene.vertices, &scene.indices),
        };
        manifest.validate()?;
        let bytes = serde_json::to_vec(&manifest)?;
        ensure!(
            bytes.len() as u64 <= MAX_DIRECTORY,
            "mesh directory too large"
        );
        writer.stream.seek(SeekFrom::Start(MAGIC.len() as u64))?;
        writer
            .stream
            .write_all(&checksum(&[&bytes]).to_le_bytes())?;
        writer.stream.flush()?;
        drop(writer.stream);
        fs::write(&staging, bytes)?;
        fs::rename(&pending, dir.join(STREAM))?;
        fs::rename(&staging, dir.join(DIRECTORY))?;
        Ok(manifest)
    })();
    if result.is_err() {
        let _ = fs::remove_file(pending);
        let _ = fs::remove_file(staging);
    }
    result
}

impl Manifest {
    fn prototype(&self, id: u32) -> Result<&Prototype> {
        let index = self
            .parts
            .binary_search_by_key(&id, |p| p.part)
            .ok()
            .context("unknown page part")?;
        Ok(&self.parts[index])
    }

    fn validate(&self) -> Result<()> {
        self.limits.check()?;
        ensure!(
            self.version == VERSION,
            "unsupported MeshMerge directory version {}. Repack with --mesh-merge in a fresh directory",
            self.version
        );
        ensure!(
            cfg!(target_endian = "little")
                && (1..=VERTEX_BUDGET).contains(&(self.vertex_count as usize))
                && (3..=TRIANGLE_BUDGET * 3).contains(&(self.index_count as usize))
                && self.index_count.is_multiple_of(3)
                && (1..=1024).contains(&self.part_count)
                && self.parts.len() <= self.part_count as usize
                && self.pages.len() <= MAX_PAGES,
            "invalid mesh directory"
        );
        let mut source = 0;
        let mut end = 0;
        let mut next = 0;
        for p in &self.parts {
            ensure!(
                p.part >= next
                    && p.part < self.part_count
                    && !p.name.is_empty()
                    && p.first >= end
                    && p.first < self.index_count / 3
                    && p.triangles > 0
                    && p.triangles <= self.index_count / 3 - p.first,
                "invalid static mesh range"
            );
            next = p.part + 1;
            end = p.first + p.triangles;
            source += p.triangles;
        }
        let mut offset = HEADER;
        let mut vertices = 0u64;
        let mut triangles = 0u64;
        for p in &self.pages {
            let lo = Vec3::from(p.lo);
            let hi = Vec3::from(p.hi);
            ensure!(
                p.cell_span.is_power_of_two()
                    && p.cell_span <= 1024
                    && p.offset == offset
                    && p.bytes == p.payload_bytes()
                    && (1..=self.limits.max_triangles).contains(&p.triangles)
                    && (1..=self.limits.max_vertices.min(self.vertex_count)).contains(&p.vertices)
                    && (1..=p.vertices).contains(&p.vertex_spans)
                    && (1..=p.triangles).contains(&p.index_spans)
                    && p.vertices <= 3 * p.triangles
                    && lo.is_finite()
                    && hi.is_finite()
                    && lo.cmple(hi).all()
                    && p.parts.first() == Some(&p.part)
                    && p.parts.len() <= p.index_spans as usize
                    && p.parts.windows(2).all(|pair| pair[0] < pair[1]),
                "invalid mesh page at byte {}",
                offset
            );
            for &id in &p.parts {
                let proto = self.prototype(id)?;
                ensure!(!proto.local || p.parts.len() == 1, "merged local mesh");
            }
            offset += p.bytes;
            triangles += u64::from(p.triangles);
            vertices += u64::from(p.vertices);
        }
        ensure!(
            source == self.static_triangles
                && triangles == u64::from(source)
                && vertices == self.stored_vertices
                && self.remainder_vertices <= self.vertex_count
                && self.remainder_indices == self.index_count - 3 * source
                && offset == self.remainder_offset
                && self.bytes
                    == offset
                        + u64::from(self.remainder_vertices) * 64
                        + u64::from(self.remainder_indices) * 4,
            "inconsistent mesh totals"
        );
        Ok(())
    }
}

pub struct Reader {
    manifest: Manifest,
    file: File,
    used: Vec<u8>,
}

impl Reader {
    pub fn open(dir: &Path) -> Result<Self> {
        let mut file = File::open(dir.join(STREAM))?;
        let mut header = [0; HEADER as usize];
        file.read_exact(&mut header)?;
        ensure!(
            &header[..8] == MAGIC,
            "unsupported MeshMerge stream. Repack with --mesh-merge in a fresh directory (expected version {VERSION})"
        );
        let mut directory = File::open(dir.join(DIRECTORY))?;
        let length = directory.metadata()?.len();
        ensure!(
            length > 0 && length <= MAX_DIRECTORY,
            "invalid mesh directory size"
        );
        let mut bytes = vec![0; length as usize];
        directory.read_exact(&mut bytes)?;
        ensure!(
            header[8..] == checksum(&[&bytes]).to_le_bytes(),
            "mesh directory mismatch"
        );
        let manifest: Manifest = serde_json::from_slice(&bytes)?;
        manifest.validate()?;
        ensure!(
            file.metadata()?.len() == manifest.bytes,
            "incorrect mesh stream length"
        );
        Ok(Self {
            used: vec![0; manifest.vertex_count as usize],
            manifest,
            file,
        })
    }

    pub fn manifest(&self) -> &Manifest {
        &self.manifest
    }

    /// Compare descriptor metadata before allocating or reading the slabs.
    pub fn validate_layout(
        &self,
        parts: &[Part],
        site: Option<&Site>,
        vertex_count: usize,
        index_count: usize,
    ) -> Result<()> {
        let m = &self.manifest;
        ensure!(
            vertex_count == m.vertex_count as usize
                && index_count == m.index_count as usize
                && parts.len() == m.part_count as usize
                && prototypes(parts, site, vertex_count, index_count)? == m.parts,
            "mesh stream does not match layout"
        );
        Ok(())
    }

    /// Reject stale original slots even when counts and part names match.
    #[cfg(test)]
    pub fn validate_scene(&self, scene: &Scene) -> Result<()> {
        self.validate_layout(
            &scene.parts,
            scene.site.as_ref(),
            scene.vertices.len(),
            scene.indices.len(),
        )?;
        ensure!(
            source_checksum(&scene.vertices, &scene.indices) == self.manifest.source_checksum,
            "mesh stream does not match scene"
        );
        Ok(())
    }

    /// On success the packed payload follows its corresponding span list.
    /// A rejected page never leaves partially valid output for the uploader.
    pub fn read_page(&mut self, page_id: usize, dst: &mut PageData) -> Result<()> {
        let result = self.read_at(page_id, dst);
        if result.is_err() {
            dst.clear();
        }
        result
    }

    fn read_at(&mut self, page_id: usize, dst: &mut PageData) -> Result<()> {
        let page = self
            .manifest
            .pages
            .get(page_id)
            .context("unknown mesh page")?;
        self.file.seek(SeekFrom::Start(page.offset))?;
        dst.read(&mut self.file, page, &self.manifest, &mut self.used)
    }
}

// Packed occupancy maps cost one bit per source slot, not a second slab.
struct Slots(Vec<u64>);

impl Slots {
    fn new(n: usize) -> Self {
        Self(vec![0; n.div_ceil(64)])
    }
    fn marked(&self, slot: usize) -> bool {
        self.0[slot / 64] & (1u64 << (slot % 64)) != 0
    }
    fn insert(&mut self, slot: usize) -> bool {
        let mask = 1u64 << (slot % 64);
        let word = &mut self.0[slot / 64];
        let fresh = *word & mask == 0;
        *word |= mask;
        fresh
    }
}

impl Reader {
    /// Scatter only the original static slots. Shared vertices must agree
    /// bit for bit and each static primitive must have exactly one owner.
    /// Discard partially filled buffers if an I/O or validation error occurs.
    #[cfg(test)]
    pub fn restore(&mut self, vertices: &mut [Vertex], indices: &mut [u32]) -> Result<()> {
        self.restore_static(vertices, indices).map(|_| ())
    }

    fn restore_static(&mut self, vertices: &mut [Vertex], indices: &mut [u32]) -> Result<Slots> {
        ensure!(
            vertices.len() == self.manifest.vertex_count as usize
                && indices.len() == self.manifest.index_count as usize,
            "incorrect mesh slab sizes"
        );
        let mut seen = Slots::new(vertices.len());
        let mut faces = Slots::new(indices.len() / 3);
        let mut unique = 0;
        let mut total = 0;
        let mut data = PageData::default();
        for id in 0..self.manifest.pages.len() {
            self.read_page(id, &mut data)?;
            let mut payload = data.vertices.iter();
            for span in &data.vertex_spans {
                for slot in span.range() {
                    let v = payload.next().context("truncated vertex run")?;
                    if seen.insert(slot) {
                        vertices[slot] = *v;
                        unique += 1;
                    } else {
                        ensure!(
                            bytemuck::bytes_of(&vertices[slot]) == bytemuck::bytes_of(v),
                            "inconsistent shared mesh vertex"
                        );
                    }
                }
            }
            let mut start = 0;
            for span in &data.index_spans {
                let range = span.range();
                ensure!(
                    (range.start / 3..range.end / 3).all(|t| faces.insert(t)),
                    "overlapping mesh triangles"
                );
                let end = start + span.count as usize;
                indices[range].copy_from_slice(&data.indices[start..end]);
                start = end;
                total += span.count / 3;
            }
        }
        // read_page already restricts spans to the declared static parts.
        // Unique, in-range slots with the exact count leave no internal gaps.
        ensure!(
            total == self.manifest.static_triangles
                && unique == self.manifest.vertex_count - self.manifest.remainder_vertices,
            "incomplete mesh pages"
        );
        Ok(seen)
    }

    /// Restore the complete source without allocating a duplicate geometry slab.
    pub fn restore_all(&mut self, vertices: &mut [Vertex], indices: &mut [u32]) -> Result<()> {
        let seen = self.restore_static(vertices, indices)?;
        self.file
            .seek(SeekFrom::Start(self.manifest.remainder_offset))?;
        let mut rest = BufReader::with_capacity(1 << 20, &mut self.file);
        remaining_vertices(
            vertices.len(),
            |i| seen.marked(i),
            |r| {
                let dst = &mut vertices[r];
                rest.read_exact(cast_slice_mut(dst))?;
                ensure!(dst.iter().all(finite), "nonfinite mesh remainder");
                Ok(())
            },
        )?;
        remaining_indices(&self.manifest.parts, indices.len(), |r| {
            let dst = &mut indices[r];
            rest.read_exact(cast_slice_mut(dst))?;
            ensure!(
                dst.iter().all(|&id| (id as usize) < vertices.len()),
                "invalid dynamic mesh indices"
            );
            Ok(())
        })?;
        ensure!(
            source_checksum(vertices, indices) == self.manifest.source_checksum,
            "restored mesh checksum mismatch"
        );
        Ok(())
    }
}

fn read_items<T: Pod>(file: &mut File, out: &mut Vec<T>, count: u32) -> Result<()> {
    let count = count as usize;
    // Reuse the initialized prefix between pages. read_exact overwrites all of it.
    out.try_reserve(count.saturating_sub(out.len()))?;
    out.resize(count, T::zeroed());
    file.read_exact(cast_slice_mut(out))?;
    Ok(())
}

fn check_spans(spans: &[Span], limit: u32, expected: usize, step: u32) -> Result<()> {
    let mut end = 0;
    let mut total = 0;
    for &span in spans {
        ensure!(
            span.first >= end
                && span.first < limit
                && span.count > 0
                && span.count <= limit - span.first
                && span.first.is_multiple_of(step)
                && span.count.is_multiple_of(step),
            "invalid mesh destination run"
        );
        end = span.first + span.count;
        total += span.count as usize;
    }
    ensure!(total == expected, "incorrect mesh run length");
    Ok(())
}

impl PageData {
    fn read(&mut self, file: &mut File, page: &Page, m: &Manifest, used: &mut [u8]) -> Result<()> {
        read_items(file, &mut self.vertex_spans, page.vertex_spans)?;
        read_items(file, &mut self.index_spans, page.index_spans)?;
        read_items(file, &mut self.vertices, page.vertices)?;
        read_items(file, &mut self.indices, page.triangles * 3)?;
        ensure!(
            checksum(&self.payload()) == page.checksum,
            "mesh page checksum mismatch"
        );
        check_spans(&self.vertex_spans, m.vertex_count, self.vertices.len(), 1)?;
        check_spans(&self.index_spans, m.index_count, self.indices.len(), 3)?;

        let mut parts = page.parts.iter();
        let mut p = m.prototype(*parts.next().context("empty mesh page")?)?;
        let mut found = false;
        for span in &self.index_spans {
            if span.first / 3 >= p.first + p.triangles {
                ensure!(found, "missing mesh part");
                p = m.prototype(*parts.next().context("misplaced mesh indices")?)?;
            }
            ensure!(
                span.first / 3 >= p.first && (span.first + span.count) / 3 <= p.first + p.triangles,
                "mesh run crosses a part boundary"
            );
            found = true;
        }
        ensure!(parts.next().is_none(), "unused mesh page part");

        let mut lo = Vec3::INFINITY;
        let mut hi = Vec3::NEG_INFINITY;
        for v in &self.vertices {
            ensure!(finite(v), "invalid mesh vertex");
            lo = lo.min(v.position.truncate());
            hi = hi.max(v.position.truncate());
        }
        ensure!(
            lo.to_array() == page.lo && hi.to_array() == page.hi,
            "mesh page bounds mismatch"
        );

        // Validate both directions of the vertex membership relation without
        // clearing the whole scene-sized scratch array for each page.
        for span in &self.vertex_spans {
            used[span.range()].fill(1);
        }
        let mut seen = 0;
        let valid = self
            .indices
            .iter()
            .all(|&id| match used.get_mut(id as usize) {
                Some(slot) if *slot != 0 => {
                    if *slot == 1 {
                        seen += 1;
                        *slot = 2;
                    }
                    true
                }
                _ => false,
            });
        for span in &self.vertex_spans {
            used[span.range()].fill(0);
        }
        ensure!(
            valid && seen == self.vertices.len(),
            "mesh page references missing or extra vertices"
        );
        Ok(())
    }
}
