use crate::{
    accel::World,
    clock,
    gpu::{Buffer, Gpu, Queue, Usage},
    motion::{Kind, Part, Pose, Time},
    scene::{AT_FIRST, Camera, ROOMS, Scene, slim::Source},
};
use anyhow::{Context, Result, ensure};
use ash::{
    util::read_spv,
    vk::{self, AccessFlags as Access, DescriptorType as Dt, PipelineStageFlags as Stage},
};
use bytemuck::{Pod, Zeroable};
use glam::{Mat4, UVec4, Vec4};
use std::{
    io::{Cursor, Write},
    sync::Arc,
};

pub const OPAQUE_RESPONSE: &str = "projected_v1";

#[cfg(test)]
mod breeze_test;
#[cfg(test)]
mod dawn_test;
pub(crate) mod diagnostics;
mod fire;
pub use fire::{CARRIED, Coals, FLAME_POINTS, Flame, Iron};
#[cfg(test)]
mod ground_test;
#[cfg(test)]
mod hearth_test;
mod held;
mod history;
mod launch;
#[cfg(test)]
mod leak_test;
mod meter;
pub use meter::Seen;
mod residency;
mod smoke;
mod sparks;
pub use sparks::Spark;
mod ripples;
pub use ripples::Ripples;
#[cfg(test)]
mod steel_test;
mod survey;
pub use survey::Survey;
mod vertex_cache;
use vertex_cache::Cache;

/// Match the film tag in frame.glsl, including placements beyond 65,535.
fn object_number(tag: u32) -> u32 {
    (tag & 0xffff) | ((tag >> 4) & 0x0fff_0000)
}

#[test]
fn placement_tags_keep_flags_clear_across_the_sixteen_bit_boundary() {
    for index in [1_u32, 65535, 65536, 65537, 88900, 524288, 1048576] {
        let tag = (index & 0xffff) | ((index & 0x0fff_0000) << 4);
        assert_eq!(tag & 0xf_0000, 0);
        assert_ne!(tag, 0);
        for flags in 0..16 {
            assert_eq!(object_number(tag | (flags << 16)), index);
        }
    }
}

#[test]
fn ray_queries_reject_nonfinite_origins_and_directions() {
    let shader = include_str!("../shaders/visibility.glsl");
    let (before, _) = shader.split_once("rayQueryInitializeEXT").unwrap();
    let (check, query) = before.split_once("bool query(").unwrap();
    assert!(check.contains("0x7f800000u"));
    assert!(check.contains("all(notEqual(floatBitsToUint(v)&uvec3(most),uvec3(most)))"));
    assert!(query.contains("if(!isNumber(o) || !isNumber(d))return false;"));
}

mod listen;
mod place;
mod power;
mod presentation_check;
pub use place::{Form, Over, Place};
mod rain;
mod sky;
mod stains;
mod terrain;

fn read_field<T: Pod>(g: &Arc<Gpu>, q: &mut Queue, field: &Buffer) -> Result<Vec<T>> {
    let dest = Buffer::new(g, field.size, Usage::TRANSFER_DST, true)?;
    let cmd = q.begin()?;
    q.barrier(
        Stage::COMPUTE_SHADER,
        Stage::TRANSFER,
        Access::SHADER_WRITE,
        Access::TRANSFER_READ,
    );
    field.copy_to(cmd, &dest);
    q.barrier(
        Stage::TRANSFER,
        Stage::HOST,
        Access::TRANSFER_WRITE,
        Access::HOST_READ,
    );
    q.stamp();
    q.finish(None)?;
    dest.read()
}

const FIRE_WORDS: u64 = 64 * 64 * 128 + 8 * 8 * 128 + 128 + 8192;
// And of fire_reach.glsl, with four directions to a word.
const REACH_WORDS: u64 = 64 * 64 / 4;

#[repr(C)]
#[derive(Copy, Clone, Pod, Zeroable)]
struct Frame {
    camera: [Vec4; 4],
    light: [Vec4; 4],
    film: UVec4,
    config: UVec4,
    view: Vec4,
    previous: [Vec4; 4],
    mode: UVec4,
    jitter: Vec4,
    change: Vec4,
    portal: Vec4,
    proposal: Vec4,
    reflector: Vec4,
    daylight: Vec4,
    climate: Vec4,
    fires: [Vec4; fire::FIRES],
    windows: [Vec4; crate::site::WINDOW_WORDS],
    legend: UVec4,
    weather: Vec4,
    fill: [Vec4; 4],
    streaming: UVec4,
    page_addresses: UVec4,
    reconstruction: UVec4,
    rooms: [[Vec4; 2]; crate::site::MAX_INTERIORS],
    sun_footprint: [Vec4; 3],
    material_layers: [UVec4; 32],
    layer_controls: [UVec4; crate::nvidia::layers::GROUPS],
    layer_colours: [UVec4; crate::nvidia::layers::GROUPS],
    storm: Vec4,
    fall: Vec4,
    listener: UVec4,
    landscape: Vec4,
    soles: [Vec4; 2],
    blood: UVec4,
    crowns: [Vec4; ROOMS],
    sight: [Vec4; 2],
    carried: UVec4,
    torches: [fire::Torch; fire::CARRIED],
    hair: crate::accel::Threads,
    bodies: crate::accel::Shared,
    sparks: sparks::Sparks,
    /// sunSky, moonSky, lowCloud, highCloud, moonDisc, night and cones.
    hours: [Vec4; 7],
    meter: UVec4,
    iron: Vec4,
    /// Smoke from the nearest louvres, how many of them, and how bright the
    /// flames of lamps and rooms are.
    smokes: [Vec4; smoke::PLUMES],
    town: Vec4,
    ripples: UVec4,
    soaked: Vec4,
    clay: Vec4,
    stands: Vec4,
    lens: Vec4,
    held: UVec4,
    compass: crate::legend::compass::Words,
}

#[repr(C)]
#[derive(Copy, Clone, Pod, Zeroable)]
struct Transform {
    current: Mat4,
    previous: Mat4,
    flags: UVec4,
}

impl Transform {
    fn from_part(p: &Part, prefix: u32) -> Self {
        // flags.w holds motion in bit 0, thermal class in bits 1..2 and 14,
        // material override in bits 3..10, contact group in bits 11..13,
        // look of a copy or the room of a body from bit 15 on and skinned
        // history in bit 31. See frame.glsl and looks.glsl.
        let moving = matches!(
            p.kind,
            Kind::Rigid
                | Kind::Interactive
                | Kind::Equipment
                | Kind::Object
                | Kind::Droplet
                | Kind::Skinned
                | Kind::Head
        ) as u32;
        let skin = (p.kind == Kind::Skinned) as u32;
        let group = stains::group(p.kind, p.actor, &AT_FIRST);
        Self {
            current: p.placement,
            previous: p.placement,
            flags: UVec4::new(
                (p.kind == Kind::Foliage) as u32,
                prefix,
                (p.first << 1) | matches!(p.kind, Kind::Emitter | Kind::Fill) as u32,
                (p.layer.map_or(0, |layer| layer as u32) << 3)
                    | ((p.thermal as u32 & 3) << 1)
                    | ((p.thermal as u32 >> 2) << 14)
                    | moving
                    | group
                    | (skin << 31),
            ),
        }
    }
}

/// Every part starts where the pose puts it. Someone who stands still from the
/// first frame on gets no later update, and a head left at its unposed place
/// would look for its history there for as long as it stays still.
fn placed(parts: &[Part], prefixes: &[u32], pose: &[Mat4]) -> Vec<Transform> {
    parts
        .iter()
        .zip(prefixes)
        .zip(pose)
        .map(|((part, &prefix), &m)| Transform {
            current: m,
            previous: m,
            ..Transform::from_part(part, prefix)
        })
        .collect()
}

#[repr(u32)]
#[derive(Clone, Copy, Debug, PartialEq, Eq, serde::Serialize)]
#[serde(rename_all = "lowercase")]
pub enum Curve {
    Linear,
    Reinhard,
    Filmic,
}

impl Curve {
    pub fn next(self, village: bool) -> Self {
        match self {
            Self::Linear if village => Self::Filmic,
            Self::Linear | Self::Filmic => Self::Reinhard,
            Self::Reinhard => Self::Linear,
        }
    }

    // Independent CPU path used to verify the final readback after a hold.
    pub fn preview(self, x: f32) -> f32 {
        let v = x.clamp(0., 1.0e12);
        match self {
            Self::Linear => v,
            Self::Reinhard => v / (1. + v),
            Self::Filmic => {
                0.919 * v * (v + 0.216) / (v * (v + 0.815) + 0.333) + 0.081 * v / (v + 8.)
            }
        }
    }
}

impl Settings {
    /// Ray Reconstruction takes the noisy light as it is. Our own denoiser
    /// then runs beside it only for views of its layers and for its times.
    fn denoises_itself(&self, timed: bool) -> bool {
        self.temporal && (!self.dlss.denoises() || self.debug_view != 0 || timed)
    }
}

