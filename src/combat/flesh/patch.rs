//! A piece of surface taken out of a body or a garment to be cut. Every rule
//! here depends on positions alone, so both sides of a texture seam and the
//! untouched faces around the piece still meet afterwards.
use super::{look::random, nets::each, rig::Hold};
use crate::people::cloth::Attachment;
use glam::{Mat3, Vec3, Vec4};
use std::{
    collections::{HashMap, HashSet},
    hash::{BuildHasherDefault, Hasher},
};

pub(super) const NEW: u32 = u32::MAX;

/// What a blade goes through. Cloth parts a little wider for each layer
/// below it, and its edge leaves thread ends of about this length.
#[derive(Clone, Copy, PartialEq)]
pub(super) enum Kind {
    Skin,
    Cloth { over: f32, thread: f32 },
}

impl Kind {
    /// Leather. It keeps its shape close to the cut.
    pub fn tough(self) -> bool {
        matches!(self, Self::Cloth { thread, .. } if thread <= 0.)
    }
}

#[derive(Clone, Copy)]
pub(super) struct Node {
    /// Where the point was before any wound, in the bind pose.
    pub rest: Vec3,
    /// How far every wound together has moved it.
    pub shift: Vec3,
    pub normal: Vec3,
    pub colour: Vec4,
    pub uv: Vec4,
    pub rough: f32,
    pub spec: f32,
    pub tie: Attachment,
    /// Which loose piece it belongs to. 0 for the man himself.
    pub piece: u8,
    pub hold: Hold,
    /// Its number in the sheet while nothing about it has changed.
    pub old: u32,
}

/// Along the warp and the weft of a face of woven cloth, either way round.
fn weave(corners: [Node; 3]) -> Option<[Vec3; 2]> {
    let [a, b, c] = corners.map(|n| (n.place(), n.uv.truncate().truncate()));
    let (e, f) = (b.0 - a.0, c.0 - a.0);
    let (s, t) = (b.1 - a.1, c.1 - a.1);
    let warp = (e * t.y - f * s.y).try_normalize()?;
    let weft = (f * s.x - e * t.x).try_normalize()?;
    (warp.dot(weft).abs() < 0.7).then_some([warp, weft])
}

/// Where skin outside every chart lay at rest, in the steps that its two
/// coordinates count, and its part of the body. See `packed` in
/// tools/people/skin.py.
fn unpacked(uv: Vec4) -> Option<(Vec3, u32)> {
    let [a, b] = [uv.x as u32, uv.y as u32];
    let place = [a & 0xffff, (a >> 16) | (b >> 16) << 8, b & 0x3fff];
    let place = Vec3::from_array(place.map(|v| v as f32));
    // Opened tissue can have the same two there, but counts down from -400 in
    // the last one.
    (uv.z == -1. && uv.x > 0. && uv.w > -100.).then_some((place, b >> 14 & 3))
}

fn packed(place: Vec3, part: u32) -> [f32; 2] {
    let [x, y, z] = place.round().to_array().map(|v| v as u32);
    let words = [x | (y & 255) << 16, z | part << 14 | (y >> 8) << 16];
    words.map(|w| w as f32)
}

impl Node {
    /// A point part of the way along an edge. The result is the same from
    /// either end.
    fn between(a: &Self, b: &Self, t: f32) -> Self {
        let (a, b, t) = if before(a.rest, b.rest) {
            (a, b, t)
        } else {
            (b, a, 1. - t)
        };
        let mut tie = a.tie;
        if a.tie.corner == b.tie.corner {
            for (to, end) in tie.uv.iter_mut().zip(b.tie.uv) {
                *to = (f32::from(*to) + (f32::from(end) - f32::from(*to)) * t).round() as u16;
            }
        }
        // The address of a picture must arrive exactly. The slightest rounding
        // would send the shader somewhere else.
        let mut uv = Vec4::select(a.uv.cmpeq(b.uv), a.uv, a.uv.lerp(b.uv, t));
        if let (Some(from), Some(to)) = (unpacked(a.uv), unpacked(b.uv)) {
            [uv.x, uv.y] = packed(from.0.lerp(to.0, t), from.1);
        }
        Self {
            rest: a.rest.lerp(b.rest, t),
            shift: a.shift.lerp(b.shift, t),
            normal: a.normal.lerp(b.normal, t).normalize_or(a.normal),
            colour: a.colour.lerp(b.colour, t),
            uv,
            rough: a.rough + (b.rough - a.rough) * t,
            spec: a.spec + (b.spec - a.spec) * t,
            tie,
            piece: a.piece,
            hold: a.hold,
            old: NEW,
        }
    }

