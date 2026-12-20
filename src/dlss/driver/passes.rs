//! A set of compute pipelines sharing one storage-image descriptor set.
//! Each set owns only its own images. Optional reconstruction passes borrow
//! the four existing SR views when populating the initial bindings.
use super::{super::perspective_tiles, Image};
use crate::gpu::{Gpu, Queue};
use anyhow::{Result, ensure};
use ash::{
    util::read_spv,
    vk::{self, AccessFlags as Access, PipelineStageFlags as Stage},
};
use std::{io::Cursor, rc::Rc};

/// Pipeline creation and submission must agree on support for a nonzero
/// dispatch base. Keep this choice with the shader, not the caller.
#[derive(Clone, Copy)]
pub(super) struct Kernel {
    slot: usize,
    code: &'static [u8],
    tiled: bool,
}

impl Kernel {
    pub(super) const fn new(slot: usize, code: &'static [u8]) -> Self {
        Self {
            slot,
            code,
            tiled: false,
        }
    }

    pub(super) const fn tiled(self) -> Self {
        Self {
            tiled: true,
            ..self
        }
    }
}

fn subresource() -> vk::ImageSubresourceRange {
    vk::ImageSubresourceRange::default()
        .aspect_mask(vk::ImageAspectFlags::COLOR)
        .level_count(1)
        .layer_count(1)
}

pub(super) struct Passes<const N: usize> {
    g: Rc<Gpu>,
    images: Vec<(Image, vk::DeviceMemory)>,
    dsl: vk::DescriptorSetLayout,
    pool: vk::DescriptorPool,
    set: vk::DescriptorSet,
    layout: vk::PipelineLayout,
    pipes: [vk::Pipeline; N],
}

impl<const N: usize> Drop for Passes<N> {
    fn drop(&mut self) {
        unsafe {
            let d = &self.g.dev;
            for p in self.pipes {
                d.destroy_pipeline(p, None);
            }
            d.destroy_pipeline_layout(self.layout, None);
            d.destroy_descriptor_pool(self.pool, None);
            d.destroy_descriptor_set_layout(self.dsl, None);
            for (i, m) in &self.images {
                d.destroy_image_view(i.view, None);
                d.destroy_image(i.raw, None);
                d.free_memory(*m, None);
            }
        }
    }
}

impl<const N: usize> Passes<N> {
    pub(super) fn new(g: &Rc<Gpu>) -> Self {
        Self {
            g: Rc::clone(g),
            images: Vec::new(),
            dsl: vk::DescriptorSetLayout::null(),
            pool: vk::DescriptorPool::null(),
            set: vk::DescriptorSet::null(),
            layout: vk::PipelineLayout::null(),
            pipes: [vk::Pipeline::null(); N],
        }
    }

    pub(super) fn image(&self, i: usize) -> Image {
        self.images[i].0
    }

    pub(super) fn ready(&self, kernel: Kernel) -> bool {
        self.pipes[kernel.slot] != vk::Pipeline::null()
    }

    pub(super) fn allocate(
        &mut self,
        format: vk::Format,
        [w, h]: [u32; 2],
        usage: vk::ImageUsageFlags,
    ) -> Result<()> {
        let d = &self.g.dev;
        let info = vk::ImageCreateInfo::default()
            .image_type(vk::ImageType::TYPE_2D)
            .extent(vk::Extent3D {
                width: w,
                height: h,
                depth: 1,
            })
            .format(format)
            .tiling(vk::ImageTiling::OPTIMAL)
            .array_layers(1)
            .mip_levels(1)
            .samples(vk::SampleCountFlags::TYPE_1)
            .usage(usage | vk::ImageUsageFlags::STORAGE);
        ensure!(
            self.g.supports_image(&info)?,
            "unsupported {w}x{h} reconstruction image {format:?}"
        );
        unsafe {
            let raw = d.create_image(&info, None)?;
            self.images.push((
                Image {
                    raw,
                    view: vk::ImageView::null(),
                    format,
                    w,
                    h,
                },
                vk::DeviceMemory::null(),
            ));
            let (item, mem) = self.images.last_mut().unwrap();
            let req = d.get_image_memory_requirements(raw);
            *mem = d.allocate_memory(
                &vk::MemoryAllocateInfo::default()
                    .memory_type_index(self.g.device_memory_index(req.memory_type_bits)?)
                    .allocation_size(req.size),
                None,
            )?;
            d.bind_image_memory(raw, *mem, 0)?;
            item.view = d.create_image_view(
                &vk::ImageViewCreateInfo::default()
                    .image(raw)
                    .view_type(vk::ImageViewType::TYPE_2D)
                    .format(format)
                    .subresource_range(subresource()),
                None,
            )?;
        }
        Ok(())
    }