#[derive(Clone, Copy)]
pub struct Settings {
    pub dlss: crate::dlss::Mode,
    pub depth: u32,
    pub seed: u32,
    pub filter: bool,
    pub bgra: bool,
    pub exposure: f32,
    pub curve: Curve,
    pub power: f32,
    pub rebuild: bool,
    /// Trace in a ray generation shader that regroups its paths, where the
    /// card supports it.
    pub regroup: bool,
    /// Let fixed outdoor meshes share a ray structure.
    pub join: bool,
    /// Hair as round threads, where the card knows them.
    pub threads: bool,
    pub micromap: Option<u32>,
    pub uniform: bool,
    pub nee: u32,
    pub coverage: u32,
    pub sky_coverage: u32,
    pub mesh_cache_mib: u32,
    pub bounce_nee: u32,
    pub temporal: bool,
    pub debug_view: u32,
}

struct Programs {
    g: Arc<Gpu>,
    dsl: vk::DescriptorSetLayout,
    pool: vk::DescriptorPool,
    // Frame history pair followed by the grass update. Its private
    // bindings keep the existing per-stage storage buffer limit.
    sets: [vk::DescriptorSet; 3],
    layout: vk::PipelineLayout,
    pipes: [vk::Pipeline; 24],
    // Takes the place of pipes[0] on cards that can regroup paths.
    launch: Option<launch::Launch>,
}
impl Drop for Programs {
    fn drop(&mut self) {
        unsafe {
            let d = &self.g.dev;
            for p in self.pipes {
                d.destroy_pipeline(p, None);
            }
            d.destroy_pipeline_layout(self.layout, None);
            d.destroy_descriptor_pool(self.pool, None);
            d.destroy_descriptor_set_layout(self.dsl, None);
        }
    }
}
#[test]
fn compute_passes_run_together_and_keep_every_success_for_cleanup() {
    use ash::vk::Handle;
    use std::sync::mpsc;
    use std::time::Duration;

    let (send, receive) = mpsc::channel();
    let receive = std::sync::Mutex::new(receive);
    let mut pipes = [vk::Pipeline::null(); 4];
    let wanted = [Some(1), None, Some(3), Some(4)];
    let result = Programs::compute(&mut pipes, wanted, |n| {
        if n == 1 {
            receive
                .lock()
                .unwrap()
                .recv_timeout(Duration::from_secs(5))?;
            anyhow::bail!("first pass failed");
        }
        if n == 4 {
            send.send(())?;
        }
        Ok(vk::Pipeline::from_raw(n))
    });
    assert_eq!(result.unwrap_err().to_string(), "first pass failed");
    assert_eq!(pipes.map(Handle::as_raw), [0, 0, 3, 4]);
}

impl Programs {
    fn compute<T: Send, const N: usize>(
        pipes: &mut [vk::Pipeline; N],
        wanted: [Option<T>; N],
        make: impl Fn(T) -> Result<vk::Pipeline> + Sync,
    ) -> Result<()> {
        std::thread::scope(|scope| {
            let make = &make;
            let mut jobs = Vec::new();
            for (i, (slot, input)) in pipes.iter_mut().zip(wanted).enumerate() {
                let Some(input) = input else { continue };
                // Drop must find this pipeline even if another one fails.
                let job = std::thread::Builder::new().spawn_scoped(scope, move || {
                    *slot = make(input)?;
                    Ok(())
                })?;
                jobs.push((i, job));
            }
            let mut result = Ok(());
            for (i, job) in jobs {
                let made = job
                    .join()
                    .unwrap_or_else(|_| Err(anyhow::anyhow!("compute {i} panicked")));
                if made.is_ok() {
                    crate::load_mark(format_args!("compute {i}"));
                }
                result = result.and(made);
            }
            result
        })
    }

    // The reconstruction backend and the geometry class are fixed for
    // this renderer, including across resize. Do not compile a traversal
    // program whose dispatch is unreachable in this configuration.
    fn needed(i: usize, mode: crate::dlss::Mode, form: Form) -> bool {
        let reference = mode == crate::dlss::Mode::REFERENCE;
        let Form {
            glass,
            outdoor,
            fire,
            living,
            ..
        } = form;
        match i {
            1 | 4 => reference,         // native resolve and edge samples
            5 => glass,                 // transmission
            6 => reference && !outdoor, // edge support in the test room
            7 => reference && !outdoor && glass,
            11..=13 | 22 => fire, // a hearth can be lit in a studio too
            14..=21 => outdoor,   // atmosphere, meadow, precipitation and listening probes
            meter::PASS => living,
            _ => true, // includes replay counters
        }
    }

    /// Pixels in a group of a pass over the film. No pixel sees the others
    /// of its group in the passes that leave this open. The shape decides
    /// how they walk through memory and how many the card has under way.
    fn group(g: &Gpu, pass: usize) -> [u32; 2] {
        let shape = match pass {
            2 | 9 => [16, 8],
            3 => [32, 4],
            10 => [64, 16],
            meter::PASS => [32, 18],
            _ => [8, 8],
        };
        if shape[0] * shape[1] <= g.group_threads {
            shape
        } else {
            [8, 8]
        }
    }