    pub fn place(&self) -> Vec3 {
        self.rest + self.shift
    }
}

fn before(a: Vec3, b: Vec3) -> bool {
    a.to_array() < b.to_array()
}

#[derive(Clone, Copy)]
pub(super) struct Face {
    pub ids: [u32; 3],
    /// Its number in the sheet while it is still whole.
    pub old: u32,
}

#[derive(Clone, Default)]
pub(super) struct Patch {
    pub nodes: Vec<Node>,
    pub faces: Vec<Face>,
    /// Faces of the sheet that this piece replaces.
    pub lifted: Vec<u32>,
}

type Edge = (u32, u32);
fn edge(a: u32, b: u32) -> Edge {
    (a.min(b), a.max(b))
}

/// Quick hashing for point numbers.
#[derive(Default)]
pub(super) struct Mix(u64);

impl Hasher for Mix {
    fn write(&mut self, bytes: &[u8]) {
        for &b in bytes {
            self.write_u32(u32::from(b));
        }
    }

    fn write_u32(&mut self, v: u32) {
        self.0 = (self.0.rotate_left(26) ^ u64::from(v)).wrapping_mul(0x9e37_79b9_7f4a_7c15);
    }

    fn finish(&self) -> u64 {
        self.0 ^ (self.0 >> 32)
    }
}

pub(super) type Map<K, V> = HashMap<K, V, BuildHasherDefault<Mix>>;
pub(super) type Set<K> = HashSet<K, BuildHasherDefault<Mix>>;

/// Points that hang together share a number.
pub(super) struct Groups(Vec<u32>);

impl Groups {
    pub fn new(count: usize, faces: impl Iterator<Item = [u32; 3]>) -> Self {
        let mut groups = Self((0..count as u32).collect());
        for [a, b, c] in faces {
            groups.join(a, b);
            groups.join(b, c);
        }
        groups
    }

    fn join(&mut self, a: u32, b: u32) {
        let (a, b) = (self.of(a), self.of(b));
        self.0[a.max(b) as usize] = a.min(b);
    }

    pub fn of(&mut self, mut i: u32) -> u32 {
        while self.0[i as usize] != i {
            let up = self.0[self.0[i as usize] as usize];
            self.0[i as usize] = up;
            i = up;
        }
        i
    }
}

impl Patch {
    /// Whether a face goes back exactly as it was.
    pub fn kept(&self, f: &Face) -> bool {
        f.old != NEW && f.ids.iter().all(|&i| self.nodes[i as usize].old != NEW)
    }

