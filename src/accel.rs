//! A persistent BLAS per part. Rigid poses edit only TLAS instances.
//! Wind changes only the foliage BLASes and the TLAS bounds. The renderer
//! owns submission and retires the previous frame before recording again.
mod articulate;
mod deform;
#[cfg(test)]
mod item_cost;
mod kernel;
mod mask;
mod meadow;
mod mesh_inputs;
mod opacity;
mod opened;

use crate::{
    gpu::{Buffer, Gpu, Queue, Usage},
    motion::{Kind, Part},
    scene::{Scene, Vertex},
};
use anyhow::{Context, Result, ensure};
pub(crate) use articulate::{
    AROUND, Arm, Binding, EXTRA, Edit, Follow, Girth, Opened, Runs, Stiff,
};
use ash::vk::{
    self, AccelerationStructureTypeKHR as Level, AccessFlags as Access,
    BuildAccelerationStructureFlagsKHR as Flags, BuildAccelerationStructureModeKHR as Mode,
    PipelineStageFlags as Stage,
};
use bytemuck::{Pod, Zeroable};
use deform::Deformer;
use glam::{Mat3, Mat4, Vec4};
use mesh_inputs::MeshInputs;
pub(crate) use mesh_inputs::STREAM_BLOCK_VERTICES;
use std::rc::Rc;

const BUILD: Stage = Stage::ACCELERATION_STRUCTURE_BUILD_KHR;
const COMPUTE: Stage = Stage::COMPUTE_SHADER;
const AS_READ: Access = Access::ACCELERATION_STRUCTURE_READ_KHR;
const AS_WRITE: Access = Access::ACCELERATION_STRUCTURE_WRITE_KHR;

fn triangles<'a>(scene: &'a Scene, part: &Part) -> &'a [u32] {
    &scene.indices[part.first as usize * 3..(part.first + part.count) as usize * 3]
}

struct Staging<'a> {
    g: &'a Rc<Gpu>,
    cmd: vk::CommandBuffer,
    uploads: Vec<Buffer>,
}

impl Staging<'_> {
    fn upload<T: Pod>(&mut self, data: &[T], extra: Usage) -> Result<Buffer> {
        self.upload_pair(data, &[], extra)
    }

    fn upload_pair<T: Pod>(&mut self, data: &[T], tail: &[T], extra: Usage) -> Result<Buffer> {
        let size = (size_of_val(data) + size_of_val(tail)) as u64;
        let src = Buffer::new(self.g, size, Usage::TRANSFER_SRC, true)?;
        src.write_pair(data, tail)?;
        let dst = Buffer::new(
            self.g,
            size,
            Usage::STORAGE_BUFFER | Usage::TRANSFER_DST | extra,
            false,
        )?;
        src.copy_to(self.cmd, &dst);
        self.uploads.push(src);
        Ok(dst)
    }
}

