//! The device outlives all child handles. Offline work and tests wait on
//! each batch. The live window can process events while one batch runs.
use crate::nvidia::presentation::Marker;
#[cfg(streamline)]
use crate::nvidia::presentation::Session;
use anyhow::{Context, Result, anyhow, bail, ensure};
use ash::{
    ext::debug_utils,
    khr::{
        acceleration_structure as accel, deferred_host_operations, ray_query,
        ray_tracing_pipeline as ray_pipeline, surface, swapchain,
    },
    vk,
};
use std::{
    cell::RefCell,
    collections::BTreeMap,
    ffi::{CStr, c_void},
    panic::Location,
    sync::{
        Arc, Mutex, OnceLock,
        atomic::{AtomicU64, AtomicUsize, Ordering},
    },
    time::{Duration, Instant},
};
use winit::{
    raw_window_handle::{HasDisplayHandle, HasWindowHandle},
    window::Window,
};

pub mod gentle;
pub mod pages;
pub mod shelf;
pub mod slice;
pub(crate) mod swept;

static ERRORS: AtomicUsize = AtomicUsize::new(0);

/// Constant 0 selects a pass profile when present. Constant 1 subtracts the
/// omitted prefix of the material buffer in every shader using visibility.
/// Constant 2 enables material-space contact marks for armed encounters.
/// Constants 3 and 4 shape the groups of a pass that leaves them open.
/// Constant 5 stands for hair as round threads, and 6 leaves out the hours
/// where the sun stands still. Constant 7 says that somebody is in the scene,
/// whose corners lie elsewhere (accel/bodies.rs), and 8 that a lake or a wide
/// river is.
/// Vulkan ignores specialization entries absent from a particular module.
pub(crate) fn shader_constants<const N: usize>(values: &[u32; N]) -> vk::SpecializationInfo<'_> {
    const ENTRIES: [vk::SpecializationMapEntry; 9] = [
        vk::SpecializationMapEntry {
            constant_id: 0,
            offset: 0,
            size: 4,
        },
        vk::SpecializationMapEntry {
            constant_id: 1,
            offset: 4,
            size: 4,
        },
        vk::SpecializationMapEntry {
            constant_id: 2,
            offset: 8,
            size: 4,
        },
        vk::SpecializationMapEntry {
            constant_id: 3,
            offset: 12,
            size: 4,
        },
        vk::SpecializationMapEntry {
            constant_id: 4,
            offset: 16,
            size: 4,
        },
        vk::SpecializationMapEntry {
            constant_id: 5,
            offset: 20,
            size: 4,
        },
        vk::SpecializationMapEntry {
            constant_id: 6,
            offset: 24,
            size: 4,
        },
        vk::SpecializationMapEntry {
            constant_id: 7,
            offset: 28,
            size: 4,
        },
        vk::SpecializationMapEntry {
            constant_id: 8,
            offset: 32,
            size: 4,
        },
    ];
    const { assert!(N <= ENTRIES.len(), "a constant without an entry") }
    let start = usize::from(values[0] == u32::MAX);
    vk::SpecializationInfo::default()
        .map_entries(&ENTRIES[start..N])
        .data(bytemuck::cast_slice(&values[..]))
}

pub fn validation_errors() -> usize {
    ERRORS.load(Ordering::Relaxed)
}
unsafe extern "system" fn debug(
    severity: vk::DebugUtilsMessageSeverityFlagsEXT,
    _: vk::DebugUtilsMessageTypeFlagsEXT,
    data: *const vk::DebugUtilsMessengerCallbackDataEXT<'_>,
    _: *mut c_void,
) -> vk::Bool32 {
    if severity.contains(vk::DebugUtilsMessageSeverityFlagsEXT::ERROR) {
        ERRORS.fetch_add(1, Ordering::Relaxed);
    }
    if !data.is_null() {
        let msg = unsafe { (*data).p_message };
        if !msg.is_null() {
            eprintln!(
                "Vulkan {severity:?}: {}",
                unsafe { CStr::from_ptr(msg) }.to_string_lossy()
            );
        }
    }
    vk::FALSE
}
struct Instance {
    #[cfg(streamline)]
    streamline: Option<Own<Session>>,
    _entry: ash::Entry,
    raw: ash::Instance,
    debug: Option<(debug_utils::Instance, vk::DebugUtilsMessengerEXT)>,
    surface: Option<(surface::Instance, vk::SurfaceKHR)>,
}
/// Something for the thread that has made it, and for no other. The card can be
/// shared, but the presentation library belongs to the thread with the window.
#[cfg(streamline)]
struct Own<T> {
    it: std::mem::ManuallyDrop<T>,
    thread: std::thread::ThreadId,
}

// SAFETY: every way to what is inside asks for the thread first, and another
// one does not even drop it.
#[cfg(streamline)]
unsafe impl<T> Send for Own<T> {}
#[cfg(streamline)]
unsafe impl<T> Sync for Own<T> {}

#[cfg(streamline)]
impl<T> Own<T> {
    fn new(it: T) -> Self {
        Self {
            it: std::mem::ManuallyDrop::new(it),
            thread: std::thread::current().id(),
        }
    }

    fn is_here(&self) -> bool {
        self.thread == std::thread::current().id()
    }

    fn get(&self) -> Option<&T> {
        self.is_here().then_some(&*self.it)
    }

    fn get_mut(&mut self) -> Option<&mut T> {
        self.is_here().then_some(&mut *self.it)
    }
}

#[cfg(streamline)]
impl<T> Drop for Own<T> {
    fn drop(&mut self) {
        if self.is_here() {
            // SAFETY: nobody can use it after this.
            unsafe { std::mem::ManuallyDrop::drop(&mut self.it) }
        }
    }
}

impl Drop for Instance {
    fn drop(&mut self) {
        #[cfg(streamline)]
        if let Some(sl) = self.streamline.as_ref().and_then(Own::get) {
            sl.shutdown();
        }
        unsafe {
            if let Some((loader, v)) = &self.surface {
                loader.destroy_surface(*v, None)
            }
            if let Some((loader, v)) = &self.debug {
                loader.destroy_debug_utils_messenger(*v, None)
            }
            self.raw.destroy_instance(None)
        }
    }
}
impl Instance {
    fn create(
        window: Option<&Window>,
        validate: bool,
        #[cfg(streamline)] streamline: Option<Session>,
    ) -> Result<Self> {
        unsafe {
            #[cfg(streamline)]
            let entry = match &streamline {
                Some(sl) => sl.entry(),
                None => ash::Entry::load()?,
            };
            #[cfg(not(streamline))]
            let entry = ash::Entry::load()?;
            let mut ext = Vec::new();
            if let Some(w) = window {
                ext.extend_from_slice(ash_window::enumerate_required_extensions(
                    w.display_handle()?.as_raw(),
                )?);
            }
            let mut layers = vec![];
            #[cfg(streamline)]
            let layer_path = streamline
                .as_ref()
                .and_then(|sl| sl.sync.as_ref())
                .map(|sync| sync.register(&mut layers, &mut ext))
                .transpose()?;
            if validate {
                let layer = c"VK_LAYER_KHRONOS_validation";
                ensure!(
                    entry
                        .enumerate_instance_layer_properties()?
                        .iter()
                        .any(|x| x.layer_name_as_c_str() == Ok(layer)),
                    "Install the Vulkan validation layer"
                );
                layers.push(layer.as_ptr());
                if !ext.iter().any(|&p| CStr::from_ptr(p) == debug_utils::NAME) {
                    ext.push(debug_utils::NAME.as_ptr());
                }
            }
            let app = vk::ApplicationInfo::default()
                .application_name(c"EnglandRPG")
                .api_version(vk::API_VERSION_1_2);
            #[cfg(ngx)]
            let ngx_names = crate::dlss::extensions(true);
            #[cfg(ngx)]
            {
                let advertised = entry.enumerate_instance_extension_properties(None)?;
                for name in &ngx_names {
                    if advertised
                        .iter()
                        .any(|x| x.extension_name_as_c_str() == Ok(name))
                        && !ext.iter().any(|&p| CStr::from_ptr(p) == name.as_c_str())
                    {
                        ext.push(name.as_ptr());
                    }
                }
            }
            let checks = [vk::ValidationFeatureEnableEXT::SYNCHRONIZATION_VALIDATION];
            let mut validation =
                vk::ValidationFeaturesEXT::default().enabled_validation_features(&checks);
            let mut ci = vk::InstanceCreateInfo::default()
                .application_info(&app)
                .enabled_layer_names(&layers)
                .enabled_extension_names(&ext);
            if validate {
                ci = ci.push_next(&mut validation);
            }
            let raw = entry.create_instance(&ci, None)?;
            #[cfg(streamline)]
            drop(layer_path);
            let mut inst = Self {
                #[cfg(streamline)]
                streamline: streamline.map(Own::new),
                _entry: entry,
                raw,
                debug: None,
                surface: None,
            };
            if validate {
                let loader = debug_utils::Instance::new(&inst._entry, &inst.raw);
                let desc = vk::DebugUtilsMessengerCreateInfoEXT::default()
                    .message_severity(
                        vk::DebugUtilsMessageSeverityFlagsEXT::ERROR
                            | vk::DebugUtilsMessageSeverityFlagsEXT::WARNING,
                    )
                    .message_type(
                        vk::DebugUtilsMessageTypeFlagsEXT::GENERAL
                            | vk::DebugUtilsMessageTypeFlagsEXT::VALIDATION
                            | vk::DebugUtilsMessageTypeFlagsEXT::PERFORMANCE,
                    )
                    .pfn_user_callback(Some(debug));
                let messenger = loader.create_debug_utils_messenger(&desc, None)?;
                inst.debug = Some((loader, messenger));
            }
            if let Some(w) = window {
                let s = ash_window::create_surface(
                    &inst._entry,
                    &inst.raw,
                    w.display_handle()?.as_raw(),
                    w.window_handle()?.as_raw(),
                    None,
                )?;
                inst.surface = Some((surface::Instance::new(&inst._entry, &inst.raw), s));
            }
            Ok(inst)
        }
    }
}

