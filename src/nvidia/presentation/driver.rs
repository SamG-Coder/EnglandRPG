//! Streamline on the single Vulkan window thread. One session owns the
//! interposer dispatch table for the complete lifetime of the Vulkan instance.
use super::{Capabilities, Marker, Reflex, camera::Camera, sync::Sync};
use anyhow::{Context, Result, ensure};
use ash::vk;
use glam::Vec4;
use std::{
    cell::Cell,
    env,
    ffi::c_void,
    os::windows::ffi::OsStrExt,
    path::{Path, PathBuf},
    ptr::NonNull,
    sync::atomic::{AtomicBool, AtomicU32, Ordering},
};
use winit::{event_loop::EventLoopBuilder, platform::windows::EventLoopBuilderExtWindows};

#[repr(C)]
#[derive(Default)]
struct Support {
    ping_message: u32,
    reflex: u32,
    max_generated: u32,
    min_dimension: u32,
}

#[repr(C)]
pub(crate) struct Guide {
    pub image: vk::Image,
    pub memory: vk::DeviceMemory,
    pub view: vk::ImageView,
    pub format: vk::Format,
    pub width: u32,
    pub height: u32,
    pub usage: vk::ImageUsageFlags,
}

type Handle = NonNull<c_void>;

unsafe extern "C" {
    fn er_nvidia_signed(path: *const u16) -> bool;
    fn er_sl_open(
        directory: *const u16,
        interposer: *const u16,
        reconstruction: *const u16,
        neural: *const u16,
        allow_generation: bool,
        entry: *mut Option<vk::PFN_vkGetInstanceProcAddr>,
    ) -> Option<Handle>;
    fn er_sl_support(session: Handle, physical: vk::PhysicalDevice, support: *mut Support);
    fn er_sl_load_generation(session: Handle, load: bool) -> bool;
    fn er_sl_generation(session: Handle, multiplier: u32) -> bool;
    fn er_sl_release(session: Handle);
    fn er_sl_reflex(session: Handle, mode: u32) -> bool;
    fn er_sl_sleep(session: Handle) -> bool;
    fn er_sl_mark(session: Handle, marker: u32) -> bool;
    fn er_sl_message(message: *const c_void) -> u32;
    fn er_sl_post_present(session: Handle, count: *mut u32) -> bool;
    fn er_sl_inputs(
        session: Handle,
        cmd: vk::CommandBuffer,
        camera: *const Camera,
        images: *const Guide,
        rect: *const u32,
    ) -> bool;
    fn er_sl_shutdown(session: Handle);
    fn er_sl_close(session: Handle);
}

// Winit owns the Win32 message pump. Observe registered PCL pings without
// removing messages or intercepting input. Pings before simulation belong to
// the NEXT real frame, never the previous frame waiting on its GPU fence.
static PING_ID: AtomicU32 = AtomicU32::new(0);
static PING: AtomicBool = AtomicBool::new(false);

pub(crate) fn listen(builder: &mut EventLoopBuilder<()>) {
    builder.with_msg_hook(|message| {
        let id = PING_ID.load(Ordering::Relaxed);
        if id != 0 && id == unsafe { er_sl_message(message) } {
            PING.store(true, Ordering::Relaxed);
        }
        false
    });
}

fn wide(path: &Path) -> Vec<u16> {
    path.as_os_str().encode_wide().chain(Some(0)).collect()
}

fn directory() -> Result<PathBuf> {
    if let Some(path) = env::var_os("ENGLANDRPG_STREAMLINE_DIR") {
        return Ok(path.into());
    }
    let local = env::current_exe()?.with_file_name("streamline");
    if !local.exists()
        && let Some(sdk) = env::var_os("STREAMLINE_SDK")
    {
        return Ok(PathBuf::from(sdk).join("bin/x64"));
    }
    Ok(local)
}

pub(crate) struct Session {
    pub sync: Option<Sync>,
    handle: Handle,
    entry: vk::PFN_vkGetInstanceProcAddr,
    caps: Cell<Capabilities>,
    /// What it could do before anything failed, and whether it was ready.
    at_first: (Capabilities, bool),
    min_side: u32,
    ready: Cell<bool>,
    loaded: Cell<bool>,
    active: Cell<u32>,
    rendered: Cell<u64>,
    presented: Cell<u64>,
}

