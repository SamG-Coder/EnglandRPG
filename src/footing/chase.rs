//! Optional player camera collision. Build while the scene still owns its
//! CPU meshes. Keep compact solid columns and detailed footing after the
//! renderer releases its triangle buffers.

mod leaves;
mod shells;
mod solid;
mod support;
#[cfg(test)]
mod tests;

use super::{CLEARANCE, EYE, Floor, Footing, Kind, Rect, Scene};
use crate::{
    nvidia::layers::Layer,
    people::{Ground, Wall},
    pond::Waters,
};
use glam::{IVec2, Mat4, Vec2, Vec3};
use leaves::Leaves;
use shells::Shells;
use solid::{Arm, Solids};
use std::{collections::HashMap, sync::Arc};
use support::Support;

/// Metres of a line of sight that are looked at in one piece, and from one
/// point over the ground to the next.
const PIECE: f32 = 8.;
const GROUND: f32 = 1.5;
/// The lens stays so far above the water.
const LENS: f32 = 0.18;
/// No roof is higher over the ground.
const HIGH: f32 = 30.;

// The walk controller resolves up to 240 substeps per second. Include all
// barriers reachable from a cell in a short sweep in their original order.
const SHORT_STEP: f32 = 0.25;

fn sector(p: Vec2) -> IVec2 {
    (p * 0.5).floor().as_ivec2()
}

#[derive(Default)]
pub(super) struct Geometry {
    solids: Solids,
    /// The walls of whatever has many copies.
    shells: Shells,
    /// The cloths of the market, for the lens of a talk.
    cloths: Shells,
    support: Support,
    leaves: Leaves,
    /// The showroom stands on one deck that lets nothing through.
    deck: bool,
    gate_heights: Vec<[f32; 2]>,
    sectors: HashMap<IVec2, Vec<Rect>>,
}

/// The pond, and the solids without the boxes that keep others out of it.
/// Sectors without such a box are left out.
pub(super) struct Water {
    pond: Arc<Waters>,
    blocks: Vec<Rect>,
    sectors: HashMap<IVec2, Vec<Rect>>,
}

impl Water {
    fn new(pond: &Arc<Waters>, blocks: &[Rect], sectors: &HashMap<IVec2, Vec<Rect>>) -> Self {
        let keeps = |r: &Rect| pond.keeps_out([r.lo.x, r.lo.y, r.hi.x, r.hi.y]);
        let free = |all: &[Rect]| all.iter().copied().filter(|r| !keeps(r)).collect();
        let shores = sectors.iter().filter(|(_, all)| all.iter().any(keeps));
        Self {
            blocks: free(blocks),
            sectors: shores.map(|(at, all)| (*at, free(all))).collect(),
            pond: pond.clone(),
        }
    }
}

fn material(scene: &Scene, index: u32) -> Layer {
    // Use the exporter's surface directory even with neural rendering off.
    // Respect the same special cases as the first hit in layers.glsl.
    let vertex = &scene.vertices[index as usize];
    let uv = vertex.uv;
    if vertex.color.w > 0.5 {
        return Layer::Light;
    }
    if uv.z < 0. {
        return if uv.w > 0. {
            Layer::Leaves
        } else {
            Layer::Other
        };
    }
    if uv.w > 1. {
        return Layer::Water;
    }
    if uv.w < 0. {
        return Layer::Soil;
    }
    scene.layers.of(uv.z as u32)
}