/// Optional four-state micromaps. Other adapters keep the shader cutout.
pub struct OpacitySupport {
    pub loader: ash::ext::opacity_micromap::Device,
    pub sync: ash::khr::synchronization2::Device,
    pub max_level: u32,
}

/// Ray generation shaders whose paths the card can regroup as they run.
/// Every other adapter runs the same path tracer as a compute shader.
pub struct RaySupport {
    pub loader: ray_pipeline::Device,
    pub handle: u32,
    pub base: u64,
}

/// No picture can be made without these.
const RAYS: [&CStr; 3] = [accel::NAME, ray_query::NAME, deferred_host_operations::NAME];

fn named(inst: &ash::Instance, card: vk::PhysicalDevice) -> (String, vk::PhysicalDeviceProperties) {
    let props = unsafe { inst.get_physical_device_properties(card) };
    let name = props
        .device_name_as_c_str()
        .unwrap_or(c"a card without a name");
    (name.to_string_lossy().into_owned(), props)
}

/// Whether the renderer can run there.
unsafe fn suits(
    inst: &ash::Instance,
    card: vk::PhysicalDevice,
    required: &[&CStr],
) -> Result<bool> {
    unsafe {
        let props = inst.get_physical_device_properties(card);
        if props.api_version < vk::API_VERSION_1_2 {
            return Ok(false);
        }
        let there = inst.enumerate_device_extension_properties(card)?;
        let has = |e: &&CStr| (there.iter()).any(|x| x.extension_name_as_c_str() == Ok(*e));
        if !required.iter().all(has) {
            return Ok(false);
        }
        let mut a = vk::PhysicalDeviceAccelerationStructureFeaturesKHR::default();
        let mut q = vk::PhysicalDeviceRayQueryFeaturesKHR::default();
        let mut b = vk::PhysicalDeviceBufferDeviceAddressFeatures::default();
        let mut features = vk::PhysicalDeviceFeatures2::default()
            .push_next(&mut a)
            .push_next(&mut q)
            .push_next(&mut b);
        inst.get_physical_device_features2(card, &mut features);
        Ok(a.acceleration_structure != 0
            && q.ray_query != 0
            && b.buffer_device_address != 0
            && props.limits.max_per_stage_descriptor_storage_buffers >= 23
            && props.limits.max_descriptor_set_storage_buffers >= 23
            && props.limits.max_per_stage_descriptor_storage_images >= 5
            && props.limits.max_descriptor_set_storage_images >= 5)
    }
}

/// All cards of this computer, and whether the game can be played on them. It
/// needs DLSS, and with that a card of NVIDIA.
fn cards() -> Result<Vec<(String, bool)>> {
    with_cards(|inst, card| {
        let (name, props) = named(inst, card);
        let required = [&RAYS[..], &[swapchain::NAME]].concat();
        let fits = props.vendor_id == 0x10de && unsafe { suits(inst, card, &required)? };
        Ok((name, fits))
    })
}

/// Ask something of all cards before anything is open.
fn with_cards<T>(look: impl Fn(&ash::Instance, vk::PhysicalDevice) -> Result<T>) -> Result<Vec<T>> {
    unsafe {
        // The driver stays loaded, for the game needs it in a moment.
        let entry = std::mem::ManuallyDrop::new(ash::Entry::load()?);
        let app = vk::ApplicationInfo::default().api_version(vk::API_VERSION_1_2);
        let info = vk::InstanceCreateInfo::default().application_info(&app);
        let inst = entry.create_instance(&info, None)?;
        let all = inst.enumerate_physical_devices().map_err(Into::into);
        let all = all.and_then(|all| all.into_iter().map(|card| look(&inst, card)).collect());
        inst.destroy_instance(None);
        all
    }
}

/// Whether the game can be played here at all, before anybody waits for it.
/// The reason is for a player, and says what he can do.
pub fn check(filter: &str) -> Result<()> {
    judge(cards(), filter)
}

fn judge(cards: Result<Vec<(String, bool)>>, filter: &str) -> Result<()> {
    let cards = cards.unwrap_or_else(|reason| {
        eprintln!("No Vulkan: {reason:#}");
        vec![]
    });
    let filter = filter.to_lowercase();
    if (cards.iter()).any(|(name, fits)| *fits && name.to_lowercase().contains(&filter)) {
        return Ok(());
    }
    const NEEDS: &str = "This game needs an NVIDIA GeForce RTX card and its current driver";
    ensure!(
        !cards.is_empty(),
        "{NEEDS}. No graphics card with a driver for Vulkan was found in this computer"
    );
    if let Some((name, _)) = cards
        .iter()
        .find(|(name, fits)| !fits && name.contains("RTX"))
    {
        bail!("The driver of the {name} is too old for this game. Please install the current one");
    }
    let names: Vec<_> = cards.into_iter().map(|(name, _)| name).collect();
    bail!("{NEEDS}. This computer has: {}", names.join(", "))
}

/// What a card needs to go over rays in another order.
const REGROUP: [&CStr; 2] = [
    ray_pipeline::NAME,
    ash::nv::ray_tracing_invocation_reorder::NAME,
];

/// How its groups of shaders are laid out, if this card does that.
fn regroups(
    inst: &ash::Instance,
    card: vk::PhysicalDevice,
) -> Result<Option<vk::PhysicalDeviceRayTracingPipelinePropertiesKHR<'static>>> {
    if !has(inst, card, &REGROUP)? {
        return Ok(None);
    }
    let mut groups = vk::PhysicalDeviceRayTracingPipelinePropertiesKHR::default();
    let mut launch = vk::PhysicalDeviceRayTracingPipelineFeaturesKHR::default();
    let mut reorder = vk::PhysicalDeviceRayTracingInvocationReorderFeaturesNV::default();
    let mut order = vk::PhysicalDeviceRayTracingInvocationReorderPropertiesNV::default();
    unsafe {
        inst.get_physical_device_features2(
            card,
            &mut vk::PhysicalDeviceFeatures2::default()
                .push_next(&mut launch)
                .push_next(&mut reorder),
        );
        inst.get_physical_device_properties2(
            card,
            &mut vk::PhysicalDeviceProperties2::default()
                .push_next(&mut groups)
                .push_next(&mut order),
        );
    }
    // Older cards accept the call and move nothing. They have not been measured
    // here and keep the compute shader.
    let does = launch.ray_tracing_pipeline != 0
        && reorder.ray_tracing_invocation_reorder != 0
        && order.ray_tracing_invocation_reorder_reordering_hint
            == vk::RayTracingInvocationReorderModeNV::REORDER;
    groups.p_next = std::ptr::null_mut();
    Ok(does.then_some(groups))
}

/// Whether rays can meet a hair as a chain of spheres. That builds on ray
/// tracing pipelines.
fn sweeps(inst: &ash::Instance, card: vk::PhysicalDevice) -> Result<bool> {
    if !has(inst, card, &[swept::NAME])? {
        return Ok(false);
    }
    let mut hairs = swept::Features::new(false);
    let mut all = vk::PhysicalDeviceFeatures2::default().push_next(&mut hairs);
    unsafe { inst.get_physical_device_features2(card, &mut all) };
    Ok(hairs.linear != 0)
}

fn has(inst: &ash::Instance, card: vk::PhysicalDevice, names: &[&CStr]) -> Result<bool> {
    let all = unsafe { inst.enumerate_device_extension_properties(card)? };
    let known = |name: &&CStr| all.iter().any(|x| x.extension_name_as_c_str() == Ok(*name));
    Ok(names.iter().all(known))
}

