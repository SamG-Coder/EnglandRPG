//! Swept walking and eye height on the room mesh and exported site surfaces.

mod chase;
pub(crate) mod lofts;

use crate::{
    motion::{Kind, Time},
    people::treads,
    scene::Scene,
};
use glam::{Vec2, Vec3};
use std::sync::Arc;

const RADIUS: f32 = 0.22;
const CLEARANCE: f32 = RADIUS + 0.0005;
pub const EYE: f32 = 1.60;
/// Whoever is suddenly not clear steps aside by so many metres at most. The
/// rings round him in which he looks for a place grow by this factor.
const ASIDE: f32 = 3.;
const RINGS: [f32; 2] = [0.02, 1.1];
/// How fast one takes the steps of a stair, up and down, at a walk and at a
/// run, in metres a second along the ground.
const STAIRS: [[f32; 2]; 2] = [[0.72, 0.85], [1.05, 1.25]];
/// And no more than so many steps in a second at a walk and at a run. On one
/// as steep as a ladder a walk is slower still, by so many for each metre that
/// it rises on a metre beyond the usual.
const QUICK: [f32; 2] = [3., 4.2];
const USUAL: f32 = 0.6;
const SLOWER: f32 = 1.8;
/// Whoever is faster than this runs, in metres a second.
const RUNS: f32 = 2.5;

#[derive(Clone, Copy)]
struct Rect {
    lo: Vec2,
    hi: Vec2,
}

impl Rect {
    fn empty() -> Self {
        Self {
            lo: Vec2::INFINITY,
            hi: Vec2::NEG_INFINITY,
        }
    }

    fn include(&mut self, p: Vec2) {
        self.lo = self.lo.min(p);
        self.hi = self.hi.max(p);
    }

    fn solid(self) -> Obstacle {
        Obstacle {
            centre: 0.5 * (self.lo + self.hi),
            along: Vec2::X,
            half: 0.5 * (self.hi - self.lo),
        }
    }

    fn separation(self, p: Vec2) -> Vec2 {
        p - p.clamp(self.lo, self.hi)
    }

    // A disk swept against a rectangle touches a straight side or a
    // quarter-circle. Check the whole segment, including on a long frame.
    fn sweep(self, p: Vec2, v: Vec2, hit: &mut Contact) {
        let end = p + v * hit.fraction;
        // At a rounded corner, rounding p after a contact can make a
        // tangent look very slightly inward. Re-hitting at t=0 would
        // consume all six sweeps without moving. At live walking speed
        // this threshold is under a micrometre, well inside the skin.
        let grazing = 16. * f32::EPSILON * CLEARANCE * v.abs().max_element();
        if p.max(end).cmplt(self.lo - CLEARANCE).any()
            || p.min(end).cmpgt(self.hi + CLEARANCE).any()
            || self.separation(p).dot(v) >= -grazing
        {
            return;
        }
        for i in 0..2 {
            if v[i] == 0. {
                continue;
            }
            let sign = -v[i].signum();
            let side = if sign > 0. { self.hi[i] } else { self.lo[i] };
            if (p[i] - side) * sign < 0. {
                continue;
            }
            // Starting in the half-millimetre skin is a zero-time
            // contact. Keep tangential motion even at very low speeds.
            let u = ((side + sign * CLEARANCE - p[i]) / v[i]).max(0.);
            let j = 1 - i;
            let on_side = p[j] + u * v[j];
            if u < hit.fraction && (self.lo[j]..=self.hi[j]).contains(&on_side) {
                hit.fraction = u;
                hit.normal = Vec2::AXES[i] * sign;
            }
        }
        for x in [self.lo.x, self.hi.x] {
            for y in [self.lo.y, self.hi.y] {
                let q = p - Vec2::new(x, y);
                let b = -v.dot(q);
                if b <= 0. {
                    continue;
                }
                let c = q.length_squared() - CLEARANCE * CLEARANCE;
                let disc = b * b - v.length_squared() * c;
                if disc <= 0. {
                    continue;
                }
                let u = c.max(0.) / (b + disc.sqrt());
                if u < hit.fraction {
                    hit.fraction = u;
                    hit.normal = (q + u * v).normalize_or_zero();
                }
            }
        }
    }
}

struct Contact {
    fraction: f32,
    normal: Vec2,
}

/// Upright, moveable solid. The walker's disk stays round in its frame.
/// Sweeping the same side and corner tests there keeps narrow clearances
/// when a leaf is oblique and the long axis of a carried load is turning.
#[derive(Clone, Copy, Debug)]
pub struct Obstacle {
    pub centre: Vec2,
    pub along: Vec2,
    pub half: Vec2,
}