// The optional attachment borrows its owning Map for one call only.
struct Geometry {
    raw: vk::AccelerationStructureGeometryKHR<'static>,
    mask: Option<opacity::Map>,
}
impl Geometry {
    fn with_attachment<'a>(
        &'a self,
        chain: &'a mut vk::AccelerationStructureTrianglesOpacityMicromapEXT<'a>,
    ) -> vk::AccelerationStructureGeometryKHR<'a> {
        let mut geometry: vk::AccelerationStructureGeometryKHR<'a> = self.raw;
        if let Some(m) = &self.mask {
            debug_assert_eq!(geometry.geometry_type, vk::GeometryTypeKHR::TRIANGLES);
            *chain = m.attach();
            let input = unsafe { geometry.geometry.triangles };
            geometry.geometry = vk::AccelerationStructureGeometryDataKHR {
                triangles: input.push_next(chain),
            };
        }
        geometry
    }
}
struct Structure {
    raw: vk::AccelerationStructureKHR,
    backing: Buffer,
    geometry: Geometry,
    count: u32,
    level: Level,
    flags: Flags,
    bytes: u64,
    scratch_offset: u64,
    scratch_bytes: u64,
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

impl Structure {
    fn new(
        g: &Rc<Gpu>,
        level: Level,
        geometry: Geometry,
        count: u32,
        updatable: bool,
        scratch_cursor: &mut u64,
    ) -> Result<Self> {
        let mut flags = Flags::PREFER_FAST_TRACE;
        if updatable {
            flags |= Flags::ALLOW_UPDATE;
        }
        let mut attachment = vk::AccelerationStructureTrianglesOpacityMicromapEXT::default();
        let geo = geometry.with_attachment(&mut attachment);
        let info = vk::AccelerationStructureBuildGeometryInfoKHR::default()
            .ty(level)
            .flags(flags)
            .geometries(std::slice::from_ref(&geo));
        let mut size = vk::AccelerationStructureBuildSizesInfoKHR::default();
        unsafe {
            g.accel.get_acceleration_structure_build_sizes(
                vk::AccelerationStructureBuildTypeKHR::DEVICE,
                &info,
                &[count],
                &mut size,
            )
        };
        let bytes = size.acceleration_structure_size;
        let backing = Buffer::new(
            g,
            bytes,
            Usage::ACCELERATION_STRUCTURE_STORAGE_KHR | Usage::SHADER_DEVICE_ADDRESS,
            false,
        )?;
        let ci = vk::AccelerationStructureCreateInfoKHR::default()
            .ty(level)
            .buffer(backing.raw)
            .size(bytes);
        let raw = unsafe { g.accel.create_acceleration_structure(&ci, None)? };
        let scratch_offset = *scratch_cursor;
        let required = size.build_scratch_size.max(size.update_scratch_size);
        let scratch_bytes = required.next_multiple_of(g.scratch_alignment);
        *scratch_cursor += scratch_bytes;
        Ok(Self {
            raw,
            backing,
            geometry,
            count,
            level,
            flags,
            bytes,
            scratch_offset,
            scratch_bytes,
        })
    }

    fn address(&self) -> u64 {
        unsafe {
            self.backing
                .gpu
                .accel
                .get_acceleration_structure_device_address(
                    &vk::AccelerationStructureDeviceAddressInfoKHR::default()
                        .acceleration_structure(self.raw),
                )
        }
    }

    fn record(&self, cmd: vk::CommandBuffer, scratch: u64, mode: Mode) {
        let mut attachment = vk::AccelerationStructureTrianglesOpacityMicromapEXT::default();
        let geo = self.geometry.with_attachment(&mut attachment);
        let mut info = vk::AccelerationStructureBuildGeometryInfoKHR::default()
            .ty(self.level)
            .mode(mode)
            .flags(self.flags)
            .geometries(std::slice::from_ref(&geo))
            .dst_acceleration_structure(self.raw)
            .scratch_data(vk::DeviceOrHostAddressKHR {
                device_address: scratch + self.scratch_offset,
            });
        if mode == Mode::UPDATE {
            debug_assert!(self.flags.contains(Flags::ALLOW_UPDATE));
            info = info.src_acceleration_structure(self.raw);
        }
        let range =
            [vk::AccelerationStructureBuildRangeInfoKHR::default().primitive_count(self.count)];
        unsafe {
            self.backing
                .gpu
                .accel
                .cmd_build_acceleration_structures(cmd, &[info], &[&range])
        }
    }
}

struct Scratch {
    _allocation: Buffer,
    address: u64,
}

impl Scratch {
    fn new(g: &Rc<Gpu>, bytes: u64) -> Result<Self> {
        // Both the base address and every subrange must be aligned.
        let buffer = Buffer::new(
            g,
            bytes + g.scratch_alignment,
            Usage::STORAGE_BUFFER | Usage::SHADER_DEVICE_ADDRESS,
            false,
        )?;
        let address = buffer.address().next_multiple_of(g.scratch_alignment);
        Ok(Self {
            _allocation: buffer,
            address,
        })
    }
}

// VkAccelerationStructureInstanceKHR encoded explicitly, avoiding a cast
// through an uninitialised union. The custom index is the triangle base,
// while gl_InstanceID is the part slot and indexes current and old poses.
#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct Instance {
    rows: [[f32; 4]; 3],
    triangle_and_mask: u32,
    sbt_and_flags: u32,
    blas: u64,
}
const _: () = assert!(size_of::<Instance>() == size_of::<vk::AccelerationStructureInstanceKHR>());