/// Whether the people of a crowd can come and go on this card (accel/crowd.rs).
/// A place is read before anybody has opened it.
pub fn brings_crowds(filter: &str) -> bool {
    static KNOWN: OnceLock<bool> = OnceLock::new();
    let look = || -> Result<bool> {
        let filter = filter.to_lowercase();
        let all = with_cards(|inst, card| {
            let (name, props) = named(inst, card);
            if !name.to_lowercase().contains(&filter) || !unsafe { suits(inst, card, &RAYS)? } {
                return Ok(None);
            }
            let brings = gentle::Joiner::family(inst, card).is_some()
                && regroups(inst, card)?.is_some()
                && sweeps(inst, card)?;
            // The game takes this one rather than one inside the processor.
            let discrete = props.device_type == vk::PhysicalDeviceType::DISCRETE_GPU;
            Ok(Some((discrete, brings)))
        })?;
        let mine = all.into_iter().flatten().max_by_key(|card| card.0);
        Ok(mine.is_some_and(|card| card.1))
    };
    *KNOWN.get_or_init(|| look().unwrap_or(false))
}

pub struct Gpu {
    instance: Instance,
    physical: vk::PhysicalDevice,
    pub dev: ash::Device,
    pub accel: accel::Device,
    pub opacity: Option<OpacitySupport>,
    pub rays: Option<RaySupport>,
    /// Whether rays can meet a hair as a chain of swept spheres.
    pub swept: bool,
    pub queue: vk::Queue,
    family: u32,
    pub graphics_queue: bool,
    pub sampler_anisotropy: f32,
    pub name: String,
    pub driver: u32,
    pub scratch_alignment: u64,
    pub max_storage: u64,
    pub storage_alignment: u64,
    /// Threads allowed in one group of a compute pass.
    pub group_threads: u32,
    pub timestamp_ns: f64,
    pub bits: u32,
    memory: vk::PhysicalDeviceMemoryProperties,
    budget_ext: bool,
    committed: AtomicU64,
    peak: AtomicU64,
    /// Bytes on the card by the line that asked for them.
    ledger: Mutex<BTreeMap<&'static Location<'static>, u64>>,
    /// Joins large buffers from pieces, where the card can do that.
    joiner: Option<gentle::Joiner>,
    /// What another place can use as well.
    pub shelf: shelf::Shelf,
}
impl Drop for Gpu {
    fn drop(&mut self) {
        unsafe {
            self.wait_idle();
            #[cfg(streamline)]
            if let Some(sl) = self.streamline() {
                sl.shutdown();
            }
            self.dev.destroy_device(None);
        }
    }
}
impl Gpu {
    pub fn new(window: Option<&Window>, validate: bool, filter: &str) -> Result<Arc<Self>> {
        #[cfg(streamline)]
        if window.is_some() {
            let attempt = Session::open().and_then(|session| {
                crate::load_mark("presentation library");
                session
                    .map(|sl| Self::create(window, validate, filter, Some(sl)))
                    .transpose()
            });
            match attempt {
                Ok(Some(gpu)) => return Ok(gpu),
                Ok(None) => {}
                Err(e) => eprintln!("Continuing without NVIDIA presentation. {e:#}"),
            }
        }
        Self::create(
            window,
            validate,
            filter,
            #[cfg(streamline)]
            None,
        )
    }
    #[cfg(streamline)]
    pub(crate) fn streamline(&self) -> Option<&Session> {
        self.instance.streamline.as_ref().and_then(Own::get)
    }
    pub(crate) fn mark(&self, marker: Marker) {
        #[cfg(streamline)]
        if let Some(sl) = self.streamline() {
            sl.mark(marker);
        }
        #[cfg(not(streamline))]
        let _ = marker;
    }
    fn create(
        window: Option<&Window>,
        validate: bool,
        filter: &str,
        #[cfg(streamline)] streamline: Option<Session>,
    ) -> Result<Arc<Self>> {
        unsafe {
            let instance = Instance::create(
                window,
                validate,
                #[cfg(streamline)]
                streamline,
            )?;
            crate::load_mark("Vulkan instance");
            #[cfg(streamline)]
            let mut instance = instance;
            let inst = &instance.raw;
            let mut required = RAYS.to_vec();
            if window.is_some() {
                required.push(swapchain::NAME);
            }
            let mut suitable = vec![];
            for physical in inst.enumerate_physical_devices()? {
                let (name, props) = named(inst, physical);
                if !name.to_lowercase().contains(&filter.to_lowercase())
                    || !suits(inst, physical, &required)?
                {
                    continue;
                }
                let extensions = inst.enumerate_device_extension_properties(physical)?;
                let has = |e: &CStr| {
                    extensions
                        .iter()
                        .any(|x| x.extension_name_as_c_str() == Ok(e))
                };
                for (i, f) in inst
                    .get_physical_device_queue_family_properties(physical)
                    .iter()
                    .enumerate()
                {
                    if !f.queue_flags.contains(vk::QueueFlags::COMPUTE)
                        || f.timestamp_valid_bits == 0
                    {
                        continue;
                    }
                    if let Some((surface, s)) = &instance.surface
                        && !surface.get_physical_device_surface_support(physical, i as u32, *s)?
                    {
                        continue;
                    }
                    let discrete = props.device_type == vk::PhysicalDeviceType::DISCRETE_GPU;
                    let graphics = f.queue_flags.contains(vk::QueueFlags::GRAPHICS);
                    suitable.push((
                        (discrete, graphics),
                        physical,
                        props,
                        name.clone(),
                        i as u32,
                        f.timestamp_valid_bits,
                        has(ash::ext::memory_budget::NAME),
                        has(ash::ext::opacity_micromap::NAME)
                            && has(ash::khr::synchronization2::NAME),
                    ));
                    if graphics {
                        break;
                    }
                }
            }
            let ((_, graphics_queue), physical, props, name, family, bits, budget_ext, can_mask) =
                suitable.into_iter().max_by_key(|d| d.0).context(
                    "No matching Vulkan 1.2 device with KHR ray queries, acceleration structures, BDA, 23 storage slots and timestamped compute queue",
                )?;
            if budget_ext {
                required.push(ash::ext::memory_budget::NAME);
            }
            let mut asp = vk::PhysicalDeviceAccelerationStructurePropertiesKHR::default();
            inst.get_physical_device_properties2(
                physical,
                &mut vk::PhysicalDeviceProperties2::default().push_next(&mut asp),
            );
            let mut sync = vk::PhysicalDeviceSynchronization2Features::default();
            let mut mic = vk::PhysicalDeviceOpacityMicromapFeaturesEXT::default();
            let mut limit = 0;
            if can_mask {
                inst.get_physical_device_features2(
                    physical,
                    &mut vk::PhysicalDeviceFeatures2::default()
                        .push_next(&mut mic)
                        .push_next(&mut sync),
                );
                if sync.synchronization2 != 0 && mic.micromap != 0 {
                    let mut p = vk::PhysicalDeviceOpacityMicromapPropertiesEXT::default();
                    inst.get_physical_device_properties2(
                        physical,
                        &mut vk::PhysicalDeviceProperties2::default().push_next(&mut p),
                    );
                    limit = p.max_opacity4_state_subdivision_level;
                }
            }
            if limit > 0 {
                required.extend([
                    ash::ext::opacity_micromap::NAME,
                    ash::khr::synchronization2::NAME,
                ]);
            }
            let regroups = regroups(inst, physical)?;
            let can_regroup = regroups.is_some();
            let groups = regroups.unwrap_or_default();
            if can_regroup {
                required.extend(REGROUP);
            }
            let can_sweep = can_regroup && sweeps(inst, physical)?;
            if can_sweep {
                required.push(swept::NAME);
            }
            #[cfg(ngx)]
            let ngx_names = crate::dlss::extensions(false);
            #[cfg(streamline)]
            let mut maintenance = vk::PhysicalDeviceSwapchainMaintenance1FeaturesEXT::default();
            #[cfg(ngx)]
            {
                let available = inst.enumerate_device_extension_properties(physical)?;
                #[cfg(streamline)]
                if instance.streamline.is_some() {
                    // Streamline adds VK_NV_low_latency2 itself. Enable the
                    // present ID dependency and frame pacer metadata it needs.
                    ensure!(
                        props.api_version >= vk::API_VERSION_1_3
                            && available
                                .iter()
                                .any(|x| x.extension_name_as_c_str()
                                    == Ok(ash::khr::present_id::NAME)),
                        "Streamline needs Vulkan 1.3 and VK_KHR_present_id"
                    );
                    required.push(ash::khr::present_id::NAME);
                    if instance
                        .streamline
                        .as_ref()
                        .and_then(Own::get)
                        .is_some_and(|sl| sl.sync.is_some())
                    {
                        let ext = ash::ext::swapchain_maintenance1::NAME;
                        ensure!(
                            available
                                .iter()
                                .any(|x| x.extension_name_as_c_str() == Ok(ext)),
                            "DLSS-G synchronization needs VK_EXT_swapchain_maintenance1"
                        );
                        inst.get_physical_device_features2(
                            physical,
                            &mut vk::PhysicalDeviceFeatures2::default().push_next(&mut maintenance),
                        );
                        ensure!(
                            maintenance.swapchain_maintenance1 != 0,
                            "present fences unavailable"
                        );
                        required.push(ext);
                    }
                }
                for ext in &ngx_names {
                    if !required.contains(&ext.as_c_str())
                        && available
                            .iter()
                            .any(|x| x.extension_name_as_c_str() == Ok(ext))
                    {
                        required.push(ext.as_c_str());
                    }
                }
            }
            crate::load_mark("card chosen");
            let memory = inst.get_physical_device_memory_properties(physical);
            let mut a = vk::PhysicalDeviceAccelerationStructureFeaturesKHR::default()
                .acceleration_structure(true);
            let mut q = vk::PhysicalDeviceRayQueryFeaturesKHR::default().ray_query(true);
            let mut b = vk::PhysicalDeviceBufferDeviceAddressFeatures::default()
                .buffer_device_address(true);
            let supported = inst.get_physical_device_features(physical);
            let joins = gentle::Joiner::family(inst, physical);
            let queue_info: Vec<_> = (std::iter::once(family).chain(joins))
                .map(|family| {
                    vk::DeviceQueueCreateInfo::default()
                        .queue_family_index(family)
                        .queue_priorities(&[1.])
                })
                .collect();
            let exts = required.iter().map(|s| s.as_ptr()).collect::<Vec<_>>();
            let mut create = vk::DeviceCreateInfo::default()
                .queue_create_infos(&queue_info)
                .enabled_extension_names(&exts)
                .push_next(&mut a)
                .push_next(&mut q)
                .push_next(&mut b);
            let anisotropic = supported.sampler_anisotropy == vk::TRUE;
            let features = vk::PhysicalDeviceFeatures::default()
                .sampler_anisotropy(anisotropic)
                .sparse_binding(joins.is_some())
                .sparse_residency_buffer(joins.is_some())
                .sparse_residency_aliased(joins.is_some());
            #[cfg(ngx)]
            let features = features
                .shader_storage_image_write_without_format(
                    supported.shader_storage_image_write_without_format == vk::TRUE,
                )
                .shader_storage_image_read_without_format(
                    supported.shader_storage_image_read_without_format == vk::TRUE,
                )
                .shader_storage_image_extended_formats(
                    supported.shader_storage_image_extended_formats == vk::TRUE,
                );
            create = create.enabled_features(&features);
            #[cfg(streamline)]
            let (mut private_data, mut present_id) = (
                vk::PhysicalDevicePrivateDataFeatures::default().private_data(true),
                vk::PhysicalDevicePresentIdFeaturesKHR::default().present_id(true),
            );
            #[cfg(streamline)]
            if instance.streamline.is_some() {
                create = create
                    .push_next(&mut private_data)
                    .push_next(&mut present_id);
                if maintenance.swapchain_maintenance1 != 0 {
                    create = create.push_next(&mut maintenance);
                }
            }
            let mut enable_sync =
                vk::PhysicalDeviceSynchronization2Features::default().synchronization2(true);
            let mut enable_mic =
                vk::PhysicalDeviceOpacityMicromapFeaturesEXT::default().micromap(true);
            if limit > 0 {
                create = create
                    .push_next(&mut enable_sync)
                    .push_next(&mut enable_mic);
            }
            let mut enable_launch = vk::PhysicalDeviceRayTracingPipelineFeaturesKHR::default()
                .ray_tracing_pipeline(true);
            let mut enable_reorder =
                vk::PhysicalDeviceRayTracingInvocationReorderFeaturesNV::default()
                    .ray_tracing_invocation_reorder(true);
            if can_regroup {
                create = create
                    .push_next(&mut enable_launch)
                    .push_next(&mut enable_reorder);
            }
            let mut enable_hairs = swept::Features::new(true);
            if can_sweep {
                create = create.push_next(&mut enable_hairs);
            }
            let dev = inst.create_device(physical, &create, None)?;
            crate::load_mark("device created");
            #[cfg(streamline)]
            if let Some(sl) = instance.streamline.as_mut().and_then(Own::get_mut) {
                let immediate = instance.surface.as_ref().is_some_and(|(surface, s)| {
                    let usage = vk::ImageUsageFlags::TRANSFER_SRC
                        | vk::ImageUsageFlags::TRANSFER_DST
                        | vk::ImageUsageFlags::COLOR_ATTACHMENT;
                    surface
                        .get_physical_device_surface_capabilities(physical, *s)
                        .is_ok_and(|caps| caps.supported_usage_flags.contains(usage))
                        && surface
                            .get_physical_device_surface_present_modes(physical, *s)
                            .is_ok_and(|modes| modes.contains(&vk::PresentModeKHR::IMMEDIATE))
                });
                sl.connect(physical, immediate);
            }
            let opacity = (limit > 0).then(|| OpacitySupport {
                loader: ash::ext::opacity_micromap::Device::new(inst, &dev),
                sync: ash::khr::synchronization2::Device::new(inst, &dev),
                max_level: limit,
            });
            let rays = can_regroup.then(|| RaySupport {
                loader: ray_pipeline::Device::new(inst, &dev),
                handle: groups.shader_group_handle_size,
                base: groups
                    .shader_group_base_alignment
                    .max(groups.shader_group_handle_alignment)
                    .into(),
            });
            let queue = dev.get_device_queue(family, 0);
            let joiner = joins.map(|family| gentle::Joiner::new(&dev, family));
            let accel = accel::Device::new(inst, &dev);
            eprintln!(
                "{} driver {} | timestamp {} ns | sync validation {}",
                name, props.driver_version, props.limits.timestamp_period, validate
            );
            Ok(Arc::new(Self {
                instance,
                physical,
                dev,
                accel,
                opacity,
                rays,
                swept: can_sweep,
                queue,
                family,
                graphics_queue,
                sampler_anisotropy: if anisotropic {
                    props.limits.max_sampler_anisotropy.min(4.)
                } else {
                    1.
                },
                name,
                driver: props.driver_version,
                scratch_alignment: asp
                    .min_acceleration_structure_scratch_offset_alignment
                    .into(),
                max_storage: props.limits.max_storage_buffer_range.into(),
                storage_alignment: props.limits.min_storage_buffer_offset_alignment,
                group_threads: props.limits.max_compute_work_group_invocations,
                timestamp_ns: props.limits.timestamp_period as f64,
                bits,
                memory,
                budget_ext,
                committed: 0.into(),
                peak: 0.into(),
                ledger: Default::default(),
                joiner,
                shelf: Default::default(),
            }))
        }
    }
    pub(crate) fn format_features(&self, format: vk::Format) -> vk::FormatFeatureFlags {
        unsafe {
            self.instance
                .raw
                .get_physical_device_format_properties(self.physical, format)
                .optimal_tiling_features
        }
    }
    /// Feature flags alone cannot confirm support for a mutable-format
    /// array with this exact combination of image usages and mip levels.
    pub(crate) fn supports_image(&self, info: &vk::ImageCreateInfo<'_>) -> Result<bool> {
        let properties = unsafe {
            self.instance
                .raw
                .get_physical_device_image_format_properties(
                    self.physical,
                    info.format,
                    info.image_type,
                    info.tiling,
                    info.usage,
                    info.flags,
                )
        };
        match properties {
            Ok(p) => Ok(info.extent.width <= p.max_extent.width
                && info.extent.height <= p.max_extent.height
                && info.extent.depth <= p.max_extent.depth
                && info.mip_levels <= p.max_mip_levels
                && info.array_layers <= p.max_array_layers
                && p.sample_counts.contains(info.samples)),
            Err(vk::Result::ERROR_FORMAT_NOT_SUPPORTED) => Ok(false),
            Err(err) => Err(err.into()),
        }
    }
    pub(crate) fn device_memory_index(&self, bits: u32) -> Result<u32> {
        let i = self
            .memory
            .memory_types_as_slice()
            .iter()
            .enumerate()
            .position(|(i, m)| {
                bits & (1 << i) != 0
                    && m.property_flags
                        .contains(vk::MemoryPropertyFlags::DEVICE_LOCAL)
            })
            .context("no device-local image memory")?;
        Ok(i as u32)
    }
    #[cfg(ngx)]
    pub(crate) fn ngx_parts(&self) -> (&ash::Entry, &ash::Instance, vk::PhysicalDevice) {
        (&self.instance._entry, &self.instance.raw, self.physical)
    }

