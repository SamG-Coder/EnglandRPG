//! The passes that draw a display of fireworks (`crate::show`). The stars are
//! drawn on the screen itself, after everything else, and once more as still
//! water mirrors them. What the shaders read of it lies behind one address in
//! the frame, so nothing here is there while nobody lets off a shell.
use super::*;
use crate::show::{BURSTS, LIGHTS, Now, PUFFS};
use ash::util::read_spv;
use std::io::Cursor;

/// Points along one side of what the water mirrors.
const MIRROR: u32 = 1536;
/// The columns of smoke before the lens. The same are in show.glsl.
const COLUMNS: [u32; 2] = [640, 360];
const STOPS: u64 = 24;
const LEVELS: u32 = 8;
/// So much light a burst of strength one gives, so that a pale wall three
/// hundred metres away is well lit on the screen.
const LIGHT: f32 = 7e5;
/// And so bright is the glow that water mirrors of it.
const GLOW: f32 = 0.09;

#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct Row {
    rows: [Vec4; 7],
    what: UVec4,
    more: Vec4,
}

#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct Head {
    rooms: [UVec4; 3],
    size: UVec4,
    counts: UVec4,
    clock: Vec4,
    wind: Vec4,
}

/// The head, the lamps, the smoke, the bursts and where the stars of each begin.
const TABLE: usize = size_of::<Head>() + 32 * (LIGHTS + PUFFS) + BURSTS * (size_of::<Row>() + 4);

pub(super) struct Display {
    g: Arc<Gpu>,
    layout: vk::PipelineLayout,
    pipes: [vk::Pipeline; 3],
    output: [u32; 2],
    table: Buffer,
    sums: Buffer,
    film: Buffer,
    mirror_sums: Buffer,
    mirror: Buffer,
    air: Buffer,
    stars: u32,
    /// Its sums hold nothing yet.
    fresh: bool,
}

impl Drop for Display {
    fn drop(&mut self) {
        unsafe {
            let d = &self.g.dev;
            for pipe in self.pipes {
                d.destroy_pipeline(pipe, None);
            }
            d.destroy_pipeline_layout(self.layout, None);
        }
    }
}

fn size(full: [u32; 2], level: u32) -> [u32; 2] {
    full.map(|x| ((x + (1 << level) - 1) >> level).max(1))
}

impl Display {
    pub fn new(g: &Arc<Gpu>, dsl: vk::DescriptorSetLayout, output: [u32; 2]) -> Result<Self> {
        let room = |bytes: u64| {
            let usage = Usage::STORAGE_BUFFER | Usage::SHADER_DEVICE_ADDRESS | Usage::TRANSFER_DST;
            Buffer::new(g, bytes, usage, false)
        };
        let pixels = u64::from(output[0]) * u64::from(output[1]);
        let all: u64 = (0..LEVELS)
            .map(|level| size(output, level).map(u64::from).iter().product::<u64>())
            .sum();
        let side = u64::from(MIRROR) * u64::from(MIRROR);
        let columns: u64 = COLUMNS.map(u64::from).iter().product();
        let usage = Usage::STORAGE_BUFFER | Usage::SHADER_DEVICE_ADDRESS;
        let table = Buffer::new(g, TABLE as u64, usage, true)?;
        let mut it = Self {
            g: g.clone(),
            layout: vk::PipelineLayout::null(),
            pipes: Default::default(),
            output,
            table,
            sums: room(pixels * 12)?,
            film: room(all * 8)?,
            mirror_sums: room(side * 16)?,
            mirror: room(side * 8)?,
            air: room(columns * STOPS * 8)?,
            stars: 0,
            fresh: true,
        };
        let push = [vk::PushConstantRange::default()
            .stage_flags(vk::ShaderStageFlags::COMPUTE)
            .size(16)];
        unsafe {
            let d = &g.dev;
            it.layout = d.create_pipeline_layout(
                &vk::PipelineLayoutCreateInfo::default()
                    .set_layouts(&[dsl])
                    .push_constant_ranges(&push),
                None,
            )?;
            let modules: [(&[u8], [u32; 2]); 3] = [
                (
                    include_bytes!(concat!(env!("OUT_DIR"), "/stars.spv")),
                    [64, 1],
                ),
                (
                    include_bytes!(concat!(env!("OUT_DIR"), "/stars_ink.spv")),
                    [8, 8],
                ),
                (
                    include_bytes!(concat!(env!("OUT_DIR"), "/stars_air.spv")),
                    [8, 8],
                ),
            ];
            for (pipe, (code, group)) in it.pipes.iter_mut().zip(modules) {
                let constants = [u32::MAX, 0, 0, group[0], group[1], 0, 0, 0, 0];
                let info = crate::gpu::shader_constants(&constants);
                let spv = read_spv(&mut Cursor::new(code))?;
                let module = vk::ShaderModuleCreateInfo::default().code(&spv);
                let module = d.create_shader_module(&module, None)?;
                let stage = vk::PipelineShaderStageCreateInfo::default()
                    .stage(vk::ShaderStageFlags::COMPUTE)
                    .module(module)
                    .name(c"main")
                    .specialization_info(&info);
                let made = vk::ComputePipelineCreateInfo::default()
                    .layout(it.layout)
                    .stage(stage);
                let made = d.create_compute_pipelines(vk::PipelineCache::null(), &[made], None);
                d.destroy_shader_module(module, None);
                *pipe = made.map_err(|(_, reason)| reason)?[0];
            }
        }
        Ok(it)
    }

