//! Derive leaf bending planes once at load time, then update only the
//! vertex positions and normals inside the native GPU vertex buffer.
use super::Staging;
use crate::{
    gpu::{Buffer, Gpu, Usage},
    motion::Kind,
    scene::Scene,
};
use anyhow::{Context, Result, ensure};
use ash::{util::read_spv, vk};
use bytemuck::{Pod, Zeroable};
use glam::Vec3;
use std::{collections::BTreeMap, io::Cursor, rc::Rc};

#[cfg(test)]
mod tests;

#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct Driver {
    rest: Vec3,
    vertex: u32,
    normal: Vec3,
    wind: u32,
    pivot: Vec3,
    phase: f32,
    hinge: Vec3,
    flex: f32,
}
const _: () = assert!(size_of::<Driver>() == 64);

#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct Pose {
    time: f32,
    previous: f32,
    height: f32,
    count: u32,
    flags: u32,
    trunk_share: f32,
    crown_wave: [f32; 2],
    stream_prefix: u32,
    previous_base: u32,
}
const _: () = assert!(size_of::<Pose>() == 40);

// Some TreeGen twig caps have edges only a few micrometres long. A single
// ulp at crown height can be large relative to their lengths. Evaluate
// motion at one endpoint for these tiny connected groups and add the original
// offsets back. Position keys keep coincident vertices on UV seams together.
type Point = [u32; 3];

#[derive(Default)]
struct WoodOrigins(BTreeMap<Point, Point>);

impl WoodOrigins {
    fn key(p: Vec3) -> Point {
        p.to_array().map(|v| (v + 0.).to_bits())
    }

    fn root(&mut self, p: Vec3) -> Point {
        let start = Self::key(p);
        let mut end = start;
        while let Some(next) = self.0.get(&end) {
            end = *next;
        }
        if end != start {
            self.0.insert(start, end);
        }
        end
    }

    fn link(&mut self, a: Vec3, b: Vec3) {
        // Ground points are absolute constraints. Even a neighbour a few
        // micrometres above the plane would impart some vertical motion.
        if a.z <= 0. || b.z <= 0. {
            return;
        }
        let (a, b) = (self.root(a), self.root(b));
        if a != b {
            self.0.insert(a.max(b), a.min(b));
        }
    }

    fn origin(&mut self, p: Vec3, tolerance: f32) -> Vec3 {
        let q = Vec3::from_array(self.root(p).map(f32::from_bits));
        // Long chains cannot turn an entire branch into a translating patch.
        if p.distance_squared(q) <= 4. * tolerance * tolerance {
            q
        } else {
            p
        }
    }
}

// TreeGen builds each regular grid from the centre of its first UV row.
// The other basal points are the curled sides of the blade. Detailed
// stalks have a ring at the base with one repeated point on the UV seam.
fn endpoint(s: &Scene, blade: &[Driver], weight: u32) -> Vec3 {
    let points = blade.iter().filter(|v| v.wind & 255 == weight);
    let first = points.clone().next().unwrap();
    if weight == 0 || weight == 255 {
        let u = |v: &Driver| s.vertices[v.vertex as usize].uv.x;
        let (lo, hi) = points.clone().fold((u(first), u(first)), |(lo, hi), v| {
            (lo.min(u(v)), hi.max(u(v)))
        });
        let middle = (lo + hi) * 0.5;
        if hi > lo
            && let Some(p) = points.clone().find(|p| (u(p) - middle).abs() < 1e-6)
        {
            return p.rest;
        }
    }
    let mut sum = Vec3::ZERO;
    let mut count = 1;
    for v in points.filter(|v| v.rest != first.rest) {
        sum += v.rest - first.rest;
        count += 1;
    }
    first.rest + sum / count as f32
}

// A detailed compound leaf contains separate mesh islands for its rachis
// and leaflets. TGE1 writes all these vertices together with the same packed
// phase, flex and span. Resolve consecutive runs, never merging separate
// leaves elsewhere in the crown whose packed values happen to collide.
fn bind_blade(s: &Scene, blade: &mut [Driver], normal: Vec3) {
    let weight = |v: &Driver| v.wind & 255;
    let pivot = endpoint(s, blade, blade.iter().map(weight).min().unwrap());
    let head = endpoint(s, blade, blade.iter().map(weight).max().unwrap());
    let hinge = (head - pivot).cross(normal).normalize_or_zero();
    let phase = ((blade[0].wind >> 8) & 255) as f32 / 255. * std::f32::consts::TAU;
    let flex = ((blade[0].wind >> 16) & 255) as f32 / 255.;
    for v in blade {
        // A degenerate or uniformly weighted patch follows the branch alone.
        if hinge == Vec3::ZERO {
            v.wind = 0;
        } else {
            v.pivot = pivot;
            v.hinge = hinge;
            v.phase = phase;
            v.flex = flex;
        }
    }
}

