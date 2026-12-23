//! Derive leaf bending planes once at load time, then update only the
//! vertex positions and normals inside the native GPU vertex buffer.
use super::{Staging, Tail, kernel::Kernel};
use crate::{
    gpu::{Buffer, Gpu, Usage},
    motion::Kind,
    scene::{Scene, Vertex},
};
use anyhow::{Context, Result, ensure};
use ash::vk;
use bytemuck::{Pod, Zeroable};
use glam::{Vec3, Vec4};
use std::{collections::BTreeMap, rc::Rc};

#[cfg(test)]
mod tests;

#[derive(Clone, Copy, Zeroable)]
struct Driver {
    rest: Vec3,
    vertex: u32,
    normal: Vec3,
    wind: u32,
    pivot: Vec3,
    phase: f32,
    hinge: Vec3,
    flex: f32,
}

/// A vertex as the card reads it. Whole shoots share a hinge, so each of
/// their vertices needs only the number of it. See deform.comp.
#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct Bound {
    rest: Vec3,
    vertex: u32,
    normal: Vec3,
    hinge: u32,
}

#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct Hinge {
    pivot: Vec3,
    phase: f32,
    axis: Vec3,
    flex: f32,
    /// Roughness and specular weight.
    finish: [f32; 4],
}
const WOOD: u32 = 1 << 31;
const FREE: u32 = 1 << 30;

fn bind(rig: &[Driver], vertices: &[Vertex]) -> Result<(Vec<Bound>, Vec<Hinge>)> {
    let bits = |v: Vec3| v.to_array().map(f32::to_bits);
    let mut hinges = Vec::<Hinge>::new();
    // Wood that moves with its own place needs only the finish.
    let mut free = BTreeMap::new();
    let bound = rig.iter().map(|v| {
        let skin = &vertices[v.vertex as usize];
        let finish = [skin.position.w, skin.normal.w, 0., 0.];
        let leaf = v.wind >> 24 != 0;
        let hinge = if leaf || bits(v.pivot) != bits(v.rest) {
            let hinge = Hinge {
                pivot: v.pivot,
                phase: v.phase,
                axis: v.hinge,
                flex: v.flex,
                finish,
            };
            // The vertices of a shoot follow each other.
            let last = hinges.last().map(bytemuck::bytes_of);
            if last != Some(bytemuck::bytes_of(&hinge)) {
                hinges.push(hinge);
            }
            (hinges.len() - 1) as u32 | if leaf { 0 } else { WOOD }
        } else {
            let place = free.entry(finish.map(f32::to_bits)).or_insert_with(|| {
                hinges.push(Hinge {
                    finish,
                    ..Hinge::zeroed()
                });
                (hinges.len() - 1) as u32
            });
            *place | WOOD | FREE
        };
        Bound {
            rest: v.rest,
            vertex: v.vertex,
            normal: v.normal,
            hinge,
        }
    });
    let bound = bound.collect();
    ensure!(hinges.len() <= FREE as usize, "too many shoots");
    Ok((bound, hinges))
}

#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct Pose {
    time: f32,
    previous: f32,
    height: f32,
    count: u32,
    seek: u32,
    trunk_share: f32,
    crown_wave: [f32; 2],
    stream_prefix: u32,
    position_base: u32,
}
const _: () = assert!(size_of::<Pose>() == 40);

// Some TreeGen twig caps have edges only a few micrometres long. A single
// ulp at crown height can be large relative to their lengths. Evaluate
// motion at one endpoint for these tiny connected groups and add the original
// offsets back. Position keys keep coincident vertices on UV seams together.
type Point = [u32; 3];

#[derive(Default)]
struct WoodOrigins(BTreeMap<Point, Point>);

impl WoodOrigins {
    fn key(p: Vec3) -> Point {
        p.to_array().map(|v| (v + 0.).to_bits())
    }

    fn root(&mut self, p: Vec3) -> Point {
        let start = Self::key(p);
        let mut end = start;
        while let Some(next) = self.0.get(&end) {
            end = *next;
        }
        if end != start {
            self.0.insert(start, end);
        }
        end
    }

    fn link(&mut self, a: Vec3, b: Vec3) {
        // Ground points are absolute constraints. Even a neighbour a few
        // micrometres above the plane would impart some vertical motion.
        if a.z <= 0. || b.z <= 0. {
            return;
        }
        let (a, b) = (self.root(a), self.root(b));
        if a != b {
            self.0.insert(a.max(b), a.min(b));
        }
    }

