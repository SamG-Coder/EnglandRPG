//! How the card keeps the corners and faces of everything but people. All of
//! them lie there for as long as the scene does, so they are packed.
//!
//! A corner takes 36 bytes in place of 64. Its place and its position on the
//! maps stay exact. Its normal is a point on an unfolded octahedron, and its
//! colour has half precision. The map, the way it blends and the lamp are the
//! same all over a surface: they are a number in a short list.
//!
//! Sixty-four faces that follow each other use corners that lie close
//! together. Each such group names its lowest corner, and the others count
//! from there in as few bytes as their distance needs.
use super::{Buffer, Staging, Usage, bodies::direction};
use crate::{
    bulk,
    crowd::GRAIN,
    scene::{Vertex, crowd::GROUP as FACES},
};
use anyhow::{Context, Result, ensure};
use bytemuck::{Pod, Zeroable};
use std::{
    collections::{BTreeMap, BTreeSet},
    sync::{Arc, Mutex},
};

/// See packed.glsl.
#[repr(C)]
#[derive(Clone, Copy, Debug, PartialEq, Pod, Zeroable)]
pub(crate) struct Corner {
    pub place: [f32; 3],
    pub normal: u32,
    uv: [f32; 2],
    colour: [u16; 3],
    rough: u16,
    specular: u16,
    kind: u16,
}
const _: () = assert!(size_of::<Corner>() == crate::site::PACKED);

/// How many kinds fit into the list, see corners.glsl.
const KINDS: usize = 4096;
/// Marks earth. The other bits say how much of either layer shows.
const EARTH: u16 = 1 << 15;

/// Map, blending and lamp of a corner.
type Kind = [u32; 3];

/// Every kind of surface in a scene.
pub(crate) struct Kinds(BTreeMap<Kind, u16>);

fn earth(v: &Vertex) -> bool {
    v.uv.z == 0. && (-2. ..=-1.).contains(&v.uv.w) && v.color.w == 0.
}

fn kind(v: &Vertex) -> Kind {
    [v.uv.z, v.uv.w, v.color.w].map(f32::to_bits)
}

/// The nearest half float to a number that is not negative.
fn half(x: f32) -> u16 {
    const SMALLEST: f32 = 1. / 16384.;
    let x = x.clamp(0., 65504.);
    if x < SMALLEST {
        (x * 16_777_216.).round() as u16
    } else {
        (((x.to_bits() + (1 << 12)) >> 13) - (112 << 10)) as u16
    }
}

impl Kinds {
    pub fn of(all: &[Vertex]) -> Result<Self> {
        let kinds = Mutex::new(BTreeSet::new());
        bulk::check(all, |_, piece| {
            let mut own = BTreeSet::new();
            let mut last = None;
            for v in piece.iter().filter(|v| !earth(v)) {
                let kind = kind(v);
                if last != Some(kind) {
                    last = Some(kind);
                    own.insert(kind);
                }
            }
            kinds.lock().expect("a list of kinds").append(&mut own);
            Ok(())
        })?;
        let kinds = kinds.into_inner().expect("a list of kinds");
        ensure!(
            kinds.len() <= KINDS,
            "{} kinds of surface, and room for {KINDS}",
            kinds.len()
        );
        Ok(Self(kinds.into_iter().zip(0..).collect()))
    }

    pub fn corner(&self, v: &Vertex) -> Corner {
        let share = |x: f32| (x.clamp(0., 1.) * 65535.).round() as u16;
        let [r, g, b, _] = v.color.to_array().map(half);
        Corner {
            place: v.position.truncate().to_array(),
            normal: direction(v.normal.truncate()),
            uv: v.uv.truncate().truncate().to_array(),
            colour: [r, g, b],
            rough: share(v.position.w),
            specular: share(v.normal.w),
            kind: if earth(v) {
                EARTH | ((v.uv.w + 2.) * 32767.).round() as u16
            } else {
                self.0[&kind(v)]
            },
        }
    }

    /// The list at the head of the faces.
    fn words(&self) -> Vec<u32> {
        let mut words: Vec<_> = self.0.keys().flatten().copied().collect();
        words.resize(3 * KINDS, 0);
        words
    }
}

