//! A single storage-buffer dispatch for updating vertices before BLAS refits.
//! The push-constant type fixes the pipeline ABI for all submissions.
use crate::gpu::{Buffer, Gpu};
use anyhow::Result;
use ash::{util::read_spv, vk};
use bytemuck::Pod;
use std::{io::Cursor, marker::PhantomData, rc::Rc};

pub(super) struct Kernel<T> {
    gpu: Rc<Gpu>,
    constants: PhantomData<T>,
    layout: vk::PipelineLayout,
    pipe: vk::Pipeline,
    dsl: vk::DescriptorSetLayout,
    pool: vk::DescriptorPool,
    set: vk::DescriptorSet,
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
    pub fn new(g: &Rc<Gpu>, shader: &[u8], data: &[&Buffer]) -> Result<Self> {
        let mut out = Self {
            gpu: g.clone(),
            constants: PhantomData,
            layout: vk::PipelineLayout::null(),
            pipe: vk::Pipeline::null(),
            dsl: vk::DescriptorSetLayout::null(),
            pool: vk::DescriptorPool::null(),
            set: vk::DescriptorSet::null(),
        };
        let count = data.len() as u32;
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
                .descriptor_count(count)];
            out.pool = d.create_descriptor_pool(
                &vk::DescriptorPoolCreateInfo::default()
                    .max_sets(1)
                    .pool_sizes(&counts),
                None,
            )?;
            out.set = d.allocate_descriptor_sets(
                &vk::DescriptorSetAllocateInfo::default()
                    .descriptor_pool(out.pool)
                    .set_layouts(&[out.dsl]),
            )?[0];
            let buffers: Vec<_> = data.iter().map(|b| b.desc()).collect();
            let writes: Vec<_> = (0..count)
                .map(|i| {
                    vk::WriteDescriptorSet::default()
                        .dst_set(out.set)
                        .dst_binding(i)
                        .descriptor_type(storage)
                        .buffer_info(&buffers[i as usize])
                })
                .collect();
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

    pub fn dispatch(&self, cmd: vk::CommandBuffer, pose: &T, groups: u32) {
        let d = &self.gpu.dev;
        let bind = vk::PipelineBindPoint::COMPUTE;
        unsafe {
            d.cmd_bind_pipeline(cmd, bind, self.pipe);
            d.cmd_bind_descriptor_sets(cmd, bind, self.layout, 0, &[self.set], &[]);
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