impl Obstacle {
    fn project(self, v: Vec2) -> Vec2 {
        Vec2::new(v.dot(self.along), v.dot(self.along.perp()))
    }
    fn rect(self) -> Rect {
        Rect {
            lo: -self.half,
            hi: self.half,
        }
    }
    /// The two corners of the upright box round it.
    fn corners(self) -> [Vec2; 2] {
        let half = self.along.abs() * self.half.x + self.along.perp().abs() * self.half.y;
        [self.centre - half, self.centre + half]
    }
    pub fn distance(self, p: Vec2) -> f32 {
        self.rect()
            .separation(self.project(p - self.centre))
            .length()
    }
    fn sweep(self, p: Vec2, v: Vec2, hit: &mut Contact) {
        let mut local = Contact {
            fraction: hit.fraction,
            normal: Vec2::ZERO,
        };
        self.rect()
            .sweep(self.project(p - self.centre), self.project(v), &mut local);
        if local.fraction < hit.fraction {
            hit.fraction = local.fraction;
            hit.normal = self.along.rotate(local.normal);
        }
    }
    pub fn intersects(self, other: Self) -> bool {
        fn apart(a: Obstacle, b: Obstacle) -> bool {
            let d = a.project(b.centre - a.centre).abs();
            let r = a.project(b.along).abs();
            let radius = b.half.x * r + b.half.y * Vec2::new(r.y, r.x);
            d.cmpgt(a.half + radius).any()
        }
        !apart(self, other) && !apart(other, self)
    }
}

// The floor in tools/blender/aperture_shell.py is an indexed, row-major
// 161 by 167 height field. Verify its layout before using direct indexing.
#[derive(Clone)]
struct Floor {
    bounds: Rect,
    scale: Vec2,
    cols: usize,
    heights: Vec<f32>,
}

impl Floor {
    const COLS: usize = 161;
    const ROWS: usize = 167;

    fn read(scene: &Scene, ids: &[u32]) -> Option<Self> {
        let first = *ids.first()? as usize;
        let points = scene.vertices.get(first..first + Self::COLS * Self::ROWS)?;
        let lo = points.first()?.position.truncate().truncate();
        let hi = points.last()?.position.truncate().truncate();
        let scale = Vec2::new((Self::COLS - 1) as f32, (Self::ROWS - 1) as f32) / (hi - lo);
        if !scale.is_finite()
            || scale.min_element() <= 0.
            || ids.len() != 6 * (Self::COLS - 1) * (Self::ROWS - 1)
        {
            return None;
        }
        for (i, v) in points.iter().enumerate() {
            let col = i % Self::COLS;
            let row = i / Self::COLS;
            let xy = v.position.truncate().truncate();
            if !(lo + Vec2::new(col as f32, row as f32) / scale).abs_diff_eq(xy, 1.0e-5) {
                return None;
            }
            if col + 1 < Self::COLS && row + 1 < Self::ROWS {
                let j = (i + first) as u32;
                let k = j + Self::COLS as u32;
                let start = (row * (Self::COLS - 1) + col) * 6;
                if ids[start..start + 6] != [j, j + 1, k + 1, j, k + 1, k] {
                    return None;
                }
            }
        }
        Some(Self {
            bounds: Rect { lo, hi },
            scale,
            cols: Self::COLS,
            heights: points.iter().map(|v| v.position.z).collect(),
        })
    }

    fn sample(&self, xy: Vec2) -> f32 {
        let grid = (xy - self.bounds.lo) * self.scale;
        let cell = grid.floor();
        let uv = grid - cell;
        let i = cell.y as usize * self.cols + cell.x as usize;
        let z = &self.heights;
        let a = z[i];
        let d = z[i + self.cols + 1];
        if uv.x >= uv.y {
            a * (1. - uv.x) + z[i + 1] * (uv.x - uv.y) + d * uv.y
        } else {
            a * (1. - uv.y) + z[i + self.cols] * (uv.y - uv.x) + d * uv.x
        }
    }

    // Smooth the small grit frequencies under a 16 cm footprint. The
    // shoulder clearance also keeps all nine samples inside the grid.
    fn support(&self, p: Vec2) -> f32 {
        let mut z = 0.;
        for y in -1..=1 {
            for x in -1..=1 {
                z += self.sample(p + 0.08 * Vec2::new(x as f32, y as f32));
            }
        }
        z / 9.
    }
}

fn root(parent: &mut [usize], mut i: usize) -> usize {
    while parent[i] != i {
        parent[i] = parent[parent[i]];
        i = parent[i];
    }
    i
}

