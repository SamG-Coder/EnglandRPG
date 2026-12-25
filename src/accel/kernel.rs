//! A single storage-buffer dispatch for updating vertices before BLAS refits.
//! The push-constant type fixes the pipeline ABI for all submissions. Two
//! descriptor sets serve frames in turn, as the positions of a frame and of
//! the one before swap their buffers.
use crate::gpu::Gpu;
use anyhow::Result;
use ash::{util::read_spv, vk};
use bytemuck::Pod;
use std::{io::Cursor, marker::PhantomData, sync::Arc};

pub(super) struct Kernel<T> {
    gpu: Arc<Gpu>,
    constants: PhantomData<T>,
    layout: vk::PipelineLayout,
    pipe: vk::Pipeline,
    dsl: vk::DescriptorSetLayout,
    pool: vk::DescriptorPool,
    sets: [vk::DescriptorSet; 2],
}

impl<T> Drop for Kernel<T> {
    fn drop(&mut self) {
        unsafe {
            let d = &self.gpu.dev;
            d.destroy_pipeline(self.pipe, None);
            d.destroy_pipeline_layout(self.layout, None);
            d.destroy_descriptor_pool(self.pool, None);
            d.destroy_descriptor_set_layout(self.dsl, None);
        }
    }
}

impl<T: Pod> Kernel<T> {
    /// `data` lists the bindings of either turn.
    pub fn new<const N: usize>(
        g: &Arc<Gpu>,
        shader: &[u8],
        data: [[vk::DescriptorBufferInfo; N]; 2],
    ) -> Result<Self> {
        let mut out = Self {
            gpu: g.clone(),
            constants: PhantomData,
            layout: vk::PipelineLayout::null(),
            pipe: vk::Pipeline::null(),
            dsl: vk::DescriptorSetLayout::null(),
            pool: vk::DescriptorPool::null(),
            sets: Default::default(),
        };
        let count = N as u32;
        let code = read_spv(&mut Cursor::new(shader))?;
        let d = &g.dev;
        let storage = vk::DescriptorType::STORAGE_BUFFER;
        let compute = vk::ShaderStageFlags::COMPUTE;
        let bindings: Vec<_> = (0..count)
            .map(|binding| {
                vk::DescriptorSetLayoutBinding::default()
                    .binding(binding)
                    .descriptor_type(storage)
                    .descriptor_count(1)
                    .stage_flags(compute)
            })
            .collect();
        unsafe {
            out.dsl = d.create_descriptor_set_layout(
                &vk::DescriptorSetLayoutCreateInfo::default().bindings(&bindings),
                None,
            )?;
            let counts = [vk::DescriptorPoolSize::default()
                .ty(storage)
                .descriptor_count(2 * count)];
            out.pool = d.create_descriptor_pool(
                &vk::DescriptorPoolCreateInfo::default()
                    .max_sets(2)
                    .pool_sizes(&counts),
                None,
            )?;
            let sets = d.allocate_descriptor_sets(
                &vk::DescriptorSetAllocateInfo::default()
                    .descriptor_pool(out.pool)
                    .set_layouts(&[out.dsl; 2]),
            )?;
            out.sets.copy_from_slice(&sets);
            let bound = data.iter().zip(sets).flat_map(|(data, set)| {
                data.iter().enumerate().map(move |(i, buffer)| {
                    vk::WriteDescriptorSet::default()
                        .dst_set(set)
                        .dst_binding(i as u32)
                        .descriptor_type(storage)
                        .buffer_info(std::slice::from_ref(buffer))
                })
            });
            let writes: Vec<_> = bound.collect();
            d.update_descriptor_sets(&writes, &[]);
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
        Ok(out)
    }

    pub fn dispatch(&self, cmd: vk::CommandBuffer, turn: usize, pose: &T, groups: u32) {
        let d = &self.gpu.dev;
        let bind = vk::PipelineBindPoint::COMPUTE;
        unsafe {
            d.cmd_bind_pipeline(cmd, bind, self.pipe);
            d.cmd_bind_descriptor_sets(cmd, bind, self.layout, 0, &[self.sets[turn]], &[]);
            d.cmd_push_constants(
                cmd,
                self.layout,
                vk::ShaderStageFlags::COMPUTE,
                0,
                bytemuck::bytes_of(pose),
            );
            d.cmd_dispatch(cmd, groups, 1, 1);
        }
    }
}
