//! One BLAS for the controlled static fixture, identity instance in a TLAS.
//! All vertices use world metres. The temporary build buffers live to the fence.
use crate::{
    gpu::{Buffer, Gpu, Queue, Usage},
    scene::{Scene, Vertex},
};
use anyhow::Result;
use ash::vk::{self, AccessFlags as Access, PipelineStageFlags as Stage};
use std::rc::Rc;

struct Structure {
    raw: vk::AccelerationStructureKHR,
    backing: Buffer,
}
impl Drop for Structure {
    fn drop(&mut self) {
        unsafe {
            self.backing
                .gpu
                .accel
                .destroy_acceleration_structure(self.raw, None)
        }
    }
}

fn build(
    g: &Rc<Gpu>,
    cmd: vk::CommandBuffer,
    kind: vk::AccelerationStructureTypeKHR,
    geo: vk::AccelerationStructureGeometryKHR<'_>,
    count: u32,
) -> Result<(Structure, Buffer, u64)> {
    let geometries = [geo];
    let mut info = vk::AccelerationStructureBuildGeometryInfoKHR::default()
        .ty(kind)
        .mode(vk::BuildAccelerationStructureModeKHR::BUILD)
        .flags(vk::BuildAccelerationStructureFlagsKHR::PREFER_FAST_TRACE)
        .geometries(&geometries);
    let mut size = vk::AccelerationStructureBuildSizesInfoKHR::default();
    unsafe {
        g.accel.get_acceleration_structure_build_sizes(
            vk::AccelerationStructureBuildTypeKHR::DEVICE,
            &info,
            &[count],
            &mut size,
        )
    };
    let backing = Buffer::new(
        g,
        size.acceleration_structure_size,
        Usage::ACCELERATION_STRUCTURE_STORAGE_KHR | Usage::SHADER_DEVICE_ADDRESS,
        false,
    )?;
    let ci = vk::AccelerationStructureCreateInfoKHR::default()
        .ty(kind)
        .buffer(backing.raw)
        .size(size.acceleration_structure_size);
    let raw = unsafe { g.accel.create_acceleration_structure(&ci, None)? };
    let object = Structure { raw, backing };
    let scratch = Buffer::new(
        g,
        size.build_scratch_size + g.scratch_alignment,
        Usage::STORAGE_BUFFER | Usage::SHADER_DEVICE_ADDRESS,
        false,
    )?;
    let address = scratch.address().next_multiple_of(g.scratch_alignment);
    info = info
        .dst_acceleration_structure(raw)
        .scratch_data(vk::DeviceOrHostAddressKHR {
            device_address: address,
        });
    let r = [vk::AccelerationStructureBuildRangeInfoKHR::default().primitive_count(count)];
    unsafe {
        g.accel
            .cmd_build_acceleration_structures(cmd, &[info], &[&r])
    };
    Ok((object, scratch, size.acceleration_structure_size))
}