/// Faces in a group.
const GROUP: usize = FACES as usize;
/// What the two highest bits of a group say: the corners of its faces take
/// one, two or four bytes each.
const BYTE: u32 = 0;
const PAIR: u32 = 1 << 30;
const WHOLE: u32 = 2 << 30;

/// Groups that follow each other. Two words for each: its lowest corner with
/// the size of the others, and where they begin among `words`.
#[derive(Default)]
struct Groups {
    heads: Vec<[u32; 2]>,
    words: Vec<u32>,
}

impl Groups {
    fn of(ids: &[u32]) -> Self {
        let mut all = Self::default();
        for group in ids.chunks(3 * GROUP) {
            let low = group.iter().copied().min().unwrap_or(0);
            let far = group.iter().copied().max().unwrap_or(0) - low;
            let from = all.words.len() as u32;
            let (size, each) = match far {
                0..=0xff => (BYTE, 4),
                0x100..=0xffff => (PAIR, 2),
                _ => (WHOLE, 1),
            };
            let bits = 32 / each;
            // A whole number counts from zero, so its bits stay as they are.
            let low = if size == WHOLE { 0 } else { low };
            all.words.extend(group.chunks(each).map(|some| {
                let place = |(k, id): (usize, &u32)| (id - low) << (k * bits % 32);
                some.iter().enumerate().map(place).fold(0, |a, b| a | b)
            }));
            all.heads.push([low | size, from]);
        }
        all
    }

    /// All cores pack them together.
    fn pack(ids: &[u32]) -> Self {
        const PIECE: usize = 3 * GROUP * 4096;
        let mut pieces = Vec::new();
        pieces.resize_with(ids.len().div_ceil(PIECE), Self::default);
        rayon_core::scope(|s| {
            for (piece, ids) in pieces.iter_mut().zip(ids.chunks(PIECE)) {
                s.spawn(move |_| *piece = Self::of(ids));
            }
        });
        let mut all = Self::default();
        all.heads.reserve(ids.len().div_ceil(3 * GROUP));
        all.words
            .reserve(pieces.iter().map(|p| p.words.len()).sum());
        for piece in pieces {
            let from = all.words.len() as u32;
            let heads = piece.heads.iter().map(|[low, at]| [*low, from + at]);
            all.heads.extend(heads);
            all.words.extend(piece.words);
        }
        all
    }
}

/// What the shaders read of every face, behind the list of kinds.
pub(super) struct Faces {
    pub buffer: Arc<Buffer>,
    /// The first of those that wounds can change and that structures read
    /// again and again. They lie there as whole numbers.
    first: u32,
    /// The byte where that one begins.
    from: u64,
    /// Faces that come and go: the first one, how many there are and the byte
    /// where they begin.
    near: Vec<(u32, u32, u64)>,
}