/// A leaf that hangs in its frame, and how far down and up it reaches.
#[derive(Clone, Copy, Debug)]
pub struct Shut {
    pub solid: Obstacle,
    pub heights: [f32; 2],
}

/// A copy shares the large part, which never changes once it is prepared.
#[derive(Clone)]
pub struct Footing {
    floor: Floor,
    blocks: Vec<Rect>,
    /// So many of them, the last ones, were put there later (`Footing::put`).
    added: usize,
    /// These came after the barriers of a short step were gathered.
    /// Whoever moves can make `moving` anew.
    later: Vec<Obstacle>,
    pub moving: Vec<Obstacle>,
    /// The leaves near the player that are shut (src/viewer/living/doors.rs).
    pub doors: Vec<Shut>,
    /// The stairs or the upper room where the player is.
    pub aloft: Option<lofts::Aloft>,
    /// The two corners of each leaf of the gate where it stands open.
    leaves: Vec<[Vec2; 2]>,
    home: Vec2,
    camera: Option<Arc<chase::Geometry>>,
    /// The pond, and what is solid for whoever wades into it.
    water: Option<Arc<chase::Water>>,
    /// Whoever moves next may go into the water. All others stay on the bank.
    pub wades: bool,
}

impl Footing {
    pub(crate) fn level([lo, hi]: [Vec2; 2], home: Vec2) -> Option<Self> {
        if !(hi - lo).cmpgt(Vec2::splat(1.)).all() {
            return None;
        }
        let floor = Self {
            floor: Floor {
                bounds: Rect { lo, hi },
                scale: (hi - lo).recip(),
                cols: 2,
                heights: vec![0.; 4],
            },
            blocks: vec![],
            added: 0,
            later: vec![],
            doors: vec![],
            aloft: None,
            moving: vec![],
            leaves: vec![],
            home,
            camera: None,
            water: None,
            wades: false,
        };
        floor.clear(home).then_some(floor)
    }

    /// The same level floor with solids on it: west, south, east and north.
    #[cfg(test)]
    pub(crate) fn with_solids(mut self, solids: &[[f32; 4]]) -> Self {
        self.blocks.extend(solids.iter().map(|&[x, y, u, v]| Rect {
            lo: Vec2::new(x, y),
            hi: Vec2::new(u, v),
        }));
        self
    }

    /// The same level floor so high.
    #[cfg(test)]
    pub(crate) fn lies_at(mut self, high: f32) -> Self {
        self.floor.heights.fill(high);
        self
    }

    /// The same level floor on a slope that rises by so much each metre.
    #[cfg(test)]
    pub(crate) fn rising(mut self, grade: Vec2) -> Self {
        let Rect { lo, hi } = self.floor.bounds;
        for (i, z) in self.floor.heights.iter_mut().enumerate() {
            let corner = Vec2::new((i % 2) as f32, (i / 2) as f32);
            *z = grade.dot(lo + (hi - lo) * corner);
        }
        self
    }

    /// The same level floor with six steps, each so high and so long, that
    /// go up to the south from its middle to a landing of three metres, and
    /// down again.
    #[cfg(test)]
    pub(crate) fn stepped(mut self, high: f32, long: f32) -> Self {
        const CELL: f32 = 0.0625;
        let Rect { lo, hi } = self.floor.bounds;
        let rows = ((hi.y - lo.y) / CELL) as usize + 1;
        let whole = 12. * long + 3.;
        let height = |row: usize| {
            let far = -(lo.y + row as f32 * CELL);
            let step = (far.min(whole - far) / long + 1e-3).floor() + 1.;
            high * step.clamp(0., 6.)
        };
        self.floor.scale = Vec2::new((hi.x - lo.x).recip(), CELL.recip());
        self.floor.heights = (0..2 * rows).map(|i| height(i / 2)).collect();
        self
    }