impl Session {
    pub fn open() -> Result<Option<Self>> {
        let root = directory()?;
        if !root.exists() && env::var_os("ENGLANDRPG_STREAMLINE_DIR").is_none() {
            return Ok(None);
        }
        let root = std::path::absolute(root)?;
        use crate::nvidia::runtime::{self, Runtime};
        let verified = |name| -> Result<[u16; 4]> {
            let path = root.join(name);
            match runtime::inspect(&path) {
                Runtime::Signed(version) => Ok(version),
                _ => anyhow::bail!("missing or unverified NVIDIA runtime {}", path.display()),
            }
        };
        let interposer = verified("sl.interposer.dll")?;
        let common = verified("sl.common.dll")?;
        verified("sl.reflex.dll")?;
        verified("sl.pcl.dll")?;
        let latency = root.join("NvLowLatencyVk.dll");
        if latency.exists() {
            // The production latency plugin is signed without a version resource.
            ensure!(
                unsafe { er_nvidia_signed(wide(&latency).as_ptr()) },
                "unverified NVIDIA runtime {}",
                latency.display()
            );
        }
        let generation = (|| {
            Sync::for_runtime([
                interposer,
                common,
                verified("sl.dlss_g.dll")?,
                verified("nvngx_dlssg.dll")?,
            ])
        })();
        if let Err(e) = &generation {
            eprintln!("Frame Generation unavailable. {e:#}");
        }
        let sr = env::var_os("ENGLANDRPG_DLSS_DIR")
            .map(PathBuf::from)
            .unwrap_or(env::current_exe()?.with_file_name("dlss"));
        ensure!(
            matches!(
                runtime::inspect(&sr.join("nvngx_dlss.dll")),
                Runtime::Signed(_)
            ),
            "Streamline requires a signed Super Resolution runtime"
        );
        let neural = runtime::neural_file();
        let nr = neural
            .parent()
            .filter(|_| {
                neural.is_absolute()
                    && neural
                        .file_name()
                        .is_some_and(|n| n.eq_ignore_ascii_case("nvngx_dlssnr.dll"))
                    && matches!(runtime::neural_rendering(), Runtime::Signed(_))
            })
            .map(wide);
        crate::load_mark("signatures checked");
        let mut entry = None;
        let handle = unsafe {
            er_sl_open(
                wide(&root).as_ptr(),
                wide(&root.join("sl.interposer.dll")).as_ptr(),
                wide(&std::path::absolute(sr)?).as_ptr(),
                nr.as_ref().map_or(std::ptr::null(), |v| v.as_ptr()),
                generation.is_ok(),
                &mut entry,
            )
        }
        .context("Streamline initialization failed")?;
        Ok(Some(Self {
            sync: generation.ok().flatten(),
            handle,
            entry: entry.context("missing Streamline Vulkan entry")?,
            caps: Default::default(),
            at_first: Default::default(),
            min_side: 0,
            ready: Cell::new(false),
            loaded: Cell::new(false),
            active: Cell::new(0),
            rendered: Cell::new(0),
            presented: Cell::new(0),
        }))
    }

    pub fn entry(&self) -> ash::Entry {
        unsafe {
            ash::Entry::from_static_fn(ash::StaticFn {
                get_instance_proc_addr: self.entry,
            })
        }
    }

    pub fn connect(&mut self, device: vk::PhysicalDevice, immediate: bool) {
        let mut support = Support::default();
        unsafe { er_sl_support(self.handle, device, &mut support) };
        PING_ID.store(support.ping_message, Ordering::Relaxed);
        self.ready
            .set(support.ping_message != 0 || support.reflex != 0);
        self.min_side = support.min_dimension;
        self.loaded.set(support.max_generated != 0);
        if let Some(sync) = &self.sync
            && let Err(e) = sync.enable(false)
        {
            eprintln!("Frame Generation unavailable. {e:#}");
            self.sync = None;
            support.max_generated = 0;
        }
        self.caps.set(Capabilities {
            reflex: support.reflex != 0,
            max_multiplier: if immediate && support.max_generated > 0 {
                support.max_generated.min(5) + 1
            } else {
                0
            },
            // Dynamic MFG and synchronized generation are D3D12 only in 2.14.
            ..Default::default()
        });
        self.at_first = (self.caps.get(), self.ready.get());
        println!(
            "Streamline Vulkan    Reflex {}    Frame Generation up to {}x    minimum side {}",
            self.caps.get().reflex,
            self.caps.get().max_multiplier.max(1),
            self.min_side,
        );
    }

    pub fn capabilities(&self) -> Capabilities {
        self.caps.get()
    }
    pub fn counts(&self) -> (u64, u64) {
        (self.rendered.get(), self.presented.get())
    }