    /// Divide the faces next to each new edge point. Looks at some of the
    /// faces and returns the ones that are new.
    fn divide(&mut self, points: &Map<Edge, u32>, faces: &[u32]) -> Vec<u32> {
        let mut fresh = Vec::with_capacity(3 * points.len());
        for &f in faces {
            let ids = self.faces[f as usize].ids;
            let on: [Option<u32>; 3] =
                std::array::from_fn(|k| points.get(&edge(ids[k], ids[(k + 1) % 3])).copied());
            if on == [None; 3] {
                continue;
            }
            // The first part takes the place of the whole.
            let mut place = Some(f);
            let nodes = &self.nodes;
            let faces = &mut self.faces;
            let mut add = |a, b, c| {
                let face = Face {
                    ids: [a, b, c],
                    old: NEW,
                };
                if let Some(f) = place.take() {
                    faces[f as usize] = face;
                    fresh.push(f);
                } else {
                    fresh.push(faces.len() as u32);
                    faces.push(face);
                }
            };
            match on.iter().flatten().count() {
                1 => {
                    let k = on.iter().position(Option::is_some).unwrap();
                    let [a, b, c] = std::array::from_fn(|j| ids[(k + j) % 3]);
                    let m = on[k].unwrap();
                    add(a, m, c);
                    add(m, b, c);
                }
                2 => {
                    // Turn the face until its whole edge is the last one.
                    let k = (on.iter().position(Option::is_none).unwrap() + 1) % 3;
                    let [a, b, c] = std::array::from_fn(|j| ids[(k + j) % 3]);
                    let (m, n) = (on[k].unwrap(), on[(k + 1) % 3].unwrap());
                    add(m, b, n);
                    let at = |i: u32| nodes[i as usize].rest;
                    if at(a).distance_squared(at(n)) < at(m).distance_squared(at(c)) {
                        add(a, m, n);
                        add(a, n, c);
                    } else {
                        add(a, m, c);
                        add(m, n, c);
                    }
                }
                _ => {
                    let [m, n, o] = on.map(Option::unwrap);
                    let [a, b, c] = ids;
                    add(a, m, o);
                    add(m, b, n);
                    add(o, n, c);
                    add(m, n, o);
                }
            }
        }
        fresh
    }

    /// Halve edges until none is longer than the size wanted at its middle.
    /// An infinite size leaves an edge alone.
    pub fn refine(&mut self, size: impl Fn(Vec3) -> f32) {
        // An edge short enough once stays so. Only new faces have others.
        let mut faces: Vec<u32> = (0..self.faces.len() as u32).collect();
        for _ in 0..9 {
            let mut points = Map::default();
            let mut seen = Set::default();
            for &f in &faces {
                let ids = self.faces[f as usize].ids;
                for k in 0..3 {
                    let e = edge(ids[k], ids[(k + 1) % 3]);
                    if !seen.insert(e) {
                        continue;
                    }
                    let (a, b) = (&self.nodes[e.0 as usize], &self.nodes[e.1 as usize]);
                    let limit = size((a.rest + b.rest) * 0.5);
                    if a.rest.distance_squared(b.rest) > limit * limit {
                        let middle = Node::between(a, b, 0.5);
                        points.insert(e, self.nodes.len() as u32);
                        self.nodes.push(middle);
                    }
                }
            }
            if points.is_empty() {
                break;
            }
            faces = self.divide(&points, &faces);
        }
    }

    /// Put an edge wherever the piece crosses a plane inside `region`, and
    /// tell on which side each node lies. Nodes closer than `snap` move onto
    /// the plane.
    pub fn split(
        &mut self,
        origin: Vec3,
        normal: Vec3,
        snap: f32,
        region: impl Fn(Vec3) -> bool,
    ) -> Vec<i8> {
        let height = |p: Vec3| (p - origin).dot(normal);
        let mut side: Vec<i8> = self
            .nodes
            .iter_mut()
            .map(|n| {
                let h = height(n.rest);
                if h.abs() < snap && region(n.rest) {
                    n.rest -= normal * h;
                    n.old = NEW;
                    0
                } else if h < 0. {
                    -1
                } else {
                    1
                }
            })
            .collect();
        let mut points = Map::default();
        for i in 0..self.faces.len() {
            let ids = self.faces[i].ids;
            for k in 0..3 {
                let e = edge(ids[k], ids[(k + 1) % 3]);
                if side[e.0 as usize] * side[e.1 as usize] != -1 || points.contains_key(&e) {
                    continue;
                }
                let (mut a, mut b) = (&self.nodes[e.0 as usize], &self.nodes[e.1 as usize]);
                if before(b.rest, a.rest) {
                    (a, b) = (b, a);
                }
                let (from, to) = (height(a.rest), height(b.rest));
                let mut middle = Node::between(a, b, from / (from - to));
                if !region(middle.rest) {
                    continue;
                }
                middle.rest -= normal * height(middle.rest);
                points.insert(e, self.nodes.len() as u32);
                self.nodes.push(middle);
                side.push(0);
            }
        }
        let all: Vec<u32> = (0..self.faces.len() as u32).collect();
        self.divide(&points, &all);
        side
    }