fn drivers(s: &Scene) -> Result<Vec<Driver>> {
    let p = |i: u32| s.vertices[i as usize].position.truncate();
    // Find the foliage span while measuring its height. In a village this
    // excludes millions of immutable vertices before the planted trees.
    let foliage = s.parts.iter().filter(|part| part.kind == Kind::Foliage);
    let (mut first, mut end, mut height) = (s.vertices.len(), 0, 0f32);
    for &id in foliage.clone().flat_map(|part| super::triangles(s, part)) {
        first = first.min(id as usize);
        end = end.max(id as usize + 1);
        height = height.max(p(id).z);
    }
    if end == 0 {
        return Ok(Vec::new());
    }
    let tolerance = (64. * f32::EPSILON * height).min(1e-4);
    let mut wood = WoodOrigins::default();
    let wind = &s.wind[first..end];
    let local = |id: u32| id as usize - first;
    let mut used = vec![false; wind.len()];
    let mut normals = vec![Vec3::ZERO; wind.len()];
    let mut count = 0;
    // Preserve all intervening wind words, including unused vertices and
    // static gaps. Equal phase keys in separate runs are different blades.
    let mut group = vec![0u32; wind.len()];
    for i in 1..wind.len() {
        group[i] = group[i - 1] + u32::from(wind[i - 1] >> 8 != wind[i] >> 8);
    }
    for part in foliage {
        for tri in super::triangles(s, part).chunks_exact(3) {
            for &id in tri {
                let slot = &mut used[local(id)];
                count += usize::from(!*slot);
                *slot = true;
            }
            if tri.iter().any(|&id| s.wind[id as usize] >> 24 != 0) {
                let a = local(tri[0]);
                ensure!(
                    tri.iter().all(|&id| group[local(id)] == group[a]),
                    "inconsistent blade phase, flex or span"
                );
                let e1 = p(tri[1]) - p(tri[0]);
                let e2 = p(tri[2]) - p(tri[0]);
                // Sum once per face. The whole shoot defines the plane,
                // including leaflets whose own attachment has nonzero weight.
                normals[a] += e1.cross(e2);
            } else {
                let [a, b, c] = [p(tri[0]), p(tri[1]), p(tri[2])];
                for (x, y) in [(a, b), (b, c), (c, a)] {
                    if x != y && x.distance_squared(y) < tolerance * tolerance {
                        wood.link(x, y);
                    }
                }
            }
        }
    }
    // Check static ownership after marking every moving vertex. This also
    // catches shared points when static parts occur before the first tree.
    for part in s.parts.iter().filter(|part| part.kind != Kind::Foliage) {
        ensure!(
            super::triangles(s, part).iter().all(|&id| {
                let i = id as usize;
                i < first || i >= end || !used[i - first]
            }),
            "vertex shared by static and deforming geometry"
        );
    }
    let mut out = Vec::with_capacity(count);
    for (offset, live) in used.into_iter().enumerate() {
        if live {
            let i = first + offset;
            let v = s.vertices[i];
            out.push(Driver {
                rest: v.position.truncate(),
                vertex: i as u32,
                normal: v.normal.truncate(),
                wind: s.wind[i],
                pivot: if s.wind[i] >> 24 == 0 {
                    wood.origin(v.position.truncate(), tolerance)
                } else {
                    v.position.truncate()
                },
                phase: 0.,
                hinge: Vec3::ZERO,
                flex: 0.,
            });
        }
    }
    for blade in out.chunk_by_mut(|a, b| group[local(a.vertex)] == group[local(b.vertex)]) {
        if blade[0].wind >> 24 != 0 {
            let normal = blade.iter().map(|v| normals[local(v.vertex)]).sum();
            bind_blade(s, blade, normal);
        }
    }
    Ok(out)
}

/// Drivers are emitted in global vertex order. Retain intervening gaps so
/// one subtraction resolves any foliage corner, including after a seek.
fn previous_span(rig: &[Driver], prefix: u32) -> Result<std::ops::Range<u32>> {
    let first = rig.first().context("empty wind rig")?.vertex;
    let last = rig.last().unwrap().vertex;
    ensure!(first >= prefix, "moving vertex in immutable prefix");
    Ok(first..last + 1)
}