    pub fn new(scene: &Scene) -> Option<Self> {
        if scene.site.is_none()
            && let Some(bounds) = scene.level_deck()
        {
            return Self::level(bounds, scene.camera.eye.truncate());
        }
        if let Some(site) = &scene.site {
            // The export has it open.
            let leaves = (site.gate.as_ref()).map_or(vec![], |gate| gate.obstacles().to_vec());
            let ground = Self {
                camera: None,
                water: None,
                wades: false,
                floor: Floor {
                    bounds: Rect {
                        lo: site.lower.into(),
                        hi: site.upper(),
                    },
                    scale: Vec2::splat(site.pitch.recip()),
                    cols: site.shape[0],
                    heights: site.height_mm.iter().map(|&z| z as f32 * 0.001).collect(),
                },
                blocks: site
                    .barriers
                    .iter()
                    .map(|&[x, y, u, v]| Rect {
                        lo: Vec2::new(x, y),
                        hi: Vec2::new(u, v),
                    })
                    .collect(),
                leaves: leaves.iter().map(|leaf| leaf.corners()).collect(),
                moving: leaves,
                home: scene.camera.eye.truncate(),
                added: 0,
                later: vec![],
                doors: vec![],
                aloft: None,
            };
            return ground.clear(ground.home).then_some(ground);
        }
        let find = |label: &str| scene.parts.iter().position(|p| p.name.starts_with(label));
        let floor_id = find("Floor | trodden earth")?;
        let shutter = find("Shutter | three boards")?;
        if scene.parts[shutter].kind != Kind::Rigid {
            return None;
        }
        let indices = |i: usize| scene.corners(&scene.parts[i]);
        let floor = Floor::read(scene, indices(floor_id))?;
        let point = |id: u32| scene.vertices[id as usize].position.truncate();
        let mut blocks = Vec::new();
        let mut parent: Vec<_> = (0..scene.vertices.len()).collect();
        let mut groups = vec![usize::MAX; parent.len()];
        // Split at disconnected pieces after removing overhead geometry.
        // One box for the entire roof, for instance, would fill the room.
        for (i, part) in scene.parts.iter().enumerate() {
            if i == floor_id
                || i == shutter
                || matches!(
                    part.kind,
                    Kind::Emitter | Kind::Fill | Kind::Foliage | Kind::Skinned | Kind::Head
                )
                || part.name.starts_with("Margins |")
            {
                continue;
            }
            if part.kind != Kind::Static {
                return None;
            }
            let within_height = |t: &&[u32]| t.iter().any(|&j| point(j).z <= 1.85);
            for t in indices(i).chunks_exact(3).filter(within_height) {
                let a = root(&mut parent, t[0] as usize);
                for &k in &t[1..] {
                    let b = root(&mut parent, k as usize);
                    parent[b] = a;
                }
            }
            for t in indices(i).chunks_exact(3).filter(within_height) {
                let a = root(&mut parent, t[0] as usize);
                if groups[a] == usize::MAX {
                    groups[a] = blocks.len();
                    blocks.push(Rect::empty());
                }
                for &k in t {
                    blocks[groups[a]].include(point(k).truncate());
                }
            }
        }

        // Bound the angular motion between neighbouring shutter poses by
        // the circular segment height, 0.5 * chord * tan(angle / 4).
        let mut sweep = Rect::empty();
        let mut chord: f32 = 0.;
        let mut seen = vec![false; scene.vertices.len()];
        let shutter_points: Vec<_> = indices(shutter)
            .iter()
            .filter(|&&id| !std::mem::replace(&mut seen[id as usize], true))
            .map(|&id| point(id))
            .collect();
        // At 32 intervals the validated motion limit guarantees a turn
        // below 180 degrees per interval. Require the room's vertical hinge.
        let at = |k| Some(scene.pose(Time::at(k as f32 / 32.)).ok()?.transforms[shutter]);
        let first = at(1)?;
        if !first.z_axis.truncate().abs_diff_eq(Vec3::Z, 1.0e-6)
            || !(first * first).abs_diff_eq(at(2)?, 1.0e-6)
        {
            return None;
        }
        let angle = first.x_axis.x.clamp(-1., 1.).acos();
        for k in 0..=32 {
            let m = at(k)?;
            for &p in &shutter_points {
                let q = m.transform_point3(p);
                if k == 1 {
                    chord = chord.max(q.distance(p));
                }
                sweep.include(q.truncate());
            }
        }
        let pad = 0.5 * chord * (angle * 0.25).tan() + 0.0001;
        blocks.push(Rect {
            lo: sweep.lo - pad,
            hi: sweep.hi + pad,
        });

        let room = Self {
            camera: None,
            water: None,
            wades: false,
            floor,
            blocks,
            added: 0,
            later: Vec::new(),
            doors: Vec::new(),
            aloft: None,
            moving: Vec::new(),
            leaves: Vec::new(),
            home: scene.camera.eye.truncate(),
        };
        room.clear(room.home).then_some(room)
    }

    /// Something stands there from now on. Nobody walks through it, and
    /// everybody can see past it.
    pub(crate) fn put(&mut self, solid: Obstacle) {
        let [lo, hi] = solid.corners();
        self.blocks.push(Rect { lo, hi });
        self.added += 1;
        if self.camera.is_some() {
            self.later.push(solid);
        }
    }

    fn others(&self) -> impl Iterator<Item = &Obstacle> {
        let doors = self.doors.iter().map(|it| &it.solid);
        self.moving.iter().chain(&self.later).chain(doors)
    }