    pub fn load_proxy(&self, enabled: bool) -> Result<()> {
        if let Some(sync) = &self.sync {
            sync.enable(enabled)?;
        }
        if enabled != self.loaded.get() {
            self.suspend();
            ensure!(
                unsafe { er_sl_load_generation(self.handle, enabled) },
                "could not change the Frame Generation swapchain proxy"
            );
            self.loaded.set(enabled);
        }
        Ok(())
    }

    pub fn reflex(&self, mode: Reflex) -> Result<()> {
        if self.caps.get().reflex {
            ensure!(
                unsafe { er_sl_reflex(self.handle, mode as u32) },
                "Reflex options rejected"
            );
            println!("NVIDIA Reflex    {mode:?}");
        }
        Ok(())
    }

    pub fn sleep(&self) {
        if self.ready.get() && !unsafe { er_sl_sleep(self.handle) } {
            self.failed(true);
        }
    }

    pub fn mark(&self, marker: Marker) {
        if !self.ready.get() {
            return;
        }
        if matches!(marker, Marker::SimulationStart) && PING.swap(false, Ordering::Relaxed) {
            unsafe { er_sl_mark(self.handle, 8) }; // ePCLatencyPing
        }
        if !unsafe { er_sl_mark(self.handle, marker as u32) } {
            self.failed(true);
        }
    }

    pub fn acquired_wait(&self) -> bool {
        self.loaded.get()
    }

    fn failed(&self, latency: bool) {
        self.suspend();
        let mut caps = self.caps.get();
        caps.max_multiplier = 0;
        if latency {
            self.ready.set(false);
            if caps.reflex {
                unsafe { er_sl_reflex(self.handle, 0) };
            }
            caps.reflex = false;
        }
        self.caps.set(caps);
        eprintln!("Streamline runtime failed. Returning to rendered frames only.");
    }

    /// After a failure it can do again whatever it could at first, unless that
    /// fails once more. False if nothing has failed.
    pub fn recovers(&self) -> bool {
        let (caps, ready) = self.at_first;
        self.ready.set(ready);
        self.caps.replace(caps) != caps
    }

    #[cfg(test)]
    pub fn fails(&self) {
        self.failed(false);
    }

    pub fn suspend(&self) {
        if self.active.replace(0) != 0 {
            unsafe { er_sl_generation(self.handle, 0) };
        }
    }

    pub fn release(&self) {
        if self.loaded.get() {
            unsafe { er_sl_release(self.handle) };
        }
    }

    pub fn tag(
        &self,
        cmd: vk::CommandBuffer,
        multiplier: u32,
        rect: [u32; 4],
        view: ([Vec4; 4], [Vec4; 4], Vec4, bool),
        guides: [Guide; 4],
    ) {
        if multiplier <= 1
            || multiplier > self.caps.get().max_multiplier
            || rect[2].min(rect[3]) < self.min_side
        {
            self.suspend();
            return;
        }
        let change = self.active.get() != multiplier;
        if change && !unsafe { er_sl_generation(self.handle, multiplier) } {
            self.failed(false);
            return;
        }
        self.active.set(multiplier);
        let (now, previous, jitter, reset) = view;
        let camera = Camera::new(now, previous, jitter, reset || change);
        if !unsafe { er_sl_inputs(self.handle, cmd, &camera, guides.as_ptr(), rect.as_ptr()) } {
            self.failed(false);
        }
    }

    pub fn presented(&self) {
        if !self.ready.get() {
            return;
        }
        let mut count = 0;
        let query = if self.active.get() != 0 {
            &mut count
        } else {
            std::ptr::null_mut()
        };
        if !unsafe { er_sl_post_present(self.handle, query) } {
            self.failed(false);
        } else if self.active.get() != 0 {
            self.rendered.set(self.rendered.get() + 1);
            self.presented.set(self.presented.get() + u64::from(count));
        }
    }

    pub fn shutdown(&self) {
        PING_ID.store(0, Ordering::Relaxed);
        self.suspend();
        unsafe { er_sl_shutdown(self.handle) };
    }
}

impl Drop for Session {
    fn drop(&mut self) {
        if self.rendered.get() > 0 {
            println!(
                "DLSS Frame Generation    {} rendered frames tagged    {} presents reported by Streamline",
                self.rendered.get(),
                self.presented.get()
            );
        }
        unsafe { er_sl_close(self.handle) };
    }
}
