//! The device outlives all child handles. Offline work and tests wait on
//! each batch. The live window can process events while one batch runs.
use anyhow::{Context, Result, anyhow, ensure};
use ash::{
    ext::debug_utils,
    khr::{
        acceleration_structure as accel, deferred_host_operations, ray_query, surface, swapchain,
    },
    vk,
};
use std::{
    ffi::{CStr, c_void},
    rc::Rc,
    sync::atomic::{AtomicUsize, Ordering},
};
use winit::{
    raw_window_handle::{HasDisplayHandle, HasWindowHandle},
    window::Window,
};

static ERRORS: AtomicUsize = AtomicUsize::new(0);

/// Constant 0 selects a pass profile when present. Constant 1 subtracts the
/// omitted prefix of the material buffer in every shader using visibility.
/// Vulkan ignores specialization entries absent from a particular module.
pub(crate) fn shader_constants(values: &[u32; 2]) -> vk::SpecializationInfo<'_> {
    const ENTRIES: [vk::SpecializationMapEntry; 2] = [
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
    ];
    let start = usize::from(values[0] == u32::MAX);
    vk::SpecializationInfo::default()
        .map_entries(&ENTRIES[start..])
        .data(bytemuck::bytes_of(values))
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
    _entry: ash::Entry,
    raw: ash::Instance,
    debug: Option<(debug_utils::Instance, vk::DebugUtilsMessengerEXT)>,
    surface: Option<(surface::Instance, vk::SurfaceKHR)>,
}
impl Drop for Instance {
    fn drop(&mut self) {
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
    fn create(window: Option<&Window>, validate: bool) -> Result<Self> {
        unsafe {
            let entry = ash::Entry::load()?;
            let mut ext = Vec::new();
            if let Some(w) = window {
                ext.extend_from_slice(ash_window::enumerate_required_extensions(
                    w.display_handle()?.as_raw(),
                )?);
            }
            let mut layers = vec![];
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
                ext.push(debug_utils::NAME.as_ptr());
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
            let mut inst = Self {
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

pub struct Gpu {
    instance: Instance,
    physical: vk::PhysicalDevice,
    pub dev: ash::Device,
    pub accel: accel::Device,
    pub opacity: Option<OpacitySupport>,
    pub queue: vk::Queue,
    family: u32,
    pub graphics_queue: bool,
    pub sampler_anisotropy: f32,
    pub name: String,
    pub driver: u32,
    pub scratch_alignment: u64,
    pub max_storage: u64,
    pub timestamp_ns: f64,
    pub bits: u32,
    memory: vk::PhysicalDeviceMemoryProperties,
    budget_ext: bool,
    committed: std::cell::Cell<u64>,
    peak: std::cell::Cell<u64>,
}
impl Drop for Gpu {
    fn drop(&mut self) {
        unsafe {
            let _ = self.dev.device_wait_idle();
            self.dev.destroy_device(None);
        }
    }
}
impl Gpu {
    pub fn new(window: Option<&Window>, validate: bool, filter: &str) -> Result<Rc<Self>> {
        unsafe {
            let instance = Instance::create(window, validate)?;
            let inst = &instance.raw;
            let mut required = vec![accel::NAME, ray_query::NAME, deferred_host_operations::NAME];
            if window.is_some() {
                required.push(swapchain::NAME);
            }
            let mut suitable = vec![];
            for physical in inst.enumerate_physical_devices()? {
                let props = inst.get_physical_device_properties(physical);
                let name = props.device_name_as_c_str()?.to_string_lossy().to_string();
                if props.api_version < vk::API_VERSION_1_2
                    || !name.to_lowercase().contains(&filter.to_lowercase())
                {
                    continue;
                }
                let extensions = inst.enumerate_device_extension_properties(physical)?;
                let has = |e: &CStr| {
                    extensions
                        .iter()
                        .any(|x| x.extension_name_as_c_str() == Ok(e))
                };
                if !required.iter().all(|e| has(e)) {
                    continue;
                }
                let mut a = vk::PhysicalDeviceAccelerationStructureFeaturesKHR::default();
                let mut q = vk::PhysicalDeviceRayQueryFeaturesKHR::default();
                let mut b = vk::PhysicalDeviceBufferDeviceAddressFeatures::default();
                let mut features = vk::PhysicalDeviceFeatures2::default()
                    .push_next(&mut a)
                    .push_next(&mut q)
                    .push_next(&mut b);
                inst.get_physical_device_features2(physical, &mut features);
                if a.acceleration_structure == 0
                    || q.ray_query == 0
                    || b.buffer_device_address == 0
                    || props.limits.max_per_stage_descriptor_storage_buffers < 23
                    || props.limits.max_descriptor_set_storage_buffers < 23
                    || props.limits.max_per_stage_descriptor_storage_images < 5
                    || props.limits.max_descriptor_set_storage_images < 5
                {
                    continue;
                }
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
                    "No matching Vulkan 1.2 device with KHR ray queries, acceleration structures, BDA, 22 storage slots and timestamped compute queue",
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
            #[cfg(ngx)]
            let ngx_names = crate::dlss::extensions(false);
            #[cfg(ngx)]
            {
                let available = inst.enumerate_device_extension_properties(physical)?;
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
            let memory = inst.get_physical_device_memory_properties(physical);
            let mut a = vk::PhysicalDeviceAccelerationStructureFeaturesKHR::default()
                .acceleration_structure(true);
            let mut q = vk::PhysicalDeviceRayQueryFeaturesKHR::default().ray_query(true);
            let mut b = vk::PhysicalDeviceBufferDeviceAddressFeatures::default()
                .buffer_device_address(true);
            let queue_info = [vk::DeviceQueueCreateInfo::default()
                .queue_family_index(family)
                .queue_priorities(&[1.])];
            let exts = required.iter().map(|s| s.as_ptr()).collect::<Vec<_>>();
            let mut create = vk::DeviceCreateInfo::default()
                .queue_create_infos(&queue_info)
                .enabled_extension_names(&exts)
                .push_next(&mut a)
                .push_next(&mut q)
                .push_next(&mut b);
            let supported = inst.get_physical_device_features(physical);
            let anisotropic = supported.sampler_anisotropy == vk::TRUE;
            let features = vk::PhysicalDeviceFeatures::default().sampler_anisotropy(anisotropic);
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
            let mut enable_sync =
                vk::PhysicalDeviceSynchronization2Features::default().synchronization2(true);
            let mut enable_mic =
                vk::PhysicalDeviceOpacityMicromapFeaturesEXT::default().micromap(true);
            if limit > 0 {
                create = create
                    .push_next(&mut enable_sync)
                    .push_next(&mut enable_mic);
            }
            let dev = inst.create_device(physical, &create, None)?;
            let opacity = (limit > 0).then(|| OpacitySupport {
                loader: ash::ext::opacity_micromap::Device::new(inst, &dev),
                sync: ash::khr::synchronization2::Device::new(inst, &dev),
                max_level: limit,
            });
            let queue = dev.get_device_queue(family, 0);
            let accel = accel::Device::new(inst, &dev);
            eprintln!(
                "{} driver {} | timestamp {} ns | sync validation {}",
                name, props.driver_version, props.limits.timestamp_period, validate
            );
            Ok(Rc::new(Self {
                instance,
                physical,
                dev,
                accel,
                opacity,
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
                timestamp_ns: props.limits.timestamp_period as f64,
                bits,
                memory,
                budget_ext,
                committed: 0.into(),
                peak: 0.into(),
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
    pub(crate) fn ngx_parts(
        &self,
    ) -> (
        &ash::Entry,
        &ash::Instance,
        vk::PhysicalDevice,
        &vk::PhysicalDeviceMemoryProperties,
    ) {
        (
            &self.instance._entry,
            &self.instance.raw,
            self.physical,
            &self.memory,
        )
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
    pub fn memory_stats(&self) -> serde_json::Value {
        let mut heaps = vec![];
        if self.budget_ext {
            let mut budget = vk::PhysicalDeviceMemoryBudgetPropertiesEXT::default();
            let mut m = vk::PhysicalDeviceMemoryProperties2::default().push_next(&mut budget);
            unsafe {
                self.instance
                    .raw
                    .get_physical_device_memory_properties2(self.physical, &mut m)
            };
            for (i, h) in self.memory.memory_heaps_as_slice().iter().enumerate() {
                if h.flags.contains(vk::MemoryHeapFlags::DEVICE_LOCAL) {
                    heaps.push(serde_json::json!({"usage":budget.heap_usage[i],"budget":budget.heap_budget[i]}));
                }
            }
        }
        serde_json::json!({"buffer_bytes":self.committed.get(),"peak_buffer_bytes":self.peak.get(),"driver_device_local_bytes":heaps})
    }
}

pub type Usage = vk::BufferUsageFlags;
pub struct Buffer {
    pub gpu: Rc<Gpu>,
    pub raw: vk::Buffer,
    memory: vk::DeviceMemory,
    pub size: u64,
    allocated: u64,
    host: bool,
    device_local: bool,
}
impl Drop for Buffer {
    fn drop(&mut self) {
        unsafe {
            self.gpu.dev.destroy_buffer(self.raw, None);
            if self.memory != vk::DeviceMemory::null() {
                self.gpu.dev.free_memory(self.memory, None);
            }
            self.gpu
                .committed
                .set(self.gpu.committed.get() - self.allocated);
        }
    }
}
impl Buffer {
    pub fn new(g: &Rc<Gpu>, size: u64, usage: Usage, host: bool) -> Result<Self> {
        unsafe {
            ensure!(
                size > 0 && (!usage.contains(Usage::STORAGE_BUFFER) || size <= g.max_storage),
                "unsupported buffer size {size}"
            );
            let raw = g.dev.create_buffer(
                &vk::BufferCreateInfo::default()
                    .size(size)
                    .usage(usage)
                    .sharing_mode(vk::SharingMode::EXCLUSIVE),
                None,
            )?;
            let mut buf = Self {
                gpu: g.clone(),
                raw,
                memory: vk::DeviceMemory::null(),
                size,
                allocated: 0,
                host,
                device_local: false,
            };
            let req = g.dev.get_buffer_memory_requirements(raw);
            let wanted = if host {
                vk::MemoryPropertyFlags::HOST_VISIBLE | vk::MemoryPropertyFlags::HOST_COHERENT
            } else {
                vk::MemoryPropertyFlags::DEVICE_LOCAL
            };
            // Only small, directly mapped storage (transforms and instance
            // records) is both CPU-written and GPU read/write every frame.
            // Prefer the graphics heap for those when a mapped window exists.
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
            let preferred = if host && usage.contains(Usage::STORAGE_BUFFER) && size <= 16 << 20 {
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
            buf.memory = g.dev.allocate_memory(&info, None)?;
            buf.allocated = req.size;
            g.committed.set(g.committed.get() + req.size);
            g.peak.set(g.peak.get().max(g.committed.get()));
            g.dev.bind_buffer_memory(raw, buf.memory, 0)?;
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
    pub fn write<T: bytemuck::Pod>(&self, data: &[T]) -> Result<()> {
        self.write_pair(data, &[])
    }

    /// Stage an optional suffix in the same mapping, without making a
    /// temporary copy of a large texture atlas.
    pub fn write_pair<T: bytemuck::Pod>(&self, data: &[T], tail: &[T]) -> Result<()> {
        ensure!(
            size_of_val(data).checked_add(size_of_val(tail)) == Some(self.size as usize),
            "host write size"
        );
        self.write_start(data, tail)
    }
    /// Update CPU-owned rows only. A GPU-owned suffix must survive an
    /// unrelated rigid pose change (including the last frame of a swing).
    pub fn write_prefix<T: bytemuck::Pod>(&self, data: &[T]) -> Result<()> {
        self.write_start(data, &[])
    }
    fn write_start<T: bytemuck::Pod>(&self, data: &[T], tail: &[T]) -> Result<()> {
        let bytes = bytemuck::cast_slice::<T, u8>(data);
        let end = bytemuck::cast_slice::<T, u8>(tail);
        ensure!(
            self.host
                && bytes
                    .len()
                    .checked_add(end.len())
                    .is_some_and(|n| n <= self.size as usize),
            "host write size"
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

pub struct Queue {
    g: Rc<Gpu>,
    pool: vk::CommandPool,
    pub cmd: vk::CommandBuffer,
    fence: vk::Fence,
    stamps: vk::QueryPool,
    n: u32,
    defer_presentation: bool,
    pending: bool,
    /// CPU times for the most recently completed batch, excluding readback.
    pub submit_ms: f64,
    pub wait_ms: f64,
}
impl Drop for Queue {
    fn drop(&mut self) {
        unsafe {
            let d = &self.g.dev;
            let _ = d.device_wait_idle();
            d.destroy_query_pool(self.stamps, None);
            d.destroy_fence(self.fence, None);
            d.destroy_command_pool(self.pool, None);
        }
    }
}

impl Queue {
    pub fn new(g: &Rc<Gpu>) -> Result<Self> {
        unsafe {
            let pool = g.dev.create_command_pool(
                &vk::CommandPoolCreateInfo::default().queue_family_index(g.family),
                None,
            )?;
            let mut q = Self {
                g: g.clone(),
                pool,
                cmd: vk::CommandBuffer::null(),
                fence: vk::Fence::null(),
                stamps: vk::QueryPool::null(),
                n: 0,
                defer_presentation: false,
                pending: false,
                submit_ms: 0.,
                wait_ms: 0.,
            };
            q.cmd = g.dev.allocate_command_buffers(
                &vk::CommandBufferAllocateInfo::default()
                    .command_pool(pool)
                    .command_buffer_count(1),
            )?[0];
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
    pub fn begin(&mut self) -> Result<vk::CommandBuffer> {
        ensure!(!self.pending, "previous presentation still owns this queue");
        unsafe {
            self.g
                .dev
                .reset_command_pool(self.pool, vk::CommandPoolResetFlags::empty())?;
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
            Ok(self.cmd)
        }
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
    /// touched again. Blocking is reserved for shutdown. The timestamps are
    /// read after the fence, before the next command resets the query pool.
    pub fn retire_present(&mut self, block: bool) -> Result<Option<f64>> {
        ensure!(self.pending, "no queued presentation to retire");
        let ready = unsafe {
            if block {
                self.g
                    .dev
                    .wait_for_fences(&[self.fence], true, u64::MAX)
                    .map(|()| true)
            } else {
                self.g.dev.get_fence_status(self.fence)
            }
        };
        if matches!(ready, Err(vk::Result::ERROR_DEVICE_LOST)) {
            // A lost device cannot yield a usable frame or valid timestamps.
            // Do not retry this fence when the window is torn down.
            self.pending = false;
        }
        if !ready? {
            return Ok(None);
        }
        self.pending = false;
        Ok(Some(self.timestamps()?.iter().sum()))
    }
    pub fn finish(&mut self, present: Option<(vk::Semaphore, vk::Semaphore)>) -> Result<Vec<f64>> {
        unsafe {
            let d = &self.g.dev;
            d.end_command_buffer(self.cmd)?;
            let commands = [self.cmd];
            let mut info = vk::SubmitInfo::default().command_buffers(&commands);
            let (wait, signal);
            if let Some((a, b)) = present {
                wait = [a];
                signal = [b];
                info = info
                    .wait_semaphores(&wait)
                    .signal_semaphores(&signal)
                    .wait_dst_stage_mask(&[vk::PipelineStageFlags::TRANSFER]);
            }
            d.reset_fences(&[self.fence])?;
            let submit = std::time::Instant::now();
            d.queue_submit(self.g.queue, &[info], self.fence)?;
            let wait = std::time::Instant::now();
            self.submit_ms = (wait - submit).as_secs_f64() * 1e3;
            if self.defer_presentation && present.is_some() {
                self.pending = true;
                self.wait_ms = 0.;
                return Ok(Vec::new());
            }
            d.wait_for_fences(&[self.fence], true, u64::MAX)?;
            self.wait_ms = wait.elapsed().as_secs_f64() * 1e3;
        }
        self.timestamps()
    }
    fn timestamps(&self) -> Result<Vec<f64>> {
        unsafe {
            let mut stamps = vec![0u64; self.n as usize];
            self.g.dev.get_query_pool_results(
                self.stamps,
                0,
                &mut stamps,
                vk::QueryResultFlags::TYPE_64 | vk::QueryResultFlags::WAIT,
            )?;
            let mask = u64::MAX >> (64 - self.g.bits);
            Ok(stamps
                .windows(2)
                .map(|t| (t[1].wrapping_sub(t[0]) & mask) as f64 * self.g.timestamp_ns / 1.0e6)
                .collect())
        }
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