    pub fn presentation(
        &self,
    ) -> Result<(
        &surface::Instance,
        vk::SurfaceKHR,
        vk::PhysicalDevice,
        swapchain::Device,
    )> {
        let (loader, s) = self.instance.surface.as_ref().context("no surface")?;
        Ok((
            loader,
            *s,
            self.physical,
            swapchain::Device::new(&self.instance.raw, &self.dev),
        ))
    }
    fn ledger(&self) -> std::sync::MutexGuard<'_, BTreeMap<&'static Location<'static>, u64>> {
        // A number that is off by one buffer harms nobody.
        let ledger = self.ledger.lock();
        ledger.unwrap_or_else(std::sync::PoisonError::into_inner)
    }
    /// What this program uses of each heap on the card, and how much of it
    /// Windows leaves to the program while others want theirs. Nothing if the
    /// driver does not say.
    fn budgets(&self) -> Vec<[u64; 2]> {
        if !self.budget_ext {
            return vec![];
        }
        let mut budget = vk::PhysicalDeviceMemoryBudgetPropertiesEXT::default();
        let mut m = vk::PhysicalDeviceMemoryProperties2::default().push_next(&mut budget);
        unsafe {
            self.instance
                .raw
                .get_physical_device_memory_properties2(self.physical, &mut m)
        };
        let heaps = self.memory.memory_heaps_as_slice().iter().enumerate();
        heaps
            .filter(|(_, h)| h.flags.contains(vk::MemoryHeapFlags::DEVICE_LOCAL))
            .map(|(i, _)| [budget.heap_usage[i], budget.heap_budget[i]])
            .collect()
    }

    /// Whether the processor can write to all of the card's memory. Without
    /// a resizable window that part is a small heap of its own.
    fn wide_open(&self) -> bool {
        use vk::MemoryPropertyFlags as F;
        let heap = |flags| {
            let mut types = self.memory.memory_types_as_slice().iter();
            let first = types.find(|m| m.property_flags.contains(flags));
            first.map(|m| m.heap_index)
        };
        let open = heap(F::DEVICE_LOCAL | F::HOST_VISIBLE | F::HOST_COHERENT);
        open.is_some() && open == heap(F::DEVICE_LOCAL)
    }

    /// Returns once the card has nothing left to do. Vulkan wants nobody else
    /// at any of its queues meanwhile, and a thread beside the game has one.
    pub fn wait_idle(&self) {
        let _turn = self.joiner.as_ref().map(gentle::Joiner::turn);
        // A card that is lost has nothing left to do either.
        let _ = unsafe { self.dev.device_wait_idle() };
    }

    /// Whether memory can come and go under a buffer, see pages.rs.
    pub fn has_pages(&self) -> bool {
        self.joiner.is_some()
    }

    /// How many bytes all buffers have at present.
    #[cfg(test)]
    pub fn committed_bytes(&self) -> u64 {
        self.committed.load(Ordering::Relaxed)
    }

    /// How many bytes of the card this program can still have.
    pub fn room(&self) -> Option<u64> {
        let largest = self.budgets().into_iter().max_by_key(|it| it[1]);
        largest.map(|[used, most]| most.saturating_sub(used))
    }

    pub fn memory_stats(&self) -> serde_json::Value {
        let heaps = self.budgets();
        let heaps: Vec<_> = (heaps.iter())
            .map(|[usage, budget]| serde_json::json!({"usage":usage,"budget":budget}))
            .collect();
        // Which line of the program holds how many megabytes on the card.
        let mut ledger: Vec<_> = (self.ledger().iter())
            .map(|(at, bytes)| (bytes >> 20, format!("{}:{}", at.file(), at.line())))
            .filter(|(megabytes, _)| *megabytes > 0)
            .collect();
        ledger.sort_unstable_by(|a, b| b.cmp(a));
        serde_json::json!({"buffer_bytes":self.committed.load(Ordering::Relaxed),"peak_buffer_bytes":self.peak.load(Ordering::Relaxed),"driver_device_local_bytes":heaps,"ledger_megabytes":ledger})
    }
}