impl Faces {
    /// `near` are the first face and the number of those that come and go.
    /// `theirs` are the faces of people behind `still`. Their corners count
    /// from the first one that people have.
    pub fn upload(
        stage: &mut Staging<'_>,
        kinds: &Kinds,
        still: &[u32],
        theirs: &[u32],
        corner: u32,
        near: &[(u32, u32)],
    ) -> Result<Self> {
        ensure!(
            theirs.iter().all(|&id| id >= corner),
            "somebody shares a corner with something else"
        );
        // A group that people share with something else is whole as well.
        let open = if theirs.is_empty() {
            still.len()
        } else {
            still.len() / (3 * GROUP) * (3 * GROUP)
        };
        let (packed, shared) = still.split_at(open);
        let mut groups = Groups::pack(packed);
        ensure!(still.iter().all(|&id| id < PAIR), "too many corners");
        let count = shared.len() + theirs.len();
        let start = groups.words.len();
        let whole = (0..count.div_ceil(3 * GROUP)).map(|k| start + 3 * GROUP * k);
        for at in whole {
            groups.heads.push([WHOLE, u32::try_from(at)?]);
        }
        let mut head = kinds.words();
        let last = near
            .last()
            .map_or(0, |(first, count)| (first + count) as usize);
        let begin = head.len() + 2 * groups.heads.len().max(last.div_ceil(GROUP));
        for [low, at] in &groups.heads {
            head.extend([*low, u32::try_from(begin + *at as usize)?]);
        }
        let words = begin + start + count;
        // Between them lie the numbers of hair, which has no faces here.
        let (mut all, mut far) = (words, vec![]);
        for &(first, count) in near {
            ensure!(
                first.is_multiple_of(FACES) && 2 * first as usize / GROUP + 3 * KINDS >= head.len(),
                "faces out of order"
            );
            head.resize(3 * KINDS + 2 * first as usize / GROUP, 0);
            all = all.next_multiple_of(GRAIN as usize);
            for group in 0..count.div_ceil(FACES) as usize {
                head.extend([WHOLE, u32::try_from(all + 3 * GROUP * group)?]);
            }
            far.push((first, count, 4 * all as u64));
            all += 3 * count as usize;
        }
        head.resize(begin, 0);
        let usage =
            Usage::SHADER_DEVICE_ADDRESS | Usage::ACCELERATION_STRUCTURE_BUILD_INPUT_READ_ONLY_KHR;
        let buffer = stage.open_room::<u32>(words, all, usage)?;
        let bytes = |words: usize| 4 * words as u64;
        stage.place(&head, &buffer, 0)?;
        if start != 0 {
            stage.place(&groups.words, &buffer, bytes(begin))?;
        }
        let from = bytes(begin + start);
        if !shared.is_empty() {
            stage.place(shared, &buffer, from)?;
        }
        stage.carry_each(
            theirs,
            |id| id - corner,
            &buffer,
            from + bytes(shared.len()),
        )?;
        Ok(Self {
            buffer,
            first: u32::try_from(open / 3)?,
            from,
            near: far,
        })
    }

    /// Where in the buffer a face of somebody lies.
    pub fn place(&self, face: u32) -> Result<u64> {
        let far = self
            .near
            .iter()
            .find(|it| (it.0..it.0 + it.1).contains(&face));
        if let Some((first, _, from)) = far {
            return Ok(from + 12 * u64::from(face - first));
        }
        let after = face.checked_sub(self.first);
        let after = after.context("a face that never changes")?;
        Ok(self.from + 12 * u64::from(after))
    }
}

