//! The ray structures of a place. What never moves shares some, everything
//! else has one for each part while it shows. Rigid poses edit only instances
//! of the scene structure. Wind changes only the foliage and the bounds of the
//! scene. The renderer owns submission and retires the previous frame before
//! recording again.
mod articulate;
mod away;
mod bodies;
mod clerk;
mod common;
mod corners;
pub(crate) mod crowd;
mod deform;
mod dress;
mod hair;
#[cfg(test)]
mod item_cost;
mod kernel;
mod mask;
mod meadow;
mod mesh_inputs;
mod moving;
mod opacity;
mod opened;
mod press;
mod tray;

use crate::{
    clock,
    gpu::{Buffer, Gpu, Queue, Usage, pages::Land, shelf::Mark, swept},
    motion::{Kind, Part},
    people::Crew,
    people::GONE,
    scene::{Scene, Vertex, hair::Tail, slim::Source, surface_table},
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
use away::Away;
use bodies::Bodies;
use bytemuck::{Pod, Zeroable};
use deform::{Deformer, Sway};
use glam::{Mat3, Mat4, Vec3, Vec4};
use hair::Hair;
use mesh_inputs::MeshInputs;
pub(crate) use mesh_inputs::STREAM_BLOCK_VERTICES;
use moving::Moving;
use std::sync::Arc;
pub(crate) use {
    bodies::{CORNER, Shared},
    corners::{Corner, Kinds},
    hair::Threads,
};

const BUILD: Stage = Stage::ACCELERATION_STRUCTURE_BUILD_KHR;
const COMPUTE: Stage = Stage::COMPUTE_SHADER;
const AS_READ: Access = Access::ACCELERATION_STRUCTURE_READ_KHR;
const AS_WRITE: Access = Access::ACCELERATION_STRUCTURE_WRITE_KHR;

/// An instance keeps two things in one word: which rays meet it, in the bits
/// of `RAYS`, and the first face of its part, in those of `FIRST`.
const RAYS: u32 = 0xff00_0000;
const FIRST: u32 = 0x00ff_ffff;
/// Rays that look only for what never moves carry this bit alone.
const FIXED: u32 = 0x4000_0000;
/// People, and what is carried or put somewhere. A footstep probe must reach
/// the ground through the boot. All camera and light rays include this bit.
const LOOSE: u32 = 0x8000_0000;
/// The same for somebody past whom the lens looks. Its rays leave this bit out
/// (`trace.comp`), and all others meet him as before.
const UNSEEN: u32 = 0x2000_0000;

/// Whose part it is. Whatever stands in the scene counts as the player's, and
/// so does a drop of blood, whose number says only which of the drops it is.
fn owner(part: &Part) -> usize {
    if part.kind == Kind::Droplet {
        0
    } else {
        part.actor
    }
}

fn triangles<'a>(scene: &'a Scene, part: &Part) -> &'a [u32] {
    scene.corners(part)
}

struct Staging<'a> {
    g: &'a Arc<Gpu>,
    cmd: vk::CommandBuffer,
    uploads: Vec<Buffer>,
    tray: Option<tray::Tray<'a>>,
    /// What another place can use once it has arrived.
    fresh: Vec<(Mark, Arc<Land>)>,
}

impl<'a> Staging<'a> {
    fn new(g: &'a Arc<Gpu>, cmd: vk::CommandBuffer) -> Self {
        Self {
            g,
            cmd,
            uploads: vec![],
            tray: None,
            fresh: vec![],
        }
    }

    #[track_caller]
    fn upload<T: Pod>(&mut self, data: &[T], extra: Usage) -> Result<Buffer> {
        self.upload_pair(data, &[], extra)
    }

    #[track_caller]
    fn upload_pair<T: Pod>(&mut self, data: &[T], tail: &[T], extra: Usage) -> Result<Buffer> {
        let size = (size_of_val(data) + size_of_val(tail)) as u64;
        let usage = Usage::STORAGE_BUFFER | Usage::TRANSFER_DST | extra;
        let dst = Buffer::new(self.g, size, usage, false)?;
        if let Some(tray) = &mut self.tray {
            tray.carry(&[data, tail].map(bytemuck::cast_slice), &dst, 0)?;
            self.cmd = tray.commands();
        } else {
            let src = Buffer::new(self.g, size, Usage::TRANSFER_SRC, true)?;
            src.write_pair(data, tail)?;
            src.copy_to(self.cmd, &dst);
            self.uploads.push(src);
        }
        Ok(dst)
    }
}

// The optional attachment borrows its owning Map for one call only.
struct Geometry {
    raw: vk::AccelerationStructureGeometryKHR<'static>,
    mask: Option<opacity::Map>,
    /// Hair in place of triangles.
    threads: Option<swept::Chains>,
    /// Somebody's surface. Its corners lie elsewhere in the next frame.
    body: bool,
    count: u32,
}
impl Geometry {
    /// Read the places of this turn from now on.
    fn follow(&mut self, bodies: Option<u64>, middles: Option<u64>) {
        if let (true, Some(device_address)) = (self.body, bodies) {
            let place = vk::DeviceOrHostAddressConstKHR { device_address };
            self.raw.geometry.triangles.vertex_data = place;
        }
        if let (Some(threads), Some(middles)) = (&mut self.threads, middles) {
            threads.follow(middles);
        }
    }

    fn with_attachment<'a>(
        &'a self,
        chain: &'a mut vk::AccelerationStructureTrianglesOpacityMicromapEXT<'a>,
    ) -> vk::AccelerationStructureGeometryKHR<'a> {
        if let Some(threads) = &self.threads {
            return threads.geometry();
        }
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

