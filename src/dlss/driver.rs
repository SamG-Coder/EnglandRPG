//! Vulkan resource bridge to Super Resolution and Ray Reconstruction.
//! Extra G-buffer images exist only while the ray model is selected.
mod neural;
use super::{Evaluation, Reconstruction};
use crate::gpu::{Gpu, Queue};
use anyhow::{Context, Result, ensure};
use ash::{
    util::read_spv,
    vk::{self, AccessFlags as Access, PipelineStageFlags as Stage},
};
use std::{
    ffi::{CStr, CString, c_char},
    io::Cursor,
    sync::Arc,
    sync::atomic::{AtomicBool, Ordering},
};

#[repr(C)]
#[derive(Clone, Copy, Default)]
struct Image {
    raw: vk::Image,
    view: vk::ImageView,
    format: vk::Format,
    w: u32,
    h: u32,
}

#[repr(C)]
struct Inputs {
    color: Image,
    output: Image,
    depth: Image,
    motion: Image,
    x: f32,
    y: f32,
    w: u32,
    h: u32,
    reset: i32,
    milliseconds: f32,
    ray: *const Image,
}

unsafe extern "C" {
    fn er_dlss_required_extensions(
        ic: *mut u32,
        inst: *mut *const *const c_char,
        dc: *mut u32,
        dev: *mut *const *const c_char,
    ) -> i32;
    fn er_dlss_init(
        instance: vk::Instance,
        gpu: vk::PhysicalDevice,
        dev: vk::Device,
        gipa: vk::PFN_vkGetInstanceProcAddr,
        gdpa: vk::PFN_vkGetDeviceProcAddr,
        libs: *const u16,
        data: *const u16,
        guard_clears: bool,
        neural_dir: *const u16,
    ) -> i32;
    fn er_dlss_create(
        cmd: vk::CommandBuffer,
        w: u32,
        h: u32,
        output_w: u32,
        output_h: u32,
        quality: u32,
        model: u32,
        ray: u32,
    ) -> i32;
    fn er_dlss_evaluate(cmd: vk::CommandBuffer, args: *const Inputs) -> i32;
    fn er_dlss_shutdown();
    fn er_dlss_supports_rr() -> bool;
}

pub fn extensions(instance: bool) -> Vec<CString> {
    let (mut ic, mut dc) = (0, 0);
    let (mut ie, mut de) = (std::ptr::null(), std::ptr::null());
    unsafe {
        if er_dlss_required_extensions(&mut ic, &mut ie, &mut dc, &mut de) != 0 {
            return vec![];
        }
        let (len, p) = if instance { (ic, ie) } else { (dc, de) };
        if len == 0 || p.is_null() {
            return vec![];
        }
        std::slice::from_raw_parts(p, len as usize)
            .iter()
            .map(|&s| CStr::from_ptr(s).to_owned())
            .collect()
    }
}

static ACTIVE: AtomicBool = AtomicBool::new(false);
const COLOR: vk::Format = vk::Format::R16G16B16A16_SFLOAT;
const GUIDE_FORMATS: [vk::Format; 4] = [
    COLOR,
    vk::Format::R32_SFLOAT,
    vk::Format::R16G16_SFLOAT,
    COLOR,
];
const RAY_FORMATS: [vk::Format; 4] = [COLOR, COLOR, COLOR, vk::Format::R16G16_SFLOAT];
/// The finished scene without its text and what the text covers of it, both
/// for Frame Generation. They come last and are bound from here on.
const APART: [vk::Format; 2] = [vk::Format::R8G8B8A8_UNORM, vk::Format::R8_UNORM];
const APART_BINDING: usize = 11;
fn subresource() -> vk::ImageSubresourceRange {
    vk::ImageSubresourceRange::default()
        .aspect_mask(vk::ImageAspectFlags::COLOR)
        .level_count(1)
        .layer_count(1)
}

