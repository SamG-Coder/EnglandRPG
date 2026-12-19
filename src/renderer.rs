use crate::{
    accel::World,
    gpu::{Buffer, Gpu, Queue, Usage},
    motion::{Kind, Pose, Time},
    scene::{Camera, Scene},
};
use anyhow::{Result, ensure};
use ash::{
    util::read_spv,
    vk::{self, AccessFlags as Access, DescriptorType as Dt, PipelineStageFlags as Stage},
};
use bytemuck::{Pod, Zeroable};
use glam::{Mat4, UVec4, Vec4};
use std::{io::Cursor, rc::Rc};

#[repr(C)]
#[derive(Copy, Clone, Pod, Zeroable)]
struct Frame {
    camera: [Vec4; 4],
    light: [Vec4; 4],
    film: UVec4,
    config: UVec4,
    view: Vec4,
}

#[repr(C)]
#[derive(Copy, Clone, Pod, Zeroable)]
struct Transform {
    current: Mat4,
    previous: Mat4,
    flags: UVec4,
}

#[derive(Clone, Copy)]
pub struct Settings {
    pub depth: u32,
    pub seed: u32,
    pub filter: bool,
    pub bgra: bool,
    pub exposure: f32,
    pub reinhard: bool,
    pub power: f32,
    pub rebuild: bool,
}

