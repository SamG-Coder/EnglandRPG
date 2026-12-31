//! Skin, eyes, clothes and opened flesh of everybody. What a corner keeps for
//! good is packed and stored once. Only its place and its normal lie on the
//! card twice, for this frame and for the last one. Hair has a form of its
//! own (hair.rs) on cards that know round threads.
use super::{
    Buffer, Scene, Staging, Usage, Vertex,
    articulate::{self, Binding, Dispatch},
    away::{self, Turns},
    kernel::Program,
    opened::Region,
};
use crate::{crowd, people::Piece, scene::hair::People};
use anyhow::{Context, Result, ensure};
use ash::vk::{self, DescriptorBufferInfo};
use bytemuck::{Pod, Zeroable};
use glam::Vec3;
use std::{ops::Range, sync::Arc};

/// Steps to a metre for a place in the bind pose. The first step lies one
/// metre to the right, in front of and below the origin.
const STEPS: f32 = 1048576.;

/// A corner in the bind pose and what moves it, see packed.glsl.
#[repr(C)]
#[derive(Clone, Copy, Debug, PartialEq, Pod, Zeroable)]
pub(super) struct Bound {
    rest: [u32; 2],
    normal: u32,
    joint: [u8; 4],
    weight: [u16; 2],
}

impl From<&Binding> for Bound {
    fn from(b: &Binding) -> Self {
        // Room for a man with his arms stretched out.
        let last = Vec3::new(2097151., 2097151., 4194303.);
        let steps = ((b.rest * STEPS).round() + STEPS).clamp(Vec3::ZERO, last);
        let [x, y, z] = steps.to_array().map(|v| v as u32);
        let w = b.weights();
        Self {
            rest: [x | y << 21, y >> 11 | z << 10],
            normal: direction(b.normal),
            joint: w.joint,
            weight: w.weight,
        }
    }
}

/// A direction as a place on an unfolded octahedron.
pub(super) fn direction(n: Vec3) -> u32 {
    let n = n / (n.x.abs() + n.y.abs() + n.z.abs());
    let fold = |a: f32, b: f32| (1. - b.abs()) * if a < 0. { -1. } else { 1. };
    let flat = if n.z < 0. {
        [fold(n.x, n.y), fold(n.y, n.x)]
    } else {
        [n.x, n.y]
    };
    let [x, y] = flat.map(|v| (v * 32767.).round() as i16 as u16);
    u32::from(x) | u32::from(y) << 16
}

/// What never changes about a corner: its place on the maps, its colour, its
/// roughness and its specular weight. Square roots keep dark shades apart.
#[repr(C)]
#[derive(Clone, Copy, Debug, Pod, Zeroable)]
pub(super) struct Look {
    uv: [f32; 4],
    shade: [u32; 2],
}

pub(super) fn look(v: &Vertex) -> Look {
    let share = |x: f32, all: f32| (x.clamp(0., 1.) * all).round() as u32;
    let [r, g, b, _] = (v.color.to_array()).map(|c| share((c / 2.).sqrt(), 4095.));
    let [rough, specular] = [v.position.w, v.normal.w].map(|x| share(x, 16383.));
    Look {
        uv: v.uv.to_array(),
        shade: [r | g << 12 | b << 24, b >> 8 | rough << 4 | specular << 18],
    }
}

/// Place and normal, as articulate.comp writes them in every frame.
pub(super) type Place = [u32; 4];

/// The most bytes that one of these buffers keeps for a corner.
pub(crate) const CORNER: usize = size_of::<Look>();
const _: () = assert!(size_of::<Bound>() <= CORNER && size_of::<Place>() <= CORNER);
const _: () = assert!(
    size_of::<Look>() == crowd::LOOK
        && size_of::<Bound>() == crowd::BOUND
        && size_of::<Place>() == crowd::PLACE
);

/// Nobody shines, and nobody is brighter than snow.
pub(super) fn plain(v: &Vertex) -> bool {
    v.color.w == 0. && v.color.max_element() <= 2.
}

pub(super) fn place(v: &Vertex) -> Place {
    let [x, y, z, _] = v.position.to_array().map(f32::to_bits);
    [x, y, z, direction(v.normal.truncate())]
}

/// What the shaders need to find all this, see bodies.glsl.
#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
pub struct Shared {
    looks: u64,
    bindings: u64,
    now: u64,
    before: u64,
    face: u32,
    _pad: [u32; 3],
}

pub(super) struct Bodies {
    /// Where they begin in the scene.
    from: People,
    pub looks: Arc<Buffer>,
    pub bindings: Arc<Buffer>,
    /// The places in this frame and in the last one. They take turns.
    pub places: Turns,
    /// What writes them.
    pub program: Arc<Program<Dispatch>>,
}

