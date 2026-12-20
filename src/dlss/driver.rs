//! Thin Vulkan image bridge. All geometry, sampling, animation, hit data
//! and denoising stay in the renderer. NGX resolves the denoised, jittered
//! HDR image to the display at DLSS 4.5 Super Resolution Quality.
use super::Evaluation;
use crate::gpu::{Gpu, Queue};
use anyhow::{Context, Result, ensure};
use ash::{
    util::read_spv,
    vk::{self, AccessFlags as Access, PipelineStageFlags as Stage},
};
use std::{
    ffi::{CStr, CString, c_char},
    io::Cursor,
    rc::Rc,
    sync::atomic::{AtomicBool, Ordering},
};

#[repr(C)]
#[derive(Clone, Copy)]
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
    ) -> i32;
    fn er_dlss_create(cmd: vk::CommandBuffer, w: u32, h: u32, output_w: u32, output_h: u32) -> i32;
    fn er_dlss_evaluate(cmd: vk::CommandBuffer, args: *const Inputs) -> i32;
    fn er_dlss_shutdown();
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
fn subresource() -> vk::ImageSubresourceRange {
    vk::ImageSubresourceRange::default()
        .aspect_mask(vk::ImageAspectFlags::COLOR)
        .level_count(1)
        .layer_count(1)
}

pub struct Driver {
    g: Rc<Gpu>,
    images: Vec<(Image, vk::DeviceMemory)>,
    dsl: vk::DescriptorSetLayout,
    pool: vk::DescriptorPool,
    set: vk::DescriptorSet,
    layout: vk::PipelineLayout,
    pipes: [vk::Pipeline; 2],
}

impl Drop for Driver {
    fn drop(&mut self) {
        unsafe {
            let d = &self.g.dev;
            let _ = d.device_wait_idle();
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

impl Driver {
    pub fn new(
        g: &Rc<Gpu>,
        q: &mut Queue,
        base: vk::DescriptorSetLayout,
        [w, h]: [u32; 2],
        out: [u32; 2],
        map_bias: u32,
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
        let wide = |p: &Path| {
            p.as_os_str()
                .encode_wide()
                .chain(Some(0))
                .collect::<Vec<_>>()
        };
        let logs = folder.join("ngx");
        std::fs::create_dir_all(&logs)?;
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
            g: Rc::clone(g),
            images: Vec::with_capacity(GUIDE_FORMATS.len()),
            dsl: vk::DescriptorSetLayout::null(),
            pool: vk::DescriptorPool::null(),
            set: vk::DescriptorSet::null(),
            layout: vk::PipelineLayout::null(),
            pipes: [vk::Pipeline::null(); 2],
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
            );
            ensure!(
                r == 0,
                "NGX initialization or Super Resolution support failed ({r:#010x})"
            );
        }
        crate::load_mark("NGX ready");
        for (i, format) in GUIDE_FORMATS.into_iter().enumerate() {
            this.allocate(format, if i == 3 { out } else { [w, h] })?;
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
            er_dlss_create(cmd, w, h, out[0], out[1])
        };
        crate::load_mark("SR feature created");
        q.finish(None)?;
        crate::load_mark("SR ready");
        ensure!(r == 0, "NGX create feature failed ({r:#010x})");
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
        let bindings = (0..GUIDE_FORMATS.len() as u32)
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
                .descriptor_count(GUIDE_FORMATS.len() as u32)];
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
            for (slot, code) in [
                include_bytes!(concat!(env!("OUT_DIR"), "/sr_input.spv")).as_slice(),
                include_bytes!(concat!(env!("OUT_DIR"), "/sr_display.spv")).as_slice(),
            ]
            .into_iter()
            .enumerate()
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

    pub fn evaluate(&self, q: &Queue, f: Evaluation) -> Result<()> {
        let image = |i: usize| self.images[i].0;
        let input = image(0);
        let (w, h) = (input.w, input.h);
        q.barrier(
            Stage::ALL_COMMANDS,
            Stage::COMPUTE_SHADER,
            Access::MEMORY_WRITE,
            Access::SHADER_WRITE | Access::SHADER_READ,
        );
        self.dispatch(q, f.set, 0, input);
        q.barrier(
            Stage::COMPUTE_SHADER,
            Stage::ALL_COMMANDS,
            Access::SHADER_WRITE,
            Access::MEMORY_READ | Access::MEMORY_WRITE,
        );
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
        };
        let result = unsafe { er_dlss_evaluate(q.cmd, &args) };
        ensure!(
            result == 0,
            "DLSS Super Resolution failed to evaluate ({result:#010x})"
        );
        Ok(())
    }

    pub(super) fn diagnostic_images(&self) -> [vk::Image; GUIDE_FORMATS.len()] {
        std::array::from_fn(|i| self.images[i].0.raw)
    }

    pub fn display(&self, q: &Queue, set: vk::DescriptorSet) {
        q.barrier(
            Stage::ALL_COMMANDS,
            Stage::COMPUTE_SHADER,
            Access::MEMORY_WRITE,
            Access::SHADER_READ | Access::SHADER_WRITE,
        );
        self.dispatch(q, set, 1, self.images[3].0);
    }
}