    /// The two corners of the ground.
    pub(crate) fn bounds(&self) -> [Vec2; 2] {
        [self.floor.bounds.lo, self.floor.bounds.hi]
    }

    /// The two corners of everything solid that never moves.
    pub(crate) fn solids(&self) -> impl Iterator<Item = [Vec2; 2]> + '_ {
        self.blocks.iter().map(|b| [b.lo, b.hi])
    }

    /// The same, and where the gate stands when it is open. A way leads round
    /// its leaves.
    pub(crate) fn lasting(&self) -> impl Iterator<Item = [Vec2; 2]> + '_ {
        self.solids().chain(self.leaves.iter().copied())
    }

    /// How far the ground rises towards the east and the north on one metre.
    pub(crate) fn rise(&self, p: Vec2) -> Vec2 {
        let Rect { lo, hi } = self.floor.bounds;
        let z = |d: Vec2| {
            let ground = || self.floor.sample((p + d).clamp(lo, hi - 0.01));
            self.aloft(p + d, true).unwrap_or_else(ground)
        };
        Vec2::AXES.map(|d| z(0.5 * d) - z(-0.5 * d)).into()
    }

    /// How much of his speed one keeps who goes this way from here, up or down
    /// a slope. Whoever runs loses more of it uphill.
    pub(crate) fn climbs(&self, at: Vec2, way: Vec2, runs: bool) -> f32 {
        let rise = self.rise(at).dot(way).clamp(-0.5, 0.5);
        1. - if runs { 1.1 } else { 0.6 } * rise.max(0.) - 0.3 * (-rise).max(0.)
    }

    /// How fast one goes at most this way from here, if there are steps.
    pub(crate) fn stair(&self, at: Vec2, way: Vec2, runs: bool) -> Option<f32> {
        if way == Vec2::ZERO {
            return None;
        }
        let [long, rise] = treads(at, way, &|p| self.ground_height(p))?;
        let steep = (rise.abs() / long - USUAL).clamp(0., 0.45);
        let quick = QUICK[usize::from(runs)] - SLOWER * steep;
        Some(STAIRS[usize::from(runs)][usize::from(rise < 0.)].min(quick * long))
    }

    /// How fast somebody goes here who would go like this on level ground.
    pub(crate) fn goes(&self, at: Vec2, wish: Vec2) -> Vec2 {
        let (way, speed) = (wish.normalize_or_zero(), wish.length());
        let runs = speed > RUNS;
        let most = self.stair(at, way, runs).unwrap_or(f32::MAX);
        way * (speed * self.climbs(at, way, runs)).min(most)
    }

    pub fn clear(&self, p: Vec2) -> bool {
        if let Some(clear) = self.clear_above(p) {
            return clear;
        }
        let area = self.floor.bounds;
        p.cmpge(area.lo + RADIUS).all()
            && p.cmple(area.hi - RADIUS).all()
            && self.others().all(|b| b.distance(p) >= RADIUS)
            && self
                .barriers(p, Vec2::ZERO)
                .iter()
                .all(|b| b.separation(p).length_squared() >= RADIUS * RADIUS)
    }

    /// A guided interaction checks many small steps in the same area.
    /// Cull once around its pivot. Check the moving obstacles afresh
    /// for each step, using the same swept disk as ordinary travel.
    pub fn nearby(&self, pivot: Vec2, reach: f32) -> impl Fn(Vec2, Vec2, &[Obstacle]) -> bool {
        let radius = (reach + CLEARANCE).powi(2);
        let fixed: Vec<Rect> = self
            .blocks
            .iter()
            .copied()
            .filter(|b| b.separation(pivot).length_squared() <= radius)
            .collect();
        let area = self.floor.bounds;
        move |p, q, moving| {
            for at in [p, q] {
                if at.distance_squared(pivot) > reach * reach
                    || at.cmplt(area.lo + RADIUS).any()
                    || at.cmpgt(area.hi - RADIUS).any()
                    || fixed
                        .iter()
                        .any(|b| b.separation(at).length_squared() < RADIUS * RADIUS)
                    || moving.iter().any(|b| b.distance(at) < RADIUS)
                {
                    return false;
                }
            }
            let mut hit = Contact {
                fraction: 1.,
                normal: Vec2::ZERO,
            };
            for b in &fixed {
                b.sweep(p, q - p, &mut hit);
            }
            for b in moving {
                b.sweep(p, q - p, &mut hit);
            }
            hit.fraction == 1.
        }
    }

    /// Separating axes for a level, two-handed load against the same
    /// solids as the walker. Only the source and receiving boards admit
    /// overlap, and only while the base is above their working surfaces.
    pub fn admits(&self, base: Vec3, along: Vec2, extent: Vec2, boards: [Vec3; 2]) -> bool {
        let p = base.truncate();
        let across = along.perp();
        let span = extent.x * along.abs() + extent.y * across.abs();
        let load = Obstacle {
            centre: p,
            along,
            half: extent,
        };
        if (p - span).cmplt(self.floor.bounds.lo).any()
            || (p + span).cmpgt(self.floor.bounds.hi).any()
            || self.others().any(|b| b.intersects(load))
        {
            return false;
        }
        for &b in &self.blocks {
            if (p + span).cmplt(b.lo).any() || (p - span).cmpgt(b.hi).any() {
                continue;
            }
            let center = 0.5 * (b.lo + b.hi);
            let dims = 0.5 * (b.hi - b.lo);
            let d = p - center;
            if d.dot(along).abs() > extent.x + along.abs().dot(dims)
                || d.dot(across).abs() > extent.y + across.abs().dot(dims)
            {
                continue;
            }
            if boards
                .into_iter()
                .any(|top| base.z >= top.z - 0.001 && b.separation(top.truncate()) == Vec2::ZERO)
            {
                continue;
            }
            return false;
        }
        true
    }

    /// Whether something that is longer than a man has room there, such as a
    /// horse. Every solid counts, whoever or whatever it is.
    pub(crate) fn holds(&self, body: Obstacle) -> bool {
        let span = body.along.abs() * body.half.x + body.along.perp().abs() * body.half.y;
        let [lo, hi] = [body.centre - span, body.centre + span];
        let area = self.floor.bounds;
        lo.cmpge(area.lo).all()
            && hi.cmple(area.hi).all()
            && !self.others().any(|b| b.intersects(body))
            && !self.within(lo, hi, |b| {
                b.lo.cmple(hi).all() && b.hi.cmpge(lo).all() && b.solid().intersects(body)
            })
    }

    /// The nearest place to this one where a man has room, people and horses
    /// counted, on the same side of every wall. None if there is none near.
    pub(crate) fn nearest(&self, p: Vec2) -> Option<Vec2> {
        const WAYS: usize = 24;
        if self.clear(p) {
            return Some(p);
        }
        // What he is inside of does not stand between.
        let open = |q: &Vec2| {
            let way = Obstacle {
                centre: 0.5 * (p + q),
                along: (q - p).normalize_or(Vec2::X),
                half: Vec2::new(0.5 * p.distance(*q), 0.),
            };
            let moves = |b: &Obstacle| b.distance(p) > 0. && b.intersects(way);
            !self.others().any(moves)
                && !self.within(p.min(*q), p.max(*q), |b| {
                    b.separation(p) != Vec2::ZERO && b.solid().intersects(way)
                })
        };
        let rings = std::iter::successors(Some(RINGS[0]), |far| Some(far * RINGS[1]));
        rings.take_while(|far| *far < ASIDE).find_map(|far| {
            let turn = |i| Vec2::from_angle(i as f32 * std::f32::consts::TAU / WAYS as f32);
            let all = (0..WAYS).map(|i| p + far * turn(i));
            all.into_iter().find(|q| self.clear(*q) && open(q))
        })
    }

    /// Manual travel only. Whoever is not clear, because somebody has come to
    /// stand there or he lands after free inspection, is at the nearest place
    /// that is, and goes no farther. The start is only for whoever has none.
    pub fn step(&self, eye: Vec3, displacement: Vec3) -> Vec3 {
        let mut p = eye.truncate();
        let mut v = displacement.truncate();
        if !self.clear(p) || !v.is_finite() {
            p = self.nearest(p).unwrap_or(self.home);
            v = Vec2::ZERO;
        }
        for _ in 0..6 {
            if v.length_squared() < 1.0e-14 {
                break;
            }
            let mut hit = Contact {
                fraction: 1.,
                normal: Vec2::ZERO,
            };
            if let Some(above) = self.above(p) {
                above.iter().for_each(|b| b.sweep(p, v, &mut hit));
            } else {
                for b in self.barriers(p, v) {
                    b.sweep(p, v, &mut hit);
                }
                for b in self.others() {
                    b.sweep(p, v, &mut hit);
                }
            }
            let next = p + v * hit.fraction;
            if !self.clear(next) {
                break;
            }
            p = next;
            if hit.fraction == 1. {
                break;
            }
            v *= 1. - hit.fraction;
            let tangent = hit.normal.perp();
            v = tangent * v.dot(tangent);
        }
        let ground = || self.floor.support(p);
        p.extend(EYE + self.aloft(p, true).unwrap_or_else(ground))
    }
}