fn bytes<T>(count: u32) -> u64 {
    u64::from(count) * size_of::<T>() as u64
}

impl Bodies {
    /// Everybody in the bind pose. What moves each corner follows with `bind`.
    /// There is room for `open` corners, of which some come and go. `absent`
    /// are not there at first.
    pub fn upload(
        stage: &mut Staging<'_>,
        s: &Scene,
        [end, open]: [usize; 2],
        absent: &[usize],
    ) -> Result<Self> {
        let from = s.people().context("nobody is here")?;
        let all = &s.vertices[from.vertex as usize..end];
        ensure!(all.iter().all(plain), "somebody shines like a lamp");
        let read = Usage::SHADER_DEVICE_ADDRESS;
        let build = read | Usage::ACCELERATION_STRUCTURE_BUILD_INPUT_READ_ONLY_KHR;
        let moves = build | Usage::TRANSFER_SRC;
        let written = read | Usage::STORAGE_BUFFER | Usage::TRANSFER_DST;
        let own = |piece: &Piece| {
            let [start, end] = [piece.range.start, piece.range.end].map(|id| id - from.vertex);
            (end as usize <= all.len()).then_some(start..end)
        };
        let owners = away::owners(s, absent, own);
        Ok(Self {
            from,
            looks: stage.upload_open(all, open, look, read)?,
            bindings: stage.open_room::<Bound>(all.len(), open, written)?,
            places: Turns::upload(stage, (all, open), &owners, place, moves)?,
            program: articulate::corners_program(stage.g)?,
        })
    }

    /// Whether this face of the scene belongs to somebody.
    pub fn has(&self, face: u32) -> bool {
        face >= self.from.triangle
    }

    /// Where these corners of the scene lie here.
    pub fn own(&self, ids: &Range<u32>) -> Range<u32> {
        let [start, end] = [ids.start, ids.end].map(|id| id - self.from.vertex);
        start..end
    }

    /// What moves corners that follow each other.
    pub fn bind(&self, stage: &mut Staging<'_>, first: u32, bound: &[Bound]) -> Result<()> {
        stage.place(bound, &self.bindings, bytes::<Bound>(first))
    }

    /// Other things move some corners from now on.
    pub fn rebind(
        &self,
        stage: &mut Staging<'_>,
        spans: impl IntoIterator<Item = (u32, u32)>,
        items: &[Binding],
    ) -> Result<()> {
        let mut from = 0;
        let runs = spans.into_iter().map(|(at, count)| {
            let run = [from, at, count].map(bytes::<Bound>);
            from += count;
            (run[0], run[1], run[2])
        });
        let runs: Vec<Region> = runs.collect();
        let bound: Vec<_> = items.iter().map(Bound::from).collect();
        stage.share(&bound, [(&runs, &self.bindings)])
    }

    /// The looks of new corners.
    pub fn paint(&self, stage: &mut Staging<'_>, first: u32, new: &[Vertex]) -> Result<()> {
        let looks: Vec<_> = new.iter().map(look).collect();
        stage.place(&looks, &self.looks, bytes::<Look>(first))
    }

    /// What articulate.comp reads and writes in either turn, and where the
    /// first of these corners goes.
    pub fn bound(
        &self,
        own: Range<u32>,
        with: [&Buffer; 4],
    ) -> ([[DescriptorBufferInfo; 6]; 2], u32) {
        let [palette, ties, motion, ways] = with.map(|b| b.desc()[0]);
        let runs = (self.places.both.each_ref()).map(|b| b.run::<Place>(own.clone()));
        let lead = runs[0].1;
        let bindings = self.bindings.desc()[0];
        (
            runs.map(|(new, _)| [bindings, palette, new, ties, motion, ways]),
            lead,
        )
    }

