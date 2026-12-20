//! Direct presentation at the surface size, or one filtered blit for a distinct film size.
use crate::gpu::Gpu;
use anyhow::{Context, Result, ensure};
use ash::{khr::swapchain, vk};
use std::rc::Rc;
use viewport::Viewport;

mod viewport;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Acquired {
    Ready,
    Retry,
    OutOfDate,
}

fn presentation(
    interactive: bool,
    modes: &[vk::PresentModeKHR],
    min: u32,
    max: u32,
) -> (vk::PresentModeKHR, u32) {
    use vk::PresentModeKHR as Mode;
    // Mailbox replaces stale pending presents at a display boundary. In
    // FIFO, favour the shortest supported queue for live controls. The
    // synchronous, fixed-step diagnostics keep their original extra image.
    let (mode, images) = if interactive && modes.contains(&Mode::MAILBOX) {
        (Mode::MAILBOX, (min + 1).max(3))
    } else if interactive {
        (Mode::FIFO, min.max(2))
    } else {
        (Mode::FIFO, min + 1)
    };
    (mode, if max == 0 { images } else { images.min(max) })
}

/// The viewer retires the previous submission before changing or reusing this
/// image. Only the swapchain image is still needed by presentation at that point.
struct TransferImage {
    g: Rc<Gpu>,
    image: vk::Image,
    memory: vk::DeviceMemory,
}

impl Drop for TransferImage {
    fn drop(&mut self) {
        unsafe {
            self.g.dev.destroy_image(self.image, None);
            self.g.dev.free_memory(self.memory, None);
        }
    }
}

impl TransferImage {
    fn new(g: &Rc<Gpu>, format: vk::Format, size: [u32; 2]) -> Result<Self> {
        use vk::FormatFeatureFlags as Features;
        let required = Features::TRANSFER_SRC
            | Features::TRANSFER_DST
            | Features::BLIT_SRC
            | Features::BLIT_DST
            | Features::SAMPLED_IMAGE_FILTER_LINEAR;
        ensure!(
            g.graphics_queue && g.format_features(format).contains(required),
            "scaled presentation requires graphics and a linear blit for {format:?}"
        );
        let info = vk::ImageCreateInfo::default()
            .image_type(vk::ImageType::TYPE_2D)
            .format(format)
            .extent(extent(size))
            .mip_levels(1)
            .array_layers(1)
            .samples(vk::SampleCountFlags::TYPE_1)
            .tiling(vk::ImageTiling::OPTIMAL)
            .usage(vk::ImageUsageFlags::TRANSFER_SRC | vk::ImageUsageFlags::TRANSFER_DST);
        ensure!(
            g.supports_image(&info)?,
            "unsupported display image {size:?}"
        );
        let d = &g.dev;
        unsafe {
            let mut target = Self {
                g: g.clone(),
                image: d.create_image(&info, None)?,
                memory: vk::DeviceMemory::null(),
            };
            let req = d.get_image_memory_requirements(target.image);
            let mut dedicated = vk::MemoryDedicatedAllocateInfo::default().image(target.image);
            let allocation = vk::MemoryAllocateInfo::default()
                .allocation_size(req.size)
                .memory_type_index(g.device_memory_index(req.memory_type_bits)?)
                .push_next(&mut dedicated);
            target.memory = d.allocate_memory(&allocation, None)?;
            d.bind_image_memory(target.image, target.memory, 0)?;
            Ok(target)
        }
    }
}

fn extent([width, height]: [u32; 2]) -> vk::Extent3D {
    vk::Extent3D {
        width,
        height,
        depth: 1,
    }
}