    fn new(g: &Arc<Gpu>, settings: Settings, form: Form) -> Result<Self> {
        let field_edges = form.outdoor;
        unsafe {
            let storage = Dt::STORAGE_BUFFER;
            let accel = Dt::ACCELERATION_STRUCTURE_KHR;
            let uniform = Dt::UNIFORM_BUFFER;
            let bindings = (0..=30)
                .map(|i| {
                    vk::DescriptorSetLayoutBinding::default()
                        .binding(i)
                        .descriptor_count(1)
                        .descriptor_type(match i {
                            0 => uniform,
                            1 => accel,
                            24 => Dt::STORAGE_IMAGE,
                            25..=28 | 30 => Dt::COMBINED_IMAGE_SAMPLER,
                            _ => storage,
                        })
                        .stage_flags(if g.rays.is_some() {
                            vk::ShaderStageFlags::COMPUTE | vk::ShaderStageFlags::RAYGEN_KHR
                        } else {
                            vk::ShaderStageFlags::COMPUTE
                        })
                })
                .collect::<Vec<_>>();
            let d = &g.dev;
            let dsl = d.create_descriptor_set_layout(
                &vk::DescriptorSetLayoutCreateInfo::default().bindings(&bindings),
                None,
            )?;
            let mut out = Self {
                g: g.clone(),
                dsl,
                pool: vk::DescriptorPool::null(),
                sets: [vk::DescriptorSet::null(); 3],
                layout: vk::PipelineLayout::null(),
                pipes: [vk::Pipeline::null(); 24],
                launch: None,
            };
            let sizes = [
                (storage, 69),
                (accel, 3),
                (uniform, 3),
                (Dt::STORAGE_IMAGE, 3),
                (Dt::COMBINED_IMAGE_SAMPLER, 15),
            ]
            .map(|(ty, n)| vk::DescriptorPoolSize::default().ty(ty).descriptor_count(n));
            out.pool = d.create_descriptor_pool(
                &vk::DescriptorPoolCreateInfo::default()
                    .max_sets(3)
                    .pool_sizes(&sizes),
                None,
            )?;
            out.sets.copy_from_slice(
                &d.allocate_descriptor_sets(
                    &vk::DescriptorSetAllocateInfo::default()
                        .descriptor_pool(out.pool)
                        .set_layouts(&[dsl, dsl, dsl]),
                )?,
            );
            out.layout = d.create_pipeline_layout(
                &vk::PipelineLayoutCreateInfo::default().set_layouts(&[dsl]),
                None,
            )?;
            let mut wanted = [None; 24];
            for (i, code) in [
                include_bytes!(concat!(env!("OUT_DIR"), "/trace.spv")).as_slice(),
                include_bytes!(concat!(env!("OUT_DIR"), "/resolve.spv")).as_slice(),
                include_bytes!(concat!(env!("OUT_DIR"), "/reproject.spv")).as_slice(),
                include_bytes!(concat!(env!("OUT_DIR"), "/atrous.spv")).as_slice(),
                if field_edges {
                    include_bytes!(concat!(env!("OUT_DIR"), "/field_edges.spv")).as_slice()
                } else {
                    include_bytes!(concat!(env!("OUT_DIR"), "/coverage.spv")).as_slice()
                },
                include_bytes!(concat!(env!("OUT_DIR"), "/transmission.spv")).as_slice(),
                include_bytes!(concat!(env!("OUT_DIR"), "/support.spv")).as_slice(),
                include_bytes!(concat!(env!("OUT_DIR"), "/glass_aa.spv")).as_slice(),
                include_bytes!(concat!(env!("OUT_DIR"), "/counters.spv")).as_slice(),
                include_bytes!(concat!(env!("OUT_DIR"), "/atrous.spv")).as_slice(),
                include_bytes!(concat!(env!("OUT_DIR"), "/atrous.spv")).as_slice(),
                include_bytes!(concat!(env!("OUT_DIR"), "/burn.spv")).as_slice(),
                include_bytes!(concat!(env!("OUT_DIR"), "/fire_distribution.spv")).as_slice(),
                include_bytes!(concat!(env!("OUT_DIR"), "/fire_samples.spv")).as_slice(),
                include_bytes!(concat!(env!("OUT_DIR"), "/cloud_noise.spv")).as_slice(),
                include_bytes!(concat!(env!("OUT_DIR"), "/air.spv")).as_slice(),
                include_bytes!(concat!(env!("OUT_DIR"), "/clouds.spv")).as_slice(),
                include_bytes!(concat!(env!("OUT_DIR"), "/cloud_shadow.spv")).as_slice(),
                include_bytes!(concat!(env!("OUT_DIR"), "/breeze.spv")).as_slice(),
                include_bytes!(concat!(env!("OUT_DIR"), "/rain_catch.spv")).as_slice(),
                include_bytes!(concat!(env!("OUT_DIR"), "/rain_fall.spv")).as_slice(),
                include_bytes!(concat!(env!("OUT_DIR"), "/listen.spv")).as_slice(),
                include_bytes!(concat!(env!("OUT_DIR"), "/fire_reach.spv")).as_slice(),
                include_bytes!(concat!(env!("OUT_DIR"), "/meter.spv")).as_slice(),
            ]
            .into_iter()
            .enumerate()
            {
                if !Self::needed(i, settings.dlss, form) {
                    continue;
                }
                let profile = match i {
                    0 => {
                        u32::from(settings.temporal)
                            | (u32::from(form.glass) << 1)
                            | (u32::from(form.fill) << 2)
                            | (u32::from(form.portal) << 3)
                    }
                    3 => 0u32,
                    4 if field_edges => u32::MAX,
                    4 | 6 => u32::from(form.free_canopy),
                    9 => 1u32,
                    10 => 2u32,
                    _ => u32::MAX,
                };
                let duel = u32::from(form.armed);
                let [across, down] = Self::group(g, i);
                let forms = [form.threads, !form.living, form.people, form.broad_water];
                let [threads, still, people, broad] = forms.map(u32::from);
                let constants = [
                    profile,
                    form.map_bias,
                    duel,
                    across,
                    down,
                    threads,
                    still,
                    people,
                    broad,
                ];
                if i == 0
                    && settings.regroup
                    && let Some(rays) = &g.rays
                {
                    let info = crate::gpu::shader_constants(&constants);
                    out.launch = Some(launch::Launch::new(g, rays, out.layout, &info)?);
                    crate::load_mark("ray generation");
                    continue;
                }
                wanted[i] = Some((code, constants));
            }
            Self::compute(&mut out.pipes, wanted, |(code, constants)| {
                let info = crate::gpu::shader_constants(&constants);
                let spv = read_spv(&mut Cursor::new(code))?;
                let m = d.create_shader_module(
                    &vk::ShaderModuleCreateInfo::default().code(&spv),
                    None,
                )?;
                let stage = vk::PipelineShaderStageCreateInfo::default()
                    .stage(vk::ShaderStageFlags::COMPUTE)
                    .module(m)
                    .name(c"main")
                    .specialization_info(&info);
                let result = d.create_compute_pipelines(
                    vk::PipelineCache::null(),
                    &[vk::ComputePipelineCreateInfo::default()
                        .layout(out.layout)
                        .stage(stage)],
                    None,
                );
                d.destroy_shader_module(m, None);
                let pipes = result.map_err(|(partial, reason)| {
                    for pipe in partial {
                        d.destroy_pipeline(pipe, None);
                    }
                    reason
                })?;
                Ok(pipes[0])
            })?;
            Ok(out)
        }
    }
    fn bind(&self, place: &Place, film: &Film, sky: &sky::Sky) {
        let Place {
            world,
            transforms,
            fire_field,
            terrain,
            ..
        } = place;
        unsafe {
            let breeze = [
                (0, Dt::UNIFORM_BUFFER, film.uniform.desc()),
                (2, Dt::STORAGE_BUFFER, world.meadow.desc()),
                (3, Dt::STORAGE_BUFFER, world.instances.desc()),
                (10, Dt::STORAGE_BUFFER, transforms.desc()),
            ];
            let writes = breeze.each_ref().map(|(binding, kind, buffer)| {
                vk::WriteDescriptorSet::default()
                    .dst_set(self.sets[2])
                    .dst_binding(*binding)
                    .descriptor_type(*kind)
                    .buffer_info(buffer)
            });
            self.g.dev.update_descriptor_sets(&writes, &[]);
            for (slot, &set) in self.sets[..2].iter().enumerate() {
                let [old, new, ping, pong, image] = film.past(slot);
                let buffers = [
                    &film.uniform,
                    &world.vertices,
                    world.faces(),
                    &world.maps,
                    &film.mean,
                    &film.guide,
                    &film.albedo,
                    &film.rays,
                    &film.encoded,
                    transforms,
                    world.positions(),
                    &film.hits,
                    &film.glossy,
                    old,
                    new,
                    ping,
                    pong,
                    image,
                    &film.signal,
                    &film.reflections,
                    &film.label,
                    fire_field,
                    &sky.table,
                ];
                let layer_info = film.layers.desc();
                let desc = buffers.map(Buffer::desc);
                let mut writes = desc
                    .iter()
                    .enumerate()
                    .map(|(i, b)| {
                        vk::WriteDescriptorSet::default()
                            .dst_set(set)
                            .dst_binding(if i == 0 { 0 } else { i as u32 + 1 })
                            .descriptor_type(if i == 0 {
                                Dt::UNIFORM_BUFFER
                            } else {
                                Dt::STORAGE_BUFFER
                            })
                            .buffer_info(b)
                    })
                    .collect::<Vec<_>>();
                writes.push(
                    vk::WriteDescriptorSet::default()
                        .dst_set(set)
                        .dst_binding(29)
                        .descriptor_type(Dt::STORAGE_BUFFER)
                        .buffer_info(&layer_info),
                );
                let handles = [world.tlas()];
                let mut a = vk::WriteDescriptorSetAccelerationStructureKHR::default()
                    .acceleration_structures(&handles);
                writes.push(
                    vk::WriteDescriptorSet::default()
                        .dst_set(set)
                        .dst_binding(1)
                        .descriptor_type(Dt::ACCELERATION_STRUCTURE_KHR)
                        .descriptor_count(1)
                        .push_next(&mut a),
                );
                let info = [sky.descriptor()];
                for (binding, kind) in [(24, Dt::STORAGE_IMAGE), (25, Dt::COMBINED_IMAGE_SAMPLER)] {
                    writes.push(
                        vk::WriteDescriptorSet::default()
                            .dst_set(set)
                            .dst_binding(binding)
                            .descriptor_type(kind)
                            .image_info(&info),
                    );
                }
                let layers = terrain.descriptors();
                for (binding, layer) in [26, 27, 28, 30].into_iter().zip(&layers) {
                    writes.push(
                        vk::WriteDescriptorSet::default()
                            .dst_set(set)
                            .dst_binding(binding)
                            .descriptor_type(Dt::COMBINED_IMAGE_SAMPLER)
                            .image_info(std::slice::from_ref(layer)),
                    );
                }
                self.g.dev.update_descriptor_sets(&writes, &[]);
            }
        }
    }
}
struct Film {
    w: u32,
    h: u32,
    output: [u32; 2],
    uniform: Buffer,
    mean: Buffer,
    guide: Buffer,
    albedo: Buffer,
    rays: Buffer,
    layers: Buffer,
    encoded: Buffer,
    hits: Buffer,
    glossy: Buffer,
    signal: Buffer,
    reflections: Buffer,
    label: Buffer,
    legend: crate::legend::Legend,
    past: Option<Past>,
    /// Stands in for all of them while there are none.
    nothing: Buffer,
}