#[test]
fn noncontiguous_planting_keeps_global_ids_and_distinct_blades() -> Result<()> {
    use crate::{motion::Part, scene::Vertex};

    let mut scene = Scene::load(std::path::Path::new("fixtures/room/room.json"))?;
    scene.vertices = vec![Vertex::zeroed(); 15];
    scene.wind = vec![0; 15];
    // Equal packed blade keys on either side of an unrelated static island.
    // Reverse their part order. Drivers must still be ordered by vertex ID.
    scene.indices = vec![0, 1, 2, 9, 10, 11, 6, 7, 8, 3, 4, 5, 12, 13, 14];
    scene.parts = vec![
        Part::new("before", 0, 1, Kind::Static),
        Part::new("second", 1, 1, Kind::Foliage),
        Part::new("between", 2, 1, Kind::Static),
        Part::new("first", 3, 1, Kind::Foliage),
        Part::new("after", 4, 1, Kind::Static),
    ];
    for (start, root, across, along) in [
        (3, Vec3::Z, Vec3::X, Vec3::Y),
        (9, 3. * Vec3::Z, Vec3::Z, Vec3::X),
    ] {
        for (j, p) in [root, root + across, root + along].into_iter().enumerate() {
            scene.vertices[start + j].position = p.extend(1.);
            scene.wind[start + j] = 0x0181_3f00 | [0, 127, 255][j];
        }
    }
    let rig = drivers(&scene)?;
    assert!(rig.iter().map(|v| v.vertex).eq([3, 4, 5, 9, 10, 11]));
    assert_eq!(previous_span(&rig, 0)?, 3..12);
    assert!(
        rig[..3]
            .iter()
            .all(|v| v.pivot == Vec3::Z && v.hinge == Vec3::X)
    );
    assert!(
        rig[3..]
            .iter()
            .all(|v| v.pivot == 3. * Vec3::Z && v.hinge == Vec3::Z)
    );
    // Neither an earlier nor a later static part may share a moving point.
    scene.indices[0] = 3;
    assert!(drivers(&scene).is_err());
    scene.indices[0] = 0;
    scene.indices[14] = 11;
    assert!(drivers(&scene).is_err());
    Ok(())
}

#[test]
fn motion_history_uses_identical_offsets_with_or_without_streaming() -> Result<()> {
    let rig = [2050, 2051, 3080].map(|vertex| Driver {
        vertex,
        ..Driver::zeroed()
    });
    for prefix in [0, 1024, 2048] {
        let span = previous_span(&rig, prefix)?;
        assert_eq!(span, 2050..3081);
        assert!(rig.iter().map(|v| v.vertex - span.start).eq([0, 1, 1030]));
    }
    assert!(previous_span(&rig, 3072).is_err());
    assert!(previous_span(&[], 0).is_err());
    Ok(())
}

pub(super) struct Deformer {
    rig: Buffer,
    pub previous: Buffer,
    pub previous_base: u32,
    stream_prefix: u32,
    count: u32,
    height: f32,
    trunk_share: f32,
    layout: vk::PipelineLayout,
    pipe: vk::Pipeline,
    dsl: vk::DescriptorSetLayout,
    pool: vk::DescriptorPool,
    set: vk::DescriptorSet,
    times: [f32; 2],
}

impl Drop for Deformer {
    fn drop(&mut self) {
        unsafe {
            let d = &self.rig.gpu.dev;
            d.destroy_pipeline(self.pipe, None);
            d.destroy_pipeline_layout(self.layout, None);
            d.destroy_descriptor_pool(self.pool, None);
            d.destroy_descriptor_set_layout(self.dsl, None);
        }
    }
}

impl Deformer {
    pub fn new(
        g: &Rc<Gpu>,
        stage: &mut Staging<'_>,
        s: &Scene,
        vertices: &Buffer,
        stream_prefix: u32,
    ) -> Result<Option<Self>> {
        if !s.parts.iter().any(|part| part.kind == Kind::Foliage) {
            return Ok(None);
        }
        ensure!(
            s.wind.len() == s.vertices.len(),
            "expected one wind word per vertex"
        );
        let data = drivers(s)?;
        let history = previous_span(&data, stream_prefix)?;
        let height = data
            .iter()
            .map(|v| v.rest.z)
            .fold(0f32, f32::max)
            .max(0.001);
        let count = data.len() as u32;
        // Bound axial compression for unusually broad crowns. The elder's
        // main trunk carries 80% of the deflection at the crown centre.
        let radius = data
            .iter()
            .map(|v| v.rest.truncate().length_squared())
            .fold(0f32, f32::max)
            .sqrt();
        let trunk_share = (height / height.max(radius)).min(0.8);
        let rig = stage.upload(&data, Usage::empty())?;
        let previous = Buffer::new(
            g,
            history.len() as u64 * 16,
            Usage::STORAGE_BUFFER | Usage::TRANSFER_SRC,
            false,
        )?;
        let mut out = Self {
            rig,
            previous,
            previous_base: history.start,
            stream_prefix,
            count,
            height,
            trunk_share,
            layout: vk::PipelineLayout::null(),
            pipe: vk::Pipeline::null(),
            dsl: vk::DescriptorSetLayout::null(),
            pool: vk::DescriptorPool::null(),
            set: vk::DescriptorSet::null(),
            times: [0.; 2],
        };
        out.setup(vertices)?;
        Ok(Some(out))
    }