pub type Usage = vk::BufferUsageFlags;
pub struct Buffer {
    pub gpu: Arc<Gpu>,
    pub raw: vk::Buffer,
    memory: vk::DeviceMemory,
    /// In place of that, for a large one that was made beside a game, and for
    /// one in which memory comes and goes.
    pieces: Vec<vk::DeviceMemory>,
    paged: bool,
    pub size: u64,
    allocated: u64,
    host: bool,
    device_local: bool,
    /// The line that asked for it, for the ledger.
    owner: &'static Location<'static>,
}
impl Drop for Buffer {
    fn drop(&mut self) {
        unsafe {
            self.gpu.dev.destroy_buffer(self.raw, None);
            if self.memory != vk::DeviceMemory::null() {
                self.gpu.dev.free_memory(self.memory, None);
            }
            if self.pieces.is_empty() {
                gentle::rest(self.allocated);
            }
            for piece in self.pieces.drain(..) {
                self.gpu.dev.free_memory(piece, None);
                gentle::rest(gentle::PIECE);
            }
            let committed = &self.gpu.committed;
            committed.fetch_sub(self.allocated, Ordering::Relaxed);
            if let Some(entry) = self.gpu.ledger().get_mut(self.owner)
                && self.device_local
            {
                *entry -= self.allocated;
            }
        }
    }
}
impl Buffer {
    #[track_caller]
    pub fn new(g: &Arc<Gpu>, size: u64, usage: Usage, host: bool) -> Result<Self> {
        Self::make(g, size, None, usage, host, Location::caller())
    }

    /// One in which memory comes and goes, see pages.rs. Only its first bytes
    /// always have some of their own.
    #[track_caller]
    pub fn paged(g: &Arc<Gpu>, size: u64, stays: u64, usage: Usage) -> Result<Self> {
        ensure!(stays <= size && g.has_pages(), "no pages for this buffer");
        Self::make(g, size, Some(stays), usage, false, Location::caller())
    }

    fn make(
        g: &Arc<Gpu>,
        size: u64,
        stays: Option<u64>,
        usage: Usage,
        host: bool,
        owner: &'static Location<'static>,
    ) -> Result<Self> {
        unsafe {
            ensure!(
                size > 0 && (!usage.contains(Usage::STORAGE_BUFFER) || size <= g.max_storage),
                "unsupported buffer size {size}"
            );
            let joiner = g.joiner.as_ref().filter(|_| {
                let alone = host || usage.contains(Usage::ACCELERATION_STRUCTURE_STORAGE_KHR);
                stays.is_some() || gentle::is_on() && size > gentle::PIECE && !alone
            });
            let mut info = vk::BufferCreateInfo::default().size(size).usage(usage);
            let families;
            if let Some(joiner) = joiner {
                info = info.flags(vk::BufferCreateFlags::SPARSE_BINDING);
                if stays.is_some() {
                    // What lies under it may lie under another one as well.
                    let shared = vk::BufferCreateFlags::SPARSE_ALIASED;
                    // Another queue fills it while this one draws.
                    families = [g.family, joiner.family];
                    info = info
                        .flags(info.flags | vk::BufferCreateFlags::SPARSE_RESIDENCY | shared)
                        .sharing_mode(vk::SharingMode::CONCURRENT)
                        .queue_family_indices(&families);
                }
            }
            let raw = g.dev.create_buffer(&info, None)?;
            let mut buf = Self {
                gpu: g.clone(),
                raw,
                memory: vk::DeviceMemory::null(),
                pieces: vec![],
                paged: stays.is_some(),
                size,
                allocated: 0,
                host,
                device_local: false,
                owner,
            };
            let mut req = g.dev.get_buffer_memory_requirements(raw);
            if let Some(stays) = stays {
                ensure!(pages::PAGE.is_multiple_of(req.alignment), "larger pages");
                req.size = stays.next_multiple_of(pages::PAGE);
            }
            let wanted = if host {
                vk::MemoryPropertyFlags::HOST_VISIBLE | vk::MemoryPropertyFlags::HOST_COHERENT
            } else {
                vk::MemoryPropertyFlags::DEVICE_LOCAL
            };
            // Only directly mapped storage (transforms and instance records)
            // is both CPU-written and GPU read/write every frame. Prefer the
            // graphics heap for those when a mapped window exists. A narrow
            // window has room for small ones alone. In a city these tables
            // are large, and every frame would fetch them over the bus.
            // Upload staging, readback and uniforms retain their old policy.
            let find = |flags| {
                g.memory
                    .memory_types_as_slice()
                    .iter()
                    .enumerate()
                    .position(|(i, m)| {
                        req.memory_type_bits & (1 << i) != 0 && m.property_flags.contains(flags)
                    })
            };
            let fits = size <= 16 << 20 || g.wide_open();
            let preferred = if host && usage.contains(Usage::STORAGE_BUFFER) && fits {
                wanted | vk::MemoryPropertyFlags::DEVICE_LOCAL
            } else {
                wanted
            };
            let idx = find(preferred)
                .or_else(|| find(wanted))
                .ok_or_else(|| anyhow!("missing memory type {wanted:?}"))?;
            let heap = g.memory.memory_types[idx].heap_index as usize;
            buf.device_local = g.memory.memory_heaps[heap]
                .flags
                .contains(vk::MemoryHeapFlags::DEVICE_LOCAL);
            let mut flags = vk::MemoryAllocateFlagsInfo::default()
                .flags(vk::MemoryAllocateFlags::DEVICE_ADDRESS);
            let mut info = vk::MemoryAllocateInfo::default()
                .memory_type_index(idx as u32)
                .allocation_size(req.size);
            if usage.contains(Usage::SHADER_DEVICE_ADDRESS) {
                info = info.push_next(&mut flags);
            }
            if let Some(joiner) = joiner {
                joiner.fill(g, raw, &info, &mut buf.pieces)?;
            } else {
                buf.memory = g.dev.allocate_memory(&info, None)?;
                gentle::rest(req.size);
            }
            buf.allocated = req.size;
            let before = g.committed.fetch_add(req.size, Ordering::Relaxed);
            g.peak.fetch_max(before + req.size, Ordering::Relaxed);
            if buf.device_local {
                *g.ledger().entry(owner).or_default() += req.size;
            }
            if joiner.is_none() {
                g.dev.bind_buffer_memory(raw, buf.memory, 0)?;
            }
            Ok(buf)
        }
    }
    pub fn device_local(&self) -> bool {
        self.device_local
    }
    pub fn address(&self) -> u64 {
        unsafe {
            self.gpu
                .dev
                .get_buffer_device_address(&vk::BufferDeviceAddressInfo::default().buffer(self.raw))
        }
    }
    pub fn desc(&self) -> [vk::DescriptorBufferInfo; 1] {
        [vk::DescriptorBufferInfo::default()
            .buffer(self.raw)
            .range(self.size)]
    }
    /// A run of elements as a binding of its own, and the place of its first
    /// element there. Some cards start a binding only on a coarse boundary.
    pub fn run<T>(&self, items: std::ops::Range<u32>) -> (vk::DescriptorBufferInfo, u32) {
        let each = size_of::<T>() as u64;
        let [start, end] = [items.start, items.end].map(|n| u64::from(n) * each);
        assert!(start < end && end <= self.size, "run outside the buffer");
        let offset = start - start % self.gpu.storage_alignment.max(each);
        let info = vk::DescriptorBufferInfo::default()
            .buffer(self.raw)
            .offset(offset)
            .range(end - offset);
        (info, ((start - offset) / each) as u32)
    }
    #[track_caller]
    pub fn write<T: bytemuck::Pod>(&self, data: &[T]) -> Result<()> {
        self.write_pair(data, &[])
    }