/// What our own denoiser remembers, by far the largest part of a film. Ray
/// Reconstruction keeps a past of its own and never looks at this one.
struct Past {
    histories: [Buffer; 2],
    ping: Buffer,
    pong: Buffer,
    image: Buffer,
}
impl Past {
    fn new(g: &Arc<Gpu>, pixels: u64) -> Result<Self> {
        let room = |k: u64| {
            let usage = Usage::STORAGE_BUFFER | Usage::TRANSFER_SRC;
            Buffer::new(g, k * pixels, usage, false)
        };
        Ok(Self {
            histories: [room(80)?, room(80)?],
            ping: room(48)?,
            pong: room(48)?,
            image: room(16)?,
        })
    }
}
impl Film {
    /// The history that a frame reads, the one it writes, two for the filter
    /// and its result.
    fn past(&self, slot: usize) -> [&Buffer; 5] {
        match &self.past {
            Some(p) => {
                let [old, new] = [1 - slot, slot].map(|k| &p.histories[k]);
                [old, new, &p.ping, &p.pong, &p.image]
            }
            None => [&self.nothing; 5],
        }
    }
    fn layer_buffer(g: &Arc<Gpu>, n: u64, active: bool) -> Result<Buffer> {
        Buffer::new(
            g,
            if active { 4 * n } else { 4 },
            Usage::STORAGE_BUFFER | Usage::TRANSFER_SRC,
            false,
        )
    }
    fn new(
        g: &Arc<Gpu>,
        output: [u32; 2],
        temporal: bool,
        sr: Option<&crate::dlss::Dlss>,
        remembers: bool,
    ) -> Result<Self> {
        let [w, h] = sr.map_or(output, |d| d.input);
        let n = u64::from(w) * u64::from(h);
        let display_pixels = u64::from(output[0]) * u64::from(output[1]);
        ensure!(
            w > 0 && h > 0 && display_pixels <= 16_777_216,
            "unsupported film size {w}x{h}"
        );
        let storage =
            |k: u64| Buffer::new(g, k * n, Usage::STORAGE_BUFFER | Usage::TRANSFER_SRC, false);
        // Bind independent small descriptors in reference mode. Those passes
        // never index the full-history buffers.
        let live = |k: u64| {
            Buffer::new(
                g,
                if temporal { k * n } else { 64 },
                Usage::STORAGE_BUFFER | Usage::TRANSFER_SRC,
                false,
            )
        };
        Ok(Self {
            w,
            h,
            output,
            uniform: Buffer::new(g, size_of::<Frame>() as u64, Usage::UNIFORM_BUFFER, true)?,
            mean: storage(16)?,
            guide: storage(16)?,
            albedo: storage(16)?,
            rays: storage(16)?,
            layers: Self::layer_buffer(g, n, sr.is_some_and(|d| d.mode.neural().is_some()))?,
            encoded: Buffer::new(
                g,
                4 * display_pixels,
                Usage::STORAGE_BUFFER | Usage::TRANSFER_SRC | Usage::TRANSFER_DST,
                false,
            )?,
            hits: live(16)?,
            glossy: live(16)?,
            signal: live(16)?,
            reflections: live(16)?,
            label: Buffer::new(g, crate::legend::bytes(output), Usage::STORAGE_BUFFER, true)?,
            legend: crate::legend::Legend::default(),
            past: remembers.then(|| Past::new(g, n)).transpose()?,
            nothing: Buffer::new(g, 64, Usage::STORAGE_BUFFER | Usage::TRANSFER_SRC, false)?,
        })
    }
}
pub struct Renderer {
    pub g: Arc<Gpu>,
    dlss: Option<crate::dlss::Dlss>,
    pub frame_ms: f32,
    pub q: Queue,
    programs: Programs,
    pub place: Place,
    film: Film,
    pub samples: u32,
    pub camera: Camera,
    /// What the player aims at in a fight.
    pub mark: Option<crate::combat::Mark>,
    /// What he can use, and how far the dot has faded in.
    pub dot: Option<(glam::Vec3, f32)>,
    pub update_ms: f64,
    pub reconstruct_ms: f64,
    /// Counters replay only. Unused passes take zero time.
    pub filter_ms: Option<[f64; 8]>,
    frame_index: u32,
    valid: bool,
    last_power: f32,
    count_probes: bool,
    sky: sky::Sky,
    listener: Option<Buffer>,
    meter: Option<meter::Meter>,
    /// The last picture of the place before, while it fades.
    held: Option<held::Held>,
    pub settings: Settings,
}
/// What a renderer has beside the place that it shows. Another place can take
/// all of it over, for making it anew takes seconds.
pub struct Kept {
    q: Queue,
    shell: Shell,
    /// The picture for which it was made.
    output: [u32; 2],
    mode: crate::dlss::Mode,
}
struct Shell {
    dlss: Option<crate::dlss::Dlss>,
    programs: Programs,
    film: Film,
    sky: sky::Sky,
    meter: Option<meter::Meter>,
    form: Form,
}
pub struct Capture {
    pub rgb: Vec<[f32; 4]>,
    pub pixels: Vec<[u8; 4]>,
    pub counts: [u64; 4],
    pub ms: f64,
}
// Project the static envelope into the orthonormal axes of the portal.
// The range controls the proposal only, so empty or flat ranges turn it off.
fn reflector_bounds(s: &Scene) -> Vec4 {
    if s.portal.is_none() || s.wind.is_empty() {
        return Vec4::ZERO;
    }
    let u = s.light[1].truncate().normalize();
    let v = s.light[2].truncate().normalize();
    let mut lo = glam::Vec2::splat(f32::INFINITY);
    let mut hi = glam::Vec2::splat(f32::NEG_INFINITY);
    for part in s.parts.iter().filter(|p| p.kind == Kind::Static) {
        let range = 3 * part.first as usize..3 * (part.first + part.count) as usize;
        for &i in &s.indices[range] {
            let p = part
                .placement
                .transform_point3(s.vertices[i as usize].position.truncate());
            let xy = glam::Vec2::new(p.dot(u), p.dot(v));
            lo = lo.min(xy);
            hi = hi.max(xy);
        }
    }
    if lo.cmplt(hi).all() {
        Vec4::new(lo.x, lo.y, hi.x, hi.y)
    } else {
        Vec4::ZERO
    }
}

impl Shell {
    fn new(
        g: &Arc<Gpu>,
        q: &mut Queue,
        form: Form,
        output: [u32; 2],
        settings: Settings,
    ) -> Result<Self> {
        let programs = Programs::new(g, settings, form)?;
        let (dsl, mode) = (programs.dsl, settings.dlss);
        let dlss = crate::dlss::Dlss::create(g, q, dsl, mode, output, form.map_bias)?;
        let film = Film::new(
            g,
            output,
            settings.temporal,
            dlss.as_ref(),
            settings.denoises_itself(false),
        )?;
        Ok(Self {
            dlss,
            programs,
            film,
            sky: sky::Sky::new(g, form.outdoor)?,
            meter: form.living.then(|| meter::Meter::new(g)).transpose()?,
            form,
        })
    }
}