    fn origin(&mut self, p: Vec3, tolerance: f32) -> Vec3 {
        let q = Vec3::from_array(self.root(p).map(f32::from_bits));
        // Long chains cannot turn an entire branch into a translating patch.
        if p.distance_squared(q) <= 4. * tolerance * tolerance {
            q
        } else {
            p
        }
    }
}

// TreeGen builds each regular grid from the centre of its first UV row.
// The other basal points are the curled sides of the blade. Detailed
// stalks have a ring at the base with one repeated point on the UV seam.
fn endpoint(s: &Scene, blade: &[Driver], weight: u32) -> Vec3 {
    let points = blade.iter().filter(|v| v.wind & 255 == weight);
    let first = points.clone().next().unwrap();
    if weight == 0 || weight == 255 {
        let u = |v: &Driver| s.vertices[v.vertex as usize].uv.x;
        let (lo, hi) = points.clone().fold((u(first), u(first)), |(lo, hi), v| {
            (lo.min(u(v)), hi.max(u(v)))
        });
        let middle = (lo + hi) * 0.5;
        if hi > lo
            && let Some(p) = points.clone().find(|p| (u(p) - middle).abs() < 1e-6)
        {
            return p.rest;
        }
    }
    let mut sum = Vec3::ZERO;
    let mut count = 1;
    for v in points.filter(|v| v.rest != first.rest) {
        sum += v.rest - first.rest;
        count += 1;
    }
    first.rest + sum / count as f32
}

// A detailed compound leaf contains separate mesh islands for its rachis
// and leaflets. TGE1 writes all these vertices together with the same packed
// phase, flex and span. Resolve consecutive runs, never merging separate
// leaves elsewhere in the crown whose packed values happen to collide.
fn bind_blade(s: &Scene, blade: &mut [Driver], normal: Vec3) {
    let weight = |v: &Driver| v.wind & 255;
    let pivot = endpoint(s, blade, blade.iter().map(weight).min().unwrap());
    let head = endpoint(s, blade, blade.iter().map(weight).max().unwrap());
    let hinge = (head - pivot).cross(normal).normalize_or_zero();
    let phase = ((blade[0].wind >> 8) & 255) as f32 / 255. * std::f32::consts::TAU;
    let flex = ((blade[0].wind >> 16) & 255) as f32 / 255.;
    for v in blade {
        // A degenerate or uniformly weighted patch follows the branch alone.
        if hinge == Vec3::ZERO {
            v.wind = 0;
        } else {
            v.pivot = pivot;
            v.hinge = hinge;
            v.phase = phase;
            v.flex = flex;
        }
    }
}

