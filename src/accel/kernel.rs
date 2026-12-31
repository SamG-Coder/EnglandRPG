//! A single storage-buffer dispatch for updating vertices before BLAS refits.
//! The push-constant type fixes the pipeline ABI for all submissions. One
//! program serves everybody whom it moves. Each kernel brings its buffers in
//! two descriptor sets for frames in turn, as the positions of a frame and of
//! the one before swap theirs.
use crate::gpu::Gpu;
use anyhow::Result;
use ash::{util::read_spv, vk};
use bytemuck::Pod;
use std::{io::Cursor, marker::PhantomData, sync::Arc};

/// Vertices in a group, as the shaders have it in local_size_x.
const GROUP: u32 = 128;
const BUFFER: vk::DescriptorType = vk::DescriptorType::STORAGE_BUFFER;

pub(super) struct Program<T> {
    gpu: Arc<Gpu>,
    constants: PhantomData<T>,
    layout: vk::PipelineLayout,
    pipe: vk::Pipeline,
    dsl: vk::DescriptorSetLayout,
}

impl<T> Drop for Program<T> {
    fn drop(&mut self) {
        unsafe {
            let d = &self.gpu.dev;
            d.destroy_pipeline(self.pipe, None);
            d.destroy_pipeline_layout(self.layout, None);
            d.destroy_descriptor_set_layout(self.dsl, None);
        }
    }
}

impl<T: Pod> Program<T> {
    /// The shader has so many buffers, numbered from nought.
    pub fn new(g: &Arc<Gpu>, shader: &[u8], buffers: u32) -> Result<Arc<Self>> {
        let mut out = Self {
            gpu: g.clone(),
            constants: PhantomData,
            layout: vk::PipelineLayout::null(),
            pipe: vk::Pipeline::null(),
            dsl: vk::DescriptorSetLayout::null(),
        };
        let code = read_spv(&mut Cursor::new(shader))?;
        let d = &g.dev;
        let compute = vk::ShaderStageFlags::COMPUTE;
        let bindings: Vec<_> = (0..buffers)
            .map(|binding| {
                vk::DescriptorSetLayoutBinding::default()
                    .binding(binding)
                    .descriptor_type(BUFFER)
                    .descriptor_count(1)
                    .stage_flags(compute)
            })
            .collect();
        unsafe {
            out.dsl = d.create_descriptor_set_layout(
                &vk::DescriptorSetLayoutCreateInfo::default().bindings(&bindings),
                None,
            )?;
            let constants = [vk::PushConstantRange::default()
                .stage_flags(compute)
                .size(size_of::<T>() as u32)];
            out.layout = d.create_pipeline_layout(
                &vk::PipelineLayoutCreateInfo::default()
                    .set_layouts(&[out.dsl])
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
                    .layout(out.layout)
                    .stage(stage)],
                None,
            );
            d.destroy_shader_module(module, None);
            out.pipe = result.map_err(|(_, err)| err)?[0];
        }
        Ok(Arc::new(out))
    }
}

pub(super) struct Kernel<T> {
    program: Arc<Program<T>>,
    pool: vk::DescriptorPool,
    sets: [vk::DescriptorSet; 2],
}

impl<T> Drop for Kernel<T> {
    fn drop(&mut self) {
        unsafe { (self.program.gpu.dev).destroy_descriptor_pool(self.pool, None) }
    }
}

impl<T: Pod> Kernel<T> {
    /// `data` lists the buffers of either turn.
    pub fn new<const N: usize>(
        program: &Arc<Program<T>>,
        data: [[vk::DescriptorBufferInfo; N]; 2],
    ) -> Result<Self> {
        let mut out = Self {
            program: program.clone(),
            pool: vk::DescriptorPool::null(),
            sets: Default::default(),
        };
        let d = &program.gpu.dev;
        unsafe {
            let counts = [vk::DescriptorPoolSize::default()
                .ty(BUFFER)
                .descriptor_count(2 * N as u32)];
            out.pool = d.create_descriptor_pool(
                &vk::DescriptorPoolCreateInfo::default()
                    .max_sets(2)
                    .pool_sizes(&counts),
                None,
            )?;
            let sets = d.allocate_descriptor_sets(
                &vk::DescriptorSetAllocateInfo::default()
                    .descriptor_pool(out.pool)
                    .set_layouts(&[program.dsl; 2]),
            )?;
            out.sets.copy_from_slice(&sets);
            let bound = data.iter().zip(sets).flat_map(|(data, set)| {
                data.iter().enumerate().map(move |(i, buffer)| {
                    vk::WriteDescriptorSet::default()
                        .dst_set(set)
                        .dst_binding(i as u32)
                        .descriptor_type(BUFFER)
                        .buffer_info(std::slice::from_ref(buffer))
                })
            });
            let writes: Vec<_> = bound.collect();
            d.update_descriptor_sets(&writes, &[]);
        }
        Ok(out)
    }

    /// Run it for so many vertices.
    pub fn dispatch(&self, cmd: vk::CommandBuffer, turn: usize, pose: &T, vertices: u32) {
        let Program {
            gpu, layout, pipe, ..
        } = &*self.program;
        let d = &gpu.dev;
        let bind = vk::PipelineBindPoint::COMPUTE;
        unsafe {
            d.cmd_bind_pipeline(cmd, bind, *pipe);
            d.cmd_bind_descriptor_sets(cmd, bind, *layout, 0, &[self.sets[turn]], &[]);
            d.cmd_push_constants(
                cmd,
                *layout,
                vk::ShaderStageFlags::COMPUTE,
                0,
                bytemuck::bytes_of(pose),
            );
            d.cmd_dispatch(cmd, vertices.div_ceil(GROUP), 1, 1);
        }
    }
}