fn rows(m: Mat4) -> [[f32; 4]; 3] {
    [
        m.row(0).to_array(),
        m.row(1).to_array(),
        m.row(2).to_array(),
    ]
}

fn rigid(m: Mat4) -> bool {
    let r = Mat3::from_mat4(m);
    m.is_finite()
        && m.row(3) == Vec4::W
        && r.determinant() > 0.
        && (r.transpose() * r).abs_diff_eq(Mat3::IDENTITY, 1e-4)
}

fn bottom_geometry(
    mesh: &MeshInputs,
    s: &Scene,
    part: usize,
) -> vk::AccelerationStructureGeometryKHR<'static> {
    let p = &s.parts[part];
    let tris = mesh.triangles(part, p);
    // Avoid visiting every bark triangle in the alpha candidate loop.
    let cutout = s.maps.len() > 1
        && triangles(s, p).iter().any(|&id| {
            let uv = s.vertices[id as usize].uv;
            uv.z >= 0. && uv.w > 0. && uv.w <= 1.
        });
    let flags = if cutout {
        vk::GeometryFlagsKHR::empty()
    } else {
        vk::GeometryFlagsKHR::OPAQUE
    };
    vk::AccelerationStructureGeometryKHR::default()
        .geometry_type(vk::GeometryTypeKHR::TRIANGLES)
        .flags(flags)
        .geometry(vk::AccelerationStructureGeometryDataKHR { triangles: tris })
}

#[derive(Default)]
pub struct UploadOptions {
    /// Immutable source vertices managed by the renderer's device cache.
    /// Zero keeps the original single-slab layout.
    pub stream_prefix: u32,
    pub micromap: u32,
    pub coverage: bool,
    /// Only temporal rendering samples the filtered ground and surface maps.
    pub filtered_maps: bool,
    /// Leading material words replaced by the renderer's ground images.
    pub map_bias: u32,
}

pub struct World {
    top: Structure,
    bottom: Vec<Structure>,
    scratch: Scratch,
    pub instances: Buffer,
    pub meadow: Buffer,
    stems: Vec<meadow::Stem>,
    poses: Vec<Instance>,
    kinds: Vec<Kind>,
    deform: Option<Deformer>,
    skin: Vec<articulate::Skinner>,
    owners: Vec<usize>,
    history: Option<deform::History>,
    // Wind BLASes keep device addresses into this rebased index array.
    wind_indices: Option<Buffer>,
    layout: opened::Layout,
    openings: opened::Openings,
    pub vertices: Buffer,
    pub indices: Buffer,
    pub maps: Buffer,
    /// Virtual address of the first material word uploaded to the buffer.
    pub map_bias: u32,
    /// Zero reads source records, -1 uses filtered images and -2 forces
    /// their raw base level for tests. Positive values point to software mips.
    pub ground_source: f32,
    pub surface_tail: f32,
    pub prefix_offsets: Vec<u32>,
    pub report: serde_json::Value,
    /// Commands actually recorded at this pose, excluding the initial build.
    pub updates: [u32; 2],
}