    pub(super) fn initialize(&self, cmd: vk::CommandBuffer, clear: bool) {
        let mut access = Access::SHADER_READ | Access::SHADER_WRITE;
        if clear {
            access |= Access::TRANSFER_WRITE;
        }
        let barriers = self
            .images
            .iter()
            .map(|(i, _)| {
                vk::ImageMemoryBarrier::default()
                    .image(i.raw)
                    .subresource_range(subresource())
                    .src_queue_family_index(vk::QUEUE_FAMILY_IGNORED)
                    .dst_queue_family_index(vk::QUEUE_FAMILY_IGNORED)
                    .old_layout(vk::ImageLayout::UNDEFINED)
                    .new_layout(vk::ImageLayout::GENERAL)
                    .dst_access_mask(access)
            })
            .collect::<Vec<_>>();
        unsafe {
            self.g.dev.cmd_pipeline_barrier(
                cmd,
                Stage::TOP_OF_PIPE,
                Stage::ALL_COMMANDS,
                vk::DependencyFlags::empty(),
                &[],
                &[],
                &barriers,
            );
            if clear {
                // Zero has the same bit pattern for float and uint history.
                // The evaluation barrier covers these transfer writes.
                for (image, _) in &self.images {
                    self.g.dev.cmd_clear_color_image(
                        cmd,
                        image.raw,
                        vk::ImageLayout::GENERAL,
                        &vk::ClearColorValue::default(),
                        &[subresource()],
                    );
                }
            }
        }
    }

    pub(super) fn bind(&mut self, base: vk::DescriptorSetLayout, guides: &[Image]) -> Result<()> {
        let count = (guides.len() + self.images.len()) as u32;
        let d = &self.g.dev;
        let storage = vk::DescriptorType::STORAGE_IMAGE;
        let bindings = (0..count)
            .map(|i| {
                vk::DescriptorSetLayoutBinding::default()
                    .binding(i)
                    .descriptor_count(1)
                    .descriptor_type(storage)
                    .stage_flags(vk::ShaderStageFlags::COMPUTE)
            })
            .collect::<Vec<_>>();
        unsafe {
            self.dsl = d.create_descriptor_set_layout(
                &vk::DescriptorSetLayoutCreateInfo::default().bindings(&bindings),
                None,
            )?;
            let sizes = [vk::DescriptorPoolSize::default()
                .ty(storage)
                .descriptor_count(count)];
            self.pool = d.create_descriptor_pool(
                &vk::DescriptorPoolCreateInfo::default()
                    .max_sets(1)
                    .pool_sizes(&sizes),
                None,
            )?;
            self.set = d.allocate_descriptor_sets(
                &vk::DescriptorSetAllocateInfo::default()
                    .descriptor_pool(self.pool)
                    .set_layouts(&[self.dsl]),
            )?[0];
            let infos = guides
                .iter()
                .chain(self.images.iter().map(|(i, _)| i))
                .map(|i| {
                    [vk::DescriptorImageInfo::default()
                        .image_view(i.view)
                        .image_layout(vk::ImageLayout::GENERAL)]
                })
                .collect::<Vec<_>>();
            let writes = infos
                .iter()
                .enumerate()
                .map(|(i, img)| {
                    vk::WriteDescriptorSet::default()
                        .dst_set(self.set)
                        .dst_binding(i as u32)
                        .descriptor_type(storage)
                        .image_info(img)
                })
                .collect::<Vec<_>>();
            d.update_descriptor_sets(&writes, &[]);
            self.layout = d.create_pipeline_layout(
                &vk::PipelineLayoutCreateInfo::default().set_layouts(&[base, self.dsl]),
                None,
            )?;
        }
        Ok(())
    }