impl Geometry {
    fn build(floor: &Footing, scene: &Scene) -> Self {
        let mut geometry = Self {
            deck: scene.site.is_none() && scene.level_deck().is_some(),
            ..Self::default()
        };
        for &r in &floor.blocks {
            let pad = CLEARANCE + SHORT_STEP;
            let lo = sector((r.lo - pad).max(floor.floor.bounds.lo));
            let hi = sector((r.hi + pad).min(floor.floor.bounds.hi));
            for y in lo.y..=hi.y {
                for x in lo.x..=hi.x {
                    geometry
                        .sectors
                        .entry(IVec2::new(x, y))
                        .or_default()
                        .push(r);
                }
            }
        }
        let indices = |part: &crate::motion::Part| scene.corners(part);
        let point = |id: u32| scene.vertices[id as usize].position.truncate();
        let terrain = |part: &crate::motion::Part| {
            part.kind == Kind::Static
                && (part.name.starts_with("Ground |")
                    || part.name.starts_with("Floor | trodden earth"))
        };
        let mut ground = Vec::new();
        let mut caps = Vec::new();
        let mut runs = Vec::new();
        let mut bark = vec![0.; scene.parts.len()];
        geometry.gate_heights.resize(floor.moving.len(), [0.; 2]);
        for (id, part) in scene.parts.iter().enumerate() {
            let ids = indices(part);
            if part.kind == Kind::Foliage && part.name == "bark" {
                let top = ids.iter().map(|&i| point(i).z).fold(0., f32::max);
                bark[id] = top;
            }
            if part.kind == Kind::Interactive {
                let mut lo = Vec3::INFINITY;
                let mut hi = Vec3::NEG_INFINITY;
                for &i in ids {
                    let v = point(i);
                    lo = lo.min(v);
                    hi = hi.max(v);
                }
                for (bounds, gate) in geometry.gate_heights.iter_mut().zip(&floor.moving) {
                    if gate.distance((0.5 * (lo + hi)).truncate()) < 0.01 {
                        *bounds = [lo.z, hi.z];
                    }
                }
            }
            if terrain(part) {
                ground.push(ids);
                continue;
            }
            if part.kind != Kind::Static
                || part.layer.is_some()
                || scene
                    .site
                    .as_ref()
                    .is_some_and(|site| site.patches.contains_key(&part.name))
            {
                continue;
            }
            let layer = material(scene, ids[0]);
            if matches!(
                layer,
                Layer::Grass | Layer::Leaves | Layer::Water | Layer::Light
            ) {
                continue;
            }
            runs.extend(ids.chunks(3 * 32_768));
            if matches!(layer, Layer::Soil | Layer::Stone) {
                caps.push((ids, layer == Layer::Stone));
            }
        }
        let vertices = &scene.vertices;
        ((geometry.support, geometry.solids), geometry.leaves) = rayon_core::join(
            || {
                rayon_core::join(
                    || Support::build(&floor.floor, vertices, &ground, &caps),
                    || Solids::build(vertices, &runs),
                )
            },
            || Leaves::build(scene, floor.floor.bounds),
        );
        for (part, &top) in scene.parts.iter().zip(&bark) {
            if top > 0. {
                geometry.trunk(floor, part.placement, top);
            }
        }
        if let Some(site) = &scene.site {
            let names: Vec<_> = scene.parts.iter().map(|it| it.name.as_str()).collect();
            geometry.shells = Shells::build(site, &names);
            geometry.cloths = Shells::cloths(scene, site, &names);
            for placement in &site.instances {
                let top = bark[placement.prototype];
                if top > 0. {
                    geometry.trunk(floor, placement.matrix, top);
                }
            }
        }
        geometry
    }

    // Use the planted trunk radius from the same obstacles as the walker.
    // Leaf cards, wind motion and draped grass prototypes are not solids.
    fn trunk(&mut self, floor: &Footing, matrix: Mat4, top: f32) {
        let base = matrix.w_axis.truncate();
        let p = base.truncate();
        let bounds = floor.floor.bounds;
        if p.cmplt(bounds.lo - 7.).any() || p.cmpgt(bounds.hi + 7.).any() {
            return;
        }
        if let Some(rect) = floor
            .blocks
            .iter()
            .find(|r| (0.5 * (r.lo + r.hi)).abs_diff_eq(p, 0.001))
        {
            let radius = 0.5 * (rect.hi - rect.lo).min_element();
            self.solids.stem(base, radius, top * matrix.z_axis.z);
        }
    }
}