    /// Which side of the last split a face lies on.
    pub fn face_side(&self, face: &Face, side: &[i8]) -> i8 {
        let sum: i8 = face.ids.iter().map(|&i| side[i as usize]).sum();
        if sum < 0 { -1 } else { 1 }
    }

    /// Edges that the last split left on its plane, as the lower side has
    /// them.
    pub fn rim(&self, side: &[i8]) -> Vec<[Vec3; 2]> {
        let mut rim = vec![];
        for face in self.faces.iter().filter(|f| self.face_side(f, side) < 0) {
            for k in 0..3 {
                let ends = [face.ids[k], face.ids[(k + 1) % 3]];
                if ends.iter().all(|&i| side[i as usize] == 0) {
                    rim.push(ends.map(|i| self.nodes[i as usize].rest));
                }
            }
        }
        rim
    }

    /// Give both sides their own copy of each node on the plane that is open.
    /// Returns every node of the new edges.
    pub fn part(&mut self, side: &mut Vec<i8>, open: impl Fn(Vec3) -> bool) -> Vec<u32> {
        let mut other = Map::default();
        for i in 0..self.faces.len() {
            if self.face_side(&self.faces[i], side) < 0 {
                continue;
            }
            for k in 0..3 {
                let id = self.faces[i].ids[k];
                if side[id as usize] != 0 || !open(self.nodes[id as usize].rest) {
                    continue;
                }
                self.faces[i].ids[k] = *other.entry(id).or_insert_with(|| {
                    let mut copy = self.nodes[id as usize];
                    copy.old = NEW;
                    self.nodes.push(copy);
                    side.push(1);
                    self.nodes.len() as u32 - 1
                });
                self.faces[i].old = NEW;
            }
        }
        let mut edge = Vec::with_capacity(2 * other.len());
        for (id, copy) in other {
            side[id as usize] = -1;
            edge.extend([id, copy]);
        }
        edge
    }

    /// Drop what the blade cut free of a garment and nothing else holds, such
    /// as the tip of a lace or half a stitch. `edge` is where it went through.
    pub fn shed(&mut self, side: &[i8], edge: &[u32]) {
        const SIZE: f32 = 0.006;
        let mut groups = Groups::new(self.nodes.len(), self.faces.iter().map(|f| f.ids));
        // Both sides of a seam are one point, but not both sides of the cut.
        let mut first = Map::default();
        for (i, node) in self.nodes.iter().enumerate() {
            let [x, y, z] = node.rest.to_array().map(f32::to_bits);
            let same = *first.entry((x, y, z, side[i] > 0)).or_insert(i as u32);
            groups.join(same, i as u32);
        }
        let mut cut: Map<u32, [Vec3; 2]> = Map::default();
        for &i in edge {
            cut.insert(groups.of(i), [Vec3::INFINITY, Vec3::NEG_INFINITY]);
        }
        for i in 0..self.nodes.len() {
            if let Some([low, high]) = cut.get_mut(&groups.of(i as u32)) {
                *low = low.min(self.nodes[i].rest);
                *high = high.max(self.nodes[i].rest);
            }
        }
        self.faces.retain(|f| {
            let size = cut.get(&groups.of(f.ids[0]));
            size.is_none_or(|[low, high]| low.distance(*high) > SIZE)
        });
    }