/// Hand over every geometry together with its attachment.
fn attached<T>(
    parts: &[Geometry],
    f: impl FnOnce(&[vk::AccelerationStructureGeometryKHR<'_>]) -> T,
) -> T {
    let mut chains = vec![Default::default(); parts.len()];
    let chained = parts.iter().zip(&mut chains);
    f(&chained
        .map(|(part, chain)| part.with_attachment(chain))
        .collect::<Vec<_>>())
}

/// Soil, litter, verges and grazing lie in the same places. In structures of
/// their own a ray has to enter each of them in turn. Fixed outdoor meshes
/// that follow each other in the scene therefore share one structure, which
/// sorts all their triangles together. Planted meshes and threads stay on
/// their own.
fn joinable(s: &Scene, threads: Option<&Tail>) -> Vec<bool> {
    let Some(site) = &s.site else {
        return vec![false; s.parts.len()];
    };
    let fixed = |p: &Part| p.kind == Kind::Static && !threads.is_some_and(|t| t.has(p));
    let mut fixed: Vec<_> = s.parts.iter().map(fixed).collect();
    for planted in &site.instances {
        fixed[planted.prototype] = false;
    }
    fixed
}

/// The surfaces of somebody that come and go, as they lie on the card.
fn near(s: &Scene, actor: usize, hair: Option<&Hair>) -> Vec<articulate::Near> {
    let (Some(cast), Some(hair)) = (&s.crowd, hair) else {
        return vec![];
    };
    let guests = cast.guests.iter().zip(&hair.near);
    let own = guests.filter(|(guest, _)| guest.actor == actor);
    let all = own.flat_map(|(guest, ring)| {
        let shapes = cast.book.form(guest.form).parts.iter();
        shapes.zip(&guest.parts).map(move |(shape, &part)| {
            let first = if shape.hair {
                *ring
            } else {
                guest.first.corner
            };
            articulate::Near {
                first: first + shape.points[0],
                count: shape.points[1],
                wear: s.parts[part].wear,
                over: shape.over,
                hair: shape.hair,
            }
        })
    });
    all.collect()
}

/// How many parts share each structure, one after the other.
fn groups(parts: &[Part], joinable: &[bool], most: u32) -> Vec<usize> {
    let mut groups: Vec<(usize, u32)> = vec![];
    let mut open = false;
    for (part, &joins) in parts.iter().zip(joinable) {
        match groups.last_mut() {
            Some((parts, triangles))
                if open && joins && triangles.saturating_add(part.count) <= most =>
            {
                *parts += 1;
                *triangles += part.count;
            }
            _ => groups.push((1, part.count)),
        }
        open = joins;
    }
    groups.into_iter().map(|group| group.0).collect()
}

/// Where a structure lies. Many that stand still share a buffer.
type Berth = (Arc<Buffer>, u64);

struct Structure {
    raw: vk::AccelerationStructureKHR,
    backing: Arc<Buffer>,
    geometry: Vec<Geometry>,
    level: Level,
    flags: Flags,
    bytes: u64,
    /// What a build needs. A copy of the true size cannot be built again.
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
    /// How much a structure takes at most, and what it needs meanwhile.
    fn sizes(
        g: &Arc<Gpu>,
        level: Level,
        geometry: &[Geometry],
        flags: Flags,
    ) -> vk::AccelerationStructureBuildSizesInfoKHR<'static> {
        let counts: Vec<_> = geometry.iter().map(|g| g.count).collect();
        let mut size = vk::AccelerationStructureBuildSizesInfoKHR::default();
        attached(geometry, |geometries| {
            let info = vk::AccelerationStructureBuildGeometryInfoKHR::default()
                .ty(level)
                .flags(flags)
                .geometries(geometries);
            unsafe {
                g.accel.get_acceleration_structure_build_sizes(
                    vk::AccelerationStructureBuildTypeKHR::DEVICE,
                    &info,
                    &counts,
                    &mut size,
                )
            }
        });
        size
    }

    fn new(
        g: &Arc<Gpu>,
        level: Level,
        geometry: Vec<Geometry>,
        flags: Flags,
        scratch_cursor: &mut u64,
    ) -> Result<Self> {
        let size = Self::sizes(g, level, &geometry, flags);
        let berth = Self::berth(g, size.acceleration_structure_size)?;
        Self::at(berth, level, geometry, flags, &size, scratch_cursor)
    }

    fn at(
        berth: Berth,
        level: Level,
        geometry: Vec<Geometry>,
        flags: Flags,
        size: &vk::AccelerationStructureBuildSizesInfoKHR,
        scratch_cursor: &mut u64,
    ) -> Result<Self> {
        let bytes = size.acceleration_structure_size;
        let raw = Self::room(&berth, level, bytes)?;
        let backing = berth.0;
        let g = &backing.gpu;
        let scratch_offset = *scratch_cursor;
        let required = size.build_scratch_size.max(size.update_scratch_size);
        let scratch_bytes = required.next_multiple_of(g.scratch_alignment);
        *scratch_cursor += scratch_bytes;
        Ok(Self {
            raw,
            backing,
            geometry,
            level,
            flags,
            bytes,
            scratch_offset,
            scratch_bytes,
        })
    }

    /// A buffer that belongs to one alone, or whose first one it is.
    fn berth(g: &Arc<Gpu>, bytes: u64) -> Result<Berth> {
        let usage = Usage::ACCELERATION_STRUCTURE_STORAGE_KHR | Usage::SHADER_DEVICE_ADDRESS;
        Ok((Arc::new(Buffer::new(g, bytes, usage, false)?), 0))
    }

    /// An empty structure.
    fn room(
        (backing, at): &Berth,
        level: Level,
        bytes: u64,
    ) -> Result<vk::AccelerationStructureKHR> {
        let ci = vk::AccelerationStructureCreateInfoKHR::default()
            .ty(level)
            .buffer(backing.raw)
            .offset(*at)
            .size(bytes);
        Ok(unsafe { backing.gpu.accel.create_acceleration_structure(&ci, None)? })
    }

    /// Record a copy of the size that the card has named. It takes over the
    /// shape. The old one has to stay until the card is done.
    fn shrink(&mut self, cmd: vk::CommandBuffer, size: u64, berth: Berth) -> Result<Self> {
        let g = &self.backing.gpu;
        let raw = Self::room(&berth, self.level, size)?;
        let info = vk::CopyAccelerationStructureInfoKHR::default()
            .src(self.raw)
            .dst(raw)
            .mode(vk::CopyAccelerationStructureModeKHR::COMPACT);
        unsafe { g.accel.cmd_copy_acceleration_structure(cmd, &info) };
        Ok(Self {
            raw,
            backing: berth.0,
            geometry: std::mem::take(&mut self.geometry),
            level: self.level,
            flags: self.flags,
            bytes: size,
            scratch_offset: 0,
            scratch_bytes: 0,
        })
    }

    fn shrunk(&self) -> bool {
        self.scratch_bytes == 0
    }

    /// Whatever looks for people and loose things meets it here from now on.
    fn shows(&self, pose: &mut Instance) {
        pose.blas = self.address();
        pose.triangle_and_mask |= LOOSE;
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

    /// Each finds its own place in the room that starts here.
    fn record(&self, cmd: vk::CommandBuffer, scratch: u64, mode: Mode) {
        self.record_at(cmd, scratch + self.scratch_offset, mode);
    }

    fn record_at(&self, cmd: vk::CommandBuffer, scratch: u64, mode: Mode) {
        let ranges: Vec<_> = (self.geometry.iter())
            .map(|g| vk::AccelerationStructureBuildRangeInfoKHR::default().primitive_count(g.count))
            .collect();
        attached(&self.geometry, |geometries| {
            let mut info = vk::AccelerationStructureBuildGeometryInfoKHR::default()
                .ty(self.level)
                .mode(mode)
                .flags(self.flags)
                .geometries(geometries)
                .dst_acceleration_structure(self.raw)
                .scratch_data(vk::DeviceOrHostAddressKHR {
                    device_address: scratch,
                });
            if mode == Mode::UPDATE {
                debug_assert!(self.flags.contains(Flags::ALLOW_UPDATE));
                info = info.src_acceleration_structure(self.raw);
            }
            unsafe {
                self.backing
                    .gpu
                    .accel
                    .cmd_build_acceleration_structures(cmd, &[info], &[&ranges])
            }
        });
    }
}

struct Scratch {
    _allocation: Buffer,
    address: u64,
    bytes: u64,
}

impl Scratch {
    fn new(g: &Arc<Gpu>, bytes: u64) -> Result<Self> {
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
            bytes,
        })
    }
}