#[cfg(test)]
impl Footing {
    /// The west of the pond with its bank, and the boxes in its shallows.
    pub(crate) fn basin() -> Self {
        let pond = crate::pond::Pond::read().unwrap();
        let lo = Vec2::new(-66., -312.);
        let (pitch, cols, rows) = (0.125, 145, 129);
        let at = |i: usize| lo + pitch * Vec2::new((i % cols) as f32, (i / cols) as f32);
        let bed = |p: Vec2| pond.level - pond.bed(p);
        let floor = Floor {
            bounds: Rect {
                lo,
                hi: at(cols * rows - 1),
            },
            scale: Vec2::splat(pitch.recip()),
            cols,
            heights: (0..cols * rows).map(|i| bed(at(i))).collect(),
        };
        let boxes = (0..60).map(|i| {
            let low = Vec2::new(-61.6, -311.5 + 0.24 * i as f32);
            Rect {
                lo: low,
                hi: Vec2::new(-49., low.y + 0.246),
            }
        });
        let blocks: Vec<_> = boxes.collect();
        Self {
            floor,
            water: Some(Arc::new(Water::new(
                &Arc::new(Waters::Mill(pond)),
                &blocks,
                &HashMap::new(),
            ))),
            blocks,
            added: 0,
            later: vec![],
            doors: vec![],
            aloft: None,
            moving: vec![],
            leaves: vec![],
            home: Vec2::new(-64., -301.),
            camera: None,
            wades: false,
        }
    }
}

impl Footing {
    pub(super) fn barriers(&self, p: Vec2, displacement: Vec2) -> &[Rect] {
        if let Some(water) = self.water.as_ref().filter(|_| self.wades) {
            if displacement.length_squared() > SHORT_STEP * SHORT_STEP {
                return &water.blocks;
            }
            if let Some(all) = water.sectors.get(&sector(p)) {
                return all;
            }
            if self.camera.is_none() {
                return &water.blocks;
            }
        }
        if let Some(g) = &self.camera
            && displacement.length_squared() <= SHORT_STEP * SHORT_STEP
        {
            g.sectors.get(&sector(p)).map_or(&[], Vec::as_slice)
        } else {
            &self.blocks
        }
    }

    /// Whether this is so for one of the barriers that reach into the
    /// rectangle between these corners. It can be asked about others too.
    pub(super) fn within(&self, lo: Vec2, hi: Vec2, mut is: impl FnMut(&Rect) -> bool) -> bool {
        let Some(g) = &self.camera else {
            return self.blocks.iter().any(is);
        };
        let [from, to] = [sector(lo), sector(hi)];
        (from.y..=to.y).any(|y| {
            (from.x..=to.x).any(|x| {
                let near = g.sectors.get(&IVec2::new(x, y));
                near.is_some_and(|all| all.iter().any(&mut is))
            })
        })
    }

    /// Whether this lies deep inside something that nobody can walk into, such
    /// as a house that is shut. What stands round it need not hide it. One can
    /// see into such a house through an open shop front, but nothing in there
    /// is lit.
    pub fn shut_in(&self, p: Vec2) -> bool {
        const DEEP: f32 = 0.6;
        let ways = [Vec2::ZERO, Vec2::X, Vec2::NEG_X, Vec2::Y, Vec2::NEG_Y];
        ways.iter().all(|way| {
            let q = p + *way * DEEP;
            self.within(q, q, |it| it.separation(q) == Vec2::ZERO)
        })
    }

    /// Only the third-person viewer needs a volume for arm obstruction.
    pub fn prepare_camera(&mut self, scene: &Scene) {
        let geometry = Geometry::build(self, scene);
        let pond = scene.site.as_ref().and_then(|site| site.pond.as_ref());
        self.water = pond.map(|it| Arc::new(Water::new(it, &self.blocks, &geometry.sectors)));
        self.camera = Some(Arc::new(geometry));
    }