impl World {
    pub fn stem_slots(&self) -> impl ExactSizeIterator<Item = usize> + '_ {
        self.stems.iter().map(meadow::Stem::slot)
    }

    pub fn stem_count(&self) -> u32 {
        self.stems.len() as u32
    }

    /// Compare the actual motion records and TLAS inputs, including
    /// the GPU-owned suffix. No BLAS or instance metadata may change.
    pub fn check_instances(
        &self,
        stage: &str,
        current: &crate::motion::Pose,
        previous: &crate::motion::Pose,
        pairs: impl ExactSizeIterator<Item = ([Mat4; 2], [Mat4; 2])>,
    ) -> Result<()> {
        let instances = self.instances.read::<Instance>()?;
        ensure!(
            current.transforms.len() == self.kinds.len()
                && instances.len() == self.poses.len()
                && pairs.len() == self.poses.len()
                && instances
                    .iter()
                    .zip(&current.transforms)
                    .all(|(instance, m)| instance.rows == rows(*m)),
            "{stage} wrong TLAS input"
        );
        let mut stems = self.stems.iter().peekable();
        for (slot, ((instance, bind), (live, cpu))) in
            instances.iter().zip(&self.poses).zip(pairs).enumerate()
        {
            ensure!(
                instance.blas == bind.blas
                    && instance.triangle_and_mask == bind.triangle_and_mask
                    && instance.sbt_and_flags == bind.sbt_and_flags
                    && instance.rows == rows(live[0]),
                "{stage} mismatched ray input at {slot}"
            );
            if let Some(stem) = stems.next_if(|v| v.slot() == slot) {
                ensure!(
                    stem.accepts(cpu[0], live[0], current.wind)
                        && stem.accepts(cpu[1], live[1], previous.wind),
                    "{stage} displaced planting at {slot}"
                );
            } else {
                ensure!(
                    live == cpu && instance.rows == bind.rows,
                    "{stage} wrong transform at {slot}"
                );
            }
        }
        ensure!(stems.next().is_none(), "{stage} incomplete planting");
        ensure!(
            self.deform
                .as_ref()
                .is_none_or(|d| !d.changed([current.wind, previous.wind])),
            "{stage} wrong wind pair"
        );
        Ok(())
    }

    pub fn tlas(&self) -> vk::AccelerationStructureKHR {
        self.top.raw
    }

    /// Global vertex corresponding to previous_positions()[0]. The live
    /// vertex buffer can start earlier, even when streaming is disabled.
    pub fn previous_base(&self) -> u32 {
        self.history.as_ref().map_or(0, |d| d.previous_base)
    }

    /// Previous local positions by global ID minus previous_base, for foliage and skinned surfaces.
    /// A non-deforming scene binds the vertex buffer as an unused valid slot.
    pub fn previous_positions(&self) -> &Buffer {
        self.history
            .as_ref()
            .map_or(&self.vertices, |d| &d.previous)
    }

    pub fn upload(g: &Rc<Gpu>, q: &mut Queue, s: &Scene, options: UploadOptions) -> Result<Self> {
        let cmd = q.begin()?;
        let input =
            Usage::SHADER_DEVICE_ADDRESS | Usage::ACCELERATION_STRUCTURE_BUILD_INPUT_READ_ONLY_KHR;
        let mut stage = Staging {
            g,
            cmd,
            uploads: Vec::new(),
        };
        let mesh = MeshInputs::upload(&mut stage, s, options.stream_prefix)?;
        let (prefix_offsets, mut tables) = mask::prefixes(s, options.coverage)?;
        let prefix_bytes = size_of_val(tables.as_slice());
        let map_bias = options.map_bias;
        let ground_source = if map_bias != 0 {
            ensure!(
                options.filtered_maps
                    && map_bias.is_multiple_of(16)
                    && (map_bias as usize) < s.maps.len(),
                "invalid ground image prefix"
            );
            -1.
        } else if options.filtered_maps
            && s.paired_ground()
            && crate::scene::ground_mips::fits(s.maps.len(), tables.len())
        {
            let at = crate::scene::ground_mips::append(&s.maps, 0, &mut tables)?;
            crate::scene::map_address(at)?
        } else {
            0.
        };
        let ground_bytes = size_of_val(tables.as_slice()) - prefix_bytes;
        let (surface_tail, filtered_surfaces, surface_bytes) = if options.filtered_maps {
            let surface = crate::scene::surface_table::append(s, &mut tables, map_bias as usize)?;
            crate::load_mark("filtered surface maps");
            surface
        } else {
            (0., 0, 0)
        };
        // Keep CPU, vertex-cache and table addresses in the original space.
        // All GPU reads subtract the same specialization constant.
        let maps = stage.upload_pair(&s.maps[map_bias as usize..], &tables, Usage::empty())?;
        drop(tables);
        let stems = meadow::stems(s);
        let empty = [meadow::Stem::zeroed()];
        let meadow = stage.upload(
            if stems.is_empty() { &empty } else { &stems[..] },
            Usage::empty(),
        )?;
        let (deform, history) =
            Deformer::upload(g, &mut stage, s, &mesh.vertices, options.stream_prefix)?;
        let skin = s
            .actors
            .iter()
            .map(|a| {
                articulate::Skinner::upload(
                    g,
                    &mut stage,
                    s,
                    a,
                    &mesh.vertices,
                    history.as_ref().unwrap(),
                    options.stream_prefix,
                )
            })
            .collect::<Result<Vec<_>>>()?;
        let owners = s.parts.iter().map(|p| p.actor).collect();
        crate::load_mark("scene staging and wind");
        q.barrier(
            Stage::TRANSFER,
            BUILD | COMPUTE,
            Access::TRANSFER_WRITE,
            Access::SHADER_READ | Access::SHADER_WRITE,
        );
        if let Some(d) = &deform {
            d.initial(cmd);
            q.barrier(
                COMPUTE,
                BUILD | COMPUTE,
                Access::SHADER_WRITE,
                Access::SHADER_READ,
            );
        }
        q.stamp();

        // Immutable BLAS scratch is needed only during upload. Dynamic BLASes
        // use disjoint offsets, then the TLAS reuses the same arena after a barrier.
        let mut once_bytes = 0;
        let mut wind_bytes = 0;
        let mut top_bytes = 0;
        let mut bottom = Vec::with_capacity(s.parts.len());
        let mut poses = Vec::with_capacity(s.parts.len());
        for (index, part) in s.parts.iter().enumerate() {
            if part.spare {
                poses.push(Instance {
                    rows: rows(part.placement),
                    triangle_and_mask: part.first.min(0x00ff_ffff),
                    sbt_and_flags: 0,
                    blas: 0,
                });
                continue;
            }
            ensure!(bottom.len() == index, "spare parts belong at the end");
            let moves = part.kind.deforms();
            ensure!(
                rigid(part.placement)
                    && (moves || part.kind == Kind::Head || part.placement == Mat4::IDENTITY),
                "invalid bind placement for {}",
                part.name
            );
            let b = Structure::new(
                g,
                Level::BOTTOM_LEVEL,
                Geometry {
                    raw: bottom_geometry(&mesh, s, index),
                    mask: opacity::Map::build(&mut stage, s, part, options.micromap)?,
                },
                part.count,
                moves,
                if moves {
                    &mut wind_bytes
                } else {
                    &mut once_bytes
                },
            )?;
            // Outdoor metadata retains a reference area and orientation.
            // Its two triangles must not occlude the directional sky.
            let visible = if s.site.is_some() && part.kind == Kind::Emitter {
                0
            } else if matches!(
                part.kind,
                Kind::Head | Kind::Skinned | Kind::Equipment | Kind::Droplet
            ) {
                // A footstep probe must reach the ground through the boot.
                // All camera and light rays include this bit.
                0x8000_0000
            } else {
                0xff00_0000
            };
            poses.push(Instance {
                rows: rows(part.placement),
                // Reserve the last custom index for full-width offsets
                // stored with the instance transform (visibility.glsl).
                triangle_and_mask: part.first.min(0x00ff_ffff) | visible,
                sbt_and_flags: 0,
                blas: b.address(),
            });
            bottom.push(b);
        }
        let mut placed_triangles = (s.indices.len() / 3) as u64;
        let mut hidden = 0;
        if let Some(site) = &s.site {
            poses.reserve(site.instances.len());
            for placement in &site.instances {
                let id = placement.prototype;
                let part = &s.parts[id];
                // Plant libraries are authored around local zero. Bind their
                // geometry once but never let a ray see this storage pose.
                // A tree's first placement is a real, visible wind frame.
                if part.kind == Kind::Static && poses[id].triangle_and_mask >> 24 != 0 {
                    poses[id].triangle_and_mask &= 0x00ff_ffff;
                    placed_triangles -= u64::from(part.count);
                    hidden += 1;
                }
                placed_triangles += u64::from(part.count);
                poses.push(Instance {
                    rows: rows(placement.matrix),
                    triangle_and_mask: part.first.min(0x00ff_ffff) | 0xff00_0000,
                    sbt_and_flags: 0,
                    blas: bottom[id].address(),
                });
            }
        }
        let instances = Buffer::new(
            g,
            size_of_val(poses.as_slice()) as u64,
            input | Usage::STORAGE_BUFFER,
            true,
        )?;
        instances.write(&poses)?;
        ensure!(
            instances.address().is_multiple_of(16),
            "misaligned TLAS instances"
        );
        let ins = vk::AccelerationStructureGeometryInstancesDataKHR::default().data(
            vk::DeviceOrHostAddressConstKHR {
                device_address: instances.address(),
            },
        );
        let geo = vk::AccelerationStructureGeometryKHR::default()
            .geometry_type(vk::GeometryTypeKHR::INSTANCES)
            .geometry(vk::AccelerationStructureGeometryDataKHR { instances: ins });
        let top = Structure::new(
            g,
            Level::TOP_LEVEL,
            Geometry {
                raw: geo,
                mask: None,
            },
            poses.len() as u32,
            true,
            &mut top_bytes,
        )?;
        let scratch = Scratch::new(g, wind_bytes.max(top_bytes))?;
        let once = Scratch::new(g, once_bytes)?;
        let kinds: Vec<_> = s.parts.iter().map(|p| p.kind).collect();
        for (b, kind) in bottom.iter().zip(&kinds) {
            let base = if kind.deforms() {
                scratch.address
            } else {
                once.address
            };
            b.record(cmd, base, Mode::BUILD);
        }
        q.stamp();
        Self::record_top(q, cmd, &top, &scratch, Mode::BUILD);
        crate::load_mark("acceleration recorded");
        q.stamp();
        let times = q.finish(None)?;
        let masks: Vec<_> = bottom
            .iter()
            .filter_map(|b| b.geometry.mask.as_ref())
            .collect();
        let report = serde_json::json!({
            "opacity_level":if masks.is_empty() {0} else {options.micromap},
            "opacity_unique":masks.iter().map(|m|m.unique).sum::<u32>(),
            "coverage_table_bytes":prefix_bytes,
            "ground_table_bytes":ground_bytes,
            "terrain_omitted_bytes":u64::from(map_bias)*4,
            "surface_table_bytes":surface_bytes,"filtered_surfaces":filtered_surfaces,
            "opacity_bytes":masks.iter().map(|m|m.bytes()).sum::<u64>(),
            "upload_ms":times[0],"blas_ms":times[1],"tlas_ms":times[2],
            "blas_bytes":bottom.iter().map(|b|b.bytes).sum::<u64>(),"tlas_bytes":top.bytes,
            "blas_count":bottom.len(),"deforming_blas":kinds.iter().filter(|&&k|k.deforms()).count(),
            "instance_count":poses.len(),"hidden_templates":hidden,
            "swaying_patches":stems.len(),
            "placed_triangles":placed_triangles,
            "scratch_bytes":wind_bytes.max(top_bytes),"initial_scratch_bytes":once_bytes,
            "stream_prefix":options.stream_prefix,"live_vertex_bytes":mesh.vertices.size,
            "wind_index_bytes":mesh.wind_indices.as_ref().map_or(0, |b| b.size),
            "previous_base":history.as_ref().map_or(0, |d| d.previous_base),
            "previous_position_bytes":history.as_ref().map_or(0, |d| d.previous.size),
            "triangles":s.indices.len()/3,"vertices":s.vertices.len()
        });
        Ok(Self {
            top,
            bottom,
            scratch,
            instances,
            poses,
            meadow,
            stems,
            kinds,
            deform,
            skin,
            owners,
            history,
            wind_indices: mesh.wind_indices,
            layout: opened::Layout {
                starts: mesh.first,
                spares: s.actors.iter().map(|a| a.spare.clone()).collect(),
                prefix: options.stream_prefix,
                first: s.parts.iter().map(|p| p.first).collect(),
            },
            openings: Default::default(),
            vertices: mesh.vertices,
            indices: mesh.indices,
            maps,
            map_bias,
            ground_source,
            surface_tail,
            prefix_offsets,
            report,
            updates: [0; 2],
        })
    }

    fn record_top(
        q: &Queue,
        cmd: vk::CommandBuffer,
        top: &Structure,
        scratch: &Scratch,
        mode: Mode,
    ) {
        // AS read/write on scratch must be ordered as well as BLAS writes.
        // Host-coherent instance writes complete before this submission.
        q.barrier(BUILD, BUILD, AS_READ | AS_WRITE, AS_READ | AS_WRITE);
        top.record(cmd, scratch.address, mode);
        q.barrier(BUILD, COMPUTE, AS_WRITE, AS_READ);
    }

    pub fn actor_dirty(&self, actors: &[crate::people::Frame]) -> bool {
        self.skin.iter().zip(actors).any(|(s, f)| s.dirty(f))
    }

    /// Record in the current command buffer. The owner waits a fence before
    /// starting another submission, so the mapped instance list can be reused.
    pub fn update(
        &mut self,
        q: &Queue,
        cmd: vk::CommandBuffer,
        frame: &crate::motion::Pose,
        previous_wind: f32,
        rebuild: bool,
    ) -> Result<()> {
        let times = [frame.wind, previous_wind];
        let transforms = &frame.transforms;
        ensure!(
            transforms.len() == self.kinds.len(),
            "incomplete instance pose"
        );
        ensure!(self.skin.len() == frame.actors.len(), "missing actor pose");
        ensure!(times.iter().all(|t| t.is_finite()), "invalid wind pose");
        let mut moved = false;
        for ((m, kind), pose) in transforms.iter().zip(&self.kinds).zip(&self.poses) {
            if matches!(
                kind,
                Kind::Emitter
                    | Kind::Rigid
                    | Kind::Interactive
                    | Kind::Equipment
                    | Kind::Droplet
                    | Kind::Foliage
                    | Kind::Head
                    | Kind::Skinned
            ) {
                ensure!(rigid(*m), "expected a proper rigid instance transform");
                moved |= rows(*m) != pose.rows;
            } else {
                ensure!(*m == Mat4::IDENTITY, "unexpected transform for fixed mesh");
            }
        }
        let edits = frame.flesh.as_ref().map_or_else(Vec::new, |f| {
            std::mem::take(&mut *f.edits.lock().unwrap_or_else(|e| e.into_inner()))
        });
        let opened = self.open(q, cmd, edits)?;
        moved |= opened.actors != 0;
        let skin = opened.actors != 0 || self.actor_dirty(&frame.actors);
        let animate = self.deform.as_mut().filter(|d| d.changed(times));
        let sway = !self.stems.is_empty() && times[0] != times[1];
        if !moved && !sway && animate.is_none() && !skin {
            return Ok(());
        }
        if moved {
            for (pose, m) in self.poses.iter_mut().zip(transforms) {
                pose.rows = rows(*m);
            }
            self.instances
                .write_prefix(&self.poses[..transforms.len()])?;
        }
        let mode = if rebuild { Mode::BUILD } else { Mode::UPDATE };
        q.barrier(
            BUILD | COMPUTE,
            BUILD | COMPUTE,
            AS_WRITE | Access::SHADER_WRITE,
            AS_READ | AS_WRITE | Access::SHADER_READ | Access::SHADER_WRITE,
        );
        if animate.is_some() || skin {
            let wind = animate.is_some_and(|d| d.advance(cmd, times));
            // Disjoint ranges share the position history and the barrier. Only
            // refit the actor whose palette advanced, including the last fall.
            let mut changed = 0u64;
            for (i, (s, f)) in self.skin.iter_mut().zip(&frame.actors).enumerate() {
                let new = opened.actors & (1 << i);
                let rows = frame.flesh.as_ref().map(|f| &f.rows[i][..]);
                if new != 0 || s.dirty(f) {
                    let moved = s.advance(q, cmd, f, frame.weather, rows)?;
                    changed |= new | (u64::from(moved) << i);
                }
            }
            q.barrier(
                COMPUTE,
                BUILD | COMPUTE,
                Access::SHADER_WRITE,
                Access::SHADER_READ,
            );
            if wind || changed != 0 {
                // A part that falls stretches the boxes it shared with the
                // man. Sort the new surfaces again on every frame of its
                // fall, and his own ones when it lies still.
                let falling = frame.flesh.as_ref().map_or([false; 2], |f| f.falling);
                let falling = u64::from(falling[0]) | u64::from(falling[1]) << 1;
                let landed = self.openings.landed(falling, changed);
                let parts = self.bottom.iter().zip(&self.kinds).zip(&self.owners);
                for (i, ((b, kind), owner)) in parts.enumerate() {
                    if (wind && *kind == Kind::Foliage)
                        || (*kind == Kind::Skinned && changed & (1 << owner) != 0)
                    {
                        // A refit may not follow a change of faces.
                        let sort = landed & (1 << owner) != 0 && self.openings.cut.contains(&i);
                        let mode = if sort || opened.parts.contains(&i) {
                            Mode::BUILD
                        } else {
                            mode
                        };
                        b.record(cmd, self.scratch.address, mode);
                        self.updates[0] += 1;
                    }
                }
                self.refit_openings(cmd, changed, opened.actors | falling, mode);
                moved = true;
            }
        }
        if moved || sway {
            // An instance cannot become active in a refit.
            let mode = if opened.actors != 0 {
                Mode::BUILD
            } else {
                mode
            };
            Self::record_top(q, cmd, &self.top, &self.scratch, mode);
            self.updates[1] += 1;
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use glam::Vec3;

    #[test]
    fn instance_layout_and_rigidity() {
        let m = Mat4::from_translation(Vec3::new(3., 4., 5.)) * Mat4::from_rotation_z(1.2);
        let p = Vec3::new(-1., 2., 0.5);
        assert!(rigid(m));
        let v = Vec3::from_array(rows(m).map(|row| Vec4::from_array(row).dot(p.extend(1.))));
        assert!(v.abs_diff_eq(m.transform_point3(p), 1e-6));
        assert!(!rigid(Mat4::from_scale(Vec3::new(-1., 1., 1.))));
        assert!(!rigid(Mat4::from_scale(Vec3::splat(2.))));
        assert!(!rigid(Mat4::ZERO));
    }
}