    /// Faces of theirs, which number the corners from the first of all.
    pub fn triangles(
        &self,
        faces: u64,
    ) -> vk::AccelerationStructureGeometryTrianglesDataKHR<'static> {
        let address = |at| vk::DeviceOrHostAddressConstKHR { device_address: at };
        let stride = size_of::<Place>() as u64;
        vk::AccelerationStructureGeometryTrianglesDataKHR::default()
            .vertex_format(vk::Format::R32G32B32_SFLOAT)
            .vertex_data(address(self.points(0)))
            .vertex_stride(stride)
            .max_vertex((self.places.both[0].size / stride - 1) as u32)
            .index_type(vk::IndexType::UINT32)
            .index_data(address(faces))
    }

    /// The places of these corners of the scene, one run behind the other, for
    /// a copy.
    pub fn runs(&self, turn: usize, of: &[Range<u32>]) -> (&Buffer, Vec<vk::BufferCopy>) {
        let mut to = 0;
        let runs = of.iter().map(|ids| {
            let own = self.own(ids);
            let size = bytes::<Place>(own.len() as u32);
            let from = bytes::<Place>(own.start);
            let run = vk::BufferCopy::default().src_offset(from).dst_offset(to);
            to += size;
            run.size(size)
        });
        let runs = runs.collect();
        (&self.places.both[turn], runs)
    }

    /// Where the structures find the places of this turn.
    pub fn points(&self, turn: usize) -> u64 {
        self.places.both[turn].address()
    }

    pub fn bytes(&self) -> u64 {
        let [now, before] = &self.places.both;
        [&self.looks, &self.bindings, now, before]
            .map(|b| b.size)
            .iter()
            .sum()
    }

    pub fn shared(&self, turn: usize) -> Shared {
        Shared {
            looks: self.looks.address(),
            bindings: self.bindings.address(),
            now: self.points(turn),
            before: self.points(turn ^ 1),
            face: self.from.triangle,
            ..Shared::zeroed()
        }
    }
}

/// The way back, as packed.glsl goes it.
#[cfg(test)]
pub(super) fn unfold(code: u32) -> Vec3 {
    let [x, y] = [code as u16, (code >> 16) as u16].map(|v| f32::from(v as i16) / 32767.);
    let z = 1. - x.abs() - y.abs();
    let sign = |v: f32| if v < 0. { -1. } else { 1. };
    let flat = if z < 0. {
        glam::Vec2::new((1. - y.abs()) * sign(x), (1. - x.abs()) * sign(y))
    } else {
        glam::Vec2::new(x, y)
    };
    flat.extend(z).normalize()
}

#[cfg(test)]
mod tests {
    use super::*;
    use glam::Vec4;

    /// The steps of packed.glsl.
    fn unpack(b: &Bound) -> (Vec3, Vec3) {
        let [a, c] = b.rest;
        let steps = [a & 0x1f_ffff, a >> 21 | (c & 0x3ff) << 11, c >> 10];
        let rest = steps.map(|v| (v as i32 - (1 << 20)) as f32 / STEPS);
        (Vec3::from_array(rest), unfold(b.normal))
    }

    /// Points spread evenly over a unit cube.
    fn spread(i: u32) -> Vec3 {
        (Vec3::new(0.754_878, 0.569_84, 0.430_16) * i as f32).fract()
    }

    #[test]
    fn a_corner_comes_back_within_half_a_thousandth_of_a_millimetre() {
        for i in 0..200_000 {
            let rest = Vec3::new(-0.9, -0.9, -0.1) + Vec3::new(1.8, 1.8, 2.2) * spread(i);
            let normal = (spread(3 * i + 1) - 0.5).normalize_or(Vec3::NEG_Z);
            let b = Binding::skin(rest, normal, Default::default());
            let (p, n) = unpack(&Bound::from(&b));
            assert!((p - rest).abs().max_element() < 0.6e-6, "{rest} {p}");
            assert!(n.dot(normal) > 0.999_999, "{normal} {n}");
        }
    }

    #[test]
    fn a_look_keeps_its_place_on_the_maps_and_its_shade() {
        for i in 0..200_000 {
            // From the darkest wool to the brightest of an eye.
            let shade = (spread(i) * 6.1 - 5.5).exp();
            let v = Vertex {
                position: Vec3::ZERO.extend(spread(i).x),
                normal: Vec3::Z.extend(spread(i).y),
                color: shade.extend(0.),
                uv: Vec4::new(1.675e7 - i as f32, i as f32 / 7., -1. - i as f32, -400.25),
            };
            let Look { uv, shade: [a, b] } = look(&v);
            assert_eq!(uv, v.uv.to_array());
            let steps = [a & 4095, a >> 12 & 4095, a >> 24 | (b & 15) << 8];
            let back = steps.map(|c| 2. * (c as f32 / 4095.).powi(2));
            let ratio = Vec3::from_array(back) / shade;
            assert!((ratio - 1.).abs().max_element() < 0.006, "{shade} {ratio}");
            let finish = [b >> 4 & 16383, b >> 18].map(|x| x as f32 / 16383.);
            assert!((finish[0] - v.position.w).abs() < 4e-5);
            assert!((finish[1] - v.normal.w).abs() < 4e-5);
        }
    }
}