fn drivers(s: &Scene) -> Result<Vec<Driver>> {
    let p = |i: u32| s.vertices[i as usize].position.truncate();
    // Find the foliage span while measuring its height. In a village this
    // excludes millions of immutable vertices before the planted trees.
    let foliage = s.parts.iter().filter(|part| part.kind == Kind::Foliage);
    let (mut first, mut end, mut height) = (s.vertices.len(), 0, 0f32);
    for &id in foliage.clone().flat_map(|part| super::triangles(s, part)) {
        first = first.min(id as usize);
        end = end.max(id as usize + 1);
        height = height.max(p(id).z);
    }
    if end == 0 {
        return Ok(Vec::new());
    }
    let tolerance = (64. * f32::EPSILON * height).min(1e-4);
    let mut wood = WoodOrigins::default();
    let wind = &s.wind[first..end];
    let local = |id: u32| id as usize - first;
    let mut used = vec![false; wind.len()];
    let mut normals = vec![Vec3::ZERO; wind.len()];
    let mut count = 0;
    // Preserve all intervening wind words, including unused vertices and
    // static gaps. Equal phase keys in separate runs are different blades.
    let mut group = vec![0u32; wind.len()];
    for i in 1..wind.len() {
        group[i] = group[i - 1] + u32::from(wind[i - 1] >> 8 != wind[i] >> 8);
    }
    for part in foliage {
        for tri in super::triangles(s, part).chunks_exact(3) {
            for &id in tri {
                let slot = &mut used[local(id)];
                count += usize::from(!*slot);
                *slot = true;
            }
            if tri.iter().any(|&id| s.wind[id as usize] >> 24 != 0) {
                let a = local(tri[0]);
                ensure!(
                    tri.iter().all(|&id| group[local(id)] == group[a]),
                    "inconsistent blade phase, flex or span"
                );
                let e1 = p(tri[1]) - p(tri[0]);
                let e2 = p(tri[2]) - p(tri[0]);
                // Sum once per face. The whole shoot defines the plane,
                // including leaflets whose own attachment has nonzero weight.
                normals[a] += e1.cross(e2);
            } else {
                let [a, b, c] = [p(tri[0]), p(tri[1]), p(tri[2])];
                for (x, y) in [(a, b), (b, c), (c, a)] {
                    if x != y && x.distance_squared(y) < tolerance * tolerance {
                        wood.link(x, y);
                    }
                }
            }
        }
    }
    // Check static ownership after marking every moving vertex. This also
    // catches shared points when static parts occur before the first tree.
    for part in s.parts.iter().filter(|part| part.kind != Kind::Foliage) {
        ensure!(
            super::triangles(s, part).iter().all(|&id| {
                let i = id as usize;
                i < first || i >= end || !used[i - first]
            }),
            "vertex shared by static and deforming geometry"
        );
    }
    let mut out = Vec::with_capacity(count);
    for (offset, live) in used.into_iter().enumerate() {
        if live {
            let i = first + offset;
            let v = s.vertices[i];
            out.push(Driver {
                rest: v.position.truncate(),
                vertex: i as u32,
                normal: v.normal.truncate(),
                wind: s.wind[i],
                pivot: if s.wind[i] >> 24 == 0 {
                    wood.origin(v.position.truncate(), tolerance)
                } else {
                    v.position.truncate()
                },
                phase: 0.,
                hinge: Vec3::ZERO,
                flex: 0.,
            });
        }
    }
    for blade in out.chunk_by_mut(|a, b| group[local(a.vertex)] == group[local(b.vertex)]) {
        if blade[0].wind >> 24 != 0 {
            let normal = blade.iter().map(|v| normals[local(v.vertex)]).sum();
            bind_blade(s, blade, normal);
        }
    }
    Ok(out)
}

/// Drivers are emitted in global vertex order. Retain intervening gaps so
/// one subtraction resolves any foliage corner, including after a seek.
fn previous_span(rig: &[Driver], prefix: u32) -> Result<std::ops::Range<u32>> {
    let first = rig.first().context("empty wind rig")?.vertex;
    let last = rig.last().unwrap().vertex;
    ensure!(first >= prefix, "moving vertex in immutable prefix");
    Ok(first..last + 1)
}

#[test]
fn noncontiguous_planting_keeps_global_ids_and_distinct_blades() -> Result<()> {
    use crate::{motion::Part, scene::Vertex};

    let mut scene = Scene::load(std::path::Path::new("fixtures/room/room.json"))?;
    scene.vertices = vec![Vertex::zeroed(); 15];
    scene.wind = vec![0; 15];
    // Equal packed blade keys on either side of an unrelated static island.
    // Reverse their part order. Drivers must still be ordered by vertex ID.
    scene.indices = vec![0, 1, 2, 9, 10, 11, 6, 7, 8, 3, 4, 5, 12, 13, 14];
    scene.parts = vec![
        Part::new("before", 0, 1, Kind::Static),
        Part::new("second", 1, 1, Kind::Foliage),
        Part::new("between", 2, 1, Kind::Static),
        Part::new("first", 3, 1, Kind::Foliage),
        Part::new("after", 4, 1, Kind::Static),
    ];
    for (start, root, across, along) in [
        (3, Vec3::Z, Vec3::X, Vec3::Y),
        (9, 3. * Vec3::Z, Vec3::Z, Vec3::X),
    ] {
        for (j, p) in [root, root + across, root + along].into_iter().enumerate() {
            scene.vertices[start + j].position = p.extend(1.);
            scene.wind[start + j] = 0x0181_3f00 | [0, 127, 255][j];
        }
    }
    let rig = drivers(&scene)?;
    assert!(rig.iter().map(|v| v.vertex).eq([3, 4, 5, 9, 10, 11]));
    assert_eq!(previous_span(&rig, 0)?, 3..12);
    assert!(
        rig[..3]
            .iter()
            .all(|v| v.pivot == Vec3::Z && v.hinge == Vec3::X)
    );
    assert!(
        rig[3..]
            .iter()
            .all(|v| v.pivot == 3. * Vec3::Z && v.hinge == Vec3::Z)
    );
    // Neither an earlier nor a later static part may share a moving point.
    scene.indices[0] = 3;
    assert!(drivers(&scene).is_err());
    scene.indices[0] = 0;
    scene.indices[14] = 11;
    assert!(drivers(&scene).is_err());
    Ok(())
}