    /// Thread ends along the edges of cut cloth, once it has moved. They leave
    /// it along the warp and the weft, and each falls apart into two fibres.
    pub fn fray(&mut self, side: &mut Vec<i8>, edge: &[u32], length: f32) {
        const APART: f32 = 0.00052;
        let cut: Set<u32> = edge.iter().copied().collect();
        for f in 0..self.faces.len() {
            let ids = self.faces[f].ids;
            let Some(k) = (0..3).find(|&k| {
                let ends = [ids[k], ids[(k + 1) % 3]];
                ends.iter().all(|i| cut.contains(i))
            }) else {
                continue;
            };
            let corners = std::array::from_fn(|j| self.nodes[ids[(k + j) % 3] as usize]);
            let [a, b, c] = corners;
            let along = b.place() - a.place();
            let run = along.length();
            let Some(along) = along.try_normalize() else {
                continue;
            };
            let into = (a.place() - c.place()).reject_from_normalized(along);
            let Some(into) = into.try_normalize() else {
                continue;
            };
            let place = ((a.rest + b.rest) * 5e5).as_ivec3();
            let here = side[ids[k] as usize];
            let ways = weave(corners).unwrap_or([into, along]);
            for (system, way) in ways.into_iter().enumerate() {
                let share = way.dot(into);
                let way = way * share.signum();
                let salt = 211 + 5003 * system as u32;
                let count = (run * share.abs() / APART + random(place, salt - 10)) as u32;
                for n in 0..count {
                    let dice = |k: u32| random(place, salt + 31 * n + k);
                    let root = Node::between(&a, &b, dice(0));
                    let up = root.normal;
                    let aside = way.cross(up).normalize_or(along);
                    let long = length * (0.3 + 0.5 * dice(1) + 1.4 * dice(2).powi(5));
                    // A thread keeps the crimp of the weave and droops.
                    let turn = |from: Vec3, k: u32, much: f32| {
                        let off = aside * (dice(k) - 0.5) + up * (dice(k + 1) - 0.55);
                        (from + off * much).normalize()
                    };
                    let first = turn(way, 3, 0.5);
                    let second = turn(first, 5, 1.1);
                    let wide = 0.00012 + 0.00004 * dice(7);
                    // Its foot fills the gap that a slanting edge leaves.
                    let foot = along * (wide / share.abs().max(0.3));
                    let foot = foot * aside.dot(along).signum();
                    let middle = first * (0.4 * long);
                    let end = middle + second * (0.35 * long);
                    let fibre = |k: u32, to: f32| {
                        let way = turn(second + aside * (0.3 * to), k, 1.2);
                        end + aside * (0.6 * to * wide) + way * (long * (0.15 + 0.3 * dice(k + 2)))
                    };
                    let start = self.nodes.len() as u32;
                    for (offset, bend) in [
                        (-foot, way),
                        (foot, way),
                        (middle - aside * wide, first),
                        (middle + aside * wide, first),
                        (end - aside * wide, second),
                        (end, second),
                        (end + aside * wide, second),
                        (fibre(8, -1.), second),
                        (fibre(11, 1.), second),
                    ] {
                        self.nodes.push(Node {
                            shift: root.shift + offset,
                            normal: up.reject_from_normalized(bend).normalize_or(up),
                            ..root
                        });
                        side.push(here);
                    }
                    for ids in [
                        [0, 1, 3],
                        [0, 3, 2],
                        [2, 3, 5],
                        [2, 5, 4],
                        [3, 6, 5],
                        [4, 5, 7],
                        [5, 6, 8],
                    ] {
                        self.faces.push(Face {
                            ids: ids.map(|i| start + i),
                            old: NEW,
                        });
                    }
                }
            }
        }
    }