    pub(super) fn compile(&mut self, kernel: Kernel, map_bias: u32) -> Result<()> {
        if self.ready(kernel) {
            return Ok(());
        }
        let d = &self.g.dev;
        let flags = if kernel.tiled {
            vk::PipelineCreateFlags::DISPATCH_BASE
        } else {
            vk::PipelineCreateFlags::empty()
        };
        unsafe {
            let words = read_spv(&mut Cursor::new(kernel.code))?;
            let module =
                d.create_shader_module(&vk::ShaderModuleCreateInfo::default().code(&words), None)?;
            // Share the renderer's map addresses in every visibility query.
            let constants = [u32::MAX, map_bias];
            let info = crate::gpu::shader_constants(&constants);
            let stage = vk::PipelineShaderStageCreateInfo::default()
                .stage(vk::ShaderStageFlags::COMPUTE)
                .module(module)
                .name(c"main")
                .specialization_info(&info);
            let result = d.create_compute_pipelines(
                vk::PipelineCache::null(),
                &[vk::ComputePipelineCreateInfo::default()
                    .flags(flags)
                    .layout(self.layout)
                    .stage(stage)],
                None,
            );
            d.destroy_shader_module(module, None);
            self.pipes[kernel.slot] = result.map_err(|(partial, err)| {
                for pipeline in partial {
                    d.destroy_pipeline(pipeline, None);
                }
                err
            })?[0];
        }
        Ok(())
    }

    pub(super) fn dispatch(
        &self,
        q: &Queue,
        set: vk::DescriptorSet,
        kernel: Kernel,
        extent: Image,
    ) {
        let d = &self.g.dev;
        let grid = [extent.w.div_ceil(8), extent.h.div_ceil(8)];
        unsafe {
            d.cmd_bind_descriptor_sets(
                q.cmd,
                vk::PipelineBindPoint::COMPUTE,
                self.layout,
                0,
                &[set, self.set],
                &[],
            );
            d.cmd_bind_pipeline(
                q.cmd,
                vk::PipelineBindPoint::COMPUTE,
                self.pipes[kernel.slot],
            );
            if kernel.tiled {
                // Perspective reads only prior history and writes disjoint
                // current pixels. Tiles need no inter-dispatch barriers.
                perspective_tiles(grid, |x, y, w, h| {
                    d.cmd_dispatch_base(q.cmd, x, y, 0, w, h, 1);
                });
            } else {
                d.cmd_dispatch(q.cmd, grid[0], grid[1], 1);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::super::{Reconstruction::*, SR_DISPLAY, SR_INPUT};

    #[test]
    fn native_kernels_have_independent_slots_and_only_perspective_is_tiled() {
        assert!(Dlss.kernel().is_none());
        const { assert!(!SR_INPUT.tiled && !SR_DISPLAY.tiled) };
        let kernels = [Perspective, Orthographic, Camera, Adaptive].map(|m| m.kernel().unwrap());
        assert_eq!(kernels.map(|k| k.tiled), [true, false, false, false]);
        let mut slots = kernels.map(|k| k.slot);
        slots.sort_unstable();
        assert_eq!(slots, [0, 1, 2, 3]);
    }
}