struct Programs {
    g: Rc<Gpu>,
    dsl: vk::DescriptorSetLayout,
    pool: vk::DescriptorPool,
    set: vk::DescriptorSet,
    layout: vk::PipelineLayout,
    pipes: [vk::Pipeline; 2],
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
impl Programs {
    fn new(g: &Rc<Gpu>) -> Result<Self> {
        unsafe {
            let storage = Dt::STORAGE_BUFFER;
            let accel = Dt::ACCELERATION_STRUCTURE_KHR;
            let uniform = Dt::UNIFORM_BUFFER;
            let bindings = (0..12)
                .map(|i| {
                    vk::DescriptorSetLayoutBinding::default()
                        .binding(i)
                        .descriptor_count(1)
                        .descriptor_type(match i {
                            0 => uniform,
                            1 => accel,
                            _ => storage,
                        })
                        .stage_flags(vk::ShaderStageFlags::COMPUTE)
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
                set: vk::DescriptorSet::null(),
                layout: vk::PipelineLayout::null(),
                pipes: [vk::Pipeline::null(); 2],
            };
            let sizes = [(storage, 10), (accel, 1), (uniform, 1)]
                .map(|(ty, n)| vk::DescriptorPoolSize::default().ty(ty).descriptor_count(n));
            out.pool = d.create_descriptor_pool(
                &vk::DescriptorPoolCreateInfo::default()
                    .max_sets(1)
                    .pool_sizes(&sizes),
                None,
            )?;
            out.set = d.allocate_descriptor_sets(
                &vk::DescriptorSetAllocateInfo::default()
                    .descriptor_pool(out.pool)
                    .set_layouts(&[dsl]),
            )?[0];
            out.layout = d.create_pipeline_layout(
                &vk::PipelineLayoutCreateInfo::default().set_layouts(&[dsl]),
                None,
            )?;
            for (i, code) in [
                include_bytes!(concat!(env!("OUT_DIR"), "/trace.spv")).as_slice(),
                include_bytes!(concat!(env!("OUT_DIR"), "/resolve.spv")).as_slice(),
            ]
            .iter()
            .enumerate()
            {
                let spv = read_spv(&mut Cursor::new(code))?;
                let m = d.create_shader_module(
                    &vk::ShaderModuleCreateInfo::default().code(&spv),
                    None,
                )?;
                let stage = vk::PipelineShaderStageCreateInfo::default()
                    .stage(vk::ShaderStageFlags::COMPUTE)
                    .module(m)
                    .name(c"main");
                let result = d.create_compute_pipelines(
                    vk::PipelineCache::null(),
                    &[vk::ComputePipelineCreateInfo::default()
                        .layout(out.layout)
                        .stage(stage)],
                    None,
                );
                d.destroy_shader_module(m, None);
                out.pipes[i] = result.map_err(|(_, e)| e)?[0];
            }
            Ok(out)
        }
    }
    fn bind(&self, world: &World, film: &Film, transforms: &Buffer) {
        unsafe {
            let buffers = [
                &film.uniform,
                &world.vertices,
                &world.indices,
                &world.maps,
                &film.mean,
                &film.guide,
                &film.albedo,
                &film.rays,
                &film.encoded,
                transforms,
                world.previous_positions(),
            ];
            let desc = buffers.map(Buffer::desc);
            let mut writes = desc
                .iter()
                .enumerate()
                .map(|(i, b)| {
                    vk::WriteDescriptorSet::default()
                        .dst_set(self.set)
                        .dst_binding(if i == 0 { 0 } else { i as u32 + 1 })
                        .descriptor_type(if i == 0 {
                            Dt::UNIFORM_BUFFER
                        } else {
                            Dt::STORAGE_BUFFER
                        })
                        .buffer_info(b)
                })
                .collect::<Vec<_>>();
            let handles = [world.tlas()];
            let mut a = vk::WriteDescriptorSetAccelerationStructureKHR::default()
                .acceleration_structures(&handles);
            writes.push(
                vk::WriteDescriptorSet::default()
                    .dst_set(self.set)
                    .dst_binding(1)
                    .descriptor_type(Dt::ACCELERATION_STRUCTURE_KHR)
                    .descriptor_count(1)
                    .push_next(&mut a),
            );
            self.g.dev.update_descriptor_sets(&writes, &[]);
        }
    }
}
struct Film {
    w: u32,
    h: u32,
    uniform: Buffer,
    mean: Buffer,
    guide: Buffer,
    albedo: Buffer,
    rays: Buffer,
    encoded: Buffer,
}
impl Film {
    fn new(g: &Rc<Gpu>, w: u32, h: u32) -> Result<Self> {
        let n = u64::from(w) * u64::from(h);
        ensure!(
            w > 0 && h > 0 && n <= 16_777_216,
            "unsupported film size {w}x{h}"
        );
        let storage =
            |k: u64| Buffer::new(g, k * n, Usage::STORAGE_BUFFER | Usage::TRANSFER_SRC, false);
        Ok(Self {
            w,
            h,
            uniform: Buffer::new(g, size_of::<Frame>() as u64, Usage::UNIFORM_BUFFER, true)?,
            mean: storage(16)?,
            guide: storage(16)?,
            albedo: storage(16)?,
            rays: storage(8)?,
            encoded: storage(4)?,
        })
    }
}
pub struct Renderer {
    pub g: Rc<Gpu>,
    pub q: Queue,
    programs: Programs,
    pub world: World,
    film: Film,
    pub samples: u32,
    pub camera: Camera,
    pose: Pose,
    loaded: Pose,
    old_wind: f32,
    transforms: Buffer,
    objects: Vec<Transform>,
    pub update_ms: f64,
    pub settings: Settings,
}
pub struct Capture {
    pub rgb: Vec<[f32; 4]>,
    pub pixels: Vec<[u8; 4]>,
    pub counts: [u64; 2],
    pub ms: f64,
}
impl Renderer {
    pub fn new(g: &Rc<Gpu>, s: &Scene, w: u32, h: u32, settings: Settings) -> Result<Self> {
        let mut q = Queue::new(g)?;
        let world = World::upload(g, &mut q, s)?;
        let programs = Programs::new(g)?;
        let film = Film::new(g, w, h)?;
        let pose = s.pose(Time::default())?;
        let objects = s
            .parts
            .iter()
            .map(|p| Transform {
                current: Mat4::IDENTITY,
                previous: Mat4::IDENTITY,
                flags: UVec4::new((p.kind == Kind::Foliage) as u32, p.first, p.count, 0),
            })
            .collect::<Vec<_>>();
        let transforms = Buffer::new(
            g,
            (objects.len() * size_of::<Transform>()) as u64,
            Usage::STORAGE_BUFFER,
            true,
        )?;
        transforms.write(&objects)?;
        programs.bind(&world, &film, &transforms);
        Ok(Self {
            g: g.clone(),
            q,
            programs,
            world,
            film,
            samples: 0,
            camera: s.camera,
            loaded: pose.clone(),
            pose,
            objects,
            transforms,
            old_wind: 0.,
            update_ms: 0.,
            settings,
        })
    }
    pub fn resize(&mut self, w: u32, h: u32) -> Result<()> {
        let film = Film::new(&self.g, w, h)?;
        self.programs.bind(&self.world, &film, &self.transforms);
        self.film = film;
        self.samples = 0;
        Ok(())
    }
    pub fn set_pose(&mut self, pose: Pose) {
        if pose.camera != self.camera
            || self.pose.transforms != pose.transforms
            || self.pose.light != pose.light
            || self.pose.wind != pose.wind
        {
            self.samples = 0;
        }
        self.camera = pose.camera;
        self.pose = pose;
    }

