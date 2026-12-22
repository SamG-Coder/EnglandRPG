//! Linear swept spheres, a hair as a chain of round segments. The Vulkan
//! bindings do not know them yet. The layouts below follow revision 1 of
//! VK_NV_ray_tracing_linear_swept_spheres.
use ash::vk;
use std::ffi::{CStr, c_void};

pub(crate) const NAME: &CStr = c"VK_NV_ray_tracing_linear_swept_spheres";
const GEOMETRY: vk::GeometryTypeKHR = vk::GeometryTypeKHR::from_raw(1_000_429_005);
/// Segment `i` runs from point `index[i]` to the one after it. Segments
/// whose numbers follow each other form a chain and share their round ends.
const SUCCESSIVE: i32 = 1;
const CHAINED: i32 = 1;

#[repr(C)]
pub(crate) struct Features {
    s_type: vk::StructureType,
    p_next: *mut c_void,
    spheres: vk::Bool32,
    pub linear: vk::Bool32,
}
unsafe impl vk::ExtendsPhysicalDeviceFeatures2 for Features {}
unsafe impl vk::ExtendsDeviceCreateInfo for Features {}

impl Features {
    pub fn new(linear: bool) -> Self {
        Self {
            s_type: vk::StructureType::from_raw(1_000_429_008),
            p_next: std::ptr::null_mut(),
            spheres: vk::FALSE,
            linear: linear.into(),
        }
    }
}

/// Points with their radius in the fourth word, and the segments between.
#[repr(C)]
#[derive(Clone, Copy)]
pub(crate) struct Chains {
    s_type: vk::StructureType,
    p_next: *const c_void,
    vertex_format: vk::Format,
    vertex_data: vk::DeviceOrHostAddressConstKHR,
    vertex_stride: vk::DeviceSize,
    radius_format: vk::Format,
    radius_data: vk::DeviceOrHostAddressConstKHR,
    radius_stride: vk::DeviceSize,
    index_type: vk::IndexType,
    index_data: vk::DeviceOrHostAddressConstKHR,
    index_stride: vk::DeviceSize,
    indexing: i32,
    end_caps: i32,
}

impl Chains {
    pub fn new(points: u64, segments: u64) -> Self {
        let at = |device_address| vk::DeviceOrHostAddressConstKHR { device_address };
        Self {
            s_type: vk::StructureType::from_raw(1_000_429_009),
            p_next: std::ptr::null(),
            vertex_format: vk::Format::R32G32B32_SFLOAT,
            vertex_data: at(points),
            vertex_stride: 16,
            radius_format: vk::Format::R32_SFLOAT,
            radius_data: at(points + 12),
            radius_stride: 16,
            index_type: vk::IndexType::UINT32,
            index_data: at(segments),
            index_stride: 4,
            indexing: SUCCESSIVE,
            end_caps: CHAINED,
        }
    }

    /// The build reads this record through the pointer, so it must outlive
    /// the call that gets the geometry.
    pub fn geometry(&self) -> vk::AccelerationStructureGeometryKHR<'_> {
        let mut geometry = vk::AccelerationStructureGeometryKHR::default()
            .geometry_type(GEOMETRY)
            .flags(vk::GeometryFlagsKHR::OPAQUE);
        geometry.p_next = std::ptr::from_ref(self).cast();
        geometry
    }
}