// VkAccelerationStructureInstanceKHR encoded explicitly, avoiding a cast
// through an uninitialised union. The custom index is the triangle base.
// The instance and geometry index add up to the part slot, which indexes
// current and old poses.
#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct Instance {
    rows: [[f32; 4]; 3],
    triangle_and_mask: u32,
    sbt_and_flags: u32,
    blas: u64,
}
const _: () = assert!(size_of::<Instance>() == size_of::<vk::AccelerationStructureInstanceKHR>());

impl Instance {
    fn place(&self) -> Vec3 {
        Vec3::from(self.rows.map(|row| row[3]))
    }
}

/// Where the parts stood when the scene structure was built. A refit keeps
/// its tree. Once an actor has walked away, the boxes reach from the old
/// place to the new one, and every ray between the two tests them for
/// nothing. A fresh build takes four times as long as a refit, so it has to
/// last for a while.
struct Anchor {
    places: Vec<Vec3>,
    age: u32,
}

impl Anchor {
    const REACH: f32 = 1.;
    const REST: u32 = 32;

    fn new(parts: &[Instance]) -> Self {
        Self {
            places: parts.iter().map(Instance::place).collect(),
            age: Self::REST,
        }
    }

    /// Whether to build afresh around these parts instead of a refit.
    fn left_behind(&mut self, parts: &[Instance]) -> bool {
        self.age = self.age.saturating_add(1);
        let far = |(old, part): (&Vec3, &Instance)| old.distance(part.place()) > Self::REACH;
        let build = self.age > Self::REST && self.places.iter().zip(parts).any(far);
        if build {
            *self = Self::new(parts);
            self.age = 0;
        }
        build
    }
}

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

/// Whether something of this kind can have such a place. Only a few things
/// give way: a falling drop is a small ball stretched to its size, ale is as
/// wide as its cup is there, and bread is pressed between teeth.
pub(crate) fn stands(kind: Kind, m: Mat4) -> bool {
    let soft = matches!(kind, Kind::Droplet | Kind::Object);
    rigid(m) || soft && m.is_finite() && m.determinant() > 0.
}

/// Whether a ray can go through holes in the image of a part. Avoid visiting
/// every bark triangle in the alpha candidate loop.
fn cutout(s: &Scene, part: &Part) -> bool {
    s.maps.len() > 1
        && triangles(s, part).iter().any(|&id| {
            let uv = s.vertices[id as usize].uv;
            uv.z >= 0. && uv.w > 0. && uv.w <= 1.
        })
}

fn bottom_geometry(
    mesh: &MeshInputs,
    bodies: Option<&Bodies>,
    s: &Scene,
    part: usize,
    cutout: bool,
) -> Result<vk::AccelerationStructureGeometryKHR<'static>> {
    let p = &s.parts[part];
    let tris = match bodies {
        Some(bodies) => {
            let faces = &mesh.faces;
            bodies.triangles(faces.buffer.address() + faces.place(p.first)?)
        }
        None => mesh.triangles(part, p)?,
    };
    let flags = if cutout {
        vk::GeometryFlagsKHR::empty()
    } else {
        vk::GeometryFlagsKHR::OPAQUE
    };
    Ok(vk::AccelerationStructureGeometryKHR::default()
        .geometry_type(vk::GeometryTypeKHR::TRIANGLES)
        .flags(flags)
        .geometry(vk::AccelerationStructureGeometryDataKHR { triangles: tris }))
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
    /// Let fixed outdoor meshes share a structure.
    pub join: bool,
    /// The most triangles that share one, if there is a limit. The card builds
    /// a structure in one go, and beside a game that shall not take long.
    pub most: Option<u32>,
    /// Hair as round threads. The card has to know them.
    pub threads: bool,
    /// These people are away until a pose has them.
    pub absent: Vec<usize>,
}