pub struct Driver {
    pub(super) ray_available: bool,
    g: Arc<Gpu>,
    images: Vec<(Image, vk::DeviceMemory)>,
    dsl: vk::DescriptorSetLayout,
    pool: vk::DescriptorPool,
    set: vk::DescriptorSet,
    layout: vk::PipelineLayout,
    pipes: [vk::Pipeline; 5],
    neural_first: bool,
    ray: bool,
    neural: Option<neural::Pass>,
}

impl Drop for Driver {
    fn drop(&mut self) {
        unsafe {
            let d = &self.g.dev;
            // Streamline must let go of these images before the swapchain changes.
            #[cfg(streamline)]
            if let Some(sl) = self.g.streamline() {
                sl.suspend();
            }
            let _ = d.device_wait_idle();
            #[cfg(streamline)]
            if let Some(sl) = self.g.streamline() {
                sl.release();
            }
            drop(self.neural.take());
            er_dlss_shutdown();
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
        ACTIVE.store(false, Ordering::Release);
    }
}

#[test]
fn streamline_lets_go_of_the_images_after_the_wait() {
    let (_, drop) = include_str!("driver.rs")
        .split_once("impl Drop for Driver")
        .unwrap();
    let (drop, _) = drop.split_once("drop(self.neural.take())").unwrap();
    let (before, after) = drop.split_once("device_wait_idle()").unwrap();
    assert!(before.contains("sl.suspend()"));
    assert!(after.contains("sl.release()"));
}

impl Driver {
    pub fn new(
        g: &Arc<Gpu>,
        q: &mut Queue,
        base: vk::DescriptorSetLayout,
        [w, h]: [u32; 2],
        out: [u32; 2],
        map_bias: u32,
        profile: Reconstruction,
    ) -> Result<Self> {
        use std::{env, os::windows::ffi::OsStrExt, path::Path};
        let exe = env::current_exe()?;
        let folder = exe.parent().context("missing executable directory")?;
        let home = env::var_os("ENGLANDRPG_DLSS_DIR")
            .map(std::path::PathBuf::from)
            .unwrap_or_else(|| folder.join("dlss"));
        ensure!(
            home.join("nvngx_dlss.dll").is_file(),
            "missing nvngx_dlss.dll in {}",
            home.display()
        );
        if profile.denoises() {
            ensure!(
                home.join("nvngx_dlssd.dll").is_file(),
                "missing Ray Reconstruction runtime in {}",
                home.display()
            );
        }
        let count = GUIDE_FORMATS.len() + usize::from(profile.denoises()) * RAY_FORMATS.len();
        let neural = neural::Pass::prepare(profile.neural, count)?;
        let total = count + usize::from(neural.is_some()) * neural::FORMATS.len() + APART.len();
        let limits = unsafe {
            g.ngx_parts()
                .1
                .get_physical_device_properties(g.ngx_parts().2)
        }
        .limits;
        ensure!(
            limits.max_per_stage_descriptor_storage_images > total as u32
                && limits.max_descriptor_set_storage_images > total as u32,
            "NVIDIA configuration requires {} storage images",
            total + 1
        );
        let wide = |p: &Path| {
            p.as_os_str()
                .encode_wide()
                .chain(Some(0))
                .collect::<Vec<_>>()
        };
        // Nobody but an administrator may write beside an installed game.
        let mut logs = folder.join("ngx");
        if std::fs::create_dir_all(&logs).is_err() {
            logs = std::env::temp_dir().join("EnglandRPG").join("ngx");
            std::fs::create_dir_all(&logs)?;
        }
        let (entry, inst, pd, _) = g.ngx_parts();
        ensure!(
            unsafe { inst.get_physical_device_properties(pd) }.vendor_id == 0x10de,
            "NGX needs an NVIDIA adapter"
        );
        ensure!(
            unsafe { inst.get_physical_device_features(pd) }.shader_storage_image_extended_formats
                == vk::TRUE,
            "no storage support for motion vectors"
        );
        ensure!(
            !ACTIVE.swap(true, Ordering::AcqRel),
            "another Super Resolution session is running"
        );
        let mut this = Self {
            ray_available: false,
            g: Arc::clone(g),
            images: Vec::with_capacity(total),
            dsl: vk::DescriptorSetLayout::null(),
            pool: vk::DescriptorPool::null(),
            set: vk::DescriptorSet::null(),
            layout: vk::PipelineLayout::null(),
            pipes: [vk::Pipeline::null(); 5],
            neural_first: profile.neural_first(),
            ray: profile.denoises(),
            neural,
        };
        unsafe {
            crate::load_mark("NGX start");
            let r = er_dlss_init(
                inst.handle(),
                pd,
                g.dev.handle(),
                entry.static_fn().get_instance_proc_addr,
                inst.fp_v1_0().get_device_proc_addr,
                wide(&home).as_ptr(),
                wide(&logs).as_ptr(),
                profile.denoises() || this.neural.is_some(),
                this.neural
                    .as_ref()
                    .map_or(std::ptr::null(), neural::Pass::directory),
            );
            ensure!(
                r == 0,
                "NGX initialization or Super Resolution support failed ({r:#010x})"
            );
        }
        this.ray_available =
            home.join("nvngx_dlssd.dll").is_file() && unsafe { er_dlss_supports_rr() };
        crate::load_mark("NGX ready");
        for (i, format) in GUIDE_FORMATS.into_iter().enumerate() {
            this.allocate(format, if i == 3 { out } else { [w, h] })?;
        }
        if profile.denoises() {
            for format in RAY_FORMATS {
                this.allocate(format, [w, h])?;
            }
        }
        let neural_extent = if this.neural_first { [w, h] } else { out };
        if this.neural.is_some() {
            for format in neural::FORMATS {
                this.allocate(format, neural_extent)?;
            }
        }
        for format in APART {
            this.allocate(format, out)?;
        }
        this.pipelines(base, map_bias)?;
        crate::load_mark("SR guides");
        let cmd = q.begin()?;
        let barriers = this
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
                    .dst_access_mask(Access::SHADER_READ | Access::SHADER_WRITE)
            })
            .collect::<Vec<_>>();
        let r = unsafe {
            g.dev.cmd_pipeline_barrier(
                cmd,
                Stage::TOP_OF_PIPE,
                Stage::ALL_COMMANDS,
                vk::DependencyFlags::empty(),
                &[],
                &[],
                &barriers,
            );
            er_dlss_create(
                cmd,
                w,
                h,
                out[0],
                out[1],
                profile.quality as u32,
                profile.model as u32,
                profile.ray as u32,
            )
        };
        let nr = if r == 0
            && let Some(pass) = &mut this.neural
        {
            pass.create(g.dev.handle(), cmd, neural_extent)
        } else {
            0
        };
        crate::load_mark("SR feature created");
        q.finish(None)?;
        crate::load_mark("SR ready");
        ensure!(r == 0, "NGX could not create {profile:?} ({r:#010x})");
        ensure!(
            nr != -3,
            "NGX did not load the selected Neural Rendering DLL"
        );
        ensure!(
            nr == 0,
            "NGX could not create Neural Rendering ({nr:#010x})"
        );
        Ok(this)
    }

    fn allocate(&mut self, format: vk::Format, [w, h]: [u32; 2]) -> Result<()> {
        let d = &self.g.dev;
        let (_, _, _, memory) = self.g.ngx_parts();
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
            .usage(
                vk::ImageUsageFlags::STORAGE
                    | vk::ImageUsageFlags::SAMPLED
                    | vk::ImageUsageFlags::TRANSFER_SRC
                    | vk::ImageUsageFlags::TRANSFER_DST,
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
            let index = memory
                .memory_types_as_slice()
                .iter()
                .enumerate()
                .position(|(i, m)| {
                    req.memory_type_bits & (1 << i) != 0
                        && m.property_flags
                            .contains(vk::MemoryPropertyFlags::DEVICE_LOCAL)
                })
                .context("no device-local Super Resolution image memory")?;
            *mem = d.allocate_memory(
                &vk::MemoryAllocateInfo::default()
                    .memory_type_index(index as u32)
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

    fn pipelines(&mut self, base: vk::DescriptorSetLayout, map_bias: u32) -> Result<()> {
        let d = &self.g.dev;
        let storage = vk::DescriptorType::STORAGE_IMAGE;
        // Optional SR guides use 4..7. NR always starts at binding 8.
        let apart = self.images.len() - APART.len();
        let binding = |i: usize| match &self.neural {
            _ if i >= apart => (APART_BINDING + i - apart) as u32,
            Some(pass) if i >= pass.offset => (8 + i - pass.offset) as u32,
            _ => i as u32,
        };
        let bindings = (0..self.images.len())
            .map(|i| {
                vk::DescriptorSetLayoutBinding::default()
                    .binding(binding(i))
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
                .descriptor_count(self.images.len() as u32)];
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
            let infos = self
                .images
                .iter()
                .map(|(i, _)| {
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
                        .dst_binding(binding(i))
                        .descriptor_type(storage)
                        .image_info(img)
                })
                .collect::<Vec<_>>();
            d.update_descriptor_sets(&writes, &[]);
            self.layout = d.create_pipeline_layout(
                &vk::PipelineLayoutCreateInfo::default().set_layouts(&[base, self.dsl]),
                None,
            )?;
            for (slot, code) in [
                if self.ray {
                    include_bytes!(concat!(env!("OUT_DIR"), "/rr_input.spv")).as_slice()
                } else if self.neural_first {
                    include_bytes!(concat!(env!("OUT_DIR"), "/nr_early.spv")).as_slice()
                } else {
                    include_bytes!(concat!(env!("OUT_DIR"), "/sr_input.spv")).as_slice()
                },
                if self.neural_first {
                    include_bytes!(concat!(env!("OUT_DIR"), "/nr_display.spv")).as_slice()
                } else if self.neural.is_some() {
                    include_bytes!(concat!(env!("OUT_DIR"), "/nr_output.spv")).as_slice()
                } else {
                    include_bytes!(concat!(env!("OUT_DIR"), "/sr_display.spv")).as_slice()
                },
                if self.neural_first {
                    include_bytes!(concat!(env!("OUT_DIR"), "/nr_merge.spv")).as_slice()
                } else {
                    include_bytes!(concat!(env!("OUT_DIR"), "/nr_input.spv")).as_slice()
                },
                if self.neural.is_some() && !self.neural_first {
                    include_bytes!(concat!(env!("OUT_DIR"), "/nr_soft.spv")).as_slice()
                } else {
                    include_bytes!(concat!(env!("OUT_DIR"), "/sr_soft.spv")).as_slice()
                },
                include_bytes!(concat!(env!("OUT_DIR"), "/soft_gather.spv")).as_slice(),
            ]
            .into_iter()
            .enumerate()
            .filter(|(slot, _)| self.neural.is_some() || *slot != 2)
            {
                let words = read_spv(&mut Cursor::new(code))?;
                let module = d.create_shader_module(
                    &vk::ShaderModuleCreateInfo::default().code(&words),
                    None,
                )?;
                // The display pass queries leaf opacity while reconstructing
                // gaps in the canopy. It uses the renderer's map addresses.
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
                        .layout(self.layout)
                        .stage(stage)],
                    None,
                );
                d.destroy_shader_module(module, None);
                self.pipes[slot] = result.map_err(|(_, err)| err)?[0];
            }
        }
        Ok(())
    }

    fn dispatch(&self, q: &Queue, set: vk::DescriptorSet, pass: usize, extent: Image) {
        let d = &self.g.dev;
        unsafe {
            d.cmd_bind_descriptor_sets(
                q.cmd,
                vk::PipelineBindPoint::COMPUTE,
                self.layout,
                0,
                &[set, self.set],
                &[],
            );
            d.cmd_bind_pipeline(q.cmd, vk::PipelineBindPoint::COMPUTE, self.pipes[pass]);
            d.cmd_dispatch(q.cmd, extent.w.div_ceil(8), extent.h.div_ceil(8), 1);
        }
    }

    pub fn evaluate(
        &self,
        q: &Queue,
        f: Evaluation,
        neural: Option<crate::nvidia::Neural>,
    ) -> Result<()> {
        let image = |i: usize| self.images[i].0;
        let input = image(0);
        let (w, h) = (input.w, input.h);
        let compute = || {
            q.barrier(
                Stage::ALL_COMMANDS,
                Stage::COMPUTE_SHADER,
                Access::MEMORY_WRITE,
                Access::SHADER_READ | Access::SHADER_WRITE,
            )
        };
        let ngx = || {
            q.barrier(
                Stage::COMPUTE_SHADER,
                Stage::ALL_COMMANDS,
                Access::SHADER_WRITE,
                Access::MEMORY_READ | Access::MEMORY_WRITE,
            )
        };
        let run_neural = |pass: &neural::Pass| -> Result<()> {
            ngx();
            pass.evaluate(
                self,
                q.cmd,
                f.reset,
                neural.context("missing Neural Rendering controls")?,
            )?;
            q.probe("neural");
            Ok(())
        };
        compute();
        self.dispatch(q, f.set, 0, input);
        q.probe("upscaler input");
        if let Some(pass) = self.neural.as_ref().filter(|_| self.neural_first) {
            run_neural(pass)?;
            compute();
            // Merge into the DLSS input. The path tracer's colour history,
            // depth and motion stay intact for the next frame.
            self.dispatch(q, f.set, 2, input);
        }
        ngx();
        let ray = (self.ray).then(|| [image(4), image(5), image(6), image(7)]);
        let args = Inputs {
            color: input,
            output: image(3),
            depth: image(1),
            motion: image(2),
            x: 0.5 - f.jitter.x,
            y: 0.5 - f.jitter.y,
            w,
            h,
            reset: f.reset as i32,
            milliseconds: f.milliseconds,
            ray: ray.as_ref().map_or(std::ptr::null(), |a| a.as_ptr()),
        };
        let result = unsafe { er_dlss_evaluate(q.cmd, &args) };
        ensure!(
            result == 0,
            "DLSS reconstruction failed to evaluate ({result:#010x})"
        );
        q.probe("upscaler");
        if let Some(pass) = self.neural.as_ref().filter(|_| !self.neural_first) {
            compute();
            self.dispatch(q, f.set, 2, image(pass.offset));
            q.probe("neural input");
            run_neural(pass)?;
        }
        Ok(())
    }

    pub(super) fn diagnostic_images(&self) -> [vk::Image; GUIDE_FORMATS.len()] {
        std::array::from_fn(|i| self.images[i].0.raw)
    }

    #[cfg(streamline)]
    pub(super) fn presentation_images(&self) -> [crate::nvidia::presentation::Guide; 4] {
        let apart = self.images.len() - APART.len();
        [1, 2, apart, apart + 1].map(|i| {
            let (image, memory) = self.images[i];
            crate::nvidia::presentation::Guide {
                image: image.raw,
                memory,
                view: image.view,
                format: image.format,
                width: image.w,
                height: image.h,
                usage: vk::ImageUsageFlags::STORAGE
                    | vk::ImageUsageFlags::SAMPLED
                    | vk::ImageUsageFlags::TRANSFER_SRC
                    | vk::ImageUsageFlags::TRANSFER_DST,
            }
        })
    }

    /// The picture for the screen. `soft` says that a lens with an opening has
    /// taken it.
    pub fn display(&self, q: &Queue, set: vk::DescriptorSet, soft: bool) {
        for pass in [3, 4].into_iter().filter(|_| soft) {
            q.barrier(
                Stage::ALL_COMMANDS,
                Stage::COMPUTE_SHADER,
                Access::MEMORY_WRITE,
                Access::SHADER_READ | Access::SHADER_WRITE,
            );
            self.dispatch(q, set, pass, self.images[0].0);
            q.probe("soft picture");
        }
        q.barrier(
            Stage::ALL_COMMANDS,
            Stage::COMPUTE_SHADER,
            Access::MEMORY_WRITE,
            Access::SHADER_READ | Access::SHADER_WRITE,
        );
        self.dispatch(q, set, 1, self.images[3].0);
    }
}