    /// Stage an optional suffix in the same mapping, without making a
    /// temporary copy of a large texture atlas.
    #[track_caller]
    pub fn write_pair<T: bytemuck::Pod>(&self, data: &[T], tail: &[T]) -> Result<()> {
        ensure!(
            size_of_val(data).checked_add(size_of_val(tail)) == Some(self.size as usize),
            "host write size, {} and {} bytes for {} at {}",
            size_of_val(data),
            size_of_val(tail),
            self.size,
            std::panic::Location::caller()
        );
        self.write_start(data, tail)
    }
    /// Update CPU-owned rows only. A GPU-owned suffix must survive an
    /// unrelated rigid pose change (including the last frame of a swing).
    #[track_caller]
    pub fn write_prefix<T: bytemuck::Pod>(&self, data: &[T]) -> Result<()> {
        self.write_start(data, &[])
    }
    #[track_caller]
    fn write_start<T: bytemuck::Pod>(&self, data: &[T], tail: &[T]) -> Result<()> {
        let bytes = bytemuck::cast_slice::<T, u8>(data);
        let end = bytemuck::cast_slice::<T, u8>(tail);
        ensure!(
            self.host
                && bytes
                    .len()
                    .checked_add(end.len())
                    .is_some_and(|n| n <= self.size as usize),
            "host write size, {} and {} bytes for {} at {}",
            bytes.len(),
            end.len(),
            self.size,
            std::panic::Location::caller()
        );
        unsafe {
            let p =
                self.gpu
                    .dev
                    .map_memory(self.memory, 0, self.size, vk::MemoryMapFlags::empty())?;
            let target = p.cast::<u8>();
            std::ptr::copy_nonoverlapping(bytes.as_ptr(), target, bytes.len());
            std::ptr::copy_nonoverlapping(end.as_ptr(), target.add(bytes.len()), end.len());
            self.gpu.dev.unmap_memory(self.memory);
        }
        Ok(())
    }
    /// Copy a few parts into place through one mapping. `f` is handed the
    /// function that writes bytes at an offset. The rest keeps its contents.
    pub fn patch(&self, f: impl FnOnce(&mut dyn FnMut(usize, &[u8]))) -> Result<()> {
        ensure!(self.host, "host write");
        let size = self.size as usize;
        unsafe {
            let p =
                self.gpu
                    .dev
                    .map_memory(self.memory, 0, self.size, vk::MemoryMapFlags::empty())?;
            let target = p.cast::<u8>();
            f(&mut |at, bytes| {
                assert!(at.checked_add(bytes.len()).is_some_and(|end| end <= size));
                std::ptr::copy_nonoverlapping(bytes.as_ptr(), target.add(at), bytes.len());
            });
            self.gpu.dev.unmap_memory(self.memory);
        }
        Ok(())
    }
    pub fn read<T: bytemuck::Pod>(&self) -> Result<Vec<T>> {
        ensure!(
            self.host && size_of::<T>() > 0 && self.size.is_multiple_of(size_of::<T>() as u64),
            "host read size"
        );
        let mut dst = vec![T::zeroed(); self.size as usize / size_of::<T>()];
        self.read_into(&mut dst)?;
        Ok(dst)
    }

    /// Read a host-coherent buffer after its submission fence has retired.
    pub fn read_into<T: bytemuck::Pod>(&self, dst: &mut [T]) -> Result<()> {
        ensure!(
            self.host && size_of_val(dst) == self.size as usize,
            "host read size"
        );
        unsafe {
            let p =
                self.gpu
                    .dev
                    .map_memory(self.memory, 0, self.size, vk::MemoryMapFlags::empty())?;
            std::ptr::copy_nonoverlapping(p.cast(), dst.as_mut_ptr(), dst.len());
            self.gpu.dev.unmap_memory(self.memory);
        }
        Ok(())
    }
    pub fn copy_to(&self, cmd: vk::CommandBuffer, other: &Buffer) {
        assert_eq!(self.size, other.size);
        unsafe {
            self.gpu.dev.cmd_copy_buffer(
                cmd,
                self.raw,
                other.raw,
                &[vk::BufferCopy::default().size(self.size)],
            )
        }
    }
}

// Start, scene update, trace, up to eight reconstruction passes, display, copy.
const MAX_STAMPS: u32 = 13;
const MAX_PROBES: u32 = 64;

/// Work for a frame that the CPU has yet to prepare. It follows everything
/// sent before it, and the fence of its frame covers it as well.
#[derive(Default)]
struct Early {
    pool: vk::CommandPool,
    cmd: vk::CommandBuffer,
    stamps: vk::QueryPool,
    names: RefCell<Vec<&'static str>>,
}
const EARLY_STAMPS: u32 = 4;

/// The time to watch the card instead of sleeping, before and after the
/// moment the last batch would have finished.
const WATCH: (Duration, Duration) = (Duration::from_micros(300), Duration::from_micros(700));

/// Named points between passes, for the speed figures only. Each one can
/// hold back the pass after it, so whole-frame totals come from other runs.
struct Probes {
    pool: vk::QueryPool,
    names: RefCell<Vec<&'static str>>,
}

pub struct Queue {
    g: Arc<Gpu>,
    pool: vk::CommandPool,
    /// The part being recorded.
    pub cmd: vk::CommandBuffer,
    parts: [vk::CommandBuffer; 2],
    fence: vk::Fence,
    stamps: vk::QueryPool,
    probes: Option<Probes>,
    /// Another thread has the card, and this one hands its work over there.
    hatch: Option<slice::Hatch>,
    /// They take turns, so one can be recorded while the other still runs.
    early: [Early; 2],
    /// Which one is being recorded, waits for its frame, or belongs to the
    /// current batch.
    leading: Option<usize>,
    waiting: Option<usize>,
    led: Option<usize>,
    turn: usize,
    n: u32,
    defer_presentation: bool,
    pending: bool,
    /// When the card was first given work of the current batch.
    sent: Option<Instant>,
    /// CPU times for the most recently completed batch, excluding readback.
    pub submit_ms: f64,
    pub wait_ms: f64,
    /// From the first submission of that batch until its fence was seen.
    pub flight_ms: f64,
    /// GPU time by pass for that batch. Empty until probes are turned on.
    pub passes: crate::clock::Row,
}

impl Early {
    /// What it has by then belongs to its queue, even if something goes wrong.
    fn fill(&mut self, g: &Gpu) -> Result<()> {
        unsafe {
            let pool = vk::CommandPoolCreateInfo::default().queue_family_index(g.family);
            self.pool = g.dev.create_command_pool(&pool, None)?;
            let one = vk::CommandBufferAllocateInfo::default()
                .command_pool(self.pool)
                .command_buffer_count(1);
            self.cmd = g.dev.allocate_command_buffers(&one)?[0];
            let stamps = vk::QueryPoolCreateInfo::default()
                .query_type(vk::QueryType::TIMESTAMP)
                .query_count(EARLY_STAMPS);
            self.stamps = g.dev.create_query_pool(&stamps, None)?;
        }
        Ok(())
    }
}