#[test]
fn motion_history_uses_identical_offsets_with_or_without_streaming() -> Result<()> {
    let rig = [2050, 2051, 3080].map(|vertex| Driver {
        vertex,
        ..Driver::zeroed()
    });
    for prefix in [0, 1024, 2048] {
        let span = previous_span(&rig, prefix)?;
        assert_eq!(span, 2050..3081);
        assert!(rig.iter().map(|v| v.vertex - span.start).eq([0, 1, 1030]));
    }
    assert!(previous_span(&rig, 3072).is_err());
    assert!(previous_span(&[], 0).is_err());
    Ok(())
}

#[test]
fn trees_that_set_out_early_stand_where_the_frame_needs_them() {
    // Drawn without a head start, every frame poses its trees.
    let mut trees = Stand::default();
    let leave = |trees: &mut Stand, clock: f32| {
        trees.turn_over();
        trees.set_out(clock);
    };
    let draw = |trees: &mut Stand, clock: [f32; 2]| {
        if !trees.early && trees.plan(clock) != Sway::Still {
            trees.turn_over();
        }
        let plan = trees.plan(clock);
        trees.show(plan, clock[0]);
        (plan, trees.at)
    };
    assert_eq!(draw(&mut trees, [0., 0.]).0, Sway::Still);
    assert_eq!(draw(&mut trees, [1., 0.]).0, Sway::Pose([1., 0.]));
    // A good guess of the next clock is kept, together with its past.
    leave(&mut trees, 1.016);
    assert_eq!(draw(&mut trees, [1.017, 1.]), (Sway::Arrived, [1.016, 1.]));
    leave(&mut trees, 1.033);
    assert_eq!(
        draw(&mut trees, [1.033, 1.017]),
        (Sway::Arrived, [1.033, 1.016])
    );
    // After a hitch they are posed again, still with the past as shown.
    leave(&mut trees, 1.05);
    let late = [1.1, 1.033];
    assert_eq!(draw(&mut trees, late), (Sway::Pose(late), late));
    // A pause sends them back to where they stood, and then holds them.
    leave(&mut trees, 1.116);
    assert_eq!(
        draw(&mut trees, [1.114, 1.1]),
        (Sway::Arrived, [1.116, 1.1])
    );
    leave(&mut trees, 1.13);
    assert_eq!(draw(&mut trees, [1.114, 1.114]).1, [1.116; 2]);
    assert_eq!(draw(&mut trees, [1.114, 1.114]).0, Sway::Still);
    // A seek names a past that was never shown.
    assert_eq!(draw(&mut trees, [7., 6.9]).0, Sway::Pose([7., 6.9]));
    // A clock can also step back and forth between two times.
    for clock in [[6.9, 7.], [7., 6.9], [6.9, 7.]] {
        assert_eq!(draw(&mut trees, clock), (Sway::Pose(clock), clock));
        assert_eq!(trees.live, clock[0]);
    }
}

/// Local positions of everything that deforms, for this frame and for the last
/// one. The two runs take turns, so no pose has to save what it replaces.
/// Whatever holds still has the same positions in both.
pub(super) struct History {
    pub positions: Buffer,
    /// Global ID of the vertex at the start of either run.
    pub base: u32,
    /// Entries from the first run to the second.
    span: u32,
    /// The run that belongs to the current frame.
    pub turn: usize,
}