    /// Whoever looks out of his own eyes has no lens behind him that something
    /// could stop. All that he needs to know is where the water is.
    pub fn prepare_water(&mut self, scene: &Scene) {
        let pond = scene.site.as_ref().and_then(|site| site.pond.as_ref());
        let none = HashMap::new();
        self.water = pond.map(|it| Arc::new(Water::new(it, &self.blocks, &none)));
    }

    /// Metres of water over the bed, where anybody can wade.
    pub(crate) fn depth(&self, p: Vec2) -> f32 {
        let bounds = self.floor.bounds;
        let Some(water) = self.water.as_ref() else {
            return 0.;
        };
        if p.cmplt(bounds.lo + 0.1).any() || p.cmpgt(bounds.hi - 0.1).any() {
            return 0.;
        }
        water.pond.depth(p, self.floor.support(p))
    }

    /// The pond or whatever other water there is.
    pub(crate) fn pond(&self) -> Option<&Waters> {
        self.water.as_ref().map(|water| &*water.pond)
    }

    /// How thick the rushes stand in its water there, up to one.
    pub(crate) fn reeds(&self, p: Vec2) -> f32 {
        self.pond().map_or(0., |it| it.reeds(p))
    }

    /// How high the water stands there, if there is any round about.
    pub(crate) fn water_level(&self, p: Vec2) -> Option<f32> {
        self.water.as_ref().and_then(|water| water.pond.level(p))
    }

    /// The lens slides along over the pond and never dips into it.
    pub fn over_water(&self, lens: Vec3) -> Vec3 {
        let p = lens.truncate();
        let wet = |water: &&Arc<Water>| water.pond.shore(p) > 0.;
        let level = self
            .water
            .as_ref()
            .filter(wet)
            .and_then(|it| it.pond.level(p));
        level.map_or(lens, |level| lens.with_z(lens.z.max(level + LENS)))
    }

    /// Metres at the boot, without the nine-point smoothing used by the eye.
    pub fn ground_height(&self, p: Vec2) -> f32 {
        if let Some(high) = self.aloft(p, false) {
            return high;
        }
        self.camera
            .as_ref()
            .map_or_else(|| self.floor.grade(p), |g| g.support.height(&self.floor, p))
    }

    /// One where the ground is earth or grass, zero on masonry and on the
    /// floor of the showroom.
    pub(crate) fn earthen(&self, p: Vec2) -> f32 {
        self.camera.as_ref().map_or(0., |g| {
            f32::from(!g.deck && g.support.earthen(&self.floor, p))
        })
    }

    /// Furthest safe arm length in metres. Cast the entire segment, never
    /// just the endpoint, including a wide camera turn on a long frame.
    pub fn camera_distance(&self, origin: Vec3, requested: Vec3, radius: f32) -> f32 {
        let lifted = self.over_water(requested);
        let Some(mut arm) = self.among_solids(origin, lifted, radius) else {
            return 0.;
        };
        self.floor
            .cast(&mut arm, self.camera.as_ref().map(|g| &g.support));
        arm.length = arm.length.min(self.lens_reach(origin, lifted, radius));
        if lifted == requested {
            return arm.length;
        }
        arm.length * (origin.distance(requested) / origin.distance(lifted))
    }

    /// No cloth of a stall hangs between these two points.
    pub fn past_the_cloths(&self, from: Vec3, to: Vec3) -> bool {
        let mut arm = Arm::new(from, to, 0.02);
        let whole = arm.length;
        if let Some(it) = &self.camera {
            it.cloths.cast(&mut arm);
        }
        arm.length > whole - 0.01
    }

    /// Metres along the arm at which the lens still sees him and not the
    /// leaves between them, or on the stairs the edge of the floor above.
    pub fn view_distance(&self, him: Vec3, lens: Vec3) -> f32 {
        let far = him.distance(lens);
        let leaves = (self.camera.as_ref()).map_or(far, |g| g.leaves.view(him, lens));
        if self.railed() {
            leaves.min(self.past_the_floor(him, lens))
        } else {
            leaves
        }
    }