pub struct World {
    /// Whoever has a near form that comes and goes.
    crowd: Option<crowd::Crowd>,
    /// Whoever gives back the memory for his places while nobody sees him.
    away: Option<Away>,
    top: Structure,
    /// One entry for each part. A part that shares the structure of an
    /// earlier one has none of its own.
    bottom: Vec<Option<Structure>>,
    moving: Moving,
    pub instances: Buffer,
    pub meadow: Buffer,
    stems: Vec<meadow::Stem>,
    poses: Vec<Instance>,
    /// Copies that no ray meets now, by their number among all copies.
    hidden: Vec<usize>,
    anchor: Anchor,
    kinds: Vec<Kind>,
    deform: Option<Deformer>,
    skin: Vec<articulate::Skinner>,
    owners: Vec<usize>,
    /// The clothes with which each part shows.
    wear: Vec<crate::people::Wear>,
    /// Hair, which comes back a little later than all else.
    hairy: Vec<bool>,
    /// Moving parts of an actor that have to wait for the clothing.
    worn: Vec<bool>,
    history: Option<deform::History>,
    /// Which of the two runs of places belongs to this frame.
    turn: usize,
    /// Everybody, except for hair that the card has as round threads.
    bodies: Option<Bodies>,
    hair: Option<Hair>,
    // Wind BLASes keep device addresses into this rebased index array.
    _wind_indices: Option<Buffer>,
    layout: opened::Layout,
    openings: opened::Openings,
    pub vertices: Buffer,
    faces: corners::Faces,
    pub maps: Arc<Buffer>,
    /// The memory under them. Another place can use some of it as well.
    _lands: Vec<Arc<Land>>,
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

/// What the shaders look up behind the maps themselves.
struct Tables {
    words: Vec<u32>,
    prefix_offsets: Vec<u32>,
    prefix_bytes: usize,
    /// Where the smaller copies of the ground begin, 0 without them and below
    /// it if the ground is an image.
    ground_source: f32,
    ground_bytes: usize,
    smaller: surface_table::Smaller,
}

impl Tables {
    fn new(s: &Source, options: &UploadOptions) -> Result<Self> {
        let map_bias = options.map_bias;
        let (prefix_offsets, mut words) = mask::prefixes(s, options.coverage)?;
        let prefix_bytes = size_of_val(words.as_slice());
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
            && crate::scene::ground_mips::fits(s.maps.len(), words.len())
        {
            let at = crate::scene::ground_mips::append(&s.maps, 0, &mut words)?;
            crate::scene::map_address(at)?
        } else {
            0.
        };
        let ground_bytes = size_of_val(words.as_slice()) - prefix_bytes;
        let smaller = if options.filtered_maps {
            let made = surface_table::append(s, &mut words, map_bias as usize)?;
            crate::load_mark("filtered surface maps");
            made
        } else {
            surface_table::Smaller::default()
        };
        Ok(Self {
            words,
            prefix_offsets,
            prefix_bytes,
            ground_source,
            ground_bytes,
            smaller,
        })
    }
}

/// Which rays meet a part where it stands.
fn seen(part: &Part, outdoors: bool) -> u32 {
    match part.kind {
        // Outdoor metadata retains a reference area and orientation. Its two
        // triangles must not occlude the directional sky.
        Kind::Emitter if outdoors => 0,
        Kind::Head | Kind::Skinned | Kind::Equipment | Kind::Object | Kind::Droplet => LOOSE,
        Kind::Static => RAYS,
        _ => RAYS & !FIXED,
    }
}

/// The structure over all instances, which is built anew for each picture.
fn whole(g: &Arc<Gpu>, instances: &Buffer, count: u32, scratch: &mut u64) -> Result<Structure> {
    let ins = vk::AccelerationStructureGeometryInstancesDataKHR::default().data(
        vk::DeviceOrHostAddressConstKHR {
            device_address: instances.address(),
        },
    );
    let geo = vk::AccelerationStructureGeometryKHR::default()
        .geometry_type(vk::GeometryTypeKHR::INSTANCES)
        .geometry(vk::AccelerationStructureGeometryDataKHR { instances: ins });
    Structure::new(
        g,
        Level::TOP_LEVEL,
        vec![Geometry {
            raw: geo,
            mask: None,
            threads: None,
            body: false,
            count,
        }],
        Flags::PREFER_FAST_TRACE | Flags::ALLOW_UPDATE,
        scratch,
    )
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
                .is_none_or(|d| d.plan([current.wind, previous.wind]) == Sway::Still),
            "{stage} wrong wind pair"
        );
        Ok(())
    }

    /// What the shaders read of every face.
    pub fn faces(&self) -> &Buffer {
        &self.faces.buffer
    }

    pub fn tlas(&self) -> vk::AccelerationStructureKHR {
        self.top.raw
    }

    /// Subtract this from a global vertex ID for its place in positions().
    /// The difference wraps. It changes whenever `turn_over` has work to do,
    /// so read it after that.
    pub fn previous_base(&self) -> u32 {
        let history = self.history.as_ref();
        history.map_or(0, |h| h.previous_base(self.turn))
    }

    /// Local positions of foliage in this frame and in the last one. A scene
    /// without any binds the vertex buffer as an unused valid slot.
    pub fn positions(&self) -> &Buffer {
        self.history
            .as_ref()
            .map_or(&self.vertices, |d| &d.positions)
    }

    /// What the shaders need to find round threads in this frame. Read it
    /// after `turn_over` as well.
    pub fn threads(&self) -> Threads {
        let hair = self.hair.as_ref();
        hair.map_or(Threads::zeroed(), |h| h.threads(self.turn))
    }

    /// The same for everything else of people.
    pub fn bodies(&self) -> Shared {
        let bodies = self.bodies.as_ref();
        bodies.map_or(Shared::zeroed(), |b| b.shared(self.turn))
    }

    /// Where these corners of people are in this picture, for a copy.
    pub fn corners(&self, of: &[std::ops::Range<u32>]) -> Option<(&Buffer, Vec<vk::BufferCopy>)> {
        Some(self.bodies.as_ref()?.runs(self.turn, of))
    }

    /// Before each frame. What stands in the scene becomes its past, if any
    /// of it is about to move or to come to rest. Trees that set out early
    /// have seen to that already.
    pub fn turn_over(&mut self, frame: &crate::motion::Pose, previous_wind: f32) -> bool {
        let clock = [frame.wind, previous_wind];
        let trees = (self.deform.as_ref()).is_some_and(|d| d.plan(clock) != Sway::Still);
        let work = trees || self.actor_dirty(frame);
        if work && !self.trees_early() {
            self.swap_positions();
        }
        work
    }

    /// How many bytes the structures of the fixed things, the trees and the
    /// people take.
    #[cfg(test)]
    pub fn holds(&self) -> [u64; 3] {
        let mut all = [0; 3];
        for (own, kind) in self.bottom.iter().zip(&self.kinds) {
            let of = match kind {
                Kind::Skinned => 2,
                kind => usize::from(kind.deforms()),
            };
            all[of] += own.as_ref().map_or(0, |b| b.bytes);
        }
        all
    }

    /// Whether an update has work to do although nothing moves.
    pub fn busy(&self) -> bool {
        self.moving.busy()
    }

    fn swap_positions(&mut self) {
        self.turn ^= 1;
        if let Some(d) = &mut self.deform {
            d.turn_over();
        }
        let places = self.bodies.as_ref().map(|b| b.points(self.turn));
        let middles = self.hair.as_ref().map(|h| h.points(self.turn));
        // What does not deform is never built again and asks for no places.
        let own = self.bottom.iter_mut().zip(&self.kinds);
        let own = own.filter(|(_, kind)| kind.deforms());
        let own = own.filter_map(|(shape, _)| shape.as_mut());
        for shape in own.chain(self.openings.shapes()) {
            (shape.geometry.iter_mut()).for_each(|g| g.follow(places, middles));
        }
    }

    pub fn upload<'s>(
        g: &Arc<Gpu>,
        q: &mut Queue,
        s: impl Into<Source<'s>>,
        options: UploadOptions,
    ) -> Result<Self> {
        Self::take(g, q, s.into(), options)
    }

    fn take(
        g: &Arc<Gpu>,
        q: &mut Queue,
        mut s: Source<'_>,
        options: UploadOptions,
    ) -> Result<Self> {
        let input =
            Usage::SHADER_DEVICE_ADDRESS | Usage::ACCELERATION_STRUCTURE_BUILD_INPUT_READ_ONLY_KHR;
        let mut stage = Staging::over_tray(g, q)?;
        let threads = s.hair.clone().filter(|_| options.threads);
        let threads = threads.as_ref();
        let people = s.people();
        ensure!(
            s.crowd.is_none() || threads.is_some() && g.has_pages(),
            "this card cannot bring a crowd"
        );
        let [corner_count, face_count] = [s.vertices.len(), s.indices.len() / 3];
        let ordinary = s.parts.iter().position(|p| p.spare);
        let ordinary = ordinary.unwrap_or(s.parts.len());
        // The images go first, and with them all that asks what is on them.
        let in_threads = |p: &Part| threads.is_some_and(|t| t.has(p));
        let shown = s.parts[..ordinary].iter();
        let cutouts: Vec<_> = (shown.clone())
            .map(|p| !in_threads(p) && cutout(&s, p))
            .collect();
        let masks = shown
            .map(|p| mask::prepare(&s, p, options.micromap))
            .collect::<Result<Vec<_>>>()?;
        let Tables {
            words: mut tables,
            prefix_offsets,
            prefix_bytes,
            ground_source,
            ground_bytes,
            smaller,
        } = Tables::new(&s, &options)?;
        let map_bias = options.map_bias;
        let surface_tail = smaller.address;
        // Keep CPU, vertex-cache and table addresses in the original space.
        // All GPU reads subtract the same specialization constant.
        let bias = map_bias as usize;
        let words = s.maps.len() + tables.len();
        let table =
            (surface_tail != 0.).then(|| surface_table::list(&s, surface_tail, &mut tables));
        let sheets = crowd::Sheets::plan(s.crowd.as_ref(), words, bias, table)?;
        let records = s.map_records()?.into_iter().chain(smaller.chains);
        let records = records.filter(|it| it.start >= bias);
        let records: Vec<_> = records.map(|it| it.start - bias..it.end - bias).collect();
        let maps = [&s.maps[bias..], &tables[..]];
        let common::Maps {
            buffer: maps,
            lands,
            found,
        } = common::Maps::upload(
            &mut stage,
            maps,
            &records,
            sheets.end - bias,
            Usage::empty(),
        )?;
        drop(tables);
        s.drops_maps();
        crate::load_mark("images sent");
        // Nearly all else belongs to the people, so they come next.
        let absent = &options.absent;
        let hair = threads.map(|tail| Hair::upload(&mut stage, &s, tail, absent));
        let mut hair = hair.transpose()?;
        let end = threads.map_or(corner_count, |t| t.vertex as usize);
        let open = s.crowd.as_ref().and_then(|it| it.corners()).unwrap_or(0) as usize;
        let bodies = people.map(|_| Bodies::upload(&mut stage, &s, [end, open], absent));
        let mut bodies = bodies.transpose()?;
        let places = bodies.as_mut().map(|it| &mut it.places);
        let middles = hair.as_mut().map(|it| &mut it.middles);
        let away = Away::new(g, places.into_iter().chain(middles).collect())?;
        crate::load_mark("bodies sent");
        let ground = articulate::Ground::default();
        let mut skin = s
            .actors
            .iter()
            .enumerate()
            .map(|(i, a)| {
                let bodies = bodies.as_ref().context("people without a place")?;
                let places = (bodies, hair.as_ref());
                let near = near(&s, i, hair.as_ref());
                articulate::Skinner::upload(g, &mut stage, &s, a, places, &ground, &near)
            })
            .collect::<Result<Vec<_>>>()?;
        for &who in &options.absent {
            skin[who].puts_on(GONE)?;
        }
        let first = dress::First::new(&s, &options.absent);
        s.drops_corners(people);
        crate::load_mark("skins sent");
        let mesh = MeshInputs::upload(&mut stage, &s, options.stream_prefix, threads)?;
        let stems = meadow::stems(&s);
        let empty = [meadow::Stem::zeroed()];
        let meadow = stage.upload(
            if stems.is_empty() { &empty } else { &stems[..] },
            Usage::empty(),
        )?;
        let trees = Deformer::upload(g, &mut stage, &s, &mesh.vertices, options.stream_prefix)?;
        // The trees were the last to ask for all faces.
        s.drops_faces(people);
        crate::load_mark("land and trees sent");
        let (deform, history) = trees.unzip();
        let owners = s.parts.iter().map(owner).collect();
        let bare = s.actors.iter().map(|a| articulate::bare(a.pieces.iter()));
        let mut bare: Vec<_> = bare.collect();
        let skinned = |p: &Part| p.kind == Kind::Skinned;
        let worn = s.parts.iter().map(|p| {
            let worn = skinned(p) && !p.lent && bare[p.actor] == 0;
            if skinned(p) && !p.lent && !worn {
                bare[p.actor] -= 1;
            }
            worn
        });
        let worn = worn.collect();
        let upload_ms = stage.arrive()?;
        crate::load_mark("scene staging and wind");
        let cmd = q.begin()?;
        let mut stage = Staging::new(g, cmd);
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

        // The scratch of a build is needed only now, and the structures share
        // it in batches (press.rs). What moves keeps room for its refits.
        let mut press = press::Press::new(q.is_beside());
        let mut slots = moving::Slots::default();
        let mut idle: Vec<Vec<Geometry>> = vec![];
        let mut top_bytes = 0;
        let mut bottom: Vec<Option<Structure>> = Vec::with_capacity(s.parts.len());
        let mut poses: Vec<Instance> = Vec::with_capacity(s.parts.len());
        ensure!(
            s.parts[ordinary..].iter().all(|p| p.spare),
            "spare parts belong at the end"
        );
        let mut joins = joinable(&s, threads);
        joins.iter_mut().for_each(|it| *it &= options.join);
        let most = options.most.unwrap_or(u32::MAX);
        for group in groups(&s.parts[..ordinary], &joins, most) {
            let at = poses.len();
            let moves = s.parts[at].kind.deforms();
            let mut shape = Vec::with_capacity(group);
            for (index, part) in s.parts.iter().enumerate().skip(at).take(group) {
                ensure!(
                    rigid(part.placement)
                        && (moves || part.kind == Kind::Head || part.placement == Mat4::IDENTITY),
                    "invalid bind placement for {}",
                    part.name
                );
                let own = bodies.as_ref().filter(|b| b.has(part.first));
                shape.push(match &hair {
                    Some(hair) if threads.is_some_and(|t| t.has(part)) => hair.geometry(part),
                    _ => Geometry {
                        raw: bottom_geometry(&mesh, own, &s, index, cutouts[index])?,
                        mask: (masks[index].as_ref())
                            .map(|mask| opacity::Map::build(&mut stage, mask, part))
                            .transpose()?,
                        threads: None,
                        body: own.is_some(),
                        count: part.count,
                    },
                });
                poses.push(Instance {
                    rows: rows(part.placement),
                    // Reserve the last custom index for full-width offsets
                    // stored with the instance transform (visibility.glsl).
                    triangle_and_mask: part.first.min(FIRST) | seen(part, s.site.is_some()),
                    sbt_and_flags: 0,
                    blas: 0,
                });
            }
            // The first part places the structure. The others keep their
            // slot without one, and each finds its own triangles there.
            if group > 1 {
                poses[at].triangle_and_mask |= FIRST;
            }
            bottom.resize_with(poses.len(), || None);
            idle.resize_with(poses.len(), Vec::new);
            let mut flags = Flags::PREFER_FAST_TRACE | Flags::ALLOW_COMPACTION;
            if moves {
                slots.add(g, at, &shape);
                flags = moving::flags(&shape);
                if !first.shows(&s.parts[at]) {
                    idle[at] = shape;
                    continue;
                }
            }
            let full = press.is_full_with(press::count(&shape));
            let mut place = |part: usize, b: Structure| {
                poses[part].blas = b.address();
                bottom[part] = Some(b);
            };
            if full {
                press.flush(q, &mut stage, &mut place)?;
            }
            if press.add(g, at, shape, flags) {
                press.flush(q, &mut stage, &mut place)?;
            }
        }
        press.flush(q, &mut stage, |part, b| {
            poses[part].blas = b.address();
            bottom[part] = Some(b);
        })?;
        let cmd = stage.cmd;
        // Room for opened bodies has no structure before a wound needs it.
        poses.extend(s.parts[ordinary..].iter().map(|part| Instance {
            rows: rows(part.placement),
            triangle_and_mask: part.first.min(FIRST),
            sbt_and_flags: 0,
            blas: 0,
        }));
        let mut placed_triangles = face_count as u64;
        let aside = first.set_aside(&mut poses, &s);
        placed_triangles -= aside.count;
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
                    poses[id].triangle_and_mask &= FIRST;
                    placed_triangles -= u64::from(part.count);
                    hidden += 1;
                }
                placed_triangles += u64::from(part.count);
                poses.push(Instance {
                    rows: rows(placement.matrix),
                    triangle_and_mask: part.first.min(FIRST) | (RAYS & !FIXED),
                    sbt_and_flags: 0,
                    blas: poses[id].blas,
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
        let top = whole(g, &instances, poses.len() as u32, &mut top_bytes)?;
        let mut moving = Moving::new(g, slots, idle, top_bytes)?;
        moving.away = aside.away;
        let crowd = match (&bodies, &hair) {
            (Some(bodies), Some(hair)) => {
                let lands = crowd::hand::Lands {
                    bodies,
                    hair,
                    faces: &mesh.faces,
                    maps: &maps,
                    sheets: &sheets,
                };
                crowd::Crowd::new(g, &s, bias, lands)?
            }
            _ => None,
        };
        let kinds: Vec<_> = s.parts.iter().map(|p| p.kind).collect();
        q.stamp();
        Self::record_top(q, cmd, &top, &moving, Mode::BUILD);
        crate::load_mark("acceleration recorded");
        q.stamp();
        let times = q.finish(None)?;
        let blas = || bottom.iter().flatten();
        let shapes = blas().flat_map(|b| &b.geometry);
        let masks: Vec<_> = shapes.filter_map(|g| g.mask.as_ref()).collect();
        let report = serde_json::json!({
            "opacity_level":if masks.is_empty() {0} else {options.micromap},
            "opacity_unique":masks.iter().map(|m|m.unique).sum::<u32>(),
            "coverage_table_bytes":prefix_bytes,
            "ground_table_bytes":ground_bytes,
            "terrain_omitted_bytes":u64::from(map_bias)*4,
            "found_map_bytes":found,"surface_table_bytes":smaller.bytes,"filtered_surfaces":smaller.count,
            "opacity_bytes":masks.iter().map(|m|m.bytes()).sum::<u64>(),
            "upload_ms":upload_ms,"blas_ms":press.ms+times[0],"tlas_ms":times[1],
            "blas_bytes":blas().map(|b|b.bytes).sum::<u64>(),"tlas_bytes":top.bytes,
            "moving_blas_bytes":blas().filter(|b|b.flags.contains(Flags::ALLOW_UPDATE)).map(|b|b.bytes).sum::<u64>(),
            "blas_bytes_before":press.loose,
            "blas_count":blas().count(),"joined_meshes":bottom.iter().filter(|b|b.is_none()).count(),"deforming_blas":kinds.iter().filter(|&&k|k.deforms()).count(),
            "instance_count":poses.len(),"hidden_templates":hidden,
            "swaying_patches":stems.len(),
            "placed_triangles":placed_triangles,
            "scratch_bytes":moving.bytes(),"initial_scratch_bytes":press.largest_scratch,
            "stream_prefix":options.stream_prefix,"live_vertex_bytes":mesh.vertices.size,
            "face_bytes":mesh.faces.buffer.size,
            "wind_index_bytes":mesh.wind_indices.as_ref().map_or(0, |b| b.size),
            "previous_base":history.as_ref().map_or(0, |d| d.base),
            "position_bytes":history.as_ref().map_or(0, |d| d.positions.size),
            "people_bytes":bodies.as_ref().map_or(0, Bodies::bytes),
            "thread_bytes":hair.as_ref().map_or(0, Hair::bytes),
            "triangles":face_count,"vertices":corner_count
        });
        let layout = opened::Layout::new(&s, bodies.as_ref());
        Ok(Self {
            crowd,
            away,
            top,
            bottom,
            moving,
            instances,
            anchor: Anchor::new(&poses[..kinds.len()]),
            poses,
            hidden: vec![],
            meadow,
            stems,
            kinds,
            deform,
            skin,
            owners,
            wear: s.parts.iter().map(|p| p.wear).collect(),
            hairy: s
                .parts
                .iter()
                .map(|p| p.layer == Some(crate::nvidia::layers::Layer::Hair))
                .collect(),
            worn,
            history,
            turn: 0,
            bodies,
            hair,
            _wind_indices: mesh.wind_indices,
            layout,
            openings: Default::default(),
            vertices: mesh.vertices,
            faces: mesh.faces,
            maps,
            _lands: lands,
            map_bias,
            ground_source,
            surface_tail,
            prefix_offsets,
            report,
            updates: [0; 2],
        })
    }

    fn record_top(q: &Queue, cmd: vk::CommandBuffer, top: &Structure, moving: &Moving, mode: Mode) {
        // AS read/write on scratch must be ordered as well as BLAS writes.
        // Host-coherent instance writes complete before this submission.
        q.barrier(BUILD, BUILD, AS_READ | AS_WRITE, AS_READ | AS_WRITE);
        top.record(cmd, moving.room(), mode);
        q.barrier(BUILD, COMPUTE, AS_WRITE, AS_READ);
    }

    pub fn actor_dirty(&self, frame: &crate::motion::Pose) -> bool {
        (self.skin.iter().zip(frame.people())).any(|(s, (f, dress))| s.dirty(f, dress))
    }

    /// Whoever goes on in this place comes from another one, whose measures lie
    /// so far from these. `who` are his numbers there and here.
    pub fn takes_over(&mut self, from: &mut Self, who: [usize; 2], by: Vec3) -> Result<()> {
        let [his, own] = who;
        let own = self.skin.get_mut(own).context("nobody comes here")?;
        own.takes_over(from.skin.get_mut(his).context("nobody leaves there")?, by)
    }

    /// Before each picture, once the last one is done: near forms come and go
    /// with the lens. Whoever has none yet is shown in the far one, and whoever
    /// comes back into sight has to have room for his places first. Returns
    /// whether somebody is on his way.
    pub fn gathers(&mut self, frame: &mut crate::motion::Pose) -> Result<bool> {
        let crowd = self.crowd.as_mut().map(|it| it.turn(frame));
        let away = self.away.as_mut().map(|it| it.turn(frame));
        Ok(crowd.transpose()?.unwrap_or(false) | away.transpose()?.unwrap_or(false))
    }

    /// No picture shows this place any more.
    pub fn is_left(&mut self) -> Result<()> {
        self.crowd.as_mut().map_or(Ok(()), crowd::Crowd::leave)
    }

    /// All steps of an update in one go.
    pub fn update(
        &mut self,
        q: &Queue,
        frame: &crate::motion::Pose,
        previous_wind: f32,
        rebuild: bool,
    ) -> Result<()> {
        self.turn_over(frame, previous_wind);
        if let Some(rest) = self.begin_update(q, frame, previous_wind, rebuild)? {
            Self::settle(q);
            self.refit_first(q, &rest);
            self.clothe(q, frame, &rest)?;
            Self::settle(q);
            self.finish_update(q, rest)?;
        }
        Ok(())
    }

    /// Begin to solve the clothing of every actor in a new pose. The thread
    /// pool works on it while the frame is recorded.
    pub fn start_clothing(&mut self, frame: &crate::motion::Pose) -> Result<()> {
        for (i, (s, (f, dress))) in self.skin.iter_mut().zip(frame.people()).enumerate() {
            let flesh = frame.flesh.as_ref();
            // A new wound comes first. It needs the clothes of the last frame.
            if !flesh.is_some_and(|f| f.waits(i)) {
                let rows = flesh.and_then(|f| f.rows.get(i));
                let mut weather = frame.weather;
                if i == 0 {
                    // What the pond has left in his clothes makes them heavy.
                    weather.wetness = weather.wetness.max(frame.soaked.y);
                }
                s.start(f, dress, weather, rows.map(|r| &r[..]))?;
            }
        }
        Ok(())
    }

    /// Record in the current command buffer. The owner waits a fence before
    /// starting another submission, so the mapped instance list can be reused.
    /// The steps up to `refit_first` need no clothing. The card can work on
    /// trees and bodies while that is still being solved.
    /// Nothing is left to do when the result is empty.
    pub fn begin_update(
        &mut self,
        q: &Queue,
        frame: &crate::motion::Pose,
        previous_wind: f32,
        rebuild: bool,
    ) -> Result<Option<Update>> {
        let times = [frame.wind, previous_wind];
        let transforms = &frame.transforms;
        ensure!(
            transforms.len() == self.kinds.len(),
            "incomplete instance pose"
        );
        ensure!(
            frame.actors.len() == self.skin.len() && frame.dress.len() <= frame.actors.len(),
            "missing actor pose"
        );
        ensure!(times.iter().all(|t| t.is_finite()), "invalid wind pose");
        self.moving.clear();
        let mut moved = false;
        let all = transforms.iter().zip(&self.kinds).zip(&self.poses);
        for (i, ((m, kind), pose)) in all.enumerate() {
            if matches!(kind, Kind::Static | Kind::Fill) {
                ensure!(*m == Mat4::IDENTITY, "unexpected transform for fixed mesh");
                continue;
            }
            ensure!(
                stands(*kind, *m),
                "part {i}, a {kind:?}, is not whole any more: {m}"
            );
            moved |= rows(*m) != pose.rows;
        }
        let edits = frame.flesh.as_ref().map_or_else(Vec::new, |f| {
            std::mem::take(&mut *f.edits.lock().unwrap_or_else(|e| e.into_inner()))
        });
        let opened = self.open(q, edits)?;
        moved |= opened.actors != 0;
        let skin = self.actor_dirty(frame);
        // Disjoint ranges share the position history and the barrier. Only
        // refit the actor whose palette advanced, including the last fall.
        let actors = self.skin.iter().zip(frame.people()).enumerate();
        let changed = actors.fold(0, |all, (i, (s, (f, dress)))| {
            all | Crew::from(s.moving(f, dress)) << i
        });
        let trees = self.deform.as_ref().map_or(Sway::Still, |d| d.plan(times));
        let sway = !self.stems.is_empty() && times[0] != times[1];
        let veiled = self.veil(&frame.unseen) | self.hide(&frame.hidden)?;
        let still = !moved && !veiled && !sway && trees == Sway::Still && !skin;
        if still && !self.moving.busy() {
            return Ok(None);
        }
        if moved || veiled {
            for (pose, m) in self.poses.iter_mut().zip(transforms) {
                pose.rows = rows(*m);
            }
            self.instances
                .write_prefix(&self.poses[..transforms.len()])?;
        }
        let mode = if rebuild { Mode::BUILD } else { Mode::UPDATE };
        if self.crowd.as_mut().is_some_and(crowd::Crowd::arrived) {
            // Another queue has brought it.
            q.barrier(
                Stage::TRANSFER,
                Stage::ALL_COMMANDS,
                Access::TRANSFER_WRITE,
                Access::MEMORY_READ | Access::MEMORY_WRITE,
            );
        }
        Self::follow_last_frame(q);
        let turn = self.turn;
        let deform = self.deform.as_mut();
        let wind = deform.is_some_and(|d| d.advance(q.cmd, turn, trees, times[0]));
        q.probe("tree sway");
        self.start_clothing(frame)?;
        for (s, (f, dress)) in self.skin.iter().zip(frame.people()) {
            if s.dirty(f, dress) {
                s.pose(q, turn);
            }
        }
        q.probe("skinning");
        clock::lap("instances");
        // A part that falls stretches the boxes it shared with the man. Sort
        // the new surfaces again on every frame of its fall, and his own ones
        // when it lies still. A refit may not follow a change of faces either.
        let falling = frame.flesh.as_ref().map_or(0, |f| f.falling);
        let landed = self.openings.landed(falling, changed);
        let mut sort = opened.parts;
        let cut = self.openings.cut.iter().copied();
        sort.extend(cut.filter(|&i| landed & (1 << self.owners[i]) != 0));
        let dressed = self.dress(&mut sort)?;
        // Hair comes back even while he holds still.
        let owner = |all, &i: &usize| all | 1 << self.owners[i];
        let changed = sort.iter().fold(changed, owner);
        if rebuild {
            sort.extend((0..self.bottom.len()).filter(|&i| match self.kinds[i] {
                Kind::Foliage => wind,
                Kind::Skinned => changed & (1 << self.owners[i]) != 0,
                _ => false,
            }));
        }
        let renewed = self.unfold(q, &sort)? || dressed;
        if renewed {
            self.instances
                .write_prefix(&self.poses[..self.kinds.len()])?;
        }
        Ok(Some(Update {
            mode,
            wind,
            skin,
            changed,
            sort,
            opened: opened.actors,
            renewed,
            falling,
            top: moved || sway || wind || trees == Sway::Arrived || changed != 0 || renewed,
        }))
    }

    /// Send the trees to where the next frame will need them. That takes no
    /// more than its clock, so the card can begin before the CPU has moved
    /// anything else. A frame that reads another clock poses them again.
    pub fn head_start(&mut self, q: &mut Queue, clock: f32) -> Result<()> {
        let ready = (self.deform.as_ref()).is_some_and(|d| !d.early() && !d.stands_at(clock));
        if !ready {
            return Ok(());
        }
        q.begin_early()?;
        self.swap_positions();
        let turn = self.turn;
        Self::follow_last_frame(q);
        let trees = self.deform.as_mut().expect("checked above");
        trees.set_out(q.cmd, turn, clock);
        q.probe("tree sway");
        Self::settle(q);
        self.refit(q, &[], |w, i| w.kinds[i] == Kind::Foliage);
        q.probe("tree structures");
        q.send_early()
    }

    /// Trees are under way for a frame that has not come yet.
    pub fn trees_early(&self) -> bool {
        self.deform.as_ref().is_some_and(Deformer::early)
    }

    /// The frame before this one has read the vertices and structures that are
    /// about to change.
    fn follow_last_frame(q: &Queue) {
        q.barrier(
            BUILD | COMPUTE,
            BUILD | COMPUTE,
            AS_WRITE | Access::SHADER_WRITE,
            AS_READ | AS_WRITE | Access::SHADER_READ | Access::SHADER_WRITE,
        );
    }

    /// Separate deformed vertices from everything that reads them.
    pub fn settle(q: &Queue) {
        q.barrier(
            COMPUTE,
            BUILD | COMPUTE,
            Access::SHADER_WRITE,
            Access::SHADER_READ | Access::SHADER_WRITE,
        );
    }

    /// Close the trees and the bodies over their settled vertices.
    pub fn refit_first(&mut self, q: &Queue, rest: &Update) {
        if rest.wind {
            self.refit(q, &rest.sort, |w, i| w.kinds[i] == Kind::Foliage);
            q.probe("tree structures");
        }
        if rest.changed != 0 {
            self.refit(q, &rest.sort, |w, i| rest.moves(w, i) && !w.worn[i]);
            q.probe("body structures");
        }
    }

    /// Wait for the clothing, then move the garments. The caller separates
    /// their vertices from what reads them.
    pub fn clothe(&mut self, q: &Queue, frame: &crate::motion::Pose, rest: &Update) -> Result<()> {
        if rest.skin {
            // Bodies and garments are ranges of one buffer, which the first
            // structures read.
            q.barrier(BUILD, COMPUTE, Access::empty(), Access::empty());
            let turn = self.turn;
            for (s, (f, dress)) in self.skin.iter_mut().zip(frame.people()) {
                if s.dirty(f, dress) {
                    s.clothe(q, turn, f, dress)?;
                }
            }
            clock::lap("cloth");
            q.probe("skinning");
        }
        Ok(())
    }

    /// Close the garments over their settled vertices and the scene over
    /// everything.
    pub fn finish_update(&mut self, q: &Queue, rest: Update) -> Result<()> {
        if rest.changed != 0 {
            self.refit(q, &rest.sort, |w, i| rest.moves(w, i) && w.worn[i]);
            self.refit_openings(q, rest.changed, rest.opened | rest.falling, rest.mode);
            q.probe("body structures");
        }
        if rest.top {
            let parts = &self.poses[..self.kinds.len()];
            // Nor can an instance become active in a refit.
            let mode = if self.anchor.left_behind(parts) || rest.opened != 0 || rest.renewed {
                Mode::BUILD
            } else {
                rest.mode
            };
            Self::record_top(q, q.cmd, &self.top, &self.moving, mode);
            self.updates[1] += 1;
            q.probe("scene structure");
        }
        self.rest(q)?;
        clock::lap("structures");
        Ok(())
    }
}