impl History {
    fn allocate(
        g: &Rc<Gpu>,
        s: &Scene,
        wind: Option<std::ops::Range<u32>>,
        prefix: u32,
        threads: Option<&Tail>,
    ) -> Result<Option<Self>> {
        let mut span = wind;
        let end = s.surfaces(threads).len();
        for actor in &s.actors {
            // Threads keep a history of their own.
            let pieces = actor.pieces.iter().map(|p| &p.range);
            let pieces = pieces.filter(|r| (r.start as usize) < end);
            for range in pieces.chain(actor.spare.iter().map(|s| &s.vertices)) {
                if let Some(use_range) = &mut span {
                    use_range.start = use_range.start.min(range.start);
                    use_range.end = use_range.end.max(range.end);
                } else {
                    span = Some(range.clone());
                }
            }
        }
        let Some(ids) = span else { return Ok(None) };
        ensure!(
            ids.start >= prefix && ids.end as usize <= end,
            "invalid deformation history range"
        );
        // Both runs start where any card can start a binding.
        let span = ids.len().next_multiple_of(256 / size_of::<Vec4>());
        let bytes = (2 * span * size_of::<Vec4>()) as u64;
        Ok(Some(Self {
            positions: Buffer::new(g, bytes, Usage::STORAGE_BUFFER | Usage::TRANSFER_SRC, false)?,
            base: ids.start,
            span: span as u32,
            turn: 0,
        }))
    }

    /// Where these vertices lie in the run of either turn, and the place of
    /// the first one within that binding.
    pub fn runs(&self, ids: std::ops::Range<u32>) -> ([vk::DescriptorBufferInfo; 2], u32) {
        let place = |turn: u32| {
            let shift = turn * self.span;
            let [start, end] = [ids.start, ids.end].map(|id| id - self.base + shift);
            self.positions.run::<Vec4>(start..end)
        };
        let [(first, lead), (second, _)] = [0, 1].map(place);
        ([first, second], lead)
    }

    /// Where the positions of the last frame lie.
    #[cfg(test)]
    pub fn past(&self) -> vk::BufferCopy {
        let bytes = u64::from(self.span) * size_of::<Vec4>() as u64;
        vk::BufferCopy::default()
            .src_offset((self.turn as u64 ^ 1) * bytes)
            .size(bytes)
    }

    /// Subtract this from a global vertex ID for its entry in the last frame.
    /// The difference may wrap.
    pub fn previous_base(&self) -> u32 {
        let past = self.turn as u32 ^ 1;
        self.base.wrapping_sub(past * self.span)
    }
}

/// How far the trees of a frame may stand from its clock, in seconds. They
/// can set out before that clock is read. A leaf moves 0.1 mm meanwhile.
const SLACK: f32 = 0.004;

/// Where the trees stand in time.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
struct Stand {
    /// Times of the positions in the run of this frame and in the other run.
    at: [f32; 2],
    /// Time of the vertices and their structures.
    live: f32,
    /// Clock of the last frame, and the time its trees stood at.
    seen: [f32; 2],
    /// Set out for a frame that has not come yet.
    early: bool,
}

/// What a frame has to do about its trees.
#[derive(Clone, Copy, Debug, PartialEq)]
pub(super) enum Sway {
    Still,
    /// They set out before the frame and stand where it needs them.
    Arrived,
    /// Pose them at the first time, with the second one as their past.
    Pose([f32; 2]),
}

impl Stand {
    fn plan(&self, [now, before]: [f32; 2]) -> Sway {
        let [clock, stood] = self.seen;
        let place = |t: f32| if t == clock { stood } else { t };
        let past = place(before);
        let near = now != clock && (now - self.at[0]).abs() <= SLACK;
        let live = if self.early && near && self.at[1] == past {
            self.at[0]
        } else {
            place(now)
        };
        // A clock that returns to the frame before last finds both runs right,
        // but the vertices still stand where that last frame had them.
        if [live, past] != self.at || live != self.live {
            Sway::Pose([live, past])
        } else if self.early {
            Sway::Arrived
        } else {
            Sway::Still
        }
    }

    fn turn_over(&mut self) {
        self.at.swap(0, 1);
    }

    fn stand(&mut self, times: [f32; 2]) {
        self.at = times;
        self.live = times[0];
    }

    fn set_out(&mut self, clock: f32) {
        self.stand([clock, self.at[1]]);
        self.early = true;
    }

    fn show(&mut self, plan: Sway, clock: f32) {
        if let Sway::Pose(times) = plan {
            self.stand(times);
        }
        self.seen = [clock, self.at[0]];
        self.early = false;
    }
}

pub(super) struct Deformer {
    kernel: Kernel<Pose>,
    _rig: [Buffer; 2],
    position_base: u32,
    stream_prefix: u32,
    count: u32,
    height: f32,
    trunk_share: f32,
    stand: Stand,
}