#[cfg(test)]
impl Kinds {
    /// The steps of corners.glsl.
    pub fn open(&self, c: &Corner) -> Vertex {
        use glam::{Vec2, Vec3, Vec4};
        let whole = |h: u16| {
            let (e, m) = (i32::from(h >> 10), f32::from(h & 1023));
            if e == 0 {
                m / 16_777_216.
            } else {
                (1. + m / 1024.) * 2f32.powi(e - 15)
            }
        };
        let share = |x: u16| f32::from(x) / 65535.;
        let [map, mode, lamp] = if c.kind & EARTH != 0 {
            [0., f32::from(c.kind ^ EARTH) / 32767. - 2., 0.]
        } else {
            let own = self.0.iter().find(|(_, at)| **at == c.kind);
            own.expect("a kind in the list").0.map(f32::from_bits)
        };
        let [u, v] = c.uv;
        Vertex {
            position: Vec3::from(c.place).extend(share(c.rough)),
            normal: super::bodies::unfold(c.normal).extend(share(c.specular)),
            color: Vec3::from(c.colour.map(whole)).extend(lamp),
            uv: Vec4::from((Vec2::new(u, v), map, mode)),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use glam::{Vec3, Vec4};

    /// Points spread evenly over a unit cube.
    fn spread(i: u32) -> Vec3 {
        (Vec3::new(0.754_878, 0.569_84, 0.430_16) * i as f32).fract()
    }

    fn scene() -> Vec<Vertex> {
        let kinds = [
            [-1., 0., 0.],
            [-2., -400.25, 0.],
            [1.6182e8, 0., 3.],
            [4.1e7, 1.333, 0.],
        ];
        let corner = |i: u32| {
            let [map, mode, lamp] = match i % 5 {
                4 => [0., -1. - spread(i).z, 0.],
                k => kinds[k as usize],
            };
            Vertex {
                position: (spread(i) * 900. - 450.).extend(spread(i).x),
                normal: (spread(3 * i + 1) - 0.5)
                    .normalize_or(Vec3::NEG_Z)
                    .extend(spread(i).y),
                color: (spread(i) * 9.4 - 7.).exp().extend(lamp),
                uv: Vec4::new(-7172.2 + i as f32 / 7., 911.4 - i as f32, map, mode),
            }
        };
        (0..200_000).map(corner).collect()
    }

    #[test]
    fn a_corner_comes_back_as_it_was() {
        let all = scene();
        let kinds = Kinds::of(&all).unwrap();
        assert_eq!(kinds.0.len(), 4);
        for v in &all {
            let back = kinds.open(&kinds.corner(v));
            assert_eq!(back.position.truncate(), v.position.truncate());
            assert_eq!(back.uv.truncate(), v.uv.truncate());
            assert_eq!(back.color.w, v.color.w);
            let mode = (back.uv.w - v.uv.w).abs();
            assert!(if earth(v) { mode < 1.7e-5 } else { mode == 0. });
            assert!((back.position.w - v.position.w).abs() < 8e-6);
            assert!((back.normal.w - v.normal.w).abs() < 8e-6);
            assert!(back.normal.truncate().dot(v.normal.truncate()) > 0.999_999);
            // A shade on a screen has steps eight times as wide at least.
            let ratio = back.color.truncate() / v.color.truncate();
            assert!((ratio - 1.).abs().max_element() < 0.0005);
        }
        // Both ends of the earth are exact, and so are black and white.
        let mut v = all[4];
        for mode in [-2., -1.] {
            v.uv.w = mode;
            v.color = Vec4::new(0., 1., 0.5, 0.);
            (v.position.w, v.normal.w) = (0., 1.);
            let back = kinds.open(&kinds.corner(&v));
            assert_eq!((back.uv, back.color), (v.uv, v.color));
            assert_eq!((back.position.w, back.normal.w), (0., 1.));
        }
    }

    #[test]
    fn half_floats_are_the_nearest_ones() {
        for (x, code) in [
            (0., 0),
            (-1., 0),
            (1., 0x3c00),
            (0.5, 0x3800),
            (65504., 0x7bff),
            (1e9, 0x7bff),
            (6.103_515_6e-5, 0x0400),
            (5.960_464_5e-8, 1),
            (1.000_4, 0x3c00),
            (1.000_6, 0x3c01),
            (1.999_9, 0x4000),
        ] {
            assert_eq!(half(x), code, "{x}");
        }
    }

    /// The steps of corners.glsl.
    fn corner(words: &[u32], face: usize, k: usize) -> u32 {
        let head = 3 * KINDS + 2 * (face / GROUP);
        let (low, place) = (words[head], words[head + 1] as usize);
        let bits = 8 << (low >> 30);
        let bit = (3 * (face % GROUP) + k) * bits;
        let word = words[place + bit / 32] >> (bit % 32);
        (low & (PAIR - 1))
            + if bits == 32 {
                word
            } else {
                word & ((1 << bits) - 1)
            }
    }

    #[test]
    fn every_face_finds_its_corners() {
        // Close together, farther apart and all over the scene.
        let ids: Vec<u32> = (0..3 * (3 * GROUP as u32 + 17))
            .map(|i| match i as usize / (3 * GROUP) {
                0 => 1_000_000 + i % 256,
                1 => 77 + i * 311 % 65_536,
                2 => i * 7_919_311 % (1 << 28),
                _ => (1 << 30) - 1 - i % 3,
            })
            .collect();
        let Groups { heads, words } = Groups::pack(&ids);
        let sizes: Vec<_> = heads.iter().map(|h| h[0] >> 30).collect();
        assert_eq!(sizes, [0, 1, 2, 0]);
        assert_eq!(words.len(), 48 + 96 + 192 + (3 * 17usize).div_ceil(4));
        let mut all = vec![0; 3 * KINDS];
        let begin = all.len() + 2 * heads.len();
        all.extend(heads.iter().flat_map(|h| [h[0], h[1] + begin as u32]));
        all.extend(words);
        for (i, id) in ids.iter().enumerate() {
            assert_eq!(corner(&all, i / 3, i % 3), *id);
        }
    }
}