impl Drop for Queue {
    fn drop(&mut self) {
        unsafe {
            let d = &self.g.dev;
            // Beside a game nothing is under way that has not been waited for.
            if self.hatch.is_none() {
                self.g.wait_idle();
            }
            if let Some(probes) = &self.probes {
                d.destroy_query_pool(probes.pool, None);
            }
            for early in &self.early {
                d.destroy_query_pool(early.stamps, None);
                d.destroy_command_pool(early.pool, None);
            }
            d.destroy_query_pool(self.stamps, None);
            d.destroy_fence(self.fence, None);
            d.destroy_command_pool(self.pool, None);
        }
    }
}

impl Queue {
    pub fn new(g: &Arc<Gpu>) -> Result<Self> {
        Self::make(g, None)
    }
    /// For a thread beside the game. Whatever it finishes goes in there.
    pub fn beside(g: &Arc<Gpu>, hatch: slice::Hatch) -> Result<Self> {
        Self::make(g, Some(hatch))
    }
    fn make(g: &Arc<Gpu>, hatch: Option<slice::Hatch>) -> Result<Self> {
        unsafe {
            let mut q = Self {
                g: g.clone(),
                pool: vk::CommandPool::null(),
                cmd: vk::CommandBuffer::null(),
                parts: Default::default(),
                fence: vk::Fence::null(),
                stamps: vk::QueryPool::null(),
                probes: None,
                hatch,
                early: Default::default(),
                leading: None,
                waiting: None,
                led: None,
                turn: 0,
                n: 0,
                defer_presentation: false,
                pending: false,
                sent: None,
                submit_ms: 0.,
                wait_ms: 0.,
                flight_ms: 0.,
                passes: Vec::new(),
            };
            for early in &mut q.early {
                early.fill(g)?;
            }
            q.pool = g.dev.create_command_pool(
                &vk::CommandPoolCreateInfo::default().queue_family_index(g.family),
                None,
            )?;
            let parts = g.dev.allocate_command_buffers(
                &vk::CommandBufferAllocateInfo::default()
                    .command_pool(q.pool)
                    .command_buffer_count(2),
            )?;
            q.parts.copy_from_slice(&parts);
            q.cmd = q.parts[0];
            q.fence = g.dev.create_fence(&vk::FenceCreateInfo::default(), None)?;
            q.stamps = g.dev.create_query_pool(
                &vk::QueryPoolCreateInfo::default()
                    .query_type(vk::QueryType::TIMESTAMP)
                    .query_count(MAX_STAMPS),
                None,
            )?;
            Ok(q)
        }
    }
    /// Whether its work has to come in slices.
    pub fn is_beside(&self) -> bool {
        self.hatch.is_some()
    }
    pub fn begin(&mut self) -> Result<vk::CommandBuffer> {
        ensure!(!self.pending, "previous presentation still owns this queue");
        unsafe {
            self.g
                .dev
                .reset_command_pool(self.pool, vk::CommandPoolResetFlags::empty())?;
            self.cmd = self.parts[0];
            self.led = self.waiting.take();
            self.sent = None;
            self.g.dev.begin_command_buffer(
                self.cmd,
                &vk::CommandBufferBeginInfo::default()
                    .flags(vk::CommandBufferUsageFlags::ONE_TIME_SUBMIT),
            )?;
            self.g
                .dev
                .cmd_reset_query_pool(self.cmd, self.stamps, 0, MAX_STAMPS);
            self.n = 0;
            self.stamp();
            if let Some(probes) = &self.probes {
                let d = &self.g.dev;
                d.cmd_reset_query_pool(self.cmd, probes.pool, 0, MAX_PROBES);
                probes.names.borrow_mut().clear();
                self.g.dev.cmd_write_timestamp(
                    self.cmd,
                    vk::PipelineStageFlags::BOTTOM_OF_PIPE,
                    probes.pool,
                    0,
                );
            }
            Ok(self.cmd)
        }
    }
    /// Split every later batch by pass.
    pub fn enable_probes(&mut self) -> Result<()> {
        ensure!(!self.pending, "a picture is on its way");
        if self.probes.is_some() {
            return Ok(());
        }
        let info = vk::QueryPoolCreateInfo::default()
            .query_type(vk::QueryType::TIMESTAMP)
            .query_count(MAX_PROBES);
        self.probes = Some(Probes {
            pool: unsafe { self.g.dev.create_query_pool(&info, None)? },
            names: RefCell::default(),
        });
        Ok(())
    }
    /// Everything recorded since the previous probe belongs to this name.
    pub fn probe(&self, name: &'static str) {
        let Some(probes) = &self.probes else { return };
        if let Some(i) = self.leading {
            let early = &self.early[i];
            self.name(early.stamps, &early.names, EARLY_STAMPS, name);
        } else {
            self.name(probes.pool, &probes.names, MAX_PROBES, name);
        }
    }
    fn name(
        &self,
        pool: vk::QueryPool,
        names: &RefCell<Vec<&'static str>>,
        room: u32,
        name: &'static str,
    ) {
        let mut names = names.borrow_mut();
        names.push(name);
        let n = names.len() as u32;
        assert!(n < room);
        let stage = vk::PipelineStageFlags::BOTTOM_OF_PIPE;
        unsafe {
            self.g.dev.cmd_write_timestamp(self.cmd, stage, pool, n);
        }
    }
    /// Record work for the next frame, before the CPU has begun on it. The
    /// last one can still be on the card. Order the work after it.
    pub fn begin_early(&mut self) -> Result<()> {
        ensure!(
            self.leading.is_none() && self.waiting.is_none(),
            "one head start for each frame"
        );
        let early = &self.early[self.turn];
        early.names.borrow_mut().clear();
        unsafe {
            let d = &self.g.dev;
            d.reset_command_pool(early.pool, vk::CommandPoolResetFlags::empty())?;
            let once = vk::CommandBufferUsageFlags::ONE_TIME_SUBMIT;
            let once = vk::CommandBufferBeginInfo::default().flags(once);
            d.begin_command_buffer(early.cmd, &once)?;
            d.cmd_reset_query_pool(early.cmd, early.stamps, 0, EARLY_STAMPS);
            let stage = vk::PipelineStageFlags::BOTTOM_OF_PIPE;
            d.cmd_write_timestamp(early.cmd, stage, early.stamps, 0);
        }
        self.cmd = early.cmd;
        self.leading = Some(self.turn);
        Ok(())
    }
    /// Hand it to the card. Its frame orders itself after it by a barrier.
    pub fn send_early(&mut self) -> Result<()> {
        let i = self.leading.take().context("nothing was begun early")?;
        let early = &self.early[i];
        if early.names.borrow().is_empty() {
            self.name(early.stamps, &early.names, EARLY_STAMPS, "head start");
        }
        unsafe {
            let d = &self.g.dev;
            d.end_command_buffer(early.cmd)?;
            let one = [early.cmd];
            let info = [vk::SubmitInfo::default().command_buffers(&one)];
            d.queue_submit(self.g.queue, &info, vk::Fence::null())?;
        }
        self.waiting = Some(i);
        self.turn = 1 - i;
        crate::clock::lap("submit");
        Ok(())
    }
    pub fn stamp(&mut self) {
        assert!(self.n < MAX_STAMPS);
        unsafe {
            self.g.dev.cmd_write_timestamp(
                self.cmd,
                vk::PipelineStageFlags::BOTTOM_OF_PIPE,
                self.stamps,
                self.n,
            )
        };
        self.n += 1;
    }
    /// Leave only a live display submission outstanding. Uploads, DLSS
    /// creation, diagnostic copies and all other commands stay synchronous.
    pub fn defer_presentation(&mut self) {
        self.defer_presentation = true;
    }
    pub fn pending(&self) -> bool {
        self.pending
    }
    /// Call before *any* of the submitted frame's shared resources can be
    /// touched again. The wait ends as soon as the card has finished, or with
    /// nothing once the time is up. Only shutdown waits without a limit. The
    /// timestamps are read after the fence, before the next command resets
    /// the query pool.
    pub fn retire_present(&mut self, patience: Option<Duration>) -> Result<Option<f64>> {
        ensure!(self.pending, "no queued presentation to retire");
        let ready = self.await_fence(patience.map(|t| Instant::now() + t));
        if matches!(ready, Err(vk::Result::ERROR_DEVICE_LOST)) {
            // A lost device cannot yield a usable frame or valid timestamps.
            // Do not retry this fence when the window is torn down.
            self.pending = false;
        }
        if !ready? {
            return Ok(None);
        }
        self.pending = false;
        self.landed();
        crate::clock::lap("wait");
        let early = self.early_ms()?;
        Ok(Some(self.timestamps()?.iter().sum::<f64>() + early))
    }
    /// Windows takes a tenth of a millisecond or more to wake a sleeping
    /// thread, and the card idles for as long. Sleep until shortly before
    /// the last batch would have come back, then keep asking the card.
    fn await_fence(&self, deadline: Option<Instant>) -> ash::prelude::VkResult<bool> {
        let d = &self.g.dev;
        let sent = self.sent.expect("a pending batch was submitted");
        let expected = sent + Duration::from_secs_f64(self.flight_ms * 1e-3);
        let watch = expected.checked_sub(WATCH.0).unwrap_or(sent)..expected + WATCH.1;
        loop {
            let now = Instant::now();
            if deadline.is_some_and(|t| t <= now) {
                return unsafe { d.get_fence_status(self.fence) };
            }
            if watch.contains(&now) {
                if unsafe { d.get_fence_status(self.fence)? } {
                    return Ok(true);
                }
                std::hint::spin_loop();
                continue;
            }
            let ends = [deadline, Some(watch.start).filter(|&t| now < t)];
            let limit = (ends.into_iter().flatten().min())
                .map_or(u64::MAX, |t| (t - now).as_nanos() as u64);
            match unsafe { d.wait_for_fences(&[self.fence], true, limit) } {
                Err(vk::Result::TIMEOUT) => {}
                other => return other.map(|()| true),
            }
        }
    }
    fn landed(&mut self) {
        let sent = self.sent.expect("a retired batch was submitted");
        self.flight_ms = sent.elapsed().as_secs_f64() * 1e3;
    }
    /// Let the card start on everything recorded so far while the CPU still
    /// prepares the rest. The fence in `finish` covers both parts, and a
    /// barrier in the second also orders it after the first.
    pub fn send_ahead(&mut self) -> Result<()> {
        ensure!(self.cmd == self.parts[0], "a batch has only two parts");
        unsafe {
            let d = &self.g.dev;
            d.end_command_buffer(self.cmd)?;
            let first = [self.cmd];
            let info = [vk::SubmitInfo::default().command_buffers(&first)];
            self.sent = Some(Instant::now());
            d.queue_submit(self.g.queue, &info, vk::Fence::null())?;
            self.cmd = self.parts[1];
            d.begin_command_buffer(
                self.cmd,
                &vk::CommandBufferBeginInfo::default()
                    .flags(vk::CommandBufferUsageFlags::ONE_TIME_SUBMIT),
            )?;
        }
        crate::clock::lap("submit");
        Ok(())
    }
    pub fn finish(&mut self, present: Option<(vk::Semaphore, vk::Semaphore)>) -> Result<Vec<f64>> {
        unsafe {
            let d = &self.g.dev;
            d.end_command_buffer(self.cmd)?;
            if let Some(hatch) = &self.hatch {
                let whole = present.is_none() && self.cmd == self.parts[0];
                ensure!(whole, "only the window shows pictures");
                d.reset_fences(&[self.fence])?;
                hatch.hand(self.cmd, self.fence)?;
                self.sent = Some(Instant::now());
                d.wait_for_fences(&[self.fence], true, u64::MAX)?;
                self.landed();
                return self.timestamps();
            }
            let commands = [self.cmd];
            let mut info = vk::SubmitInfo::default().command_buffers(&commands);
            let (wait, signal);
            let stage = vk::PipelineStageFlags::TRANSFER;
            #[cfg(streamline)]
            let stage = if self.g.streamline().is_some_and(Session::acquired_wait) {
                // The DLSS-G acquire semaphore also protects the previous
                // frame's depth and motion before any new compute writes.
                vk::PipelineStageFlags::ALL_COMMANDS
            } else {
                stage
            };
            let stages = [stage];
            if let Some((a, b)) = present {
                wait = [a];
                signal = [b];
                info = info
                    .wait_semaphores(&wait)
                    .signal_semaphores(&signal)
                    .wait_dst_stage_mask(&stages);
            }
            d.reset_fences(&[self.fence])?;
            let submit = Instant::now();
            self.sent.get_or_insert(submit);
            d.queue_submit(self.g.queue, &[info], self.fence)?;
            if present.is_some() {
                self.g.mark(Marker::RenderEnd);
            }
            let wait = Instant::now();
            self.submit_ms = (wait - submit).as_secs_f64() * 1e3;
            crate::clock::lap("submit");
            if self.defer_presentation && present.is_some() {
                self.pending = true;
                self.wait_ms = 0.;
                return Ok(Vec::new());
            }
            d.wait_for_fences(&[self.fence], true, u64::MAX)?;
            self.wait_ms = wait.elapsed().as_secs_f64() * 1e3;
            crate::clock::lap("wait");
        }
        self.landed();
        self.early_ms()?;
        self.timestamps()
    }
    /// What the head start of the current batch took on the card.
    fn early_ms(&mut self) -> Result<f64> {
        self.passes.clear();
        let Some(i) = self.led.take() else {
            return Ok(0.);
        };
        let early = &self.early[i];
        let names = early.names.borrow();
        let spans = self.spans(early.stamps, names.len() + 1)?;
        if self.probes.is_some() {
            for (name, ms) in names.iter().zip(&spans) {
                crate::clock::add(&mut self.passes, name, *ms);
            }
        }
        Ok(spans.iter().sum())
    }
    fn timestamps(&mut self) -> Result<Vec<f64>> {
        if let Some(probes) = &self.probes {
            let names = probes.names.borrow();
            let spans = self.spans(probes.pool, names.len() + 1)?;
            for (name, ms) in names.iter().zip(spans) {
                crate::clock::add(&mut self.passes, name, ms);
            }
        }
        self.spans(self.stamps, self.n as usize)
    }
    fn spans(&self, pool: vk::QueryPool, count: usize) -> Result<Vec<f64>> {
        let mut stamps = vec![0u64; count];
        unsafe {
            self.g.dev.get_query_pool_results(
                pool,
                0,
                &mut stamps,
                vk::QueryResultFlags::TYPE_64 | vk::QueryResultFlags::WAIT,
            )?;
        }
        let mask = u64::MAX >> (64 - self.g.bits);
        Ok(stamps
            .windows(2)
            .map(|t| (t[1].wrapping_sub(t[0]) & mask) as f64 * self.g.timestamp_ns / 1.0e6)
            .collect())
    }
    /// Copy what the shaders of this batch have written to where the processor
    /// can read it once the batch is done.
    pub fn bring_back(&self, copy: impl FnOnce(vk::CommandBuffer)) {
        self.barrier(
            vk::PipelineStageFlags::COMPUTE_SHADER,
            vk::PipelineStageFlags::TRANSFER,
            vk::AccessFlags::SHADER_WRITE,
            vk::AccessFlags::TRANSFER_READ,
        );
        copy(self.cmd);
        self.barrier(
            vk::PipelineStageFlags::TRANSFER,
            vk::PipelineStageFlags::HOST,
            vk::AccessFlags::TRANSFER_WRITE,
            vk::AccessFlags::HOST_READ,
        );
    }