    pub fn render(
        &mut self,
        spp: u32,
        display: bool,
        mut surface: Option<&mut crate::present::Chain>,
    ) -> Result<Vec<f64>> {
        let f = &self.film;
        let (w, h) = (f.w, f.h);
        let s = self.settings;
        let mut light = self.pose.light;
        light[3] *= s.power;
        let frame = Frame {
            camera: self.camera.vectors(w, h),
            light,
            film: UVec4::new(w, h, self.samples, spp),
            config: UVec4::new(s.depth, s.seed, s.filter as u32, s.bgra as u32),
            view: Vec4::new(s.exposure.exp2(), s.reinhard as u32 as f32, 0., 0.),
        };
        f.uniform.write(&[frame])?;
        let cmd = self.q.begin()?;
        let moving = self.pose.transforms != self.loaded.transforms;
        let update =
            moving || self.pose.wind != self.loaded.wind || self.old_wind != self.loaded.wind;
        if moving || self.objects.iter().any(|p| p.previous != p.current) {
            for (p, &mat) in self.objects.iter_mut().zip(&self.pose.transforms) {
                p.previous = p.current;
                p.current = mat;
            }
            self.transforms.write(&self.objects)?;
        }
        if update {
            self.world.update(
                &self.q,
                cmd,
                &self.pose.transforms,
                self.pose.wind,
                self.loaded.wind,
                s.rebuild,
            )?;
            self.q.stamp();
        }
        let compute = Stage::COMPUTE_SHADER;
        self.q.barrier(
            compute,
            compute,
            Access::SHADER_WRITE,
            Access::SHADER_READ | Access::SHADER_WRITE,
        );
        let p = &self.programs;
        let d = &self.g.dev;
        unsafe {
            d.cmd_bind_descriptor_sets(
                cmd,
                vk::PipelineBindPoint::COMPUTE,
                p.layout,
                0,
                &[p.set],
                &[],
            )
        };
        let dispatch = |index: usize| unsafe {
            d.cmd_bind_pipeline(cmd, vk::PipelineBindPoint::COMPUTE, p.pipes[index]);
            d.cmd_dispatch(cmd, w.div_ceil(8), h.div_ceil(8), 1);
        };
        dispatch(0);
        self.q.stamp();
        if display {
            self.q
                .barrier(compute, compute, Access::SHADER_WRITE, Access::SHADER_READ);
            dispatch(1);
            self.q.stamp();
        }
        let sem = if let Some(chain) = &mut surface {
            self.q.barrier(
                compute,
                Stage::TRANSFER,
                Access::SHADER_WRITE,
                Access::TRANSFER_READ,
            );
            let s = chain.record(cmd, f.encoded.raw);
            self.q.stamp();
            Some(s)
        } else {
            None
        };
        let mut times = self.q.finish(sem)?;
        self.update_ms = if update { times.remove(0) } else { 0. };
        self.old_wind = self.loaded.wind;
        self.loaded.clone_from(&self.pose);
        self.loaded.camera = self.camera;
        self.samples += spp;
        Ok(times)
    }

    pub fn capture(&mut self) -> Result<Capture> {
        let f = &self.film;
        let n = u64::from(f.w) * u64::from(f.h);
        let readback = |k: u64| Buffer::new(&self.g, k * n, Usage::TRANSFER_DST, true);
        let rgb = readback(16)?;
        let rays = readback(8)?;
        let png = readback(4)?;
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
        let mut counts = [0u64; 2];
        for [x, y] in rays.read::<[u32; 2]>()? {
            counts[0] += u64::from(x);
            counts[1] += u64::from(y);
        }
        Ok(Capture {
            rgb: rgb.read()?,
            pixels: png.read()?,
            counts,
            ms,
        })
    }
}
