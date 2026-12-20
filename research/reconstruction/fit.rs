// Optional presentation scaling for Studio. The camera, jitter, base film,
// reconstruction and encoded buffer all keep their requested dimensions.
// Only the final swapchain transfer sees the monitor's resolution.
use super::{Context, Gpu, Rc, Result, ensure, vk};
use vk::{AccessFlags as Access, ImageLayout as Layout, PipelineStageFlags as St};

pub(super) fn output(fallback: vk::Extent2D) -> Result<vk::Extent2D> {
    let Ok(size) = std::env::var("LAB_OUTPUT") else {
        return Ok(fallback);
    };
    let (w, h) = size
        .split_once('x')
        .context("expected LAB_OUTPUT=WIDTHxHEIGHT")?;
    let (width, height) = (w.parse::<u32>()?, h.parse::<u32>()?);
    ensure!(
        (1..=8192).contains(&width) && (1..=8192).contains(&height) && width * height <= 16_777_216,
        "unsupported Studio output"
    );
    Ok(vk::Extent2D { width, height })
}

pub(super) struct Transfer {
    gpu: Rc<Gpu>,
    source: vk::Extent2D,
    image: vk::Image,
    memory: vk::DeviceMemory,
}

impl Drop for Transfer {
    fn drop(&mut self) {
        unsafe {
            self.gpu.dev.destroy_image(self.image, None);
            self.gpu.dev.free_memory(self.memory, None);
        }
    }
}

impl Transfer {
    pub(super) fn new(
        g: &Rc<Gpu>,
        format: vk::Format,
        source: vk::Extent2D,
        target: vk::Extent2D,
    ) -> Result<Option<Self>> {
        if source == target {
            return Ok(None);
        }
        let mut scale = Self {
            gpu: g.clone(),
            source,
            image: vk::Image::null(),
            memory: vk::DeviceMemory::null(),
        };
        let d = &g.dev;
        let info = vk::ImageCreateInfo::default()
            .image_type(vk::ImageType::TYPE_2D)
            .format(format)
            .extent(vk::Extent3D {
                width: source.width,
                height: source.height,
                depth: 1,
            })
            .mip_levels(1)
            .array_layers(1)
            .samples(vk::SampleCountFlags::TYPE_1)
            .tiling(vk::ImageTiling::OPTIMAL)
            .usage(vk::ImageUsageFlags::TRANSFER_SRC | vk::ImageUsageFlags::TRANSFER_DST);
        unsafe {
            let (_, instance, adapter, _) = g.ngx_parts();
            let caps = instance.get_physical_device_format_properties(adapter, format);
            ensure!(
                caps.optimal_tiling_features.contains(
                    vk::FormatFeatureFlags::BLIT_SRC
                        | vk::FormatFeatureFlags::BLIT_DST
                        | vk::FormatFeatureFlags::SAMPLED_IMAGE_FILTER_LINEAR
                ),
                "unsupported blit format"
            );
            scale.image = d.create_image(&info, None)?;
            let req = d.get_image_memory_requirements(scale.image);
            scale.memory = d.allocate_memory(
                &vk::MemoryAllocateInfo::default()
                    .memory_type_index(g.device_memory_index(req.memory_type_bits)?)
                    .allocation_size(req.size),
                None,
            )?;
            d.bind_image_memory(scale.image, scale.memory, 0)?;
        }
        Ok(Some(scale))
    }

    pub(super) fn record(
        &self,
        cmd: vk::CommandBuffer,
        src: vk::Buffer,
        dst: vk::Image,
        extent: vk::Extent2D,
    ) {
        let d = &self.gpu.dev;
        let range = vk::ImageSubresourceRange::default()
            .aspect_mask(vk::ImageAspectFlags::COLOR)
            .level_count(1)
            .layer_count(1);
        let layers = vk::ImageSubresourceLayers::default()
            .aspect_mask(vk::ImageAspectFlags::COLOR)
            .layer_count(1);
        let barrier = |image, old, new, from, to| unsafe {
            d.cmd_pipeline_barrier(
                cmd,
                St::TRANSFER,
                St::TRANSFER,
                vk::DependencyFlags::empty(),
                &[],
                &[],
                &[vk::ImageMemoryBarrier::default()
                    .image(image)
                    .subresource_range(range)
                    .src_queue_family_index(vk::QUEUE_FAMILY_IGNORED)
                    .dst_queue_family_index(vk::QUEUE_FAMILY_IGNORED)
                    .src_access_mask(from)
                    .dst_access_mask(to)
                    .old_layout(old)
                    .new_layout(new)],
            );
        };
        let (sw, sh) = (self.source.width, self.source.height);
        let (tw, th) = (extent.width, extent.height);
        let scale = (tw as f64 / sw as f64).min(th as f64 / sh as f64);
        let w = (sw as f64 * scale).round().max(1.) as u32;
        let h = (sh as f64 * scale).round().max(1.) as u32;
        let (x, y) = ((tw - w) / 2, (th - h) / 2);
        let offset = |x: u32, y: u32, z| vk::Offset3D {
            x: x as i32,
            y: y as i32,
            z,
        };
        unsafe {
            barrier(
                self.image,
                Layout::UNDEFINED,
                Layout::TRANSFER_DST_OPTIMAL,
                Access::empty(),
                Access::TRANSFER_WRITE,
            );
            d.cmd_copy_buffer_to_image(
                cmd,
                src,
                self.image,
                Layout::TRANSFER_DST_OPTIMAL,
                &[vk::BufferImageCopy::default()
                    .image_subresource(layers)
                    .image_extent(vk::Extent3D {
                        width: sw,
                        height: sh,
                        depth: 1,
                    })],
            );
            barrier(
                self.image,
                Layout::TRANSFER_DST_OPTIMAL,
                Layout::TRANSFER_SRC_OPTIMAL,
                Access::TRANSFER_WRITE,
                Access::TRANSFER_READ,
            );
            if (w, h) != (tw, th) {
                d.cmd_clear_color_image(
                    cmd,
                    dst,
                    Layout::TRANSFER_DST_OPTIMAL,
                    &vk::ClearColorValue {
                        float32: [0., 0., 0., 1.],
                    },
                    &[range],
                );
                barrier(
                    dst,
                    Layout::TRANSFER_DST_OPTIMAL,
                    Layout::TRANSFER_DST_OPTIMAL,
                    Access::TRANSFER_WRITE,
                    Access::TRANSFER_WRITE,
                );
            }
            d.cmd_blit_image(
                cmd,
                self.image,
                Layout::TRANSFER_SRC_OPTIMAL,
                dst,
                Layout::TRANSFER_DST_OPTIMAL,
                &[vk::ImageBlit::default()
                    .src_subresource(layers)
                    .src_offsets([offset(0, 0, 0), offset(sw, sh, 1)])
                    .dst_subresource(layers)
                    .dst_offsets([offset(x, y, 0), offset(x + w, y + h, 1)])],
                vk::Filter::LINEAR,
            );
        }
    }
}