#[cfg(test)]
mod site_tests;

#[cfg(test)]
mod review_walks;

#[cfg(test)]
mod takeover_tests;

#[cfg(test)]
pub(crate) mod yard_tests;

#[cfg(test)]
mod tests {
    use super::*;
    use std::{path::Path, sync::OnceLock};

    fn room() -> &'static (Scene, Footing) {
        static ROOM: OnceLock<(Scene, Footing)> = OnceLock::new();
        ROOM.get_or_init(|| {
            let scene = Scene::load(Path::new("fixtures/aperture/aperture.json")).unwrap();
            let floor = Footing::new(&scene).unwrap();
            (scene, floor)
        })
    }

    #[test]
    fn a_turning_panel_sweeps_the_walker_and_rejects_a_crossing_load() {
        for i in 0..61 {
            let a = Vec2::from_angle(i as f32 * 0.107);
            let b = a.perp();
            let centre = Vec2::new(-1.1, 9.68);
            let solid = Obstacle {
                centre,
                along: a,
                half: Vec2::new(0.85, 0.07),
            };
            let mut hit = Contact {
                fraction: 1.,
                normal: Vec2::ZERO,
            };
            solid.sweep(centre + 2. * b, -5. * b, &mut hit);
            assert!((5. * hit.fraction - (2. - 0.07 - CLEARANCE)).abs() < 2e-6);
            assert!(hit.normal.abs_diff_eq(b, 2e-6));
            let load = Obstacle {
                centre: centre + 0.37 * b,
                along: b,
                half: Vec2::new(0.31, 0.17),
            };
            assert!(solid.intersects(load));
            assert!(load.intersects(solid));
            assert!(!solid.intersects(Obstacle {
                centre: centre + 0.39 * b,
                ..load
            }));
            assert!(!load.intersects(Obstacle {
                centre: centre + 1.03 * a,
                ..solid
            }));
        }
    }

    #[test]
    fn something_long_has_room_only_where_it_does_not_reach_into_a_solid() {
        let ends = [Vec2::splat(-9.), Vec2::splat(9.)];
        // A lane between two walls that is just wide enough, and a post.
        let solids = [[-3., 1., 3., 1.2], [-3., -0.2, 3., 0.], [5., 5., 5.1, 5.1]];
        let mut floor = Footing::level(ends, Vec2::splat(-5.)).unwrap();
        floor = floor.with_solids(&solids);
        let horse = |x: f32, y: f32, turn: f32| Obstacle {
            centre: Vec2::new(x, y),
            along: Vec2::from_angle(turn.to_radians()),
            half: Vec2::new(0.9, 0.3),
        };
        for (body, room) in [
            (horse(0., 0.5, 0.), true),
            (horse(0., 0.5, 40.), false),
            (horse(0., 0.5, 180.), true),
            (horse(5., 4., 0.), true),
            (horse(5., 4., 90.), true),
            (horse(5.05, 4.15, 90.), false),
            (horse(8.5, -5., 0.), false),
            (horse(8.5, -5., 90.), true),
        ] {
            assert_eq!(floor.holds(body), room, "{body:?}");
        }
        floor.moving.push(horse(5., 4.6, 0.));
        assert!(!floor.holds(horse(5., 4., 90.)));
    }

    #[test]
    fn camera_handoff_and_swept_leaf() {
        let (scene, f) = room();
        let id = scene
            .parts
            .iter()
            .position(|p| p.kind == Kind::Rigid)
            .unwrap();
        let part = &scene.parts[id];
        let mut ids =
            scene.indices[part.first as usize * 3..(part.first + part.count) as usize * 3].to_vec();
        ids.sort_unstable();
        ids.dedup();
        let sweep = f.blocks.last().unwrap();
        for k in 0..=120 {
            let pose = scene.pose(Time::at(k as f32 / 120.)).unwrap();
            let eye = pose.camera.eye;
            assert_eq!(f.step(eye, Vec3::ZERO).truncate(), eye.truncate());
            for &j in &ids {
                let p = pose.transforms[id]
                    .transform_point3(scene.vertices[j as usize].position.truncate());
                assert_eq!(sweep.separation(p.truncate()), Vec2::ZERO);
            }
        }
        let home = f.step(scene.camera.eye, Vec3::ZERO);
        // Out of the post he comes down beside it, and from afar at the start.
        let post = Vec2::new(-0.48, -1.43);
        let beside = f.step(post.extend(2.9), Vec3::ZERO).truncate();
        assert!(f.clear(beside) && beside.distance(post) < 0.5);
        assert_eq!(f.step(Vec3::splat(-42.), Vec3::X), home);
        let other = Scene::load(Path::new("fixtures/room/room.json")).unwrap();
        assert!(Footing::new(&other).is_none());
    }

    #[test]
    fn stops_before_post_board_shutter_and_walls() {
        let (_, f) = room();
        for (x, stop) in [
            (-0.48, -1.696),
            (-0.95, -1.178),
            (0.34, -1.305),
            (1.31, -0.372),
        ] {
            let start = Vec3::new(x, -2.32, 1.6);
            let end = f.step(start, Vec3::Y * 10.);
            assert!((end.y - stop).abs() < 0.003, "{x} reached {end}");
            assert!(f.clear(end.truncate()));
            let mut p = start;
            for _ in 0..120 {
                p = f.step(p, Vec3::Y / 30.);
            }
            assert!(end.abs_diff_eq(p, 1.0e-5));
        }
        for (v, stop) in [(Vec3::X, 1.807), (-Vec3::X, 1.807), (-Vec3::Y, 4.153)] {
            let end = f.step(Vec3::new(0., -2.32, 1.6), v * 10.);
            assert!((end.dot(v) - stop).abs() < 0.003);
        }
    }

    #[test]
    fn slide_remains_mobile_at_a_corner_and_at_low_speed() {
        let (_, f) = room();
        let corner = f.step(Vec3::new(1.4, -3.0, 1.6), Vec3::new(3., 3., 0.));
        assert!(f.clear(corner.truncate()));
        let wall = f.step(Vec3::new(0., -2.32, 1.6), Vec3::X * 3.);
        let mut p = wall;
        for _ in 0..200 {
            p = f.step(p, Vec3::new(0.0001, 0.001, 0.));
        }
        assert!((p.x - wall.x).abs() < 1.0e-6 && (p.y - wall.y - 0.2).abs() < 0.0001);
        assert!(f.step(p, -Vec3::X).x < p.x - 0.99);
        let mut hit = Contact {
            fraction: 1.,
            normal: Vec2::ZERO,
        };
        let square = Rect {
            lo: Vec2::ZERO,
            hi: Vec2::ONE,
        };
        square.sweep(-Vec2::ONE, Vec2::splat(2.), &mut hit);
        assert!((hit.fraction - (1. - CLEARANCE / 2_f32.sqrt()) * 0.5).abs() < 1.0e-5);
        assert!(hit.normal.abs_diff_eq(-Vec2::ONE.normalize(), 1.0e-5));
    }

    #[test]
    fn rounded_shutter_contact_keeps_the_tangential_remainder() {
        let (_, floor) = room();
        // This first step meets the shutter almost head-on. The previous
        // solver repeated the zero-time contact and lost 6 mm of slide.
        let p = Vec3::new(0.69377774, -1.2313138, EYE);
        let d = Vec3::new(-0.042338498, 0.045975015, 0.);
        let end = floor.step(p, d);
        assert!(floor.clear(end.truncate()));
        assert!(
            end.truncate()
                .abs_diff_eq(Vec2::new(0.69771, -1.22670), 0.0001),
            "{end}"
        );
        // Suppressing a roundoff re-hit must not disable a second, real
        // approach to the same piece.
        let normal = floor
            .blocks
            .last()
            .unwrap()
            .separation(end.truncate())
            .normalize();
        let inward = floor.step(end, -0.01 * normal.extend(0.));
        assert!(floor.clear(inward.truncate()));
        assert!(inward.distance(end) < 0.0005);
    }

    #[test]
    fn route_around_post_at_floor_height() {
        let (scene, f) = room();
        let mut eye = f.step(scene.camera.eye, Vec3::ZERO);
        for (x, y) in [
            (-1.1, -1.26),
            (-1.1, -1.95),
            (0.34, -1.95),
            (0.34, -1.31),
            (1.31, -1.31),
            (1.31, -0.38),
            (1.31, -2.52),
            (-1.24, -2.52),
        ] {
            let target = Vec2::new(x, y);
            for _ in 0..160 {
                let delta = (target - eye.truncate()).clamp_length_max(1.25 / 60.);
                let next = f.step(eye, delta.extend(0.4));
                assert!(f.clear(next.truncate()));
                assert!((next.z - eye.z).abs() < 0.004);
                assert!((next.z - EYE - f.floor.sample(next.truncate())).abs() < 0.012);
                eye = next;
            }
            assert!(
                target.abs_diff_eq(eye.truncate(), 1.0e-5),
                "{eye} failed to reach {target}"
            );
        }
    }
}