impl Deformer {
    pub fn upload(
        g: &Rc<Gpu>,
        stage: &mut Staging<'_>,
        s: &Scene,
        vertices: &Buffer,
        stream_prefix: u32,
        threads: Option<&Tail>,
    ) -> Result<(Option<Self>, Option<History>)> {
        if !s.parts.iter().any(|part| part.kind == Kind::Foliage) {
            let history = History::allocate(g, s, None, stream_prefix, threads)?;
            return Ok((None, history));
        }
        ensure!(
            s.wind.len() == s.vertices.len(),
            "expected one wind word per vertex"
        );
        let data = drivers(s)?;
        let history = previous_span(&data, stream_prefix)?;
        let height = data
            .iter()
            .map(|v| v.rest.z)
            .fold(0f32, f32::max)
            .max(0.001);
        let count = data.len() as u32;
        // Bound axial compression for unusually broad crowns. The elder's
        // main trunk carries 80% of the deflection at the crown centre.
        let radius = data
            .iter()
            .map(|v| v.rest.truncate().length_squared())
            .fold(0f32, f32::max)
            .sqrt();
        let trunk_share = (height / height.max(radius)).min(0.8);
        let (bound, hinges) = bind(&data, &s.vertices)?;
        let rig = [
            stage.upload(&bound, Usage::empty())?,
            stage.upload(&hinges, Usage::empty())?,
        ];
        let end = history.end;
        let history = History::allocate(g, s, Some(history), stream_prefix, threads)?.unwrap();
        let shader = include_bytes!(concat!(env!("OUT_DIR"), "/deform.spv"));
        // Bodies follow in the same two buffers and move at the same time.
        let (live, _) = vertices.run::<Vertex>(0..end - stream_prefix);
        let ([a, b], _) = history.runs(history.base..end);
        let [bound, hinges] = rig.each_ref().map(|b| b.desc()[0]);
        let rigged = |new, old| [bound, live, new, old, hinges];
        let out = Self {
            kernel: Kernel::new(g, shader, [rigged(a, b), rigged(b, a)])?,
            _rig: rig,
            position_base: history.base,
            stream_prefix,
            count,
            height,
            trunk_share,
            stand: Stand::default(),
        };
        Ok((Some(out), Some(history)))
    }

    pub fn initial(&self, cmd: vk::CommandBuffer) {
        // Fill every referenced position in both runs with the bind pose.
        self.dispatch(cmd, 0, [0.; 2], true);
    }

    /// The positions of the current frame become those of the last one.
    pub fn turn_over(&mut self) {
        self.stand.turn_over();
    }

    /// What a frame at this clock needs, given the clock of the last one.
    pub fn plan(&self, clock: [f32; 2]) -> Sway {
        self.stand.plan(clock)
    }

    /// Follow the plan of a frame in the run of its turn. Returns whether the
    /// live trees moved.
    pub fn advance(&mut self, cmd: vk::CommandBuffer, turn: usize, plan: Sway, clock: f32) -> bool {
        let old = self.stand.live;
        if let Sway::Pose(times) = plan {
            self.dispatch(cmd, turn, times, times[1] != self.stand.at[1]);
        }
        self.stand.show(plan, clock);
        self.stand.live != old
    }

    /// The trees are under way for a frame that has not come yet.
    pub fn early(&self) -> bool {
        self.stand.early
    }

    /// Set out for the clock the next frame will most likely read.
    pub fn set_out(&mut self, cmd: vk::CommandBuffer, turn: usize, clock: f32) {
        self.dispatch(cmd, turn, [clock, self.stand.at[1]], false);
        self.stand.set_out(clock);
    }

    /// The live trees already stand there.
    pub fn stands_at(&self, clock: f32) -> bool {
        self.stand.live == clock
    }

    /// The other run already holds the past, except after a seek.
    fn dispatch(&self, cmd: vk::CommandBuffer, turn: usize, times: [f32; 2], seek: bool) {
        let pose = Pose {
            time: times[0],
            previous: times[1],
            height: self.height,
            count: self.count,
            seek: u32::from(seek),
            trunk_share: self.trunk_share,
            // Wind at the crown centre, shared by all trunk cross sections.
            crown_wave: times.map(|t| {
                0.29 + 0.68 * (1.72 * t + 0.06 * self.height).sin()
                    + 0.31 * (2.45 * t + 0.91 * self.height).sin()
            }),
            stream_prefix: self.stream_prefix,
            position_base: self.position_base,
        };
        self.kernel
            .dispatch(cmd, turn, &pose, self.count.div_ceil(128));
    }
}