    pub fn barrier(
        &self,
        src: vk::PipelineStageFlags,
        dst: vk::PipelineStageFlags,
        from: vk::AccessFlags,
        to: vk::AccessFlags,
    ) {
        let b = [vk::MemoryBarrier::default()
            .src_access_mask(from)
            .dst_access_mask(to)];
        // The path tracer shares its buffers with the compute passes.
        let with_rays = |stage: vk::PipelineStageFlags| {
            if self.g.rays.is_some() && stage.contains(vk::PipelineStageFlags::COMPUTE_SHADER) {
                stage | vk::PipelineStageFlags::RAY_TRACING_SHADER_KHR
            } else {
                stage
            }
        };
        let (src, dst) = (with_rays(src), with_rays(dst));
        unsafe {
            self.g.dev.cmd_pipeline_barrier(
                self.cmd,
                src,
                dst,
                vk::DependencyFlags::empty(),
                &b,
                &[],
                &[],
            )
        };
    }
}

#[test]
fn a_player_reads_in_plain_words_why_his_card_will_not_do() {
    let card = |name: &str, fits| (name.to_owned(), fits);
    let (new, old) = ("NVIDIA GeForce RTX 5090", "NVIDIA GeForce GTX 1060");
    let intel = card("Intel(R) UHD Graphics 770", false);
    assert!(judge(Ok(vec![intel.clone(), card(new, true)]), "").is_ok());
    assert!(judge(Ok(vec![card(new, true)]), "rtx 5090").is_ok());
    let told = |cards| judge(cards, "").unwrap_err().to_string();
    let other = told(Ok(vec![intel, card(old, false)]));
    assert!(other.contains("needs an NVIDIA GeForce RTX card"));
    assert!(other.contains("UHD Graphics 770, NVIDIA GeForce GTX 1060"));
    assert!(told(Ok(vec![card(new, false)])).contains("driver of the NVIDIA GeForce RTX 5090"));
    assert!(told(Err(anyhow!("vulkan-1.dll"))).contains("No graphics card"));
}

#[test]
#[ignore = "requires a Vulkan device"]
fn the_card_of_this_computer_will_do() -> Result<()> {
    let began = Instant::now();
    check("")?;
    println!("asked the cards for {:.1?}", began.elapsed());
    Gpu::new(None, false, "").map(|gpu| println!("{}", gpu.name))
}