    /// His breast is seen under that edge when his head is above it already. So
    /// the lens comes closer until nothing is between it and his crown.
    fn past_the_floor(&self, him: Vec3, lens: Vec3) -> f32 {
        const PARTS: usize = 12;
        const LEAST: f32 = 0.2;
        let crown = him + Vec3::Z * 0.75;
        let share = |i: usize| i as f32 / PARTS as f32;
        let open = |i: &usize| {
            let at = him.lerp(lens, share(*i));
            let far = crown.distance(at) - 0.01;
            let arm = self.among_solids(crown, at, 0.04);
            arm.is_some_and(|arm| arm.length > far) && self.lens_reach(crown, at, 0.04) > far
        };
        let part = (1..=PARTS).rev().find(open).map_or(0., share);
        him.distance(lens) * part.max(LEAST)
    }

    /// Metres that a hand, a blade or a drop gets before anything solid.
    /// The camera takes a cell of sloping ground for a block as high as its
    /// highest corner. This follows the ground itself.
    pub(crate) fn solid_distance(&self, origin: Vec3, requested: Vec3, radius: f32) -> f32 {
        let Some(arm) = self.among_solids(origin, requested, radius) else {
            return 0.;
        };
        let sunk = |t: f32| {
            let p = arm.at(t);
            p.z - radius < self.ground_height(p.truncate())
        };
        let steps = (arm.length / 0.05).ceil().max(1.);
        let mut free = 0.;
        for i in 0..=steps as usize {
            let mut t = arm.length * i as f32 / steps;
            if sunk(t) {
                // Halve the stretch in which it meets the ground.
                for _ in 0..8 {
                    let middle = 0.5 * (free + t);
                    if sunk(middle) {
                        t = middle;
                    } else {
                        free = middle;
                    }
                }
                return free;
            }
            free = t;
        }
        arm.length
    }

    /// Whether one point can be seen from the other. Leaves, grass and people
    /// hide nothing.
    pub fn in_sight(&self, from: Vec3, to: Vec3) -> bool {
        let way = to - from;
        let far = way.length();
        // A long line would meet everything beside it too, so it is cut.
        let parts = (far / PIECE).ceil().max(1.);
        let at = |i: usize| from + way * (i as f32 / parts);
        let open = |i: usize| {
            let (a, b) = (at(i), at(i + 1));
            let whole = |arm: Arm| arm.length >= a.distance(b) - 1e-3;
            if self.camera.is_some() {
                return self.among_solids(a, b, 0.).is_some_and(whole);
            }
            let mut arm = Arm::new(a, b, 0.);
            for solid in &self.blocks[..self.blocks.len() - self.added] {
                arm.stop(solid.lo.extend(-HIGH), solid.hi.extend(HIGH));
            }
            whole(arm)
        };
        let above = |i: usize| {
            let p = from + way * (i as f32 / (far / GROUND).ceil().max(1.));
            p.z > self.ground_height(p.truncate())
        };
        (1..(far / GROUND).ceil() as usize).all(above) && (0..parts as usize).all(open)
    }

    /// Whether there is a roof over this point.
    pub fn covered(&self, at: Vec2) -> bool {
        let eye = at.extend(self.ground_height(at) + EYE);
        !self.in_sight(eye, eye + Vec3::Z * HIGH)
    }