    pub fn fits(&self, output: [u32; 2]) -> bool {
        self.output == output
    }

    /// Writes down what there is now, and says where the shaders find it.
    /// `exposure` is what the light of the scene is multiplied with.
    pub fn collect(&mut self, now: &Now, exposure: f32) -> Result<UVec4> {
        let both = |a: &Buffer, b: Option<&Buffer>| {
            let [a, b] = [a.address(), b.map_or(0, Buffer::address)];
            UVec4::new(a as u32, (a >> 32) as u32, b as u32, (b >> 32) as u32)
        };
        let mut firsts = vec![0u32; BURSTS];
        let mut rows = vec![Row::zeroed(); BURSTS];
        self.stars = 0;
        for (i, (row, what, more)) in now.bursts.iter().take(BURSTS).enumerate() {
            firsts[i] = self.stars;
            rows[i] = Row {
                rows: *row,
                what: (*what).into(),
                more: *more,
            };
            self.stars += what[1];
        }
        let strength = LIGHT / exposure.max(1e-9);
        let head = Head {
            rooms: [
                both(&self.sums, Some(&self.film)),
                both(&self.mirror_sums, Some(&self.mirror)),
                both(&self.air, None),
            ],
            size: UVec4::new(self.output[0], self.output[1], MIRROR, 0),
            counts: UVec4::new(
                now.bursts.len().min(BURSTS) as u32,
                now.lights.len() as u32,
                now.puffs.len() as u32,
                self.stars,
            ),
            clock: Vec4::new(now.clock, now.mirror, now.water, now.haze),
            wind: now.wind.extend(now.bright),
        };
        let mut lights = vec![[Vec4::ZERO; 2]; LIGHTS];
        for (to, [at, light]) in lights.iter_mut().zip(&now.lights) {
            let light = (light.truncate() * strength).extend(GLOW / strength);
            *to = [*at, light];
        }
        let mut puffs = now.puffs.clone();
        puffs.resize(PUFFS, [Vec4::ZERO; 2]);
        let bytes = [
            bytemuck::bytes_of(&head),
            bytemuck::cast_slice(&lights),
            bytemuck::cast_slice(&puffs),
            bytemuck::cast_slice(&rows),
            bytemuck::cast_slice(&firsts),
        ]
        .concat();
        self.table.write_prefix(&bytes)?;
        Ok(addressed(self.table.address(), [0; 2]))
    }

    fn run(
        &self,
        q: &Queue,
        set: vk::DescriptorSet,
        pipe: usize,
        push: [u32; 2],
        groups: [u32; 2],
    ) {
        q.barrier(
            Stage::ALL_COMMANDS,
            Stage::COMPUTE_SHADER,
            Access::MEMORY_WRITE,
            Access::SHADER_READ | Access::SHADER_WRITE,
        );
        unsafe {
            let d = &self.g.dev;
            let point = vk::PipelineBindPoint::COMPUTE;
            d.cmd_bind_descriptor_sets(q.cmd, point, self.layout, 0, &[set], &[]);
            d.cmd_bind_pipeline(q.cmd, point, self.pipes[pipe]);
            let push = [push[0], push[1], 0, 0];
            let bytes = bytemuck::bytes_of(&push);
            let stage = vk::ShaderStageFlags::COMPUTE;
            d.cmd_push_constants(q.cmd, self.layout, stage, 0, bytes);
            d.cmd_dispatch(q.cmd, groups[0].max(1), groups[1].max(1), 1);
        }
    }

    /// What the water mirrors, before the light of the picture is traced.
    pub fn mirrors(&mut self, q: &Queue, set: vk::DescriptorSet) {
        if std::mem::take(&mut self.fresh) {
            for sums in [&self.sums, &self.mirror_sums] {
                unsafe {
                    let whole = vk::WHOLE_SIZE;
                    self.g.dev.cmd_fill_buffer(q.cmd, sums.raw, 0, whole, 0);
                }
            }
        }
        if self.stars > 0 {
            self.run(q, set, 0, [1, 0], [self.stars.div_ceil(64), 1]);
        }
        self.run(q, set, 1, [3, 0], [MIRROR.div_ceil(8); 2]);
        q.probe("mirrored stars");
    }

    /// The smoke, the stars before it and their glare, once it is known where
    /// the walls are.
    pub fn draws(&self, q: &Queue, set: vk::DescriptorSet) {
        self.run(q, set, 2, [0, 0], COLUMNS.map(|x| x.div_ceil(8)));
        q.probe("smoke of the display");
        if self.stars > 0 {
            self.run(q, set, 0, [0, 0], [self.stars.div_ceil(64), 1]);
        }
        q.probe("stars");
        let over = |level: u32| size(self.output, level).map(|x| x.div_ceil(8));
        self.run(q, set, 1, [0, 0], over(0));
        for level in 1..LEVELS {
            self.run(q, set, 1, [1, level], over(level));
        }
        for level in (1..LEVELS - 1).rev() {
            self.run(q, set, 1, [2, level], over(level));
        }
        q.probe("glare");
        q.barrier(
            Stage::ALL_COMMANDS,
            Stage::ALL_COMMANDS,
            Access::MEMORY_WRITE,
            Access::MEMORY_READ | Access::MEMORY_WRITE,
        );
    }
}