impl Renderer {
    pub fn new<'a>(
        g: &Arc<Gpu>,
        s: impl Into<Source<'a>>,
        w: u32,
        h: u32,
        settings: Settings,
    ) -> Result<Self> {
        Self::with(None, g, s, [w, h], settings)
    }

    /// The place goes from the card, and the rest can show another one.
    pub fn leaves(self) -> Kept {
        let output = self.film.output;
        Kept {
            output,
            mode: self.settings.dlss,
            q: self.q,
            shell: Shell {
                dlss: self.dlss,
                programs: self.programs,
                film: self.film,
                sky: self.sky,
                meter: self.meter,
                form: self.place.form,
            },
        }
    }

    /// Shows this scene with what is left of another renderer, if that has the
    /// same settings but for the picture and DLSS.
    pub fn with<'a>(
        kept: Option<Box<Kept>>,
        g: &Arc<Gpu>,
        s: impl Into<Source<'a>>,
        output: [u32; 2],
        settings: Settings,
    ) -> Result<Self> {
        crate::load_mark("renderer start");
        let mut s = s.into();
        let same = |it: &Kept| it.output == output && it.mode == settings.dlss;
        let (mut q, shell) = match kept.filter(|it| same(it)) {
            Some(it) => {
                let Kept { q, shell, .. } = *it;
                (q, Some(shell))
            }
            None => (Queue::new(g)?, None),
        };
        let place = Place::new(g, &mut q, s.again(), settings)?;
        let camera = s.camera;
        let fits = shell.filter(|it| it.form == place.form);
        let fresh = fits.is_none();
        let shell = match fits {
            Some(shell) => shell,
            None => Shell::new(g, &mut q, place.form, output, settings)?,
        };
        let Shell {
            dlss,
            programs,
            film,
            sky,
            meter,
            form,
        } = shell;
        let mut renderer = Self {
            g: g.clone(),
            dlss,
            frame_ms: 1000. / 60.,
            q,
            programs,
            place,
            film,
            samples: 0,
            camera,
            mark: None,
            dot: None,
            count_probes: false,
            listener: None,
            meter,
            sky,
            update_ms: 0.,
            reconstruct_ms: 0.,
            filter_ms: None,
            frame_index: 0,
            valid: false,
            last_power: 0.,
            held: None,
            settings,
        };
        renderer.bind();
        if fresh {
            let it = &mut renderer;
            it.sky.initialize(&mut it.q, &it.programs, form.outdoor)?;
        }
        crate::load_mark("film and sky");
        Ok(renderer)
    }
    pub fn outdoor(&self) -> bool {
        self.place.form.outdoor
    }
    pub fn cache_report(&self) -> Option<serde_json::Value> {
        self.place.cache.as_ref().map(Cache::report)
    }
    pub fn mode(&self) -> crate::dlss::Mode {
        self.dlss
            .as_ref()
            .map_or(crate::dlss::Mode::REFERENCE, |d| d.mode)
    }
    pub fn ray_available(&self) -> bool {
        self.dlss.as_ref().is_some_and(|d| d.ray_available())
    }
    pub fn render_size(&self) -> [u32; 2] {
        [self.film.w, self.film.h]
    }
    pub fn menu(&mut self, panel: crate::menu::Panel) -> Result<()> {
        let f = &mut self.film;
        f.legend.menu(panel, f.output, &f.label)
    }

    /// Take the light out of the displayed picture, up to one for all of it.
    pub fn darken(&mut self, dark: f32) {
        self.film.legend.dark = dark;
    }

    /// The points of the compass at the top, and what waits for him. It is gone
    /// again unless every picture asks for it.
    pub fn points(&mut self, compass: Option<&crate::legend::compass::Compass>) -> Result<()> {
        let f = &mut self.film;
        f.legend.points(compass, f.output, &f.label)
    }

    pub fn notice(&mut self, text: crate::legend::Text, alpha: f32) -> Result<()> {
        let f = &mut self.film;
        f.legend.update(text, alpha, f.output, &f.label)
    }
    pub fn resize(&mut self, output: [u32; 2], mode: crate::dlss::Mode) -> Result<()> {
        // A replacement swapchain alone can reuse the entire film.
        if output == self.film.output && self.mode() == mode {
            return Ok(());
        }
        ensure!(!self.q.pending(), "cannot resize while a frame is pending");
        if output == self.film.output
            && let Some(dlss) = &mut self.dlss
            && dlss.retune(mode)?
        {
            self.settings.dlss = mode;
            self.cut();
            return Ok(());
        }
        // Only one NGX feature may be active. Leave the current film bound
        // until the new one succeeds, so rollback can reuse its buffers.
        let changed_layers = self.settings.dlss.neural().is_some() != mode.neural().is_some();
        self.dlss = None;
        let resized = crate::dlss::Dlss::create(
            &self.g,
            &mut self.q,
            self.programs.dsl,
            mode,
            output,
            self.place.world.map_bias,
        )?;
        let resized_film =
            output != self.film.output || mode.resolution(output) != self.render_size();
        if resized_film {
            let remembers = self.film.past.is_some();
            self.film = Film::new(
                &self.g,
                output,
                self.settings.temporal,
                resized.as_ref(),
                remembers,
            )?;
        } else if changed_layers {
            let n = u64::from(self.film.w) * u64::from(self.film.h);
            self.film.layers = Film::layer_buffer(&self.g, n, mode.neural().is_some())?;
        }
        if resized_film || changed_layers {
            self.bind();
        }
        self.dlss = resized;
        self.settings.dlss = mode;
        self.cut();
        Ok(())
    }
    /// Make or give back the room for our own denoiser before a frame.
    fn recall(&mut self) -> Result<()> {
        let remembers = self.settings.denoises_itself(self.filter_ms.is_some());
        if remembers == self.film.past.is_some() {
            return Ok(());
        }
        let pixels = u64::from(self.film.w) * u64::from(self.film.h);
        self.film.past = remembers.then(|| Past::new(&self.g, pixels)).transpose()?;
        self.bind();
        if remembers {
            self.cut();
        }
        Ok(())
    }
    pub fn cut(&mut self) {
        self.samples = 0;
        self.valid = false;
    }
    pub fn reset_history(&mut self) {
        self.cut();
        self.frame_index = 0;
    }
    pub fn set_pose(&mut self, pose: Pose) {
        if pose.camera != self.place.pose.camera
            || self.place.pose.focus != pose.focus
            || self.place.pose.transforms != pose.transforms
            || self.place.pose.dress != pose.dress
            || self.place.pose.light != pose.light
            || self.place.pose.hour != pose.hour
            || self.place.pose.fill != pose.fill
            || (self.dlss.is_none() && self.place.pose.gain != pose.gain)
            || self.place.pose.weather != pose.weather
            || self.place.pose.wind != pose.wind
            || self.place.pose.fire != pose.fire
            || self.place.pose.fire_power != pose.fire_power
            || self.place.pose.flames != pose.flames
            || self.place.pose.sparks != pose.sparks
            || self.place.pose.iron != pose.iron
            || self.place.pose.ripples != pose.ripples
            || self.place.pose.soaked != pose.soaked
        {
            self.samples = 0;
        }
        self.camera = pose.camera;
        self.place.pose = pose;
    }

    /// Let the card go on with the next frame while the CPU prepares it.
    /// Moving trees need nothing but the likely time on its wind clock.
    pub fn head_start(&mut self, wind: f32) -> Result<()> {
        if self.place.pose.wind == wind || self.settings.rebuild {
            return Ok(());
        }
        self.place.world.head_start(&mut self.q, wind)
    }

    pub fn render(
        &mut self,
        spp: u32,
        display: bool,
        mut surface: Option<&mut crate::present::Chain>,
    ) -> Result<Vec<f64>> {
        ensure!(
            !self.q.pending(),
            "retire the previous frame before updating GPU state"
        );
        ensure!(
            self.place.pose.transforms.len() == self.place.loaded.transforms.len(),
            "incomplete instance pose"
        );
        self.recall()?;
        self.place.world.gathers(&mut self.place.pose)?;
        clock::lap("pose");
        self.place.world.start_clothing(&self.place.pose)?;
        let f = &self.film;
        let (w, h) = (f.w, f.h);
        let s = self.settings;
        let source = power::Scale::new(s.power, self.place.pose.gain, self.dlss.is_some());
        // Eyes that open wider see more of every source alike.
        let hour = self.place.pose.hour;
        let trace = source.trace * hour.map_or(1., |h| h.eyes);
        let mut light = self.place.pose.light;
        light[3] *= trace;
        let mut fill = self.place.pose.fill.unwrap_or_default();
        fill[3] *= trace;
        ensure!(
            !s.temporal || spp == 1,
            "temporal reconstruction requires 1 spp"
        );
        // The common switch is factored out of live transport. Changes to
        // the emitter itself must still update the history in source units.
        let fire_scale = self.place.pose.fire_power * trace;
        let power = self
            .place
            .fires
            .iter()
            .fold(light[3].max(fill[3]).max_element(), |maximum, f| {
                maximum.max(f.w * fire_scale)
            });
        // The strongest lamp of the living village is another one by night.
        // Its lamps change too slowly to see. Only the eyes do not.
        let power = hour.map_or(power, |_| trace);
        let ratio = if self.last_power > 0. {
            power / self.last_power
        } else {
            0.
        };
        let mut travel = match (hour, self.place.loaded.hour) {
            (Some(now), Some(old)) => {
                let sky = [now.sky, old.sky];
                history::sun_travel(&self.place.pose.light, &self.place.loaded.light, sky)
            }
            _ => history::light_travel(self.camera.eye, &light, self.place.loaded.light[0]),
        };
        // Two lamps cannot share one history scale. Shorten the history of
        // a slow fade in proportion and leave the cut below to a switch.
        if let (Some(fill), Some(old)) = (self.place.pose.fill, self.place.loaded.fill) {
            let key = [self.place.pose.light[3], self.place.loaded.light[3]];
            let faded = history::dimming([key[0], fill[3]], [key[1], old[3]]);
            travel.diffuse += faded;
            travel.direct += faded;
        }
        let delta = travel.diffuse;
        let object_change = history::travel(
            &self.place.moving_parts,
            &self.place.pose.transforms,
            &self.place.loaded.transforms,
        );
        // Mirror the slowest diffuse history in reproject.comp. After a
        // change this large there is no shared lighting history for SR to
        // extend, even if the shutter or emitter stayed outside the view.
        let placed = |fill: Option<[Vec4; 4]>| fill.map(|panel| [panel[0], panel[1], panel[2]]);
        let light_cut = placed(self.place.pose.fill) != placed(self.place.loaded.fill)
            || self
                .place
                .pose
                .weather
                .discontinuity(self.place.loaded.weather)
            || self.place.pose.fire_power != self.place.loaded.fire_power
            || 32. * delta + 1.5 * object_change >= 1.;
        // Eyes that get used to a page or to another place at once have seen
        // nothing like it before. In play they never move so far.
        let usual = if hour.is_some() {
            0.25..=4.
        } else {
            0.02..=50.
        };
        // A spatial ablation uses the same input, passes and thresholds as
        // the full filter but never gathers a previous observation.
        let spatial = s.debug_view == 2;
        let valid = self.valid
            && !spatial
            && usual.contains(&ratio)
            && !light_cut
            && history::continuous(self.camera, self.place.loaded.camera);
        let mut portal = Vec4::ZERO;
        let mut proposal = Vec4::new(0., 0., 0., s.nee as f32);
        if let Some(p) = self.place.portal.filter(|_| !s.uniform) {
            let [x, y, z] = p.center;
            portal = Vec4::new(x, y, z, p.thickness * 0.5);
            proposal.x = p.half_size[0];
            proposal.y = p.half_size[1];
            proposal.z = 0.96;
        }
        let wind_step = (self.place.pose.wind - self.place.loaded.wind).abs();
        let (indoor, zone) = crate::site::Interior::at_eye(&self.place.interiors, self.camera.eye);
        let mut rooms = [[Vec4::ZERO; 2]; crate::site::MAX_INTERIORS];
        let room_count = zone.map_or(0, |r| {
            r.air_space(&self.place.interiors, self.camera.eye, &mut rooms)
        });
        let mut windows = [Vec4::ZERO; crate::site::WINDOW_WORDS];
        let aperture_zone = zone.filter(|r| !s.uniform && !r.openings.is_empty());
        let openings = aperture_zone.map_or(0, |r| r.apertures(&mut windows));
        let sun_footprint = aperture_zone
            .filter(|_| self.outdoor())
            .map_or([Vec4::ZERO; 3], |r| {
                r.sun_footprint(light[0].truncate().normalize_or_zero())
            });
        let mut fires = [Vec4::ZERO; fire::FIRES];
        for (f, &hearth) in fires.iter_mut().zip(&self.place.fires) {
            *f = hearth;
            f.w *= fire_scale;
        }
        // What is carried stands behind the hearths.
        let mut torches = [fire::Torch::default(); fire::CARRIED];
        let mut lit = self.place.fires.len();
        for (flame, torch) in self.place.pose.flames.iter().zip(&mut torches) {
            if lit < self.place.fire_places {
                let before = self.place.loaded.flames.iter().find(|old| flame.was(old));
                (fires[lit], *torch) = flame.boxed(before, fire_scale);
                lit += 1;
            }
        }
        let (plumes, smokes) = smoke::near(&self.place.smokes, self.camera.eye);
        let (flying, sparks) =
            sparks::Sparks::seen(&self.place.pose.sparks, self.camera, f.output, fire_scale);
        let (hot, iron) = self.place.pose.iron.map_or((0, Vec4::ZERO), |it| {
            (it.part as u32 + 1, it.middle.extend(it.kelvin))
        });
        let layers = s
            .dlss
            .neural()
            .map(|n| n.layers)
            .unwrap_or(crate::nvidia::layers::Layers::FLAT);
        let weather = if self.outdoor() {
            self.place.pose.weather
        } else {
            Default::default()
        };
        // Pictures in between need two whole ones of the same moving scene. A
        // line of text may lie over it, a page of the menu stops the world.
        let between = surface.as_ref().is_some_and(|chain| chain.generates())
            && s.temporal
            && s.debug_view == 0
            && layers.view == crate::nvidia::layers::View::Beauty
            && !f.legend.is_page();
        // Settle where the last positions are before the frame names it.
        let reposed = self
            .place
            .world
            .turn_over(&self.place.pose, self.place.loaded.wind);
        let (blood, housed) = match &mut self.place.stains {
            Some(stains) => (
                stains.collect(self.place.pose.marks.as_ref())?,
                stains.rooms,
            ),
            None => (UVec4::ZERO, AT_FIRST),
        };
        let mut frame = Frame {
            landscape: self.place.terrain.transform,
            listener: self.listener.as_ref().map_or(UVec4::ZERO, listen::address),
            soles: listen::soles(self.place.pose.actors.first()),
            carried: UVec4::new(
                self.place.fires.len() as u32,
                self.place.fire_places as u32,
                flying,
                hot,
            ),
            iron,
            ripples: match &self.place.water {
                Some(water) => water.collect(self.place.pose.ripples.as_ref())?,
                None => UVec4::ZERO,
            },
            soaked: self.place.pose.soaked,
            clay: self.place.clay,
            stands: self.place.stands,
            lens: match self.place.pose.focus {
                Some([opening, far, through]) => {
                    Vec4::new(self.place.lens.x, opening, far, through)
                }
                None => self.place.lens,
            },
            held: held::Held::frame(self.held.as_ref()),
            compass: f.legend.compass(),
            torches,
            sparks,
            sight: crate::legend::sight(self.mark, self.dot, self.camera, f.output),
            crowns: housed.map(|who| {
                let man = who.and_then(|who| self.place.pose.actors.get(who));
                let up = man.map(crate::people::Frame::crown);
                up.unwrap_or(glam::Vec3::Z).extend(0.)
            }),
            blood,
            storm: Vec4::new(weather.deck, weather.rate, weather.wetness, weather.time),
            fall: Vec4::new(
                weather.drift,
                weather.drift * 0.33,
                f.output[0] as f32,
                f.output[1] as f32,
            ),
            camera: self.camera.vectors(w, h),
            light,
            film: UVec4::new(w, h, self.samples, spp),
            config: UVec4::new(s.depth, s.seed, s.filter as u32, s.bgra as u32),
            view: Vec4::new(
                (s.exposure + indoor).exp2() * source.display(s.debug_view),
                s.curve as u32 as f32,
                // Super Resolution resolves jittered edges itself. Keep the
                // path denoiser, without the second silhouette resolve.
                if self.dlss.is_some() {
                    -1.
                } else {
                    s.coverage as f32
                },
                s.bounce_nee as f32,
            ),
            previous: self.place.loaded.camera.vectors(w, h),
            mode: UVec4::new(
                s.temporal as u32,
                valid as u32,
                self.frame_index,
                s.debug_view,
            ),
            jitter: sample_offsets(self.frame_index, s.seed),
            change: Vec4::new(
                ratio,
                delta,
                object_change,
                wind_step.min(86400. - wind_step),
            ),
            portal,
            proposal,
            reflector: self.place.reflector,
            climate: Vec4::new(self.place.pose.wind, lit as f32, indoor, openings as f32),
            fires,
            windows,
            legend: f.legend.drawn(between),
            weather: Vec4::new(
                self.place.pose.fire,
                0.,
                travel.direct,
                u32::from(self.camera == self.place.loaded.camera) as f32,
            ),
            fill,
            streaming: UVec4::new(
                self.place.cache.as_ref().map_or(0, Cache::prefix),
                s.sky_coverage,
                self.place.world.previous_base(),
                u32::from(self.count_probes),
            ),
            page_addresses: self
                .place
                .cache
                .as_ref()
                .map_or(UVec4::ZERO, Cache::pointers),
            hair: self.place.world.threads(),
            bodies: self.place.world.bodies(),
            reconstruction: UVec4::new(
                room_count as u32,
                u32::from(s.dlss.denoises()),
                s.dlss.mask() as u32,
                if layers.enabled {
                    1 | ((layers.view as u32) << 1) | (u32::from(layers.soft_colour) << 31)
                } else {
                    0
                },
            ),
            material_layers: self.place.material_layers.0,
            layer_controls: std::array::from_fn(|i| {
                UVec4::from_array(std::array::from_fn(|j| {
                    layers.mix.get(4 * i + j).map_or(0, |m| m.word())
                }))
            }),
            layer_colours: std::array::from_fn(|i| {
                UVec4::from_array(std::array::from_fn(|j| {
                    layers.mix.get(4 * i + j).map_or(0, |m| {
                        m.colour.word(s.dlss.neural().map_or(0, |n| n.intensity))
                    })
                }))
            }),
            rooms,
            sun_footprint,
            daylight: Vec4::new(
                self.place.world.ground_source,
                f.output[0] as f32,
                self.place.world.surface_tail,
                match hour {
                    _ if !self.outdoor() => 0.,
                    Some(hour) => hour.sky * trace,
                    None => light[3].x / 18000.,
                },
            ),
            hours: hour.map_or([Vec4::ZERO; 7], |h| h.words),
            meter: (self.meter.as_ref()).map_or(UVec4::ZERO, |m| m.word(hour.and_then(|h| h.him))),
            smokes,
            town: Vec4::new(plumes as f32, fire_scale, 0., 0.),
        };
        frame.weather.y = self.sky.phase(&frame);
        f.uniform.write(&[frame])?;
        if let Some(cache) = &mut self.place.cache {
            cache.prepare()?;
        }
        let cmd = self.q.begin()?;
        if let Some(cache) = &self.place.cache {
            cache.upload(&self.q);
        }
        self.q.probe("upload");
        clock::lap("frame data");
        let moving = self.place.pose.transforms != self.place.loaded.transforms;
        let wind_dirty = self.place.pose.wind != self.place.loaded.wind
            || self.place.old_wind != self.place.loaded.wind;
        let update = moving || wind_dirty || reposed || self.place.world.busy();
        let dynamic = &mut self.place.objects[..self.place.pose.transforms.len()];
        let settled = (self.place.stains.as_mut()).is_some_and(|stains| stains.settle(dynamic));
        if moving || settled || dynamic.iter().any(|p| p.previous != p.current) {
            for (p, &mat) in dynamic.iter_mut().zip(&self.place.pose.transforms) {
                p.previous = p.current;
                p.current = mat;
            }
            self.place.transforms.write_prefix(dynamic)?;
        }
        let compute = Stage::COMPUTE_SHADER;
        if wind_dirty && self.place.world.stem_count() != 0 {
            // Previous frame's fence has retired all reads of the shared
            // transforms. Also publish writes to the previous-motion input.
            let p = &self.programs;
            self.q.barrier(
                compute,
                compute,
                Access::SHADER_WRITE,
                Access::SHADER_READ | Access::SHADER_WRITE,
            );
            unsafe {
                self.g.dev.cmd_bind_descriptor_sets(
                    cmd,
                    vk::PipelineBindPoint::COMPUTE,
                    p.layout,
                    0,
                    &[p.sets[2]],
                    &[],
                );
                self.g
                    .dev
                    .cmd_bind_pipeline(cmd, vk::PipelineBindPoint::COMPUTE, p.pipes[18]);
                let groups = self.place.world.stem_count().div_ceil(64);
                // What the grass did in a place that nobody saw is no past.
                if self.place.old_wind.is_nan() {
                    self.g.dev.cmd_dispatch(cmd, groups, 1, 1);
                    self.q.barrier(
                        compute,
                        compute,
                        Access::SHADER_WRITE,
                        Access::SHADER_READ | Access::SHADER_WRITE,
                    );
                }
                self.g.dev.cmd_dispatch(cmd, groups, 1, 1);
            }
            self.q.barrier(
                compute,
                compute | Stage::ACCELERATION_STRUCTURE_BUILD_KHR | Stage::HOST,
                Access::SHADER_WRITE,
                Access::SHADER_READ | Access::ACCELERATION_STRUCTURE_READ_KHR | Access::HOST_READ,
            );
            self.q.probe("grass sway");
        }
        clock::lap("instances");
        self.place.world.updates = [0; 2];
        let rest = if update {
            self.place.world.begin_update(
                &self.q,
                &self.place.pose,
                self.place.loaded.wind,
                s.rebuild,
            )?
        } else {
            None
        };
        // The faces of a wound that has grown may lie elsewhere now.
        let moved = self.place.world.moved();
        if !moved.is_empty() {
            for (part, first) in moved {
                self.place.objects[part].flags.z = first << 1;
            }
            let parts = self.place.pose.transforms.len();
            let objects = &self.place.objects[..parts];
            self.place.transforms.write_prefix(objects)?;
        }
        let p = &self.programs;
        let d = &self.g.dev;
        let bind = |cmd| unsafe {
            d.cmd_bind_descriptor_sets(
                cmd,
                vk::PipelineBindPoint::COMPUTE,
                p.layout,
                0,
                &[p.sets[self.frame_index as usize & 1]],
                &[],
            )
        };
        // The sky and the hearths need only the clock and the eye. Their
        // passes share the card with moving trees and bodies.
        bind(cmd);
        if self.outdoor() {
            self.sky.shade(&self.q, p, &frame);
            self.q.probe("cloud shadow");
        }
        World::settle(&self.q);
        if let Some(rest) = &rest {
            self.place.world.refit_first(&self.q, rest);
        }
        if self.outdoor() {
            self.sky.update(&self.q, p, &frame);
            self.q.probe("sky");
        }
        let fire = fire::State::new(frame.weather.x, &frame.fires[..lit], frame.torches);
        fire.record(self.place.fire_state, &self.q, p);
        self.q.probe("fire");
        // Solving the clothing takes the CPU longer than anything else. The
        // card works on all of the above in the meantime.
        if rest.as_ref().is_some_and(|rest| rest.skin) {
            self.q.send_ahead()?;
        }
        let cmd = self.q.cmd;
        if let Some(rest) = rest {
            self.place.world.clothe(&self.q, &self.place.pose, &rest)?;
            World::settle(&self.q);
            self.place.world.finish_update(&self.q, rest)?;
        }
        if update {
            self.q.stamp();
        }
        self.q.barrier(
            compute,
            compute,
            Access::SHADER_WRITE,
            Access::SHADER_READ | Access::SHADER_WRITE,
        );
        bind(cmd);
        let dispatch = |index: usize| unsafe {
            assert_ne!(p.pipes[index], vk::Pipeline::null(), "missing pass {index}");
            d.cmd_bind_pipeline(cmd, vk::PipelineBindPoint::COMPUTE, p.pipes[index]);
            let [across, down] = Programs::group(&p.g, index);
            d.cmd_dispatch(cmd, w.div_ceil(across), h.div_ceil(down), 1);
        };
        if self.outdoor() {
            rain::catch(&self.q, p, &frame);
            self.q.probe("rain");
            if self.listener.is_some() && display {
                listen::sample(&self.q, p);
                self.q.probe("sound");
            }
        }
        if !self.place.surveyed && !self.place.fires.is_empty() {
            self.place.surveyed = true;
            fire::survey(&self.q, p, self.place.fires.len() as u32);
        }
        if let Some(launch) = &p.launch {
            let set = p.sets[self.frame_index as usize & 1];
            launch.record(&self.q, p.layout, set, [w, h]);
        } else {
            dispatch(0);
        }
        if let Some(cache) = &self.place.cache {
            cache.collect(&self.q);
        }
        self.q.stamp();
        self.q.probe("trace");
        let reconstruct = s.temporal && display;
        let profiling = self.filter_ms.is_some();
        let mut timed = [false; 8];
        let descriptor = p.sets[self.frame_index as usize & 1];
        if reconstruct {
            let outdoor = self.outdoor();
            let mut filter = |slot: usize, shader: usize| {
                self.q.barrier(
                    compute,
                    compute,
                    Access::SHADER_WRITE,
                    Access::SHADER_READ | Access::SHADER_WRITE,
                );
                dispatch(shader);
                if profiling {
                    self.q.stamp();
                    timed[slot] = true;
                }
                self.q.probe(match shader {
                    2 => "reproject",
                    3 => "filter 1",
                    9 => "filter 2",
                    10 => "filter 3",
                    5 => "transmission",
                    _ => "edges",
                });
            };
            // Ray Reconstruction consumes noisy transport directly. Retain a
            // parallel native estimate only for diagnostic layer readbacks.
            if s.denoises_itself(profiling) {
                if self.place.form.glass {
                    filter(0, 5);
                }
                filter(1, 2);
                // A stationary inspection has faded all the way to the raw
                // mean. Keep advancing the histories so the next step is live.
                // Offline capture and component views still need finalImage.
                let inspecting = surface.is_some() && self.samples >= 768 && s.debug_view == 0;
                if !inspecting {
                    filter(2, 3);
                    filter(3, 9);
                    filter(4, 10);
                    if self.dlss.is_none() && s.coverage > 0 {
                        filter(5, 4);
                        if !outdoor {
                            filter(6, 6);
                        }
                        if self.place.form.glass && !outdoor {
                            filter(7, 7);
                        }
                    }
                }
            }
            rain::expose(&self.q, p, &frame, &f.encoded);
            self.q.probe("rain");
            if let Some(sr) = &self.dlss {
                sr.evaluate(
                    &self.q,
                    crate::dlss::Evaluation {
                        set: descriptor,
                        jitter: frame.jitter,
                        reset: !valid,
                        milliseconds: self.frame_ms,
                    },
                )?;
                if profiling {
                    // SR and the separate glass coverage resolve are mutually exclusive.
                    self.q.stamp();
                    timed[7] = true;
                }
            }
            if !profiling {
                self.q.stamp();
            }
        } else if display {
            rain::expose(&self.q, p, &frame, &f.encoded);
        }
        let sr = self.dlss.as_ref().filter(|_| display);
        let soft = sr.is_some() && frame.lens.y > 0. && frame.lens.w == 0.;
        if let Some(sr) = sr {
            sr.display(&self.q, descriptor, soft);
            self.q.stamp();
            self.q.probe("display");
        } else if display {
            self.q.barrier(
                compute,
                compute,
                Access::SHADER_WRITE,
                Access::SHADER_READ | Access::SHADER_WRITE,
            );
            dispatch(1);
            self.q.stamp();
        }
        if let Some(meter) = self.meter.as_mut().filter(|_| display) {
            // It reads what the display has read and nothing that it wrote.
            bind(cmd);
            let shown = s.exposure - hour.map_or(0., |h| h.eyes.log2());
            meter.record(&self.q, p, shown, hour.is_some_and(|h| h.him.is_some()));
            self.q.probe("eyes");
        }
        let sem = if let Some(chain) = &mut surface {
            #[cfg(streamline)]
            chain.tag(
                cmd,
                (frame.camera, frame.previous, frame.jitter, !valid),
                self.dlss.as_ref().filter(|_| between && reconstruct),
            );
            self.q.barrier(
                compute,
                Stage::TRANSFER,
                Access::SHADER_WRITE,
                Access::TRANSFER_READ,
            );
            let s = chain.record(cmd, f.encoded.raw);
            self.q.stamp();
            self.q.probe("copy");
            Some(s)
        } else {
            None
        };
        clock::lap("encode");
        let mut times = self.q.finish(sem)?;
        self.place.fire_state = fire;
        if let Some(cache) = &mut self.place.cache {
            cache.submitted();
        }
        // The interactive viewer collects the live GPU total at retirement.
        if !self.q.pending() {
            self.update_ms = if update { times.remove(0) } else { 0. };
            self.reconstruct_ms = if let Some(passes) = &mut self.filter_ms {
                for (elapsed, active) in passes.iter_mut().zip(timed) {
                    *elapsed = if active { times.remove(1) } else { 0. };
                }
                passes.iter().sum()
            } else if reconstruct {
                times.remove(1)
            } else {
                0.
            };
        }
        self.valid = reconstruct;
        self.last_power = power;
        self.frame_index = self.frame_index.wrapping_add(1);
        self.place.old_wind = self.place.loaded.wind;
        self.place.loaded.clone_from(&self.place.pose);
        self.place.loaded.camera = self.camera;
        // A soft picture lies where the light of a still one adds up.
        self.samples = if soft { 0 } else { self.samples + spp };
        Ok(times)
    }

    /// Instrumented replay only. No stall or extra work in the live viewer.
    pub fn counter_buffer(&mut self) -> Result<Buffer> {
        self.count_probes = true;
        let f = &self.film;
        let bytes = u64::from(f.w.div_ceil(32) * f.h.div_ceil(32)) * 16;
        ensure!(bytes <= f.encoded.size, "counter scratch too small");
        Buffer::new(&self.g, bytes, Usage::TRANSFER_DST, true)
    }

    /// Reuse the disposable display buffer and read just 16 bytes per tile.
    /// Full totals on the host use u64. Replays limit per-tile work to u32.
    pub fn counter_totals(&mut self, staging: &Buffer) -> Result<[u64; 4]> {
        let f = &self.film;
        let x = f.w.div_ceil(32);
        let y = f.h.div_ceil(32);
        ensure!(
            staging.size == 16 * u64::from(x * y)
                && staging.size <= f.encoded.size
                && self.samples <= 8,
            "counter capture incompatible with frame"
        );
        let cmd = self.q.begin()?;
        let d = &self.g.dev;
        let p = &self.programs;
        let compute = Stage::COMPUTE_SHADER;
        self.q.barrier(
            compute,
            compute,
            Access::SHADER_WRITE,
            Access::SHADER_READ | Access::SHADER_WRITE,
        );
        unsafe {
            d.cmd_bind_descriptor_sets(
                cmd,
                vk::PipelineBindPoint::COMPUTE,
                p.layout,
                0,
                &[p.sets[self.frame_index.wrapping_sub(1) as usize & 1]],
                &[],
            );
            d.cmd_bind_pipeline(cmd, vk::PipelineBindPoint::COMPUTE, p.pipes[8]);
            d.cmd_dispatch(cmd, x, y, 1);
        }
        self.q.barrier(
            compute,
            Stage::TRANSFER,
            Access::SHADER_WRITE,
            Access::TRANSFER_READ,
        );
        unsafe {
            d.cmd_copy_buffer(
                cmd,
                f.encoded.raw,
                staging.raw,
                &[vk::BufferCopy::default().size(staging.size)],
            )
        };
        self.q.barrier(
            Stage::TRANSFER,
            Stage::HOST,
            Access::TRANSFER_WRITE,
            Access::HOST_READ,
        );
        self.q.finish(None)?;
        let mut counts = [0_u64; 4];
        for tile in staging.read::<[u32; 4]>()? {
            for (sum, v) in counts.iter_mut().zip(tile) {
                *sum += u64::from(v);
            }
        }
        Ok(counts)
    }

    pub fn preview_bytes(&mut self) -> Result<Vec<u8>> {
        read_field(&self.g, &mut self.q, &self.film.encoded)
    }

    /// Where these corners of people were in the last picture, for a review.
    pub fn corners(&mut self, of: &[std::ops::Range<u32>]) -> Result<Vec<glam::Vec3>> {
        let (places, runs) = self.place.world.corners(of).context("nobody is here")?;
        let size = runs.iter().map(|run| run.size).sum();
        let read = Buffer::new(&self.g, size, Usage::TRANSFER_DST, true)?;
        let cmd = self.q.begin()?;
        self.q.barrier(
            Stage::COMPUTE_SHADER,
            Stage::TRANSFER,
            Access::SHADER_WRITE,
            Access::TRANSFER_READ,
        );
        unsafe {
            (self.g.dev).cmd_copy_buffer(cmd, places.raw, read.raw, &runs);
        }
        self.q.barrier(
            Stage::TRANSFER,
            Stage::HOST,
            Access::TRANSFER_WRITE,
            Access::HOST_READ,
        );
        self.q.finish(None)?;
        let all = read.read::<Vec4>()?;
        Ok(all.into_iter().map(Vec4::truncate).collect())
    }

    /// Inspect an actual presentation frame after its fence. Copy one plane
    /// at a time to bound staging space, with no changes to the live shaders.
    pub fn write_layers(&mut self, writer: &mut impl Write) -> Result<serde_json::Value> {
        ensure!(self.valid, "no display frame");
        let [hdr, depth, motion, _] = self
            .dlss
            .as_ref()
            .ok_or_else(|| anyhow::anyhow!("missing SR inputs"))?
            .diagnostic_images()?;
        let f = &self.film;
        let uniform = f.uniform.read::<Frame>()?[0];
        let own = f.past.as_ref().map(|p| &p.image);
        let before = [&f.guide, &f.hits, &f.albedo, &f.signal, &f.glossy].map(Some);
        for plane in before.into_iter().chain([own, Some(&f.encoded)]) {
            // Beside Ray Reconstruction our own denoiser leaves no picture.
            let empty = || vec![0; f.signal.size as usize];
            let read = |plane| read_field::<u8>(&self.g, &mut self.q, plane);
            writer.write_all(&plane.map_or_else(|| Ok(empty()), read)?)?;
        }
        let size = self.render_size();
        writer.write_all(bytemuck::cast_slice(
            &self.read_image::<[u16; 4]>(hdr, size)?,
        ))?;
        writer.write_all(bytemuck::cast_slice(&self.read_image::<f32>(depth, size)?))?;
        writer.write_all(bytemuck::cast_slice(
            &self.read_image::<[u16; 2]>(motion, size)?,
        ))?;
        Ok(serde_json::json!({
            "version": 2,
            "jitter": uniform.jitter.to_array(),
            "exposure_scale": uniform.view.x,
            "history_valid": uniform.mode.y != 0,
            "camera": uniform.camera.map(|v| v.to_array())
        }))
    }

    pub fn write_analysis(&mut self, writer: &mut impl Write) -> Result<()> {
        let f = &self.film;
        ensure!(self.settings.temporal && self.valid, "no reconstruction");
        let own = f.past.as_ref().context("our own denoiser has not run")?;
        let read = || {
            Buffer::new(
                &self.g,
                16 * f.w as u64 * f.h as u64,
                Usage::TRANSFER_DST,
                true,
            )
        };
        let (image, hits, guide) = (read()?, read()?, read()?);
        let cmd = self.q.begin()?;
        self.q.barrier(
            Stage::COMPUTE_SHADER,
            Stage::TRANSFER,
            Access::SHADER_WRITE,
            Access::TRANSFER_READ,
        );
        own.image.copy_to(cmd, &image);
        f.hits.copy_to(cmd, &hits);
        f.guide.copy_to(cmd, &guide);
        self.q.barrier(
            Stage::TRANSFER,
            Stage::HOST,
            Access::TRANSFER_WRITE,
            Access::HOST_READ,
        );
        self.q.finish(None)?;
        let frame = image.read::<f32>()?;
        ensure!(
            frame.iter().all(|x| x.is_finite() && *x >= 0.),
            "bad reconstructed frame"
        );
        writer.write_all(bytemuck::cast_slice(&frame))?;
        writer.write_all(&hits.read::<u8>()?)?;
        writer.write_all(&guide.read::<u8>()?)?;
        Ok(())
    }

    /// Pause test only. Inspect the inputs submitted to the last draw after
    /// its fence, independently of the channels' playback state.
    pub fn check_present(
        &self,
        stage: &str,
        previous: &Pose,
        current: &Pose,
        history: bool,
    ) -> Result<()> {
        let f = &self.film;
        let frame = f.uniform.read::<Frame>()?[0];
        let mut light = current.light;
        let source = power::Scale::new(self.settings.power, current.gain, self.dlss.is_some());
        let trace = source.trace * current.hour.map_or(1., |h| h.eyes);
        light[3] *= trace;
        ensure!(frame.light == light, "{stage} wrong emitter");
        let mut fill = current.fill.unwrap_or_default();
        fill[3] *= trace;
        ensure!(frame.fill == fill, "{stage} wrong fill emitter");
        ensure!(
            frame.view.x
                == (self.settings.exposure + frame.climate.z).exp2()
                    * source.display(self.settings.debug_view),
            "{stage} wrong power at display"
        );
        ensure!(
            frame.camera == current.camera.vectors(f.w, f.h)
                && frame.previous == previous.camera.vectors(f.w, f.h),
            "{stage} wrong camera pair"
        );
        ensure!(
            frame.mode.y == u32::from(history),
            "{stage} unexpected history flag {}",
            frame.mode.y
        );
        let objects = self.place.transforms.read::<Transform>()?;
        ensure!(
            current.transforms.len() == previous.transforms.len()
                && objects.len() == self.place.objects.len()
                && objects.len() >= current.transforms.len()
                && objects
                    .iter()
                    .zip(&self.place.objects)
                    .all(|(a, b)| a.flags == b.flags)
                && objects
                    .iter()
                    .take(current.transforms.len())
                    .enumerate()
                    .all(|(i, object)| {
                        object.current == current.transforms[i]
                            && object.previous == previous.transforms[i]
                    }),
            "{stage} wrong instance motion"
        );
        self.place.world.check_instances(
            stage,
            current,
            previous,
            objects
                .iter()
                .zip(&self.place.objects)
                .map(|(a, b)| ([a.current, a.previous], [b.current, b.previous])),
        )
    }

    pub fn capture(&mut self) -> Result<Capture> {
        let f = &self.film;
        let n = u64::from(f.w) * u64::from(f.h);
        let readback = |k: u64| Buffer::new(&self.g, k * n, Usage::TRANSFER_DST, true);
        let rgb = readback(16)?;
        let rays = readback(16)?;
        let png = Buffer::new(&self.g, f.encoded.size, Usage::TRANSFER_DST, true)?;
        let cmd = self.q.begin()?;
        self.q.barrier(
            Stage::COMPUTE_SHADER,
            Stage::TRANSFER,
            Access::SHADER_WRITE,
            Access::TRANSFER_READ,
        );
        f.mean.copy_to(cmd, &rgb);
        f.rays.copy_to(cmd, &rays);
        f.encoded.copy_to(cmd, &png);
        self.q.barrier(
            Stage::TRANSFER,
            Stage::HOST,
            Access::TRANSFER_WRITE,
            Access::HOST_READ,
        );
        self.q.stamp();
        let ms = self.q.finish(None)?[0];
        let mut counts = [0u64; 4];
        for value in rays.read::<[u32; 4]>()? {
            for (total, n) in counts.iter_mut().zip(value) {
                *total += u64::from(n);
            }
        }
        let mut rgb = rgb.read()?;
        power::Scale::new(
            self.settings.power,
            self.place.loaded.gain,
            self.dlss.is_some(),
        )
        .resolve(&mut rgb);
        Ok(Capture {
            rgb,
            pixels: png.read()?,
            counts,
            ms,
        })
    }
}

// A single known camera sample per frame permits exact reprojection into
// the prior sample grid. Other random dimensions remain independent per path.
fn sample_offsets(i: u32, seed: u32) -> Vec4 {
    fn radical(mut index: u32, base: u32) -> f32 {
        let mut f = 1.;
        let mut value = 0.;
        while index > 0 {
            f /= base as f32;
            value += f * (index % base) as f32;
            index /= base;
        }
        value
    }
    let n = i.wrapping_add(seed);
    let a = (n & 65535) + 1;
    let b = (n.wrapping_sub(1) & 65535) + 1;
    Vec4::new(radical(a, 2), radical(a, 3), radical(b, 2), radical(b, 3))
}