    /// Move the nodes, and turn their normals with the surface.
    pub fn displace(&mut self, side: &[i8], warp: impl Fn(Vec3, i8) -> Vec3 + Sync) {
        const E: f32 = 1e-4;
        each(&mut self.nodes, 0, &|i, n: &mut Node| {
            let side = side[i];
            let at = warp(n.rest, side);
            if at == Vec3::ZERO {
                return;
            }
            let slope = |axis: Vec3| {
                (warp(n.rest + axis * E, side) - warp(n.rest - axis * E, side)) / (2. * E)
            };
            let j = Mat3::from_cols(
                Vec3::X + slope(Vec3::X),
                Vec3::Y + slope(Vec3::Y),
                Vec3::Z + slope(Vec3::Z),
            );
            let turned = Mat3::from_cols(
                j.y_axis.cross(j.z_axis),
                j.z_axis.cross(j.x_axis),
                j.x_axis.cross(j.y_axis),
            ) * n.normal;
            n.normal = turned.normalize_or(n.normal);
            n.shift += at;
            n.old = NEW;
        });
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Its rest place is packed into whole numbers there, which nobody may mix
    /// as they are.
    #[test]
    fn skin_without_a_chart_keeps_its_place_between_two_corners() {
        let mut ends = sheet([0, 0], [1, 1]).nodes;
        // The words of 48 bits that skin.py writes for these places.
        let places = [[-212.4f32, 38.2, 211.7], [-209.1, 41.9, 214.6]];
        for (node, mm) in ends.iter_mut().zip(places) {
            let x = ((mm[0] + 1024.) * 32.).round() as u32;
            let y = ((mm[1] + 64.) * 32.).round() as u32;
            let z = ((mm[2] + 512.) * 16.).round() as u32;
            node.uv.x = (x + ((y & 255) << 16)) as f32;
            node.uv.y = (z + (1 << 14) + ((y >> 8) << 16)) as f32;
            node.uv.z = -1.;
        }
        for t in [0., 0.25, 0.5, 0.9, 1.] {
            let node = Node::between(&ends[0], &ends[1], t);
            let (place, part) = unpacked(node.uv).unwrap();
            for (k, per) in [32., 32., 16.].into_iter().enumerate() {
                let shift = [1024., 64., 512.][k];
                let want = places[0][k] + (places[1][k] - places[0][k]) * t;
                assert!((place[k] / per - shift - want).abs() < 0.07, "{t} {k}");
            }
            assert!(part == 1 && node.uv.x.fract() == 0. && node.uv.y.fract() == 0.);
        }
    }

    /// A flat sheet between two corners in millimetres, in square cells.
    fn sheet(low: [i32; 2], high: [i32; 2]) -> Patch {
        let [w, h] = [high[0] - low[0] + 1, high[1] - low[1] + 1];
        let mut patch = Patch::default();
        for i in 0..w * h {
            let place = [low[0] + i % w, low[1] + i / w].map(|v| v as f32 / 1000.);
            patch.nodes.push(Node {
                rest: Vec3::new(place[0], place[1], 0.),
                shift: Vec3::ZERO,
                normal: Vec3::Z,
                colour: Vec4::ZERO,
                uv: Vec4::ZERO,
                rough: 0.,
                spec: 0.,
                tie: bytemuck::Zeroable::zeroed(),
                piece: 0,
                hold: Hold::Soft,
                old: i as u32,
            });
        }
        for i in (0..w * (h - 1)).filter(|i| i % w < w - 1) {
            let [a, b, c, d] = [i, i + 1, i + 1 + w, i + w].map(|k| k as u32);
            for ids in [[a, b, c], [a, c, d]] {
                patch.faces.push(Face { ids, old: 0 });
            }
        }
        patch
    }

    #[test]
    fn a_new_point_keeps_the_address_of_its_picture() {
        let patch = sheet([0, 0], [1, 1]);
        let (mut a, mut b) = (patch.nodes[0], patch.nodes[1]);
        for address in [1_234_568., 14_680_063., 60_000_016.] {
            a.uv = Vec4::new(0.31, 0.77, address, 0.);
            b.uv = Vec4::new(0.35, 0.71, address, 0.);
            for k in 0..200 {
                let uv = Node::between(&a, &b, k as f32 / 199.).uv;
                assert_eq!((uv.z, uv.w), (address, 0.));
                assert!((0.3099..0.3501).contains(&uv.x));
            }
        }
        // Tissue counts millimetres there instead.
        a.uv = Vec4::new(0., 0., -1., -400.);
        b.uv = Vec4::new(0., 0., -1.5, -402.);
        let uv = Node::between(&a, &b, 0.5).uv;
        assert!((uv.z + 1.25).abs() < 1e-6 && (uv.w + 401.).abs() < 1e-3);
        // Fat and the hard part of a bone have the mark of plain skin.
        a.uv = Vec4::new(12.3, -7.9, -1., -401.);
        b.uv = Vec4::new(12.8, -8.2, -1., -403.);
        let uv = Node::between(&a, &b, 0.5).uv;
        assert!(uv.abs_diff_eq(Vec4::new(12.55, -8.05, -1., -402.), 1e-3));
    }

    #[test]
    fn thread_ends_leave_a_cut_along_the_weave() {
        let mut patch = sheet([-8, -8], [8, 8]);
        // More threads of the weft than of the warp end at this edge.
        let [warp, weft] = [Vec3::new(0.6, 0.8, 0.), Vec3::new(-0.8, 0.6, 0.)];
        for n in &mut patch.nodes {
            n.uv = Vec4::new(n.rest.dot(weft), n.rest.dot(warp), 0.001, 0.) * 40.;
        }
        patch.refine(|p| 0.0004 + 0.13 * p.x.abs());
        let mut side = patch.split(Vec3::ZERO, Vec3::X, 0.00005, |_| true);
        let edge = patch.part(&mut side, |_| true);
        let whole = patch.faces.len();
        patch.fray(&mut side, &edge, 0.002);
        assert_eq!(side.len(), patch.nodes.len());
        let mut ends = [0; 2];
        for thread in patch.faces[whole..].chunks_exact(7) {
            let first = thread[0].ids[0];
            let at = |k: u32| patch.nodes[(first + k) as usize].place();
            let way = (at(2) + at(3) - at(0) - at(1)).normalize();
            let [a, b] = [warp, weft].map(|w| way.dot(w).abs());
            assert!(a.max(b) > 0.9, "a thread ran off to {way}");
            assert!(
                way.x * f32::from(side[first as usize]) < 0.,
                "into the cloth"
            );
            ends[usize::from(b > a)] += 1;
        }
        // Both sides of 16 mm, with a thread every 0.52 mm.
        assert!(
            (25..50).contains(&ends[0]) && (38..60).contains(&ends[1]),
            "{ends:?}"
        );
    }

    #[test]
    fn a_split_sheet_has_no_gaps_and_its_sides_share_no_point() {
        let mut patch = sheet([-8, -8], [8, 8]);
        // Across the grid at a slant, so that every kind of face is divided.
        let normal = Vec3::new(0.8, 0.6, 0.);
        let origin = Vec3::new(0.0003, 0.0002, 0.);
        let height = |p: Vec3| (p - origin).dot(normal);
        patch.refine(|p| 0.0004 + 0.13 * height(p).abs());
        let mut side = patch.split(origin, normal, 0.00005, |_| true);
        patch.part(&mut side, |_| true);
        let mut uses: Map<(u32, u32), i32> = Map::default();
        let mut area = 0.;
        for f in &patch.faces {
            let [a, b, c] = f.ids.map(|i| patch.nodes[i as usize].rest);
            let face = (b - a).cross(c - a).z;
            assert!(face > 0., "a face turned over");
            area += 0.5e6 * face;
            let sides = f.ids.map(|i| side[i as usize]);
            assert!(sides[0] == sides[1] && sides[1] == sides[2]);
            for k in 0..3 {
                *uses.entry((f.ids[k], f.ids[(k + 1) % 3])).or_insert(0) += 1;
            }
        }
        assert!((area - 256.).abs() < 0.01, "area {area}");
        for (&(a, b), &n) in &uses {
            assert_eq!(n, 1);
            if !uses.contains_key(&(b, a)) {
                let [a, b] = [a, b].map(|i| patch.nodes[i as usize].rest);
                let rim = |p: Vec3| p.x.abs().max(p.y.abs()) > 0.0079;
                let cut = |p: Vec3| height(p).abs() < 1e-6;
                assert!(rim(a) && rim(b) || cut(a) && cut(b), "a gap at {a} {b}");
            }
        }
    }

    #[test]
    fn the_tip_of_a_lace_falls_out_and_a_strap_stays() {
        let longest = |past: i32| {
            let mut patch = sheet([-20, 0], [past, 2]);
            let mut side = patch.split(Vec3::splat(0.0001), Vec3::X, 0.00001, |_| true);
            let edge = patch.part(&mut side, |_| true);
            patch.shed(&side, &edge);
            let ends = patch.faces.iter().flat_map(|f| f.ids);
            ends.map(|i| patch.nodes[i as usize].rest.x)
                .fold(f32::MIN, f32::max)
        };
        assert!((longest(4) - 0.0001).abs() < 1e-6);
        assert!((longest(12) - 0.012).abs() < 1e-6);
    }
}