    /// The way from one point to the other as far as walls, posts and gates
    /// leave it open.
    fn among_solids(&self, origin: Vec3, requested: Vec3, radius: f32) -> Option<Arm> {
        if !origin.is_finite() || !requested.is_finite() || !radius.is_finite() || radius < 0. {
            return None;
        }
        let mut arm = Arm::new(origin, requested, radius);
        if let Some(g) = &self.camera {
            let doors = self.doors.iter().map(|it| (&it.solid, &it.heights));
            for (gate, &[lo, hi]) in self.moving.iter().zip(&g.gate_heights).chain(doors) {
                if hi <= lo {
                    continue;
                }
                let local = |p: Vec3| gate.project(p.truncate() - gate.centre).extend(p.z);
                let mut cast = Arm::new(local(origin), local(requested), radius);
                cast.stop((-gate.half).extend(lo), gate.half.extend(hi));
                arm.length = arm.length.min(cast.length);
            }
            g.solids.cast(&mut arm);
            g.shells.cast(&mut arm);
        }
        Some(arm)
    }
}

/// A falling body meets the ground as a boot does, and every solid that
/// stops the camera arm.
impl Ground for Footing {
    fn height(&self, p: Vec2) -> f32 {
        self.ground_height(p)
    }

    fn stands(&self, at: Vec2) -> Vec2 {
        self.nearest(at).unwrap_or(at)
    }

    fn walls(&self, low: Vec2, high: Vec2, found: &mut Vec<Wall>) {
        let Some(g) = &self.camera else {
            return;
        };
        let level = self.ground_height(0.5 * (low + high));
        let (from, to) = (low.extend(level - 0.6), high.extend(level + 2.));
        // Pebbles, straw and the edge of a flagstone count as ground.
        let clutter = |p: Vec2| self.ground_height(p) + 0.10;
        let solids = g.solids.boxes(from, to, clutter);
        found.extend(solids.into_iter().map(|[low, high]| Wall { low, high }));
        g.shells.walls(from, to, found);
        // A gate leaf or shutter at an angle, as a row of short boxes.
        for (gate, &[lo, hi]) in self.moving.iter().zip(&g.gate_heights) {
            let reach = gate.half.length();
            if hi <= lo || gate.centre.clamp(low - reach, high + reach) != gate.centre {
                continue;
            }
            let half = gate.half.min_element().max(0.02);
            let steps = (gate.half.max_element() / half).ceil().min(24.);
            let along = if gate.half.x >= gate.half.y {
                gate.along * gate.half.x
            } else {
                gate.along.perp() * gate.half.y
            };
            for k in 0..=steps as usize {
                let p = gate.centre + along * (2. * k as f32 / steps - 1.);
                found.push(Wall {
                    low: (p - half).extend(lo),
                    high: (p + half).extend(hi),
                });
            }
        }
    }
}

impl Floor {
    fn cast(&self, arm: &mut Arm, detail: Option<&Support>) {
        let (lo, hi) = arm.bounds();
        let low = ((lo.truncate() - self.bounds.lo) * self.scale)
            .floor()
            .max(Vec2::ZERO)
            .as_ivec2();
        let high = ((hi.truncate() - self.bounds.lo) * self.scale)
            .floor()
            .as_ivec2();
        let w = self.cols;
        let max_x = high.x.min(w as i32 - 2);
        let max_y = high.y.min((self.heights.len() / w) as i32 - 2);
        let z = &self.heights;
        let step = self.scale.recip();
        let rise = detail.map_or(0., |s| s.rise);
        for y in low.y..=max_y {
            for x in low.x..=max_x {
                let i = y as usize * w + x as usize;
                let top = z[i].max(z[i + 1]).max(z[i + w]).max(z[i + w + 1]);
                if top + rise < lo.z {
                    continue;
                }
                // A narrow crown in the lane can stand above all four
                // corners. Read its finer samples only near the swept arm.
                let p = self.bounds.lo + Vec2::new(x as f32, y as f32) * step;
                let start = p.extend(lo.z);
                if arm.interval(start, (p + step).extend(top + rise)).is_none() {
                    continue;
                }
                let top = detail.map_or(top, |s| s.ceiling(i, top));
                if top >= lo.z {
                    arm.stop(start, (p + step).extend(top));
                }
            }
        }
    }
}