pub struct Chain {
    g: Rc<Gpu>,
    loader: swapchain::Device,
    handle: vk::SwapchainKHR,
    images: Vec<vk::Image>,
    available: vk::Semaphore,
    ready: Vec<vk::Semaphore>,
    index: usize,
    interactive: bool,
    format: vk::Format,
    viewport: Viewport,
    transfer: Option<TransferImage>,
    pub mode: vk::PresentModeKHR,
    pub extent: vk::Extent2D,
    pub bgra: bool,
}
impl Drop for Chain {
    fn drop(&mut self) {
        unsafe {
            let _ = self.g.dev.device_wait_idle();
            for s in &self.ready {
                self.g.dev.destroy_semaphore(*s, None);
            }
            self.g.dev.destroy_semaphore(self.available, None);
            self.loader.destroy_swapchain(self.handle, None);
        }
    }
}
impl Chain {
    pub fn new(g: &Rc<Gpu>, width: u32, height: u32, interactive: bool) -> Result<Self> {
        Self::create(g, width, height, vk::SwapchainKHR::null(), interactive)
    }
    pub fn resize(&mut self, width: u32, height: u32) -> Result<()> {
        // The old chain still owns this window. Retire it through the create
        // call, then wait for its outstanding presents in Drop before release.
        *self = Self::create(&self.g, width, height, self.handle, self.interactive)?;
        Ok(())
    }
    /// Set the size of the encoded frame after creation or resize, with the
    /// previous frame retired and before acquiring a new swapchain image.
    pub fn set_output(&mut self, size: [u32; 2]) -> Result<()> {
        if size == self.output() {
            return Ok(());
        }
        let surface = [self.extent.width, self.extent.height];
        let viewport = Viewport::fit(surface, size)?;
        // Leave the previous presentation path intact if allocation fails.
        self.transfer = if size == surface {
            None
        } else {
            Some(TransferImage::new(&self.g, self.format, size)?)
        };
        self.viewport = viewport;
        Ok(())
    }
    pub fn output(&self) -> [u32; 2] {
        self.viewport.output
    }
    pub fn pixel(&self, physical: [f64; 2]) -> Option<[u32; 2]> {
        self.viewport.pixel(physical)
    }
    fn create(
        g: &Rc<Gpu>,
        width: u32,
        height: u32,
        old: vk::SwapchainKHR,
        interactive: bool,
    ) -> Result<Self> {
        unsafe {
            let (surface, s, physical, loader) = g.presentation()?;
            let caps = surface.get_physical_device_surface_capabilities(physical, s)?;
            ensure!(
                caps.supported_usage_flags
                    .contains(vk::ImageUsageFlags::TRANSFER_DST),
                "surface disallows transfer"
            );
            let formats = surface.get_physical_device_surface_formats(physical, s)?;
            let f = formats
                .iter()
                .find(|f| {
                    matches!(
                        f.format,
                        vk::Format::B8G8R8A8_UNORM
                            | vk::Format::R8G8B8A8_UNORM
                            | vk::Format::B8G8R8A8_SRGB
                            | vk::Format::R8G8B8A8_SRGB
                    ) && f.color_space == vk::ColorSpaceKHR::SRGB_NONLINEAR
                })
                .context("no 8-bit sRGB surface")?;
            let extent = if caps.current_extent.width == u32::MAX {
                vk::Extent2D {
                    width: width.clamp(caps.min_image_extent.width, caps.max_image_extent.width),
                    height: height
                        .clamp(caps.min_image_extent.height, caps.max_image_extent.height),
                }
            } else {
                caps.current_extent
            };
            let modes = if interactive {
                surface.get_physical_device_surface_present_modes(physical, s)?
            } else {
                Vec::new()
            };
            let (mode, count) = presentation(
                interactive,
                &modes,
                caps.min_image_count,
                caps.max_image_count,
            );
            let ci = vk::SwapchainCreateInfoKHR::default()
                .surface(s)
                .old_swapchain(old)
                .min_image_count(count)
                .image_format(f.format)
                .image_color_space(f.color_space)
                .image_extent(extent)
                .image_array_layers(1)
                .image_usage(vk::ImageUsageFlags::TRANSFER_DST)
                .image_sharing_mode(vk::SharingMode::EXCLUSIVE)
                .pre_transform(caps.current_transform)
                .composite_alpha(vk::CompositeAlphaFlagsKHR::OPAQUE)
                .present_mode(mode)
                .clipped(true);
            let size = [extent.width, extent.height];
            let viewport = Viewport::fit(size, size)?;
            let handle = loader.create_swapchain(&ci, None)?;
            let mut out = Self {
                g: g.clone(),
                loader,
                handle,
                images: Vec::new(),
                ready: Vec::new(),
                available: vk::Semaphore::null(),
                index: 0,
                interactive,
                format: f.format,
                viewport,
                transfer: None,
                mode,
                extent,
                bgra: matches!(
                    f.format,
                    vk::Format::B8G8R8A8_UNORM | vk::Format::B8G8R8A8_SRGB
                ),
            };
            out.images = out.loader.get_swapchain_images(handle)?;
            let sem = || {
                g.dev
                    .create_semaphore(&vk::SemaphoreCreateInfo::default(), None)
            };
            out.available = sem()?;
            for _ in &out.images {
                out.ready.push(sem()?);
            }
            Ok(out)
        }
    }
    pub fn image_count(&self) -> usize {
        self.images.len()
    }
    pub fn acquire(&mut self) -> Result<Acquired> {
        unsafe {
            match self.loader.acquire_next_image(
                self.handle,
                if self.interactive { 0 } else { u64::MAX },
                self.available,
                vk::Fence::null(),
            ) {
                Ok((i, _)) => {
                    self.index = i as usize;
                    Ok(Acquired::Ready)
                }
                Err(vk::Result::NOT_READY | vk::Result::TIMEOUT) if self.interactive => {
                    Ok(Acquired::Retry)
                }
                Err(vk::Result::ERROR_OUT_OF_DATE_KHR) => Ok(Acquired::OutOfDate),
                Err(e) => Err(e.into()),
            }
        }
    }
    pub fn record(
        &self,
        cmd: vk::CommandBuffer,
        src: vk::Buffer,
    ) -> (vk::Semaphore, vk::Semaphore) {
        unsafe {
            use vk::{AccessFlags as Access, ImageLayout as Layout, PipelineStageFlags as St};
            let image = self.images[self.index];
            let dev = &self.g.dev;
            let dst = Layout::TRANSFER_DST_OPTIMAL;
            let write = Access::TRANSFER_WRITE;
            let range = vk::ImageSubresourceRange::default()
                .aspect_mask(vk::ImageAspectFlags::COLOR)
                .level_count(1)
                .layer_count(1);
            let barrier = |image, old, new, a, b| {
                vk::ImageMemoryBarrier::default()
                    .image(image)
                    .subresource_range(range)
                    .src_queue_family_index(vk::QUEUE_FAMILY_IGNORED)
                    .dst_queue_family_index(vk::QUEUE_FAMILY_IGNORED)
                    .src_access_mask(a)
                    .dst_access_mask(b)
                    .old_layout(old)
                    .new_layout(new)
            };
            let transition = |stage, barriers: &[vk::ImageMemoryBarrier<'_>]| {
                dev.cmd_pipeline_barrier(
                    cmd,
                    St::TRANSFER,
                    stage,
                    vk::DependencyFlags::empty(),
                    &[],
                    &[],
                    barriers,
                );
            };
            let begin = |image| barrier(image, Layout::UNDEFINED, dst, Access::empty(), write);
            let bars = self.viewport.size != [self.extent.width, self.extent.height];
            let target = if let Some(transfer) = &self.transfer {
                transition(St::TRANSFER, &[begin(image), begin(transfer.image)]);
                if bars {
                    let black = vk::ClearColorValue {
                        float32: [0., 0., 0., 1.],
                    };
                    dev.cmd_clear_color_image(cmd, image, dst, &black, &[range]);
                }
                transfer.image
            } else {
                transition(St::TRANSFER, &[begin(image)]);
                image
            };
            let layers = vk::ImageSubresourceLayers::default()
                .aspect_mask(vk::ImageAspectFlags::COLOR)
                .layer_count(1);
            let copy = vk::BufferImageCopy::default()
                .image_subresource(layers)
                .image_extent(extent(self.output()));
            dev.cmd_copy_buffer_to_image(cmd, src, target, dst, &[copy]);
            if self.transfer.is_some() {
                let read = Layout::TRANSFER_SRC_OPTIMAL;
                let copied = barrier(target, dst, read, write, Access::TRANSFER_READ);
                if bars {
                    // The clear also writes the pixels covered by the blit.
                    transition(
                        St::TRANSFER,
                        &[copied, barrier(image, dst, dst, write, write)],
                    );
                } else {
                    transition(St::TRANSFER, &[copied]);
                }
                let offsets = |[x, y]: [u32; 2], [w, h]: [u32; 2]| {
                    [
                        vk::Offset3D {
                            x: x as i32,
                            y: y as i32,
                            z: 0,
                        },
                        vk::Offset3D {
                            x: (x + w) as i32,
                            y: (y + h) as i32,
                            z: 1,
                        },
                    ]
                };
                let blit = vk::ImageBlit::default()
                    .src_subresource(layers)
                    .src_offsets(offsets([0, 0], self.output()))
                    .dst_subresource(layers)
                    .dst_offsets(offsets(self.viewport.origin, self.viewport.size));
                dev.cmd_blit_image(cmd, target, read, image, dst, &[blit], vk::Filter::LINEAR);
            }
            transition(
                St::BOTTOM_OF_PIPE,
                &[barrier(
                    image,
                    dst,
                    Layout::PRESENT_SRC_KHR,
                    write,
                    Access::empty(),
                )],
            );
            (self.available, self.ready[self.index])
        }
    }
    pub fn present(&self) -> Result<bool> {
        unsafe {
            let waits = [self.ready[self.index]];
            let handles = [self.handle];
            let indices = [self.index as u32];
            let desc = vk::PresentInfoKHR::default()
                .wait_semaphores(&waits)
                .swapchains(&handles)
                .image_indices(&indices);
            match self.loader.queue_present(self.g.queue, &desc) {
                Ok(suboptimal) => Ok(!suboptimal),
                Err(vk::Result::ERROR_OUT_OF_DATE_KHR) => Ok(false),
                Err(e) => Err(e.into()),
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use vk::PresentModeKHR as Mode;

    #[test]
    fn presentation_stays_within_the_surface_limits() {
        let both = [Mode::FIFO, Mode::MAILBOX];
        assert_eq!(presentation(true, &both, 2, 0), (Mode::MAILBOX, 3));
        assert_eq!(presentation(true, &both, 3, 3), (Mode::MAILBOX, 3));
        assert_eq!(presentation(true, &[Mode::FIFO], 2, 0), (Mode::FIFO, 2));
        assert_eq!(presentation(true, &[Mode::FIFO], 1, 1), (Mode::FIFO, 1));
        assert_eq!(presentation(false, &both, 2, 0), (Mode::FIFO, 3));
        assert_eq!(presentation(false, &both, 2, 2), (Mode::FIFO, 2));
    }
}