    fn setup(&mut self, vertices: &Buffer) -> Result<()> {
        let shader = include_bytes!(concat!(env!("OUT_DIR"), "/deform.spv"));
        let code = read_spv(&mut Cursor::new(shader))?;
        let d = &self.rig.gpu.dev;
        let storage = vk::DescriptorType::STORAGE_BUFFER;
        let compute = vk::ShaderStageFlags::COMPUTE;
        let bindings = [0, 1, 2].map(|binding| {
            vk::DescriptorSetLayoutBinding::default()
                .binding(binding)
                .descriptor_type(storage)
                .descriptor_count(1)
                .stage_flags(compute)
        });
        unsafe {
            self.dsl = d.create_descriptor_set_layout(
                &vk::DescriptorSetLayoutCreateInfo::default().bindings(&bindings),
                None,
            )?;
            let counts = [vk::DescriptorPoolSize::default()
                .ty(storage)
                .descriptor_count(3)];
            self.pool = d.create_descriptor_pool(
                &vk::DescriptorPoolCreateInfo::default()
                    .max_sets(1)
                    .pool_sizes(&counts),
                None,
            )?;
            self.set = d.allocate_descriptor_sets(
                &vk::DescriptorSetAllocateInfo::default()
                    .descriptor_pool(self.pool)
                    .set_layouts(&[self.dsl]),
            )?[0];
            let buffers = [&self.rig, vertices, &self.previous].map(Buffer::desc);
            let writes = [0, 1, 2].map(|i| {
                vk::WriteDescriptorSet::default()
                    .dst_set(self.set)
                    .dst_binding(i)
                    .descriptor_type(storage)
                    .buffer_info(&buffers[i as usize])
            });
            d.update_descriptor_sets(&writes, &[]);
            let constants = [vk::PushConstantRange::default()
                .stage_flags(compute)
                .size(size_of::<Pose>() as u32)];
            self.layout = d.create_pipeline_layout(
                &vk::PipelineLayoutCreateInfo::default()
                    .set_layouts(&[self.dsl])
                    .push_constant_ranges(&constants),
                None,
            )?;
            let module =
                d.create_shader_module(&vk::ShaderModuleCreateInfo::default().code(&code), None)?;
            let stage = vk::PipelineShaderStageCreateInfo::default()
                .stage(compute)
                .module(module)
                .name(c"main");
            let result = d.create_compute_pipelines(
                vk::PipelineCache::null(),
                &[vk::ComputePipelineCreateInfo::default()
                    .layout(self.layout)
                    .stage(stage)],
                None,
            );
            d.destroy_shader_module(module, None);
            self.pipe = result.map_err(|(_, err)| err)?[0];
        }
        Ok(())
    }

    pub fn initial(&self, cmd: vk::CommandBuffer) {
        // Fill every referenced position from the staged bind pose.
        self.dispatch(cmd, [0.; 2]);
    }

    pub fn changed(&self, times: [f32; 2]) -> bool {
        times != self.times
    }

    pub fn advance(&mut self, cmd: vk::CommandBuffer, times: [f32; 2]) -> bool {
        let moved = times[0] != self.times[0];
        self.dispatch(cmd, times);
        self.times = times;
        moved
    }

    fn dispatch(&self, cmd: vk::CommandBuffer, times: [f32; 2]) {
        let d = &self.rig.gpu.dev;
        let bind = vk::PipelineBindPoint::COMPUTE;
        let pose = Pose {
            time: times[0],
            previous: times[1],
            height: self.height,
            count: self.count,
            flags: u32::from(times[0] != self.times[0])
                | (u32::from(times[1] == self.times[0]) << 1),
            trunk_share: self.trunk_share,
            // Wind at the crown centre, shared by all trunk cross sections.
            crown_wave: times.map(|t| {
                0.29 + 0.68 * (1.72 * t + 0.06 * self.height).sin()
                    + 0.31 * (2.45 * t + 0.91 * self.height).sin()
            }),
            stream_prefix: self.stream_prefix,
            previous_base: self.previous_base,
        };
        unsafe {
            d.cmd_bind_pipeline(cmd, bind, self.pipe);
            d.cmd_bind_descriptor_sets(cmd, bind, self.layout, 0, &[self.set], &[]);
            d.cmd_push_constants(
                cmd,
                self.layout,
                vk::ShaderStageFlags::COMPUTE,
                0,
                bytemuck::bytes_of(&pose),
            );
            d.cmd_dispatch(cmd, self.count.div_ceil(128), 1, 1);
        }
    }
}
