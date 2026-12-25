//! Direct presentation at the surface size, or one filtered blit for a distinct film size.
use crate::gpu::Gpu;
use crate::nvidia::{Capabilities, Presentation, presentation::Marker};
use anyhow::{Context, Result, ensure};
use ash::{khr::swapchain, vk};
use std::sync::Arc;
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
    settings: Presentation,
    modes: &[vk::PresentModeKHR],
    min: u32,
    max: u32,
) -> (vk::PresentModeKHR, u32) {
    use vk::PresentModeKHR as Mode;
    // Mailbox replaces stale pending presents at a display boundary. In
    // FIFO, favour the shortest supported queue for live controls. The
    // synchronous, fixed-step diagnostics keep their original extra image.
    let (mode, images) = if settings.generated() {
        (Mode::IMMEDIATE, (min + 1).max(3))
    } else if interactive && !settings.vsync && modes.contains(&Mode::MAILBOX) {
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
    g: Arc<Gpu>,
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
    fn new(g: &Arc<Gpu>, format: vk::Format, size: [u32; 2]) -> Result<Self> {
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
    g: Arc<Gpu>,
    loader: swapchain::Device,
    handle: vk::SwapchainKHR,
    images: Vec<vk::Image>,
    available: vk::Semaphore,
    ready: Vec<vk::Semaphore>,
    index: usize,
    interactive: bool,
    settings: Presentation,
    format: vk::Format,
    viewport: Viewport,
    transfer: Option<TransferImage>,
    pub mode: vk::PresentModeKHR,
    pub extent: vk::Extent2D,
    pub bgra: bool,
}
impl Drop for Chain {
    fn drop(&mut self) {
        self.release();
    }
}
impl Chain {
    fn release(&mut self) {
        if self.handle == vk::SwapchainKHR::null() {
            return;
        }
        self.suspend();
        unsafe {
            let _ = self.g.dev.device_wait_idle();
            #[cfg(streamline)]
            if let Some(sl) = self.g.streamline() {
                sl.release();
            }
            for s in &self.ready {
                self.g.dev.destroy_semaphore(*s, None);
            }
            self.g.dev.destroy_semaphore(self.available, None);
            self.loader.destroy_swapchain(self.handle, None);
            self.handle = vk::SwapchainKHR::null();
        }
    }
    pub fn capabilities(g: &Gpu) -> Capabilities {
        #[cfg(streamline)]
        let caps = g.streamline().map(|s| s.capabilities()).unwrap_or_default();
        #[cfg(not(streamline))]
        let caps = {
            let _ = g;
            Capabilities::default()
        };
        Capabilities {
            vsync: true,
            ..caps
        }
    }
    pub fn available(&self) -> Capabilities {
        Self::capabilities(&self.g)
    }
    /// Whatever has failed in Streamline can be tried once more. The settings
    /// for it come with `configure`. False if nothing has failed.
    pub fn recovers(&self) -> bool {
        #[cfg(streamline)]
        if let Some(sl) = self.g.streamline() {
            return sl.recovers();
        }
        false
    }
    #[cfg(all(test, streamline))]
    pub fn fails(&self) {
        self.g.streamline().expect("Streamline").fails();
    }
    pub fn generation_counts(&self) -> (u64, u64) {
        #[cfg(streamline)]
        if let Some(sl) = self.g.streamline() {
            return sl.counts();
        }
        (0, 0)
    }
    pub fn new(
        g: &Arc<Gpu>,
        width: u32,
        height: u32,
        interactive: bool,
        settings: Presentation,
    ) -> Result<Self> {
        Self::create(
            g,
            width,
            height,
            vk::SwapchainKHR::null(),
            interactive,
            settings,
        )
    }
    pub fn resize(&mut self, width: u32, height: u32) -> Result<()> {
        self.recreate(width, height, self.settings)
    }
    fn recreate(&mut self, width: u32, height: u32, settings: Presentation) -> Result<()> {
        // Vulkan must never retire a Streamline proxy through a native chain,
        // or the reverse. Toggle the hooks only after releasing the old chain.
        if self.settings.generated() || settings.generated() {
            self.release();
        }
        *self = Self::create(
            &self.g,
            width,
            height,
            self.handle,
            self.interactive,
            settings,
        )?;
        Ok(())
    }
    pub fn configure(&mut self, settings: Presentation) -> Result<()> {
        settings.resolve(self.available(), true)?;
        if self.handle == vk::SwapchainKHR::null()
            || settings.generated() != self.settings.generated()
            || settings.vsync != self.settings.vsync
        {
            self.recreate(self.extent.width, self.extent.height, settings)?;
        } else if settings != self.settings {
            self.suspend();
            #[cfg(streamline)]
            if let Some(sl) = self.g.streamline() {
                sl.reflex(settings.reflex)?;
            }
            self.settings = settings;
        }
        Ok(())
    }
    pub fn suspend(&self) {
        #[cfg(streamline)]
        if let Some(sl) = self.g.streamline() {
            sl.suspend();
        }
    }
    pub fn mark(&self, marker: Marker) {
        self.g.mark(marker);
    }
    pub fn sleep(&self) {
        #[cfg(streamline)]
        if let Some(sl) = self.g.streamline() {
            sl.sleep();
        }
    }
    #[cfg(streamline)]
    pub(crate) fn tag(
        &self,
        cmd: vk::CommandBuffer,
        camera: ([glam::Vec4; 4], [glam::Vec4; 4], glam::Vec4, bool),
        dlss: Option<&crate::dlss::Dlss>,
    ) {
        if self.settings.generated()
            && let Some(sl) = self.g.streamline()
        {
            let Some(dlss) = dlss else {
                sl.suspend();
                return;
            };
            let [x, y] = self.viewport.origin;
            let [width, height] = self.viewport.size;
            sl.tag(
                cmd,
                self.settings.generation as u32,
                [x, y, width, height],
                camera,
                dlss.presentation_images(),
            );
        }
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
    /// Whether pictures are made between the rendered ones.
    pub fn generates(&self) -> bool {
        self.settings.generated()
    }
    pub fn pixel(&self, physical: [f64; 2]) -> Option<[u32; 2]> {
        self.viewport.pixel(physical)
    }
    fn create(
        g: &Arc<Gpu>,
        width: u32,
        height: u32,
        old: vk::SwapchainKHR,
        interactive: bool,
        settings: Presentation,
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
            let modes = if interactive || settings.generated() {
                surface.get_physical_device_surface_present_modes(physical, s)?
            } else {
                Vec::new()
            };
            ensure!(
                !settings.generated() || modes.contains(&vk::PresentModeKHR::IMMEDIATE),
                "Vulkan Frame Generation requires immediate presentation"
            );
            let (mode, count) = presentation(
                interactive,
                settings,
                &modes,
                caps.min_image_count,
                caps.max_image_count,
            );
            let mut usage = vk::ImageUsageFlags::TRANSFER_DST;
            if settings.generated() {
                usage |= vk::ImageUsageFlags::TRANSFER_SRC | vk::ImageUsageFlags::COLOR_ATTACHMENT;
                ensure!(
                    caps.supported_usage_flags.contains(usage),
                    "surface lacks DLSS-G usage flags"
                );
            }
            let ci = vk::SwapchainCreateInfoKHR::default()
                .surface(s)
                .old_swapchain(old)
                .min_image_count(count)
                .image_format(f.format)
                .image_color_space(f.color_space)
                .image_extent(extent)
                .image_array_layers(1)
                .image_usage(usage)
                .image_sharing_mode(vk::SharingMode::EXCLUSIVE)
                .pre_transform(caps.current_transform)
                .composite_alpha(vk::CompositeAlphaFlagsKHR::OPAQUE)
                .present_mode(mode)
                .clipped(true);
            let size = [extent.width, extent.height];
            let viewport = Viewport::fit(size, size)?;
            #[cfg(streamline)]
            if let Some(sl) = g.streamline() {
                sl.load_proxy(settings.generated())?;
            }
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
                settings,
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
            #[cfg(streamline)]
            if let Some(sl) = g.streamline() {
                sl.reflex(settings.reflex)?;
            }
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
                    if self.settings.generated() {
                        Layout::TRANSFER_SRC_OPTIMAL
                    } else {
                        Layout::PRESENT_SRC_KHR
                    },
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
            self.mark(Marker::PresentStart);
            let result = self.loader.queue_present(self.g.queue, &desc);
            self.mark(Marker::PresentEnd);
            #[cfg(streamline)]
            if let Some(sl) = self.g.streamline() {
                sl.presented();
            }
            match result {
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
    fn generated_frames_use_immediate_and_vsync_selects_fifo() {
        let modes = [Mode::FIFO, Mode::MAILBOX, Mode::IMMEDIATE];
        let mut p = Presentation {
            vsync: true,
            ..Default::default()
        };
        assert_eq!(presentation(true, p, &modes, 2, 0), (Mode::FIFO, 2));
        p.vsync = false;
        p.reflex = crate::nvidia::Reflex::On;
        p.generation = crate::nvidia::Generation::X6;
        assert_eq!(presentation(true, p, &modes, 2, 0), (Mode::IMMEDIATE, 3));
        assert_eq!(presentation(false, p, &modes, 2, 2), (Mode::IMMEDIATE, 2));
    }

    #[test]
    fn presentation_stays_within_the_surface_limits() {
        let both = [Mode::FIFO, Mode::MAILBOX];
        let presentation = |interactive, modes, min, max| {
            super::presentation(interactive, Presentation::default(), modes, min, max)
        };
        assert_eq!(presentation(true, &both, 2, 0), (Mode::MAILBOX, 3));
        assert_eq!(presentation(true, &both, 3, 3), (Mode::MAILBOX, 3));
        assert_eq!(presentation(true, &[Mode::FIFO], 2, 0), (Mode::FIFO, 2));
        assert_eq!(presentation(true, &[Mode::FIFO], 1, 1), (Mode::FIFO, 1));
        assert_eq!(presentation(false, &both, 2, 0), (Mode::FIFO, 3));
        assert_eq!(presentation(false, &both, 2, 2), (Mode::FIFO, 2));
    }
}