/// What an update still has to record.
pub struct Update {
    mode: Mode,
    /// Trees moved with the wind.
    wind: bool,
    /// Some actor has a new pose or a new entry in the position history.
    /// Solving the clothing keeps the CPU busy.
    pub skin: bool,
    /// Actors with new vertices, one bit for each.
    changed: Crew,
    /// Parts to sort again rather than refit.
    sort: Vec<usize>,
    /// Something was put on or taken off, or lies in another place.
    renewed: bool,
    /// Actors with a new wound, and those with a part that falls away.
    opened: Crew,
    falling: Crew,
    /// Something moved, so the scene needs closing again.
    top: bool,
}

impl Update {
    /// An actor's part with new vertices.
    fn moves(&self, world: &World, part: usize) -> bool {
        world.kinds[part] == Kind::Skinned
            && self.changed & (1 << world.owners[part]) != 0
            && world.poses[part].blas != 0
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_scene_tree_follows_what_walks_away() {
        let stand = |x: f32| Instance {
            rows: rows(Mat4::from_translation(Vec3::X * x)),
            ..Instance::zeroed()
        };
        let mut anchor = Anchor::new(&[stand(0.), stand(5.)]);
        assert!(!anchor.left_behind(&[stand(0.9), stand(5.)]));
        // The first one placed far from its storage counts at once.
        assert!(anchor.left_behind(&[stand(0.), stand(9.)]));
        let mut builds = 0;
        for step in 0..600 {
            // A run at 4 m/s, drawn sixty times a second.
            let x = 9. + 4. * step as f32 / 60.;
            builds += u32::from(anchor.left_behind(&[stand(0.), stand(x)]));
        }
        assert_eq!(builds, 600 / 33);
    }

    #[test]
    fn instance_layout_and_rigidity() {
        let m = Mat4::from_translation(Vec3::new(3., 4., 5.)) * Mat4::from_rotation_z(1.2);
        let p = Vec3::new(-1., 2., 0.5);
        assert!(rigid(m));
        let v = Vec3::from_array(rows(m).map(|row| Vec4::from_array(row).dot(p.extend(1.))));
        assert!(v.abs_diff_eq(m.transform_point3(p), 1e-6));
        assert!(!rigid(Mat4::from_scale(Vec3::new(-1., 1., 1.))));
        let pressed = Mat4::from_scale(Vec3::new(1., 0.5, 1.));
        assert!(!rigid(pressed) && !stands(Kind::Rigid, pressed) && stands(Kind::Object, pressed));
        assert!(!stands(
            Kind::Object,
            Mat4::from_scale(Vec3::new(-1., 1., 1.))
        ));
        assert!(!rigid(Mat4::ZERO));
    }
}