pub struct World {
    top: Structure,
    _bottom: Structure,
    pub vertices: Buffer,
    pub indices: Buffer,
    pub maps: Buffer,
    pub report: serde_json::Value,
}
impl World {
    pub fn tlas(&self) -> vk::AccelerationStructureKHR {
        self.top.raw
    }
    pub fn upload(g: &Rc<Gpu>, q: &mut Queue, s: &Scene) -> Result<Self> {
        let cmd = q.begin()?;
        let input =
            Usage::SHADER_DEVICE_ADDRESS | Usage::ACCELERATION_STRUCTURE_BUILD_INPUT_READ_ONLY_KHR;
        let mut staging = Vec::new();
        let mut upload = |bytes: &[u8], extra: Usage| -> Result<Buffer> {
            let src = Buffer::new(g, bytes.len() as u64, Usage::TRANSFER_SRC, true)?;
            src.write(bytes)?;
            let out = Buffer::new(
                g,
                bytes.len() as u64,
                Usage::STORAGE_BUFFER | Usage::TRANSFER_DST | extra,
                false,
            )?;
            src.copy_to(cmd, &out);
            staging.push(src);
            Ok(out)
        };
        let vertices = upload(bytemuck::cast_slice(&s.vertices), input)?;
        let indices = upload(bytemuck::cast_slice(&s.indices), input)?;
        let maps = upload(bytemuck::cast_slice(&s.maps), Usage::empty())?;
        let stage = Stage::ACCELERATION_STRUCTURE_BUILD_KHR;
        q.barrier(
            Stage::TRANSFER,
            stage | Stage::COMPUTE_SHADER,
            Access::TRANSFER_WRITE,
            Access::SHADER_READ,
        );
        q.stamp();
        let tris = vk::AccelerationStructureGeometryTrianglesDataKHR::default()
            .vertex_format(vk::Format::R32G32B32_SFLOAT)
            .vertex_data(vk::DeviceOrHostAddressConstKHR {
                device_address: vertices.address(),
            })
            .vertex_stride(size_of::<Vertex>() as u64)
            .max_vertex((s.vertices.len() - 1) as u32)
            .index_type(vk::IndexType::UINT32)
            .index_data(vk::DeviceOrHostAddressConstKHR {
                device_address: indices.address(),
            });
        let flags = if s.maps.len() == 1 {
            vk::GeometryFlagsKHR::OPAQUE
        } else {
            vk::GeometryFlagsKHR::empty()
        };
        let geo = vk::AccelerationStructureGeometryKHR::default()
            .geometry_type(vk::GeometryTypeKHR::TRIANGLES)
            .flags(flags)
            .geometry(vk::AccelerationStructureGeometryDataKHR { triangles: tris });
        let (bottom, _bs, blas_bytes) = build(
            g,
            cmd,
            vk::AccelerationStructureTypeKHR::BOTTOM_LEVEL,
            geo,
            (s.indices.len() / 3) as u32,
        )?;
        q.barrier(
            stage,
            stage,
            Access::ACCELERATION_STRUCTURE_WRITE_KHR,
            Access::ACCELERATION_STRUCTURE_READ_KHR,
        );
        q.stamp();
        let addr = unsafe {
            g.accel.get_acceleration_structure_device_address(
                &vk::AccelerationStructureDeviceAddressInfoKHR::default()
                    .acceleration_structure(bottom.raw),
            )
        };
        let instance = vk::AccelerationStructureInstanceKHR {
            transform: vk::TransformMatrixKHR {
                matrix: [1., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1., 0.],
            },
            instance_custom_index_and_mask: vk::Packed24_8::new(0, 0xff),
            instance_shader_binding_table_record_offset_and_flags: vk::Packed24_8::new(0, 0),
            acceleration_structure_reference: vk::AccelerationStructureReferenceKHR {
                device_handle: addr,
            },
        };
        // VkAccelerationStructureInstanceKHR is 48 + 4 + 4 + 8 initialized bytes.
        const _: () = assert!(size_of::<vk::AccelerationStructureInstanceKHR>() == 64);
        let raw =
            unsafe { std::slice::from_raw_parts(std::ptr::from_ref(&instance).cast::<u8>(), 64) };
        let instances = Buffer::new(g, 64, input, true)?;
        instances.write(raw)?;
        let ins = vk::AccelerationStructureGeometryInstancesDataKHR::default().data(
            vk::DeviceOrHostAddressConstKHR {
                device_address: instances.address(),
            },
        );
        let geo = vk::AccelerationStructureGeometryKHR::default()
            .geometry_type(vk::GeometryTypeKHR::INSTANCES)
            .geometry(vk::AccelerationStructureGeometryDataKHR { instances: ins });
        let (top, _ts, tlas_bytes) =
            build(g, cmd, vk::AccelerationStructureTypeKHR::TOP_LEVEL, geo, 1)?;
        q.barrier(
            stage,
            Stage::COMPUTE_SHADER,
            Access::ACCELERATION_STRUCTURE_WRITE_KHR,
            Access::ACCELERATION_STRUCTURE_READ_KHR,
        );
        q.stamp();
        let t = q.finish(None)?;
        let report = serde_json::json!({"upload_ms":t[0],"blas_ms":t[1],"tlas_ms":t[2],"blas_bytes":blas_bytes,
            "tlas_bytes":tlas_bytes,"triangles":s.indices.len()/3,"vertices":s.vertices.len()});
        Ok(Self {
            top,
            _bottom: bottom,
            vertices,
            indices,
            maps,
            report,
        })
    }
}
