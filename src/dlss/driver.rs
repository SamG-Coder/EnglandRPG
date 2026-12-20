//! NGX and the native compute reconstructors share the Quality guide images.
//! Only an explicitly selected native method needs the additional history.
mod passes;
use super::{Evaluation, Reconstruction};
use crate::gpu::{Gpu, Queue};
use anyhow::{Context, Result, ensure};
use ash::vk::{self, AccessFlags as Access, PipelineStageFlags as Stage};
use passes::{Kernel, Passes};
use std::{
    ffi::{CStr, CString, c_char},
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

const TAGS: vk::Format = vk::Format::R32G32B32A32_UINT;
const HISTORY_FORMATS: [vk::Format; 4] = [COLOR, COLOR, TAGS, TAGS];

const SR_INPUT: Kernel = Kernel::new(0, include_bytes!(concat!(env!("OUT_DIR"), "/sr_input.spv")));
const SR_DISPLAY: Kernel = Kernel::new(
    1,
    include_bytes!(concat!(env!("OUT_DIR"), "/sr_display.spv")),
);

impl Reconstruction {
    fn kernel(self) -> Option<Kernel> {
        match self {
            Self::Dlss => None,
            Self::Perspective => Some(
                Kernel::new(
                    0,
                    include_bytes!(concat!(env!("OUT_DIR"), "/perspective.spv")),
                )
                .tiled(),
            ),
            Self::Orthographic => Some(Kernel::new(
                1,
                include_bytes!(concat!(env!("OUT_DIR"), "/orthographic.spv")),
            )),
            Self::Camera => Some(Kernel::new(
                2,
                include_bytes!(concat!(env!("OUT_DIR"), "/camera_reconstruction.spv")),
            )),
            Self::Adaptive => Some(Kernel::new(
                3,
                include_bytes!(concat!(env!("OUT_DIR"), "/adaptive.spv")),
            )),
        }
    }
}

pub struct Driver {
    g: Rc<Gpu>,
    base: vk::DescriptorSetLayout,
    map_bias: u32,
    // Drop the extended descriptors before releasing the shared SR views.
    native: Option<Passes<4>>,
    sr: Passes<2>,
}

impl Drop for Driver {
    fn drop(&mut self) {
        unsafe {
            let _ = self.g.dev.device_wait_idle();
            er_dlss_shutdown();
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
            base,
            map_bias,
            native: None,
            sr: Passes::new(g),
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
        let usage = vk::ImageUsageFlags::SAMPLED
            | vk::ImageUsageFlags::TRANSFER_SRC
            | vk::ImageUsageFlags::TRANSFER_DST;
        for (i, format) in GUIDE_FORMATS.into_iter().enumerate() {
            this.sr
                .allocate(format, if i == 3 { out } else { [w, h] }, usage)?;
        }
        this.sr.bind(base, &[])?;
        this.sr.compile(SR_INPUT, map_bias)?;
        this.sr.compile(SR_DISPLAY, map_bias)?;
        crate::load_mark("SR guides");
        let cmd = q.begin()?;
        this.sr.initialize(cmd, false);
        let r = unsafe { er_dlss_create(cmd, w, h, out[0], out[1]) };
        crate::load_mark("SR feature created");
        q.finish(None)?;
        crate::load_mark("SR ready");
        ensure!(r == 0, "NGX create feature failed ({r:#010x})");
        Ok(this)
    }

    pub(super) fn prepare_reconstruction(
        &mut self,
        q: &mut Queue,
        method: Reconstruction,
    ) -> Result<()> {
        let Some(kernel) = method.kernel() else {
            return Ok(());
        };
        ensure!(
            !q.pending(),
            "retire the previous frame before preparing reconstruction"
        );
        if let Some(native) = &mut self.native {
            return native.compile(kernel, self.map_bias);
        }

        // Set 0 contributes one storage image in addition to the eight in set 1.
        let (_, instance, pd, _) = self.g.ngx_parts();
        let limits = unsafe { instance.get_physical_device_properties(pd) }.limits;
        let required = (1 + GUIDE_FORMATS.len() + HISTORY_FORMATS.len()) as u32;
        ensure!(
            limits.max_per_stage_descriptor_storage_images >= required
                && limits.max_descriptor_set_storage_images >= required,
            "native reconstruction requires {required} storage images"
        );

        // Build off to the side so an allocation or compilation failure leaves
        // the existing DLSS session usable. All methods share this one history.
        let guides: [Image; GUIDE_FORMATS.len()] = std::array::from_fn(|i| self.sr.image(i));
        let output = guides[3];
        let mut native = Passes::new(&self.g);
        for format in HISTORY_FORMATS {
            native
                .allocate(
                    format,
                    [output.w, output.h],
                    vk::ImageUsageFlags::TRANSFER_DST,
                )
                .context("allocate native reconstruction history")?;
        }
        native.bind(self.base, &guides)?;
        native.compile(kernel, self.map_bias)?;
        native.initialize(q.begin()?, true);
        if let Err(error) = q.finish(None) {
            // Submission can succeed before a fence wait fails.
            unsafe {
                let _ = self.g.dev.device_wait_idle();
            }
            return Err(error);
        }
        self.native = Some(native);
        Ok(())
    }

    pub fn evaluate(&self, q: &Queue, f: Evaluation) -> Result<()> {
        let method = f.reconstruction;
        let native = if let Some(kernel) = method.kernel() {
            let passes = self
                .native
                .as_ref()
                .filter(|p| p.ready(kernel))
                .with_context(|| format!("{} reconstruction was not prepared", method.label()))?;
            Some((passes, kernel))
        } else {
            None
        };
        let input = self.sr.image(0);
        let output = self.sr.image(3);
        q.barrier(
            Stage::ALL_COMMANDS,
            Stage::COMPUTE_SHADER,
            Access::MEMORY_WRITE,
            Access::SHADER_WRITE | Access::SHADER_READ,
        );
        if method.needs_sr_input() {
            self.sr.dispatch(q, f.set, SR_INPUT, input);
            q.barrier(
                Stage::COMPUTE_SHADER,
                Stage::ALL_COMMANDS,
                Access::SHADER_WRITE,
                Access::MEMORY_READ | Access::MEMORY_WRITE,
            );
        }
        if let Some((passes, kernel)) = native {
            // These methods write both HDR and the encoded display in one pass.
            passes.dispatch(q, f.set, kernel, output);
            return Ok(());
        }
        let args = Inputs {
            color: input,
            output,
            depth: self.sr.image(1),
            motion: self.sr.image(2),
            x: 0.5 - f.jitter.x,
            y: 0.5 - f.jitter.y,
            w: input.w,
            h: input.h,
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

    pub(super) fn output_image(&self) -> vk::Image {
        self.sr.image(3).raw
    }

    pub fn display(&self, q: &Queue, set: vk::DescriptorSet) {
        q.barrier(
            Stage::ALL_COMMANDS,
            Stage::COMPUTE_SHADER,
            Access::MEMORY_WRITE,
            Access::SHADER_READ | Access::SHADER_WRITE,
        );
        self.sr.dispatch(q, set, SR_DISPLAY, self.sr.image(3));
    }
}
